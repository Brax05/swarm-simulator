"""Cliente LLM asíncrono: pool de endpoints, salida estructurada y reintentos (ARQUITECTURA §3).

Dos capas:

- `ClienteBase` contiene la lógica común: compuerta de pausa, validación de la salida contra
  el esquema, validación semántica opcional y reintentos con retroalimentación del error.
- Las subclases solo implementan `_llamar`, que hace una petición y devuelve el texto crudo.
  `OllamaCliente` habla HTTP con uno o varios servidores; `MockLLM` (en `llm_mock.py`) genera
  respuestas deterministas para las pruebas. Ambos comparten exactamente el mismo ciclo.

Demo contra el servidor real (desde backend/):
    uv run python -m app.llm_client --demo
"""

from __future__ import annotations

import abc
import argparse
import asyncio
import contextlib
import json
import logging
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any, Generic, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Endpoint, PerfilHardware, Rol, Settings
from app.schemas import esquema_llm

logger = logging.getLogger("app.llm")

T = TypeVar("T", bound=BaseModel)

MENSAJE_CORRECCION = (
    "Tu respuesta anterior no cumple el formato pedido. Errores:\n{errores}\n"
    "Responde solo con el JSON corregido, sin texto adicional."
)
MAX_ERRORES_EN_CORRECCION = 5
INTENTOS_RED = 4
"""Intentos ante errores de red o 5xx antes de declarar el servidor no disponible."""


class ErrorLLM(Exception):
    """Error base del cliente LLM."""


class LLMNoDisponible(ErrorLLM):
    """El servidor de inferencia no responde o rechaza la petición. Es un error fatal."""


@dataclass(frozen=True)
class RespuestaCruda:
    """Lo que devuelve una sola petición al motor de inferencia."""

    contenido: str
    tokens_prompt: int = 0
    tokens_salida: int = 0
    duracion_generacion_s: float = 0.0
    duracion_s: float = 0.0
    """Tiempo de la petición, desde que obtuvo un cupo del servidor hasta la respuesta."""
    endpoint: str = ""


@dataclass
class ResultadoLLM(Generic[T]):
    """Resultado de `generar`, incluidos todos los intentos."""

    valor: T | None
    """`None` si se agotaron los reintentos sin una salida válida."""
    intentos: int
    latencia_s: float
    """Tiempo de servicio: suma de lo que tardaron las peticiones, sin esperas en cola ni pausas."""
    total_s: float
    """Tiempo total de `generar`, incluidas las esperas."""
    tokens_prompt: int
    tokens_salida: int
    tokens_por_s: float
    modelo: str
    endpoint: str
    errores: list[str] = field(default_factory=list)

    @property
    def valido(self) -> bool:
        return self.valor is not None

    @property
    def espera_s(self) -> float:
        """Tiempo esperando un cupo del servidor o detenido por la pausa."""
        return max(0.0, self.total_s - self.latencia_s)


class ClienteLLM(Protocol):
    """Interfaz que usa el resto del sistema."""

    async def generar(
        self,
        mensajes: list[dict[str, str]],
        esquema: type[T],
        *,
        rol: Rol,
        temperatura: float,
        semilla: int,
        validar: Callable[[T], list[str]] | None = None,
    ) -> ResultadoLLM[T]: ...

    async def salud(self) -> dict[str, Any]: ...

    def pausar(self) -> None: ...

    def reanudar(self) -> None: ...

    async def cerrar(self) -> None: ...


def resumir_errores(error: ValidationError) -> list[str]:
    """Errores de validación en una línea cada uno, para devolvérselos al modelo."""
    resumen = []
    for e in error.errors()[:MAX_ERRORES_EN_CORRECCION]:
        ubicacion = ".".join(str(p) for p in e["loc"]) or "(raíz)"
        resumen.append(f"{ubicacion}: {e['msg']}")
    return resumen


class ClienteBase(abc.ABC):
    """Ciclo común: pausa → petición → validación → reintento con retroalimentación."""

    def __init__(self, perfil: PerfilHardware, *, max_reintentos: int = 2) -> None:
        self.perfil = perfil
        self.max_reintentos = max_reintentos
        self._activo = asyncio.Event()
        self._activo.set()

    # --- pausa -------------------------------------------------------------

    def pausar(self) -> None:
        """Impide iniciar peticiones nuevas; las que están en curso terminan normalmente."""
        self._activo.clear()

    def reanudar(self) -> None:
        self._activo.set()

    @property
    def pausado(self) -> bool:
        return not self._activo.is_set()

    # --- ciclo principal ---------------------------------------------------

    async def generar(
        self,
        mensajes: list[dict[str, str]],
        esquema: type[T],
        *,
        rol: Rol,
        temperatura: float,
        semilla: int,
        validar: Callable[[T], list[str]] | None = None,
    ) -> ResultadoLLM[T]:
        """Pide al modelo una salida que cumpla `esquema` (y `validar`, si se indica)."""
        modelo = self.perfil.modelos.para(rol)
        esquema_json = esquema_llm(esquema)
        historial = list(mensajes)
        errores: list[str] = []
        tokens_prompt = tokens_salida = 0
        duracion_generacion = servicio = 0.0
        endpoint = ""
        inicio = time.perf_counter()

        for intento in range(1, self.max_reintentos + 2):
            await self._activo.wait()
            cruda = await self._llamar(
                historial,
                esquema_json,
                modelo=modelo,
                rol=rol,
                temperatura=temperatura,
                semilla=semilla,
                intento=intento,
            )
            tokens_prompt += cruda.tokens_prompt
            tokens_salida += cruda.tokens_salida
            duracion_generacion += cruda.duracion_generacion_s
            servicio += cruda.duracion_s
            endpoint = cruda.endpoint

            valor: T | None = None
            try:
                valor = esquema.model_validate_json(cruda.contenido)
                problemas = validar(valor) if validar else []
            except ValidationError as error:
                problemas = resumir_errores(error)

            if valor is not None and not problemas:
                resultado = self._resultado(
                    valor, intento, inicio, servicio, tokens_prompt, tokens_salida,
                    duracion_generacion, modelo, endpoint, errores,
                )  # fmt: skip
                logger.info(
                    "llm ok rol=%s modelo=%s intentos=%d %.1fs %.1f tok/s",
                    rol, modelo, intento, resultado.latencia_s, resultado.tokens_por_s,
                )  # fmt: skip
                return resultado

            errores.extend(f"intento {intento}: {p}" for p in problemas)
            logger.warning("llm salida inválida rol=%s intento=%d: %s", rol, intento, problemas)
            historial += [
                {"role": "assistant", "content": cruda.contenido},
                {
                    "role": "user",
                    "content": MENSAJE_CORRECCION.format(errores="\n".join(problemas)),
                },
            ]

        intentos = self.max_reintentos + 1
        return self._resultado(
            None, intentos, inicio, servicio, tokens_prompt, tokens_salida,
            duracion_generacion, modelo, endpoint, errores,
        )  # fmt: skip

    @staticmethod
    def _resultado(
        valor: T | None,
        intentos: int,
        inicio: float,
        servicio: float,
        tokens_prompt: int,
        tokens_salida: int,
        duracion_generacion: float,
        modelo: str,
        endpoint: str,
        errores: list[str],
    ) -> ResultadoLLM[T]:
        return ResultadoLLM(
            valor=valor,
            intentos=intentos,
            latencia_s=servicio,
            total_s=time.perf_counter() - inicio,
            tokens_prompt=tokens_prompt,
            tokens_salida=tokens_salida,
            tokens_por_s=tokens_salida / duracion_generacion if duracion_generacion else 0.0,
            modelo=modelo,
            endpoint=endpoint,
            errores=errores,
        )

    @abc.abstractmethod
    async def _llamar(
        self,
        mensajes: list[dict[str, str]],
        esquema_json: dict[str, Any],
        *,
        modelo: str,
        rol: Rol,
        temperatura: float,
        semilla: int,
        intento: int,
    ) -> RespuestaCruda:
        """Hace una sola petición y devuelve el texto crudo."""

    async def salud(self) -> dict[str, Any]:
        return {"tipo": type(self).__name__, "perfil": self.perfil.nombre}

    async def cerrar(self) -> None:  # noqa: B027  (las subclases sin recursos no la redefinen)
        """Libera recursos (conexiones HTTP)."""


class PoolEndpoints:
    """Reparte las peticiones entre los endpoints respetando el `paralelo` de cada uno.

    Cada petición va al endpoint con más cupos libres (el primero, ante empate). Si todos están
    llenos, espera a que alguno se libere. Con un solo endpoint equivale a un semáforo.
    """

    def __init__(self, endpoints: list[Endpoint]) -> None:
        self.endpoints = endpoints
        self.en_uso = [0] * len(endpoints)
        self._condicion = asyncio.Condition()

    def _libres(self, i: int) -> int:
        return self.endpoints[i].paralelo - self.en_uso[i]

    @contextlib.asynccontextmanager
    async def reservar(self) -> AsyncIterator[Endpoint]:
        async with self._condicion:
            await self._condicion.wait_for(
                lambda: any(self._libres(i) > 0 for i in range(len(self.endpoints)))
            )
            i = max(range(len(self.endpoints)), key=lambda k: (self._libres(k), -k))
            self.en_uso[i] += 1
        try:
            yield self.endpoints[i]
        finally:
            async with self._condicion:
                self.en_uso[i] -= 1
                self._condicion.notify_all()


class OllamaCliente(ClienteBase):
    """Cliente para uno o varios servidores Ollama (`POST /api/chat` con `format`)."""

    def __init__(
        self,
        perfil: PerfilHardware,
        *,
        timeout_s: float = 90.0,
        max_reintentos: int = 2,
        backoff_base_s: float = 1.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        no_soportados = [e.url for e in perfil.endpoints if e.backend != "ollama"]
        if no_soportados:
            raise NotImplementedError(
                f"Backend openai_compat aún no implementado (M16): {no_soportados}"
            )
        super().__init__(perfil, max_reintentos=max_reintentos)
        self.pool = PoolEndpoints(list(perfil.endpoints))
        self.backoff_base_s = backoff_base_s
        self._http = httpx.AsyncClient(timeout=timeout_s, transport=transport)

    async def _llamar(
        self,
        mensajes: list[dict[str, str]],
        esquema_json: dict[str, Any],
        *,
        modelo: str,
        rol: Rol,
        temperatura: float,
        semilla: int,
        intento: int,
    ) -> RespuestaCruda:
        cuerpo = {
            "model": modelo,
            "messages": mensajes,
            "stream": False,
            "keep_alive": "30m",
            "format": esquema_json,
            "options": {
                "temperature": temperatura,
                "seed": semilla,
                "num_ctx": self.perfil.num_ctx,
            },
        }
        logger.debug("llm petición rol=%s intento=%d mensajes=%s", rol, intento, mensajes)
        ultimo_error = ""
        for reintento_red in range(INTENTOS_RED):
            if reintento_red:
                await asyncio.sleep(self.backoff_base_s * 2 ** (reintento_red - 1))
            async with self.pool.reservar() as endpoint:
                inicio_peticion = time.perf_counter()
                try:
                    respuesta = await self._http.post(f"{endpoint.url}/api/chat", json=cuerpo)
                except httpx.TransportError as error:
                    ultimo_error = f"{endpoint.url}: {type(error).__name__}: {error}"
                    logger.warning("llm error de red: %s", ultimo_error)
                    continue
                duracion = time.perf_counter() - inicio_peticion
            if respuesta.status_code >= 500:
                ultimo_error = (
                    f"{endpoint.url}: HTTP {respuesta.status_code} {respuesta.text[:200]}"
                )
                logger.warning("llm error del servidor: %s", ultimo_error)
                continue
            if respuesta.status_code >= 400:
                raise LLMNoDisponible(
                    f"{endpoint.url} rechazó la petición (HTTP {respuesta.status_code}): "
                    f"{respuesta.text[:300]}"
                )
            datos = respuesta.json()
            return RespuestaCruda(
                contenido=datos.get("message", {}).get("content", ""),
                tokens_prompt=int(datos.get("prompt_eval_count", 0)),
                tokens_salida=int(datos.get("eval_count", 0)),
                duracion_generacion_s=int(datos.get("eval_duration", 0)) / 1e9,
                duracion_s=duracion,
                endpoint=endpoint.url,
            )
        raise LLMNoDisponible(f"Sin respuesta tras {INTENTOS_RED} intentos: {ultimo_error}")

    async def salud(self) -> dict[str, Any]:
        """Por endpoint: si responde, qué modelos del perfil faltan y qué hay cargado en GPU."""
        requeridos = set(self.perfil.modelos.model_dump().values())
        informe: list[dict[str, Any]] = []
        for endpoint in self.perfil.endpoints:
            estado: dict[str, Any] = {"url": endpoint.url, "ok": False}
            try:
                tags = (await self._http.get(f"{endpoint.url}/api/tags")).json()
                ps = (await self._http.get(f"{endpoint.url}/api/ps")).json()
            except (httpx.HTTPError, json.JSONDecodeError) as error:
                estado["error"] = f"{type(error).__name__}: {error}"
                informe.append(estado)
                continue
            disponibles = {m["name"] for m in tags.get("models", [])}
            estado.update(
                ok=True,
                modelos_faltantes=sorted(requeridos - disponibles),
                cargados=[
                    {
                        "nombre": m["name"],
                        "pct_gpu": round(100 * m.get("size_vram", 0) / m["size"])
                        if m.get("size")
                        else 0,
                        "contexto": m.get("context_length"),
                    }
                    for m in ps.get("models", [])
                ],
            )
            informe.append(estado)
        return {"tipo": "ollama", "perfil": self.perfil.nombre, "endpoints": informe}

    async def cerrar(self) -> None:
        await self._http.aclose()


def crear_cliente(settings: Settings, perfil: PerfilHardware | None = None) -> ClienteBase:
    """Cliente según la configuración: `MockLLM` si `SIM_MOCK=1`, si no `OllamaCliente`."""
    perfil = perfil or settings.cargar_perfil()
    if settings.mock:
        from app.llm_mock import MockLLM

        return MockLLM(perfil, max_reintentos=settings.max_reintentos)
    return OllamaCliente(
        perfil, timeout_s=settings.timeout_s, max_reintentos=settings.max_reintentos
    )


# ---------------------------------------------------------------------------
# Demo manual contra el servidor real
# ---------------------------------------------------------------------------


async def _demo() -> None:
    from app.schemas import decision_desde_turno, modelo_decision_turno

    cliente = crear_cliente(Settings())
    try:
        print(json.dumps(await cliente.salud(), ensure_ascii=False, indent=2))
        esquema = modelo_decision_turno(["a02", "a05"])
        mensajes = [
            {
                "role": "system",
                "content": (
                    "Eres la Junta de Vecinos del Valle de Quillahue (escenario ficticio). "
                    "Desconfías del proyecto minero porque temes por el agua. Responde solo con "
                    "el JSON pedido: pensamiento, evaluaciones de cada mensaje (nada, poco, algo, "
                    "bastante o mucho), acción (PUBLICAR, OBSERVAR o RESPONDER_<id>), contenido "
                    "y postura."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Mensajes recibidos:\n"
                    "[a02] Minera Andalí (empresa): 'Traeremos 600 empleos y cuidaremos el río.'\n"
                    "[a05] Sindicato (trabajadores): 'Necesitamos esos empleos ya.'\n"
                    "Decide qué haces."
                ),
            },
        ]
        resultado = await cliente.generar(
            mensajes, esquema, rol="agentes", temperatura=0.7, semilla=42
        )
        print(
            f"\nválida={resultado.valido} intentos={resultado.intentos} "
            f"latencia={resultado.latencia_s:.1f}s {resultado.tokens_por_s:.1f} tok/s "
            f"modelo={resultado.modelo} endpoint={resultado.endpoint}"
        )
        if resultado.valor is not None:
            print(decision_desde_turno(resultado.valor).model_dump_json(indent=2))
    finally:
        await cliente.cerrar()


def main() -> None:
    parser = argparse.ArgumentParser(description="Cliente LLM del simulador")
    parser.add_argument("--demo", action="store_true", help="petición de prueba al servidor real")
    if parser.parse_args().demo:
        logging.basicConfig(level=logging.INFO)
        asyncio.run(_demo())
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
