"""Motor de rondas sincrónicas con instantánea y buffer de orden (README §5.2, PLAN M9).

Una corrida:

1. Construye el grafo (M5) y la población (M6); publica `SIMULATION_INIT`.
2. Por cada ronda:
   - activa los eventos pendientes y toma una **instantánea** del estado;
   - sortea el orden de turno con la semilla y lanza **todos** los turnos a la vez (el cliente
     LLM limita la concurrencia);
   - recorre los turnos **en orden de turno** (buffer de orden) y publica cada `AGENT_ACTION`;
   - al cerrar, aplica todos los cambios juntos, actualiza memorias y publica `ROUND_SUMMARY`.
3. Publica `FINAL_REPORT` y marca la corrida como completada.

Cada turno se calcula solo con la instantánea, así que el orden en que terminan las peticiones
en paralelo no cambia lo que ve ningún agente ni el orden de los eventos emitidos.

Los colaboradores (memoria, selección de mensajes y construcción del prompt) se inyectan con
`Componentes`, para poder probar el motor sin ellos y cambiarlos sin tocar este archivo.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import random
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ValidationError

from app.agent_factory import OpcionesPoblacion, Poblacion, construir_payload_init, crear_poblacion
from app.bus import BusEventos
from app.config import ParametrosRegla, PerfilHardware, Settings, configuracion_corrida
from app.database import Repositorio, nuevo_run_id
from app.evaluation import (
    a_filas,
    coherencia,
    distribucion_posturas,
    resumen_ronda,
    similitud_maxima,
)
from app.graph_builder import ErrorExtraccion, ResultadoGrafo, construir_grafo
from app.intervenciones import Control, ErrorIntervencion, GestorIntervenciones
from app.llm_client import ClienteLLM, LLMNoDisponible, resumir_errores
from app.prompts_turno import EventoTurno, MensajeTurno
from app.rumores import SeguimientoRumores, con_rumores, juzgar
from app.schemas import (
    Accion,
    AgentAction,
    Decision,
    ErrorPayload,
    EstadoAgente,
    Evaluacion,
    FinalReport,
    Intervencion,
    InterventionApplied,
    ModoControl,
    PerfilAgente,
    Postura,
    decision_desde_turno,
    modelo_decision_turno,
)
from app.seleccion import Publicacion
from app.stance import (
    EventoActivo,
    MensajeRecibido,
    RumorCreido,
    actualizar_confianza,
    actualizar_puntaje,
    calcular_efecto_rumores,
    discretizar,
)

logger = logging.getLogger("app.simulator")

AVISO = (
    "Simulación exploratoria con agentes de lenguaje sintéticos. Sus opiniones no representan "
    "a poblaciones reales y los resultados no constituyen una predicción."
)
MENSAJE_REPETICION = (
    "Tu publicación se parece demasiado a otras recientes. Aporta algo distinto: otro argumento, "
    "un dato, una pregunta o una propuesta. Responde solo con el JSON."
)
MAX_CARACTERES_SITUACION = 1200
VENTANA_REPETICION = 20


# ---------------------------------------------------------------------------
# Tipos del motor
# ---------------------------------------------------------------------------


# Los tipos de datos de la selección y del prompt son los de T-007 (`seleccion.py`) y T-008
# (`prompts_turno.py`); aquí se reexportan con el nombre que usa el motor.
MensajePrompt = MensajeTurno
EventoPrompt = EventoTurno


class Prompt(Protocol):
    """Lo mínimo que el motor necesita de un prompt armado (`PromptTurno` lo cumple)."""

    @property
    def mensajes(self) -> list[dict[str, str]]: ...

    @property
    def ids_mensajes(self) -> list[str]: ...


class MemoriaAgente(Protocol):
    def registrar(
        self, ronda: int, accion: Accion, contenido: str, objetivo_nombre: str | None
    ) -> None: ...

    def texto(self) -> str: ...

    def implantar(
        self, ronda: int, accion: Accion, contenido: str, objetivo_nombre: str | None = None
    ) -> None:
        """Recuerdo falso que el agente verá como propio (M9B)."""
        ...


Seleccionar = Callable[
    [str, Sequence[str], Sequence[Publicacion], dict[str, float], int, random.Random],
    list[Publicacion],
]
"""(agente_id, vecinos, publicaciones, influencia, k, rng) → publicaciones elegidas en orden."""


class ConstruirPrompt(Protocol):
    def __call__(
        self,
        *,
        perfil: PerfilAgente,
        estado: EstadoAgente,
        situacion_inicial: str,
        memoria: str,
        mensajes: Sequence[MensajePrompt],
        eventos: Sequence[EventoPrompt],
        ronda: int,
        rondas_totales: int,
        tau: float,
        umbral_confianza: float,
        directiva: str | None,
        num_ctx: int,
    ) -> Prompt: ...


@dataclass(frozen=True)
class Componentes:
    """Colaboradores del motor. Los reales vienen de T-007 (memoria y selección) y T-008
    (prompts); en las pruebas se reemplazan por versiones simples."""

    crear_memoria: Callable[[int], MemoriaAgente]
    seleccionar: Seleccionar
    construir_prompt: ConstruirPrompt


@dataclass(frozen=True)
class EventoExterno:
    id: str
    texto: str
    direccion: float
    intensidad: float


@dataclass(frozen=True)
class BaseCorrida:
    """Grafo y población ya construidos: la gemela los reutiliza en vez de volver a extraer."""

    grafo: ResultadoGrafo
    poblacion: Poblacion


@dataclass
class ConfigCorrida:
    texto_semilla: str
    n_agentes: int
    rondas: int
    semilla: int
    regla: ParametrosRegla = field(default_factory=ParametrosRegla)
    opciones_poblacion: OpcionesPoblacion = field(default_factory=OpcionesPoblacion)
    eventos_programados: dict[int, list[EventoExterno]] = field(default_factory=dict)
    """Eventos que se activan al inicio de la ronda indicada (para experimentos)."""
    intervenciones: list[Intervencion] = field(default_factory=list)
    """Intervenciones programadas (M9B), cada una con su ronda."""
    base: BaseCorrida | None = None
    """Si se indica, no se extrae el grafo ni se crea la población (corrida gemela)."""
    gemela_de: str | None = None
    """`run_id` de la corrida intervenida de la que esta es la gemela (README §5.7)."""


@dataclass(frozen=True)
class ResultadoTurno:
    agente_id: str
    decision: Decision
    x_nuevo: float
    confianza_nueva: float
    postura_nueva: Postura
    eventos_en_contexto: list[str]
    reintentos: int
    fallback: bool
    repetida: bool
    intentos_llm: list[int]
    validas_llm: list[bool]
    controlado: ModoControl | None = None
    rumores_recibidos: dict[str, list[str]] = field(default_factory=dict)
    """Rumor → autores de los mensajes etiquetados que el agente recibió en este turno."""


def validar_turno(valor: BaseModel) -> list[str]:
    """Reglas que la gramática no puede expresar (p. ej., responder exige texto).

    Se pasa como `validar` al cliente para que un incumplimiento sea un reintento con
    corrección, y no una excepción que detenga la corrida.
    """
    try:
        decision_desde_turno(valor)
    except ValidationError as error:
        return resumir_errores(error)
    return []


def semilla_derivada(*partes: object) -> int:
    """Semilla estable (no usa `hash()`, que cambia entre procesos)."""
    clave = ":".join(str(p) for p in partes).encode()
    return int.from_bytes(hashlib.sha256(clave).digest()[:4], "big") & 0x7FFFFFFF


# ---------------------------------------------------------------------------
# Motor
# ---------------------------------------------------------------------------


class Simulacion:
    """Una corrida completa. Uso: `run_id = await Simulacion(...).ejecutar()`."""

    def __init__(
        self,
        config: ConfigCorrida,
        *,
        cliente: ClienteLLM,
        bus: BusEventos,
        repositorio: Repositorio,
        settings: Settings,
        perfil: PerfilHardware,
        componentes: Componentes,
    ) -> None:
        self.config = config
        self.cliente = cliente
        self.bus = bus
        self.repo = repositorio
        self.settings = settings
        self.perfil = perfil
        self.c = componentes
        self.run_id = nuevo_run_id()
        self.ronda_actual = 0
        self._pendientes: list[EventoExterno] = []
        self._activos: list[tuple[EventoExterno, EventoActivo]] = []
        self._cancelada = False
        # Estado que se llena al iniciar
        self.grafo: ResultadoGrafo | None = None
        self.poblacion: Poblacion | None = None
        self.estados: dict[str, EstadoAgente] = {}
        self.memorias: dict[str, MemoriaAgente] = {}
        self.publicaciones: dict[int, list[Publicacion]] = {}
        self.intervenciones = GestorIntervenciones(config.intervenciones)
        self.rumores = SeguimientoRumores()
        self._centralidad: dict[str, float] = {}

    # --- control externo ---------------------------------------------------

    def inyectar_evento(self, texto: str, direccion: float, intensidad: float) -> str:
        """Encola un evento externo; rige desde la ronda siguiente (README §6.2)."""
        evento = EventoExterno(
            id=f"e{len(self._pendientes) + len(self._activos) + 1}",
            texto=texto,
            direccion=direccion,
            intensidad=intensidad,
        )
        self._pendientes.append(evento)
        return evento.id

    def intervenir(self, intervencion: Intervencion) -> str:
        """Intervención en vivo: rige desde la ronda siguiente. Devuelve su id.

        Lanza `ErrorIntervencion` si el agente no existe o la corrida aún no tiene población.
        """
        if self.poblacion is None:
            raise ErrorIntervencion("La corrida todavía no tiene agentes")
        return self.intervenciones.en_vivo(
            intervencion, self.ronda_actual, self.poblacion.perfiles, self._centralidad
        )

    def gemela(self) -> Simulacion:
        """La corrida contrafactual: misma semilla, grafo, población y configuración, sin
        intervenciones (README §5.7). Se llama después de `ejecutar()`."""
        if self.grafo is None or self.poblacion is None:
            raise RuntimeError("La gemela se crea después de ejecutar la corrida intervenida")
        config = replace(
            self.config, intervenciones=[], base=BaseCorrida(self.grafo, self.poblacion),
            gemela_de=self.run_id,
        )  # fmt: skip
        return Simulacion(
            config, cliente=self.cliente, bus=self.bus, repositorio=self.repo,
            settings=self.settings, perfil=self.perfil, componentes=self.c,
        )  # fmt: skip

    def pausar(self) -> None:
        self.cliente.pausar()

    def reanudar(self) -> None:
        self.cliente.reanudar()

    def cancelar(self) -> None:
        """Detiene la corrida al terminar la ronda en curso."""
        self._cancelada = True

    # --- ciclo de vida -----------------------------------------------------

    async def ejecutar(self) -> str:
        cfg = self.config
        await self.repo.crear_simulacion(
            self.run_id,
            cfg.texto_semilla,
            cfg.semilla,
            configuracion_corrida(self.settings, self.perfil, cfg.regla)
            | {"n_agentes": cfg.n_agentes, "rondas": cfg.rondas}
            | {"intervenciones": [i.model_dump(mode="json") for i in cfg.intervenciones]}
            | ({"gemela_de": cfg.gemela_de} if cfg.gemela_de else {}),
        )
        try:
            await self._iniciar()
            for ronda in range(1, cfg.rondas + 1):
                if self._cancelada:
                    await self.repo.actualizar_estado(self.run_id, "cancelada")
                    return self.run_id
                await self._ronda(ronda)
            await self.bus.publicar(self.run_id, self._informe_final())
            await self.repo.actualizar_estado(self.run_id, "completada")
        except (LLMNoDisponible, ErrorExtraccion, ErrorIntervencion) as error:
            codigo = {
                LLMNoDisponible: "LLM_NO_DISPONIBLE",
                ErrorExtraccion: "EXTRACCION",
                ErrorIntervencion: "INTERVENCION",
            }[type(error)]
            logger.error("Corrida %s fallida: %s", self.run_id, error)
            await self.bus.publicar(
                self.run_id, ErrorPayload(code=codigo, message=str(error), recoverable=False)
            )
            await self.repo.actualizar_estado(self.run_id, "fallida")
        return self.run_id

    async def _iniciar(self) -> None:
        cfg = self.config
        if cfg.base is not None:
            self.grafo, self.poblacion = cfg.base.grafo, cfg.base.poblacion
        else:
            self.grafo = await construir_grafo(
                cfg.texto_semilla, cfg.n_agentes, self.cliente, cfg.semilla
            )
            self.poblacion = crear_poblacion(
                self.grafo, cfg.semilla, cfg.regla, cfg.opciones_poblacion
            )
        self.estados = dict(self.poblacion.estados)
        self._centralidad = self.grafo.centralidad()
        self.intervenciones.validar(self.poblacion.perfiles, self._centralidad)
        self.memorias = {
            p.id: self.c.crear_memoria(self.settings.n_memoria) for p in self.poblacion.perfiles
        }
        await self.repo.guardar_agentes(self.run_id, self.poblacion.perfiles)
        init = construir_payload_init(
            self.grafo,
            self.poblacion,
            rondas=cfg.rondas,
            semilla=cfg.semilla,
            config=configuracion_corrida(self.settings, self.perfil, cfg.regla),
        )
        await self.bus.publicar(self.run_id, init)

    # --- ronda -------------------------------------------------------------

    async def _ronda(self, ronda: int) -> None:
        assert self.poblacion is not None
        inicio = time.perf_counter()
        self.ronda_actual = ronda
        aplicadas = self.intervenciones.aplicar(
            ronda, self.poblacion.perfiles, self._centralidad, self.estados, self.memorias,
            self.config.regla,
        )  # fmt: skip
        eventos_nuevos = self._activar_eventos(ronda)
        self.intervenciones.historial.extend(eventos_nuevos)
        for aplicada in aplicadas + eventos_nuevos:
            await self.bus.publicar(self.run_id, aplicada)
        ids = [p.id for p in self.poblacion.perfiles]
        for rumor in self.intervenciones.rumores.values():
            self.rumores.registrar(rumor, ids)
        instantanea = {k: v.model_copy() for k, v in self.estados.items()}
        orden = [p.id for p in self.poblacion.perfiles]
        random.Random(semilla_derivada(self.config.semilla, "orden", ronda)).shuffle(orden)

        tareas = {
            agente: asyncio.create_task(self._turno(agente, ronda, instantanea)) for agente in orden
        }
        resultados: list[ResultadoTurno] = []
        try:
            for agente in orden:  # buffer de orden: se emite en orden de turno
                resultado = await tareas[agente]
                resultados.append(resultado)
                await self.bus.publicar(self.run_id, self._accion(resultado, ronda, instantanea))
        except BaseException:
            for tarea in tareas.values():
                tarea.cancel()
            raise

        self._cerrar_ronda(ronda, resultados)
        llamadas_juez = await self._cerrar_rumores(ronda, resultados)
        resumen = resumen_ronda(
            ronda=ronda,
            posturas=[e.postura for e in self.estados.values()],
            puntajes=[e.puntaje for e in self.estados.values()],
            contenidos=[r.decision.contenido for r in resultados],
            declaradas=[r.decision.postura_declarada for r in resultados],
            calculadas=[r.postura_nueva for r in resultados],
            duracion_s=time.perf_counter() - inicio,
        )
        intentos = [i for r in resultados for i in r.intentos_llm]
        validas = [v for r in resultados for v in r.validas_llm]
        # La coherencia del resumen compara con la postura *después* de la regla, que el modelo
        # no puede conocer al escribir. Esta compara con la que vio en su prompt: la diferencia
        # entre ambas separa "el modelo ignora su postura" de "la regla lo movió en este turno".
        coherencia_prompt = coherencia(
            [r.decision.postura_declarada for r in resultados],
            [instantanea[r.agente_id].postura for r in resultados],
        )
        filas = a_filas(resumen) + [
            (None, "llamadas_llm", float(len(intentos))),
            (None, "reintentos_llm", float(sum(i - 1 for i in intentos))),
            (None, "fallos_llm", float(sum(not v for v in validas))),
            (None, "fallbacks", float(sum(r.fallback for r in resultados))),
            (None, "repetidas", float(sum(r.repetida for r in resultados))),
        ]
        if coherencia_prompt is not None:
            filas.append((None, "coherencia_prompt", coherencia_prompt))
        if self.rumores.activos:
            filas.append((None, "llamadas_juez", float(llamadas_juez)))
        filas += [(r.agente_id, "puntaje", r.x_nuevo) for r in resultados]
        await self.repo.guardar_metricas(self.run_id, ronda, filas)
        await self.bus.publicar(self.run_id, resumen)

    def _activar_eventos(self, ronda: int) -> list[InterventionApplied]:
        """Activa los eventos de la ronda y los devuelve como registros para el log."""
        origenes: list[tuple[EventoExterno, Literal["programada", "en_vivo"]]] = [
            (e, "en_vivo") for e in self._pendientes
        ] + [(e, "programada") for e in self.config.eventos_programados.get(ronda, [])]
        self._pendientes = []
        registros = []
        for e, origen in origenes:
            activo = EventoActivo(
                id=e.id, direccion=e.direccion, intensidad_inicial=e.intensidad, ronda_inicio=ronda
            )
            self._activos.append((e, activo))
            registros.append(
                InterventionApplied(
                    intervention_id=e.id,
                    tipo="EVENTO_EXTERNO",
                    agent_id=None,
                    round=ronda,
                    origen=origen,
                    detalle=f"Evento «{e.texto}» (dirección {e.direccion:+.2f}, "
                    f"intensidad {e.intensidad:.2f})",
                )  # fmt: skip
            )
        return registros

    def _cerrar_ronda(self, ronda: int, resultados: list[ResultadoTurno]) -> None:
        """Aplica todos los cambios a la vez y registra memorias y publicaciones."""
        assert self.grafo is not None
        nombres = {a.id: a.nombre for a in self.grafo.actores}
        publicaciones = []
        for r in resultados:
            self.estados[r.agente_id] = EstadoAgente(
                puntaje=r.x_nuevo, confianza=r.confianza_nueva, postura=r.postura_nueva
            )
            d = r.decision
            self.memorias[r.agente_id].registrar(
                ronda, d.accion, d.contenido, nombres.get(d.objetivo_id or "")
            )
            if d.accion is not Accion.OBSERVAR:
                publicaciones.append(
                    Publicacion(r.agente_id, ronda, d.accion, d.contenido, d.objetivo_id)
                )
        self.publicaciones[ronda] = publicaciones

    async def _cerrar_rumores(self, ronda: int, resultados: list[ResultadoTurno]) -> int:
        """Juez, estados y cascada de los rumores activos. Devuelve las llamadas al juez."""
        if not self.rumores.activos:
            return 0
        recibidos = {r.agente_id: r.rumores_recibidos for r in resultados if r.rumores_recibidos}
        guionadas = {
            agente: rid
            for agente, rid in self.intervenciones.rumores_guionados(ronda).items()
            if rid in self.rumores.rumores
        }
        publicaciones = [p for p in self.publicaciones[ronda] if p.autor_id not in guionadas]
        candidatas = self.rumores.candidatas(
            ronda, publicaciones, recibidos, self.intervenciones.directivas()
        )
        clasificadas, llamadas = await juzgar(
            self.cliente, candidatas, self.rumores.rumores,
            semilla_derivada(self.config.semilla, "juez", ronda),
        )  # fmt: skip
        creencias = {r.agente_id: r.decision.creencias for r in resultados if r.decision.creencias}
        for update in self.rumores.cerrar_ronda(
            ronda, recibidos, creencias, clasificadas, guionadas
        ):
            await self.bus.publicar(self.run_id, update)
        return llamadas

    # --- turno -------------------------------------------------------------

    def _recientes(self, ronda: int) -> list[str]:
        """Contenidos de las últimas publicaciones de rondas anteriores (para la repetición)."""
        textos = [p.contenido for r in range(1, ronda) for p in self.publicaciones.get(r, [])]
        return textos[-VENTANA_REPETICION:]

    async def _turno(
        self, agente: str, ronda: int, instantanea: dict[str, EstadoAgente]
    ) -> ResultadoTurno:
        assert self.grafo is not None and self.poblacion is not None
        perfiles = {p.id: p for p in self.poblacion.perfiles}
        perfil = perfiles[agente]
        estado = instantanea[agente]
        semilla = semilla_derivada(self.config.semilla, ronda, agente)
        regla = self.config.regla
        control = self.intervenciones.control(agente)
        if control is not None and control.modo is ModoControl.GUION:
            return self._turno_guionado(agente, ronda, estado, control)

        elegidas = self.c.seleccionar(
            agente,
            list(self.grafo.grafo.neighbors(agente)),
            self.publicaciones.get(ronda - 1, []),
            {p.id: p.influencia for p in self.poblacion.perfiles},
            self.settings.k_mensajes,
            random.Random(semilla),
        )
        mensajes_prompt = [
            MensajePrompt(
                autor_id=p.autor_id,
                nombre=perfiles[p.autor_id].nombre,
                rol=perfiles[p.autor_id].rol,
                contenido=p.contenido,
                dirigido_a_mi=p.objetivo_id == agente,
            )
            for p in elegidas
        ]
        eventos_prompt = [EventoPrompt(e.id, e.texto) for e, _ in self._activos]
        prompt = self.c.construir_prompt(
            perfil=perfil,
            estado=estado,
            situacion_inicial=self._situacion_inicial(),
            memoria=self.memorias[agente].texto(),
            mensajes=mensajes_prompt,
            eventos=eventos_prompt,
            ronda=ronda,
            rondas_totales=self.config.rondas,
            tau=regla.tau,
            umbral_confianza=regla.umbral_confianza,
            directiva=self.intervenciones.directiva_para(agente),
            num_ctx=self.perfil.num_ctx,
        )
        rumores_recibidos: dict[str, list[str]] = {}
        for p in elegidas:
            if p.autor_id in prompt.ids_mensajes:
                for rid in self.rumores.etiquetas_de(ronda - 1, p.autor_id):
                    rumores_recibidos.setdefault(rid, []).append(p.autor_id)
        mensajes = con_rumores(
            prompt.mensajes, [self.rumores.rumores[r] for r in rumores_recibidos]
        )
        esquema = modelo_decision_turno(prompt.ids_mensajes, list(rumores_recibidos))
        intentos: list[int] = []
        validas: list[bool] = []

        resultado = await self.cliente.generar(
            mensajes, esquema, rol="agentes", temperatura=perfil.temperatura,
            semilla=semilla, validar=validar_turno,
        )  # fmt: skip
        intentos.append(resultado.intentos)
        validas.append(resultado.valido)
        repetida = False
        decision = self._decision(resultado.valor)

        if decision is not None and decision.accion is not Accion.OBSERVAR:
            recientes = self._recientes(ronda)
            if similitud_maxima(decision.contenido, recientes) > self.settings.umbral_repeticion:
                mensajes_extra = mensajes + [
                    {"role": "assistant", "content": resultado.valor.model_dump_json()},  # type: ignore[union-attr]
                    {"role": "user", "content": MENSAJE_REPETICION},
                ]
                segundo = await self.cliente.generar(
                    mensajes_extra, esquema, rol="agentes",
                    temperatura=perfil.temperatura, semilla=semilla + 1, validar=validar_turno,
                )  # fmt: skip
                intentos.append(segundo.intentos)
                validas.append(segundo.valido)
                nueva = self._decision(segundo.valor)
                if nueva is not None:
                    decision = nueva
                repetida = decision.accion is not Accion.OBSERVAR and (
                    similitud_maxima(decision.contenido, recientes)
                    > self.settings.umbral_repeticion
                )

        fallback = decision is None
        if decision is None:
            decision = Decision(
                accion=Accion.OBSERVAR,
                pensamiento="(sin respuesta válida del modelo)",
                contenido="",
                postura_declarada=estado.postura,
            )

        persuasion = {e.autor_id: e.valor for e in decision.evaluaciones}
        recibidos = [
            MensajeRecibido(
                autor_id=p.autor_id,
                x_autor=instantanea[p.autor_id].puntaje,
                influencia_autor=perfiles[p.autor_id].influencia,
                persuasion=persuasion.get(p.autor_id, 0.0),
            )
            for p in elegidas
            if p.autor_id in prompt.ids_mensajes
        ]
        creidos = self.rumores.creidos(agente, decision.creencias)
        efecto_rumores = calcular_efecto_rumores(
            estado.puntaje,
            perfil.susceptibilidad,
            [RumorCreido(r.direccion, r.fuerza) for r in creidos],
        )
        regla_resultado = actualizar_puntaje(
            perfil,
            estado.puntaje,
            recibidos,
            [a for _, a in self._activos],
            ronda,
            regla,
            decision.postura_declarada,
            efecto_rumores,
        )
        confianza = actualizar_confianza(
            estado.confianza, regla_resultado.x_nuevo, recibidos, regla.gamma, regla.tau
        )
        x_nuevo = regla_resultado.x_nuevo
        if control is not None and control.modo is ModoControl.FANATICO:
            # La regla no se le aplica: conserva su puntaje fijo y su confianza.
            x_nuevo, confianza = estado.puntaje, estado.confianza
        return ResultadoTurno(
            agente_id=agente,
            decision=decision,
            x_nuevo=x_nuevo,
            confianza_nueva=confianza,
            postura_nueva=discretizar(x_nuevo, confianza, regla.tau, regla.umbral_confianza),
            eventos_en_contexto=[e.id for e in eventos_prompt],
            reintentos=sum(i - 1 for i in intentos),
            fallback=fallback,
            repetida=repetida,
            intentos_llm=intentos,
            validas_llm=validas,
            controlado=control.modo if control else None,
            rumores_recibidos=rumores_recibidos,
        )

    def _turno_guionado(
        self, agente: str, ronda: int, estado: EstadoAgente, control: Control
    ) -> ResultadoTurno:
        """Títere: publica el guion de la ronda (o observa si no hay), sin LLM y sin regla."""
        guion = self.intervenciones.guion(ronda, agente)
        if guion is None:
            decision = Decision(
                accion=Accion.OBSERVAR, pensamiento="(títere sin guion en esta ronda)",
                contenido="", postura_declarada=estado.postura,
            )  # fmt: skip
        else:
            decision = Decision(
                accion=guion.accion, objetivo_id=guion.objetivo,
                pensamiento="(guion del operador)", contenido=guion.contenido,
                postura_declarada=estado.postura,
            )  # fmt: skip
        return ResultadoTurno(
            agente_id=agente,
            decision=decision,
            x_nuevo=estado.puntaje,
            confianza_nueva=estado.confianza,
            postura_nueva=estado.postura,
            eventos_en_contexto=[e.id for e, _ in self._activos],
            reintentos=0,
            fallback=False,
            repetida=False,
            intentos_llm=[],
            validas_llm=[],
            controlado=control.modo,
        )

    @staticmethod
    def _decision(valor: Any) -> Decision | None:
        """`None` (y el turno cae en el respaldo) si no hay salida o no se puede convertir."""
        if valor is None:
            return None
        try:
            return decision_desde_turno(valor)
        except ValidationError:
            return None

    def _situacion_inicial(self) -> str:
        texto = self.config.texto_semilla.strip()
        if len(texto) <= MAX_CARACTERES_SITUACION:
            return texto
        return texto[:MAX_CARACTERES_SITUACION].rsplit(" ", 1)[0] + "…"

    def _accion(
        self, r: ResultadoTurno, ronda: int, instantanea: dict[str, EstadoAgente]
    ) -> AgentAction:
        d = r.decision
        return AgentAction(
            round=ronda,
            agent_id=r.agente_id,
            action=d.accion,
            target_id=d.objetivo_id,
            thought=d.pensamiento,
            content=d.contenido,
            old_stance=instantanea[r.agente_id].postura,
            new_stance=r.postura_nueva,
            score=round(r.x_nuevo, 6),
            declared_stance=d.postura_declarada,
            evaluaciones=[
                Evaluacion(autor_id=e.autor_id, persuasion=e.persuasion) for e in d.evaluaciones
            ],
            eventos_en_contexto=r.eventos_en_contexto,
            reintentos=r.reintentos,
            fallback=r.fallback,
            repetida=r.repetida,
            controlado=r.controlado,
            creencias=d.creencias,
        )

    def _informe_final(self) -> FinalReport:
        """Informe mínimo calculado en código; M11 lo reemplaza por el analista completo."""
        distribucion = distribucion_posturas(e.postura for e in self.estados.values())
        consensos = [
            f"{p.value}: {v:.0%} de los agentes" for p, v in distribucion.items() if v >= 0.6
        ]
        partes = ", ".join(f"{p.value} {v:.0%}" for p, v in distribucion.items())
        return FinalReport(
            resumen=f"Distribución final tras {self.ronda_actual} rondas: {partes}.",
            consensos=consensos,
            limitaciones=["Informe preliminar: el análisis completo se implementa en M11."],
            aviso=AVISO,
            intervenciones=list(self.intervenciones.historial),
        )
