"""Pruebas del cliente Ollama con un transporte HTTP simulado (M2)."""

import asyncio
import json
from collections import Counter
from collections.abc import Callable, Coroutine
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.config import Endpoint, ModelosPorRol, PerfilHardware, Settings
from app.llm_client import LLMNoDisponible, OllamaCliente, PoolEndpoints, crear_cliente
from app.llm_mock import MockLLM
from app.schemas import modelo_decision_turno

Manejador = Callable[[httpx.Request], Coroutine[Any, Any, httpx.Response]]

SALIDA_VALIDA = {
    "pensamiento": "Hay que cuidar el agua",
    "evaluaciones": {"a02": "poco", "a05": "algo"},
    "accion": "RESPONDER_a05",
    "contenido": "El agua no se negocia.",
    "postura_declarada": "EN_CONTRA",
}
MENSAJES = [{"role": "user", "content": "Decide qué haces."}]


def perfil(*endpoints: Endpoint, **modelos: str) -> PerfilHardware:
    return PerfilHardware(
        nombre="prueba",
        descripcion="prueba",
        endpoints=list(endpoints) or [Endpoint(url="http://srv:11434", paralelo=2)],
        modelos=ModelosPorRol(**modelos),
        num_ctx=2048,
    )


def respuesta_chat(contenido: Any, **extra: Any) -> httpx.Response:
    texto = contenido if isinstance(contenido, str) else json.dumps(contenido)
    datos = {
        "message": {"role": "assistant", "content": texto},
        "prompt_eval_count": 120,
        "eval_count": 60,
        "eval_duration": 1_000_000_000,
    } | extra
    return httpx.Response(200, json=datos)


def cliente(manejador: Manejador, p: PerfilHardware | None = None, **kw: Any) -> OllamaCliente:
    return OllamaCliente(
        p or perfil(), backoff_base_s=0, transport=httpx.MockTransport(manejador), **kw
    )


async def generar(c: OllamaCliente, **kw: Any) -> Any:
    esquema = modelo_decision_turno(["a02", "a05"])
    opciones: dict[str, Any] = {"rol": "agentes", "temperatura": 0.7, "semilla": 42} | kw
    return await c.generar(MENSAJES, esquema, **opciones)


# ---------------------------------------------------------------------------
# Petición y respuesta
# ---------------------------------------------------------------------------


async def test_respuesta_valida_al_primer_intento() -> None:
    peticiones: list[dict[str, Any]] = []

    async def manejador(req: httpx.Request) -> httpx.Response:
        peticiones.append(json.loads(req.content))
        return respuesta_chat(SALIDA_VALIDA)

    c = cliente(manejador)
    r = await generar(c)
    await c.cerrar()

    assert r.valido and r.intentos == 1 and r.errores == []
    assert r.tokens_prompt == 120 and r.tokens_salida == 60 and r.tokens_por_s == 60.0
    assert r.endpoint == "http://srv:11434" and r.modelo == "qwen2.5:7b"
    cuerpo = peticiones[0]
    assert cuerpo["model"] == "qwen2.5:7b" and cuerpo["stream"] is False
    assert cuerpo["options"] == {"temperature": 0.7, "seed": 42, "num_ctx": 2048}
    assert "$ref" not in json.dumps(cuerpo["format"])
    assert set(cuerpo["format"]["properties"]["accion"]["enum"]) >= {"RESPONDER_a02"}


async def test_cada_rol_usa_su_modelo() -> None:
    modelos: list[str] = []

    async def manejador(req: httpx.Request) -> httpx.Response:
        modelos.append(json.loads(req.content)["model"])
        return respuesta_chat(SALIDA_VALIDA)

    c = cliente(manejador, perfil(agentes="chico", analista="grande"))
    await generar(c, rol="agentes")
    await generar(c, rol="analista")
    await generar(c, rol="juez")
    await c.cerrar()
    assert modelos == ["chico", "grande", "qwen2.5:7b"]


# ---------------------------------------------------------------------------
# Reintentos por salida inválida
# ---------------------------------------------------------------------------


async def test_invalida_y_luego_valida_reintenta_con_el_error() -> None:
    peticiones: list[dict[str, Any]] = []
    respuestas = iter([{"pensamiento": "falta todo"}, SALIDA_VALIDA])

    async def manejador(req: httpx.Request) -> httpx.Response:
        peticiones.append(json.loads(req.content))
        return respuesta_chat(next(respuestas))

    c = cliente(manejador)
    r = await generar(c)
    await c.cerrar()

    assert r.valido and r.intentos == 2
    assert r.tokens_salida == 120  # se suman los dos intentos
    assert r.errores and r.errores[0].startswith("intento 1:")
    segundo = peticiones[1]["messages"]
    assert len(segundo) == 3
    assert segundo[1] == {"role": "assistant", "content": '{"pensamiento": "falta todo"}'}
    assert "no cumple el formato" in segundo[2]["content"]
    assert "accion" in segundo[2]["content"]


async def test_json_roto_cuenta_como_invalido() -> None:
    respuestas = iter(["{no es json", SALIDA_VALIDA])

    async def manejador(req: httpx.Request) -> httpx.Response:
        return respuesta_chat(next(respuestas))

    c = cliente(manejador)
    r = await generar(c)
    await c.cerrar()
    assert r.valido and r.intentos == 2


async def test_siempre_invalida_agota_reintentos() -> None:
    llamadas = 0

    async def manejador(req: httpx.Request) -> httpx.Response:
        nonlocal llamadas
        llamadas += 1
        return respuesta_chat({"x": 1})

    c = cliente(manejador, max_reintentos=2)
    r = await generar(c)
    await c.cerrar()
    assert r.valor is None and not r.valido
    assert r.intentos == 3 and llamadas == 3
    assert len({e.split(":")[0] for e in r.errores}) == 3


async def test_validacion_semantica_provoca_reintento() -> None:
    respuestas = iter([SALIDA_VALIDA, SALIDA_VALIDA | {"accion": "PUBLICAR"}])

    async def manejador(req: httpx.Request) -> httpx.Response:
        return respuesta_chat(next(respuestas))

    def sin_responder(valor: BaseModel) -> list[str]:
        accion = valor.model_dump()["accion"]
        return ["esta vez no se puede responder"] if accion.startswith("RESPONDER") else []

    c = cliente(manejador)
    r = await generar(c, validar=sin_responder)
    await c.cerrar()
    assert r.valido and r.intentos == 2
    assert r.valor is not None and r.valor.model_dump()["accion"] == "PUBLICAR"
    assert "esta vez no se puede responder" in r.errores[0]


# ---------------------------------------------------------------------------
# Errores de red y del servidor
# ---------------------------------------------------------------------------


async def test_error_de_red_transitorio_se_recupera() -> None:
    fallos = iter([True, True, False])

    async def manejador(req: httpx.Request) -> httpx.Response:
        if next(fallos):
            raise httpx.ConnectError("conexión rechazada")
        return respuesta_chat(SALIDA_VALIDA)

    c = cliente(manejador)
    r = await generar(c)
    await c.cerrar()
    assert r.valido and r.intentos == 1


async def test_error_de_red_persistente_es_fatal() -> None:
    async def manejador(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("conexión rechazada")

    c = cliente(manejador)
    with pytest.raises(LLMNoDisponible, match="ConnectError"):
        await generar(c)
    await c.cerrar()


async def test_error_5xx_persistente_es_fatal() -> None:
    llamadas = 0

    async def manejador(req: httpx.Request) -> httpx.Response:
        nonlocal llamadas
        llamadas += 1
        return httpx.Response(503, text="sobrecargado")

    c = cliente(manejador)
    with pytest.raises(LLMNoDisponible, match="503"):
        await generar(c)
    await c.cerrar()
    assert llamadas == 4


async def test_error_4xx_es_fatal_sin_reintentar() -> None:
    llamadas = 0

    async def manejador(req: httpx.Request) -> httpx.Response:
        nonlocal llamadas
        llamadas += 1
        return httpx.Response(404, json={"error": "model 'x' not found"})

    c = cliente(manejador)
    with pytest.raises(LLMNoDisponible, match="404"):
        await generar(c)
    await c.cerrar()
    assert llamadas == 1


def test_backend_openai_compat_aun_no_implementado() -> None:
    with pytest.raises(NotImplementedError, match="M16"):
        OllamaCliente(perfil(Endpoint(url="http://vllm:8000", backend="openai_compat")))


# ---------------------------------------------------------------------------
# Concurrencia, varios endpoints y pausa
# ---------------------------------------------------------------------------


async def test_un_endpoint_respeta_su_paralelo() -> None:
    activos = maximo = 0

    async def manejador(req: httpx.Request) -> httpx.Response:
        nonlocal activos, maximo
        activos += 1
        maximo = max(maximo, activos)
        await asyncio.sleep(0.01)
        activos -= 1
        return respuesta_chat(SALIDA_VALIDA)

    c = cliente(manejador, perfil(Endpoint(url="http://srv:11434", paralelo=2)))
    resultados = await asyncio.gather(*(generar(c) for _ in range(10)))
    await c.cerrar()
    assert all(r.valido for r in resultados)
    assert maximo == 2


async def test_varios_endpoints_reparten_la_carga() -> None:
    activos: Counter[str] = Counter()
    maximos: Counter[str] = Counter()
    usados: Counter[str] = Counter()

    async def manejador(req: httpx.Request) -> httpx.Response:
        host = req.url.host
        activos[host] += 1
        usados[host] += 1
        maximos[host] = max(maximos[host], activos[host])
        await asyncio.sleep(0.01)
        activos[host] -= 1
        return respuesta_chat(SALIDA_VALIDA)

    p = perfil(
        Endpoint(url="http://equipo-a:11434", paralelo=2),
        Endpoint(url="http://equipo-b:11434", paralelo=3),
    )
    c = cliente(manejador, p)
    resultados = await asyncio.gather(*(generar(c) for _ in range(25)))
    await c.cerrar()
    assert all(r.valido for r in resultados)
    assert maximos["equipo-a"] <= 2 and maximos["equipo-b"] <= 3
    assert usados["equipo-a"] > 0 and usados["equipo-b"] > 0
    assert sum(usados.values()) == 25
    assert {r.endpoint for r in resultados} == {"http://equipo-a:11434", "http://equipo-b:11434"}


async def test_pool_elige_el_endpoint_con_mas_cupos() -> None:
    pool = PoolEndpoints(
        [Endpoint(url="http://a", paralelo=1), Endpoint(url="http://b", paralelo=3)]
    )
    async with pool.reservar() as primero, pool.reservar() as segundo:
        assert primero.url == "http://b"  # 3 libres frente a 1
        assert segundo.url == "http://b"  # 2 libres frente a 1
        assert pool.en_uso == [0, 2]
    assert pool.en_uso == [0, 0]


async def test_pausa_bloquea_llamadas_nuevas() -> None:
    llamadas = 0

    async def manejador(req: httpx.Request) -> httpx.Response:
        nonlocal llamadas
        llamadas += 1
        return respuesta_chat(SALIDA_VALIDA)

    c = cliente(manejador)
    c.pausar()
    assert c.pausado
    tarea = asyncio.create_task(generar(c))
    await asyncio.sleep(0.05)
    assert llamadas == 0 and not tarea.done()
    c.reanudar()
    r = await tarea
    await c.cerrar()
    assert r.valido and llamadas == 1


async def test_pausa_no_cancela_la_llamada_en_curso() -> None:
    empezo = asyncio.Event()

    async def manejador(req: httpx.Request) -> httpx.Response:
        empezo.set()
        await asyncio.sleep(0.05)
        return respuesta_chat(SALIDA_VALIDA)

    c = cliente(manejador)
    tarea = asyncio.create_task(generar(c))
    await empezo.wait()
    c.pausar()
    r = await asyncio.wait_for(tarea, timeout=1)
    await c.cerrar()
    assert r.valido


# ---------------------------------------------------------------------------
# Salud
# ---------------------------------------------------------------------------


async def test_salud_informa_modelos_y_gpu() -> None:
    async def manejador(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]})
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": "qwen2.5:7b", "size": 100, "size_vram": 75, "context_length": 2048}
                ]
            },
        )

    c = cliente(manejador, perfil(analista="qwen2.5:14b"))
    salud = await c.salud()
    await c.cerrar()
    estado = salud["endpoints"][0]
    assert estado["ok"] is True
    assert estado["modelos_faltantes"] == ["qwen2.5:14b"]
    assert estado["cargados"] == [{"nombre": "qwen2.5:7b", "pct_gpu": 75, "contexto": 2048}]


async def test_salud_con_endpoint_caido() -> None:
    async def manejador(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("caído")

    c = cliente(manejador)
    salud = await c.salud()
    await c.cerrar()
    assert salud["endpoints"][0]["ok"] is False
    assert "ConnectError" in salud["endpoints"][0]["error"]


# ---------------------------------------------------------------------------
# Fábrica
# ---------------------------------------------------------------------------


async def test_crear_cliente_segun_configuracion() -> None:
    real = crear_cliente(Settings(mock=False))
    simulado = crear_cliente(Settings(mock=True))
    assert isinstance(real, OllamaCliente)
    assert isinstance(simulado, MockLLM)
    await real.cerrar()
    await simulado.cerrar()


@pytest.mark.gpu
async def test_demo_contra_ollama_real() -> None:
    """Requiere `ollama serve` con qwen2.5:7b (excluida del CI)."""
    c = crear_cliente(Settings(mock=False))
    r = await generar(c)  # type: ignore[arg-type]
    await c.cerrar()
    assert r.valido


async def test_latencia_es_tiempo_de_servicio_y_la_cola_es_espera() -> None:
    async def manejador(req: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.05)
        return respuesta_chat(SALIDA_VALIDA)

    c = cliente(manejador, perfil(Endpoint(url="http://srv:11434", paralelo=1)))
    resultados = await asyncio.gather(*(generar(c) for _ in range(4)))
    await c.cerrar()
    # Con un solo cupo, las peticiones se atienden de a una: el servicio sigue siendo ~0,05 s,
    # pero la última esperó en cola a las otras tres.
    assert all(0.04 <= r.latencia_s < 0.15 for r in resultados)
    assert max(r.espera_s for r in resultados) >= 0.12
    assert all(r.total_s >= r.latencia_s for r in resultados)


async def test_latencia_suma_todos_los_intentos() -> None:
    respuestas = iter([{"x": 1}, SALIDA_VALIDA])

    async def manejador(req: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.03)
        return respuesta_chat(next(respuestas))

    c = cliente(manejador)
    r = await generar(c)
    await c.cerrar()
    assert r.intentos == 2 and r.latencia_s >= 0.06
