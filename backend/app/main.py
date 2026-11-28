"""Aplicación FastAPI: WebSocket /ws y API REST (ARQUITECTURA §6, PLAN M10).

- **Una simulación activa a la vez:** es una herramienta de un solo usuario.
- **Eventos en vivo:** se reparten a los clientes **unidos** a la corrida: quien la inició con
  `START_SIMULATION` o quien envió `RESUME_FROM_SEQ` (con `seq: 0` para verla desde el inicio).
  Un cliente que solo se conecta no recibe eventos en vivo hasta unirse; así nunca recibe un
  evento antes que los anteriores que le faltan.
- **Replay:** solo al cliente que lo pide, enmarcado por `REPLAY_STATUS`, sin usar el LLM.
- **Reconexión (`RESUME_FROM_SEQ`):** mientras se reenvían los eventos guardados, el envío en
  vivo de esa conexión se detiene; después se descartan los `seq` ya enviados. Así no hay
  huecos, duplicados ni desorden.
- **Errores de comandos:** `COMMAND_ERROR` solo al cliente que envió el comando.

Para pruebas, `crear_app` acepta el cliente LLM, los componentes del motor y la base de datos.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.bus import BusEventos, Suscripcion
from app.componentes import componentes_por_defecto
from app.config import PerfilHardware, Settings
from app.database import Repositorio
from app.intervenciones import ErrorIntervencion
from app.llm_client import ClienteLLM, crear_cliente
from app.replay import reproducir
from app.schemas import (
    ADAPTADOR_COMANDO,
    ControlErrorComando,
    Envoltura,
    ErrorPayload,
    InjectEvent,
    Intervenir,
    PauseResume,
    Replay,
    ResumeFromSeq,
    StartSimulation,
)
from app.simulator import Componentes, ConfigCorrida, Simulacion

logger = logging.getLogger("app.main")

ORIGENES_PERMITIDOS = ["http://localhost:5173", "http://127.0.0.1:5173"]
DIR_ESCENARIOS = Path(__file__).resolve().parents[1] / "escenarios"


@dataclass
class EstadoApp:
    settings: Settings
    perfil: PerfilHardware
    repo: Repositorio
    bus: BusEventos
    cliente: ClienteLLM
    fabrica_componentes: Callable[[], Componentes]
    simulacion: Simulacion | None = None
    tarea: asyncio.Task[str] | None = None
    tareas_fondo: set[asyncio.Task[Any]] = field(default_factory=set)

    @property
    def en_curso(self) -> bool:
        return self.tarea is not None and not self.tarea.done()


def crear_app(
    settings: Settings | None = None,
    *,
    cliente: ClienteLLM | None = None,
    fabrica_componentes: Callable[[], Componentes] | None = None,
) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        perfil = settings.cargar_perfil()
        repo = await Repositorio.abrir(settings.db_path)
        cli = cliente or crear_cliente(settings, perfil)
        app.state.estado = EstadoApp(
            settings=settings,
            perfil=perfil,
            repo=repo,
            bus=BusEventos(repo),
            cliente=cli,
            fabrica_componentes=fabrica_componentes or componentes_por_defecto,
        )
        try:
            salud = await cli.salud()
            logger.info("Inferencia: %s", salud)
        except Exception as error:  # noqa: BLE001 - el Replay funciona sin LLM
            logger.warning("El servidor de inferencia no responde: %s", error)
        yield
        estado: EstadoApp = app.state.estado
        if estado.simulacion is not None and estado.en_curso:
            estado.simulacion.cancelar()
            estado.simulacion.reanudar()
        for tarea in [estado.tarea, *estado.tareas_fondo]:
            if tarea is not None:
                tarea.cancel()
                with contextlib.suppress(BaseException):
                    await tarea
        await cli.cerrar()
        await repo.cerrar()

    app = FastAPI(title="Simulador Multi-Agente Local", lifespan=ciclo_de_vida)
    app.add_middleware(
        CORSMiddleware, allow_origins=ORIGENES_PERMITIDOS, allow_methods=["*"], allow_headers=["*"]
    )

    def estado_de(app_: FastAPI) -> EstadoApp:
        estado: EstadoApp = app_.state.estado
        return estado

    # ------------------------------------------------------------------ REST

    @app.get("/api/salud")
    async def salud() -> dict[str, Any]:
        e = estado_de(app)
        try:
            inferencia = await e.cliente.salud()
        except Exception as error:  # noqa: BLE001
            inferencia = {"error": str(error)}
        return {
            "perfil": e.perfil.nombre,
            "modelos": sorted(set(e.perfil.modelos.model_dump().values())),
            "max_agentes": e.perfil.max_agentes,
            "inferencia": inferencia,
            "simulacion_activa": e.simulacion.run_id if e.en_curso and e.simulacion else None,
        }

    @app.get("/api/escenarios")
    async def escenarios() -> list[dict[str, str]]:
        lista = []
        for ruta in sorted(DIR_ESCENARIOS.glob("*.md")):
            texto = ruta.read_text(encoding="utf-8")
            titulo = texto.splitlines()[0].lstrip("# ").strip() if texto else ruta.stem
            cuerpo = "\n".join(line for line in texto.splitlines() if not line.startswith("#"))
            lista.append({"id": ruta.stem, "titulo": titulo, "texto": cuerpo.strip()})
        return lista

    @app.get("/api/simulaciones")
    async def simulaciones() -> list[dict[str, Any]]:
        return await estado_de(app).repo.listar_simulaciones()

    @app.get("/api/simulaciones/{run_id}")
    async def simulacion(run_id: str) -> dict[str, Any]:
        datos = await estado_de(app).repo.obtener_simulacion(run_id)
        if datos is None:
            raise HTTPException(404, f"No existe la simulación {run_id}")
        datos["agentes"] = [p.model_dump(mode="json") for p in datos.get("agentes", [])]
        datos["metricas"] = await estado_de(app).repo.metricas(run_id)
        return datos

    @app.get("/api/simulaciones/{run_id}/eventos")
    async def eventos(run_id: str, desde: int = 0) -> list[dict[str, Any]]:
        repo = estado_de(app).repo
        return [e.model_dump(mode="json") async for e in repo.eventos_desde(run_id, desde)]

    # ------------------------------------------------------------- WebSocket

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        await websocket.accept()
        conexion = Conexion(websocket, estado_de(app))
        await conexion.atender()

    return app


class Conexion:
    """Una conexión WebSocket: envío en vivo, comandos, Replay y reconexión."""

    def __init__(self, websocket: WebSocket, estado: EstadoApp) -> None:
        self.ws = websocket
        self.estado = estado
        self.suscripcion: Suscripcion = estado.bus.suscribir()
        self.ultimo_enviado: dict[str, int] = {}
        # Una conexión recibe eventos en vivo solo después de unirse a una corrida (START o
        # RESUME_FROM_SEQ). Antes se descartan: la reanudación los lee de la base, sin perder nada.
        self.unido = False
        self.envio_vivo = asyncio.Event()
        self.envio_vivo.set()
        self.lock_envio = asyncio.Lock()
        self.tarea_replay: asyncio.Task[None] | None = None

    async def enviar(self, texto: str) -> None:
        async with self.lock_envio:
            await self.ws.send_text(texto)

    async def enviar_envoltura(self, envoltura: Envoltura) -> None:
        self.ultimo_enviado[envoltura.run_id] = max(
            envoltura.seq, self.ultimo_enviado.get(envoltura.run_id, 0)
        )
        await self.enviar(envoltura.model_dump_json())

    async def error_comando(self, code: str, mensaje: str) -> None:
        payload = ErrorPayload(code=code, message=mensaje, recoverable=True)
        await self.enviar(ControlErrorComando(payload=payload).model_dump_json())

    async def atender(self) -> None:
        emisor = asyncio.create_task(self._emitir_en_vivo())
        try:
            while True:
                texto = await self.ws.receive_text()
                await self._comando(texto)
        except WebSocketDisconnect:
            pass
        finally:
            emisor.cancel()
            if self.tarea_replay is not None:
                self.tarea_replay.cancel()
            self.estado.bus.desuscribir(self.suscripcion)
            with contextlib.suppress(BaseException):
                await emisor

    async def _emitir_en_vivo(self) -> None:
        cola = self.suscripcion.cola
        cerrada = asyncio.create_task(self.suscripcion.cerrada.wait())
        try:
            while True:
                siguiente = asyncio.create_task(cola.get())
                hecho, _ = await asyncio.wait(
                    {siguiente, cerrada}, return_when=asyncio.FIRST_COMPLETED
                )
                if cerrada in hecho and siguiente not in hecho:
                    siguiente.cancel()
                    await self.error_comando(
                        "CLIENTE_LENTO",
                        f"{self.suscripcion.motivo}. Reconéctate con RESUME_FROM_SEQ.",
                    )
                    await self.ws.close()
                    return
                envoltura = siguiente.result()
                if not self.unido:
                    continue
                await self.envio_vivo.wait()
                if envoltura.seq <= self.ultimo_enviado.get(envoltura.run_id, 0):
                    continue  # ya enviado por una reconexión
                await self.enviar_envoltura(envoltura)
        finally:
            cerrada.cancel()

    async def _comando(self, texto: str) -> None:
        try:
            comando = ADAPTADOR_COMANDO.validate_json(texto)
        except ValidationError as error:
            await self.error_comando("COMANDO_INVALIDO", str(error.errors()[:3]))
            return
        if isinstance(comando, StartSimulation):
            await self._iniciar(comando)
        elif isinstance(comando, InjectEvent):
            if not self.estado.en_curso or self.estado.simulacion is None:
                await self.error_comando("SIN_SIMULACION", "No hay una simulación en curso.")
                return
            self.estado.simulacion.inyectar_evento(
                comando.texto, comando.direccion, comando.intensidad
            )
        elif isinstance(comando, PauseResume):
            if not self.estado.en_curso or self.estado.simulacion is None:
                await self.error_comando("SIN_SIMULACION", "No hay una simulación en curso.")
                return
            if comando.pausar:
                self.estado.simulacion.pausar()
            else:
                self.estado.simulacion.reanudar()
        elif isinstance(comando, Replay):
            if self.tarea_replay is not None:
                self.tarea_replay.cancel()
            self.tarea_replay = asyncio.create_task(
                reproducir(self.estado.repo, comando.run_id, comando.velocidad, self.enviar)
            )
        elif isinstance(comando, ResumeFromSeq):
            await self._reanudar(comando)
        elif isinstance(comando, Intervenir):
            if not self.estado.en_curso or self.estado.simulacion is None:
                await self.error_comando("SIN_SIMULACION", "No hay una simulación en curso.")
                return
            try:
                self.estado.simulacion.intervenir(comando.intervencion)
            except ErrorIntervencion as error:
                await self.error_comando("INTERVENCION_INVALIDA", str(error))

    async def _iniciar(self, comando: StartSimulation) -> None:
        e = self.estado
        if e.en_curso:
            await self.error_comando("SIMULACION_EN_CURSO", "Ya hay una simulación en curso.")
            return
        errores = comando.errores_contra_perfil(e.perfil)
        if errores:
            await self.error_comando("FUERA_DEL_PERFIL", "; ".join(errores))
            return
        perfil = e.perfil
        if comando.modelo:
            modelos = perfil.modelos.model_copy(update={"agentes": comando.modelo})
            perfil = perfil.model_copy(update={"modelos": modelos})
        componentes = e.fabrica_componentes()
        config = ConfigCorrida(
            comando.texto_semilla, comando.agentes, comando.rondas, comando.semilla, comando.regla,
            intervenciones=list(comando.intervenciones),
        )  # fmt: skip
        e.simulacion = Simulacion(
            config,
            cliente=e.cliente,
            bus=e.bus,
            repositorio=e.repo,
            settings=e.settings,
            perfil=perfil,
            componentes=componentes,
        )
        self.unido = True
        e.tarea = asyncio.create_task(self._correr(e.simulacion, gemela=comando.gemela))

    async def _correr(self, simulacion: Simulacion, *, gemela: bool) -> str:
        """Ejecuta la corrida y, si se pidió, su gemela a continuación (ARQUITECTURA §5.7). Mientras
        corre la gemela, es la simulación activa (pausa, eventos y RESUME apuntan a ella)."""
        run_id = await simulacion.ejecutar()
        estado = await self.estado.repo.obtener_simulacion(run_id)
        if gemela and estado is not None and estado["estado"] == "completada":
            self.estado.simulacion = simulacion.gemela()
            await self.estado.simulacion.ejecutar()
        return run_id

    async def _reanudar(self, comando: ResumeFromSeq) -> None:
        """Reenvía lo guardado después de `seq` sin perder ni duplicar eventos en vivo."""
        self.envio_vivo.clear()
        self.unido = True
        try:
            desde = max(comando.seq, self.ultimo_enviado.get(comando.run_id, 0))
            async for envoltura in self.estado.repo.eventos_desde(comando.run_id, desde):
                await self.enviar_envoltura(envoltura)
        finally:
            self.envio_vivo.set()


app = crear_app()
