"""Pruebas del motor de simulación (M9), con MockLLM y componentes simples."""

import asyncio
import contextlib
import hashlib
import json
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from app.bus import BusEventos
from app.config import ParametrosRegla, Settings, cargar_perfil
from app.database import Repositorio
from app.llm_mock import LlamadaMock, MockLLM
from app.schemas import Accion, EstadoAgente, PerfilAgente
from app.simulator import (
    Componentes,
    ConfigCorrida,
    EventoExterno,
    EventoPrompt,
    MensajePrompt,
    Publicacion,
    Simulacion,
    semilla_derivada,
)

PERFIL = cargar_perfil("laptop-6gb")
ROLES = ["empresa", "sindicato", "agricultores", "ambiental", "municipio"]
POSTURAS = ["muy_en_contra", "en_contra", "dividido", "a_favor", "muy_a_favor"]
N_ACTORES = 20


def texto_y_extraccion(n: int = N_ACTORES) -> tuple[str, dict[str, Any]]:
    frases, actores, relaciones = [], [], []
    for i in range(1, n + 1):
        frase = f"El Grupo Ficticio {i} participa del conflicto del valle con su postura {i}."
        frases.append(frase)
        actores.append(
            {
                "nombre": f"Grupo Ficticio {i}",
                "rol": ROLES[i % len(ROLES)],
                "descripcion": "d",
                "objetivo": "o",
                "postura_sugerida": POSTURAS[(i - 1) % len(POSTURAS)],
                "cita": frase,
            }
        )
        if i > 1:
            relaciones.append(
                {
                    "origen": f"Grupo Ficticio {i - 1}",
                    "destino": f"Grupo Ficticio {i}",
                    "tipo": "informacion",
                    "intensidad": "media",
                }
            )
    return " ".join(frases), {"actores": actores, "relaciones": relaciones}  # fmt: skip


TEXTO, EXTRACCION = texto_y_extraccion()
_ABIERTOS: list[Repositorio] = []


async def abrir(ruta: Path) -> Repositorio:
    repo = await Repositorio.abrir(ruta)
    _ABIERTOS.append(repo)
    return repo


@pytest.fixture(autouse=True)
async def _cerrar_repositorios() -> Any:
    """Cierra las conexiones aunque la prueba falle: un hilo de aiosqlite abierto impide que el
    proceso de pytest termine."""
    yield
    while _ABIERTOS:
        repo = _ABIERTOS.pop()
        with contextlib.suppress(Exception):  # ya estaba cerrado por la propia prueba
            await repo.cerrar()


# --- componentes simples para probar el motor ---------------------------------


class MemoriaSimple:
    def __init__(self, n: int) -> None:
        self.entradas: list[tuple[int, Accion, str, str | None]] = []

    def registrar(self, ronda: int, accion: Accion, contenido: str, objetivo: str | None) -> None:
        self.entradas.append((ronda, accion, contenido, objetivo))

    def texto(self) -> str:
        return " | ".join(f"R{r} {a.value}: {c}" for r, a, c, _ in self.entradas[-3:])

    def implantar(
        self, ronda: int, accion: Accion, contenido: str, objetivo_nombre: str | None = None
    ) -> None:
        self.registrar(ronda, accion, contenido, objetivo_nombre)


def seleccionar_simple(
    agente: str,
    vecinos: Sequence[str],
    publicaciones: Sequence[Publicacion],
    influencia: dict[str, float],
    k: int,
    rng: random.Random,
) -> list[Publicacion]:
    candidatas = [p for p in publicaciones if p.autor_id in vecinos and p.autor_id != agente]
    candidatas.sort(
        key=lambda p: (p.objetivo_id != agente, -influencia.get(p.autor_id, 0), p.autor_id)
    )
    return candidatas[:k]


@dataclass(frozen=True)
class PromptSimple:
    mensajes: list[dict[str, str]]
    ids_mensajes: list[str]


class RegistroPrompts:
    def __init__(self) -> None:
        self.llamadas: list[dict[str, Any]] = []

    def __call__(
        self, *, perfil: PerfilAgente, estado: EstadoAgente, situacion_inicial: str, memoria: str,
        mensajes: Sequence[MensajePrompt], eventos: Sequence[EventoPrompt], ronda: int,
        rondas_totales: int, tau: float, umbral_confianza: float, directiva: str | None,
        num_ctx: int,
    ) -> PromptSimple:  # fmt: skip
        self.llamadas.append({"agente": perfil.id, "ronda": ronda, "mensajes": list(mensajes),
                              "eventos": [e.id for e in eventos]})  # fmt: skip
        usuario = "\n".join(
            [
                f"Ronda {ronda}",
                *[f"EVENTO {e.id}: {e.texto}" for e in eventos],
                f"MEMORIA {memoria}",
            ]
            + [f"[{m.autor_id}] {m.contenido}" for m in mensajes]
        )
        return PromptSimple(
            mensajes=[
                {"role": "system", "content": f"Agente {perfil.id}"},
                {"role": "user", "content": usuario},
            ],
            ids_mensajes=[m.autor_id for m in mensajes],
        )


def componentes(registro: RegistroPrompts | None = None) -> Componentes:
    return Componentes(
        crear_memoria=MemoriaSimple,
        seleccionar=seleccionar_simple,
        construir_prompt=registro or RegistroPrompts(),
    )


def _evaluaciones_todas(llamada: LlamadaMock, nivel: str) -> dict[str, Any]:
    propiedades = llamada.esquema_json["properties"]
    if "evaluaciones" not in propiedades:
        return {}
    return {"evaluaciones": {i: nivel for i in propiedades["evaluaciones"]["required"]}}


def guion_base(extra: Any = None) -> Any:
    def guion(llamada: LlamadaMock) -> Any:
        if llamada.rol == "extraccion":
            return EXTRACCION
        return extra(llamada) if extra else None

    return guion


async def correr(
    tmp_path: Path,
    *,
    mock: MockLLM | None = None,
    registro: RegistroPrompts | None = None,
    n: int = N_ACTORES,
    rondas: int = 5,
    semilla: int = 42,
    regla: ParametrosRegla | None = None,
    eventos: dict[int, list[EventoExterno]] | None = None,
    nombre_db: str = "sim.db",
) -> tuple[Simulacion, Repositorio, MockLLM]:
    mock = mock or MockLLM(PERFIL, guion=guion_base())
    repo = await abrir(tmp_path / nombre_db)
    sim = Simulacion(
        ConfigCorrida(
            TEXTO, n, rondas, semilla, regla or ParametrosRegla(),
            eventos_programados=eventos or {},
        ),
        cliente=mock, bus=BusEventos(repo), repositorio=repo,
        settings=Settings(mock=True), perfil=PERFIL, componentes=componentes(registro),
    )  # fmt: skip
    await sim.ejecutar()
    return sim, repo, mock


async def eventos_de(repo: Repositorio, run_id: str) -> list[Any]:
    return [e async for e in repo.eventos_desde(run_id)]


def huella(eventos: list[Any]) -> str:
    """Hash de la secuencia sin ts ni run_id (cambian entre corridas)."""
    datos = [[e.seq, e.type, e.payload.model_dump(mode="json")] for e in eventos]
    for d in datos:
        if d[1] == "SIMULATION_INIT":
            d[2].pop("config")
        if d[1] == "ROUND_SUMMARY":
            d[2].pop("duracion_s")
    return hashlib.sha256(json.dumps(datos, sort_keys=True).encode()).hexdigest()


# ---------------------------------------------------------------------------


async def test_corrida_completa(tmp_path: Path) -> None:
    sim, repo, _ = await correr(tmp_path)
    eventos = await eventos_de(repo, sim.run_id)
    tipos = [e.type for e in eventos]
    assert tipos[0] == "SIMULATION_INIT" and tipos[-1] == "FINAL_REPORT"
    assert tipos.count("AGENT_ACTION") == 100 and tipos.count("ROUND_SUMMARY") == 5
    assert len(eventos) == 107
    assert [e.seq for e in eventos] == list(range(1, 108))
    resumenes = [e.payload for e in eventos if e.type == "ROUND_SUMMARY"]
    assert [r.round for r in resumenes] == [1, 2, 3, 4, 5]
    # cada ronda emite 20 acciones antes de su resumen
    for ronda in range(1, 6):
        acciones = [
            e.payload for e in eventos if e.type == "AGENT_ACTION" and e.payload.round == ronda
        ]
        assert len({a.agent_id for a in acciones}) == 20
    simulacion = await repo.obtener_simulacion(sim.run_id)
    assert simulacion is not None and simulacion["estado"] == "completada"
    assert "aviso" in eventos[-1].payload.model_dump() and eventos[-1].payload.aviso
    await repo.cerrar()


async def test_orden_de_turno_es_el_sorteado(tmp_path: Path) -> None:
    sim, repo, _ = await correr(tmp_path, rondas=2)
    eventos = await eventos_de(repo, sim.run_id)
    ids = sorted({e.payload.agent_id for e in eventos if e.type == "AGENT_ACTION"})
    for ronda in (1, 2):
        esperado = list(ids)
        random.Random(semilla_derivada(42, "orden", ronda)).shuffle(esperado)
        emitido = [
            e.payload.agent_id
            for e in eventos
            if e.type == "AGENT_ACTION" and e.payload.round == ronda
        ]
        assert emitido == esperado
    await repo.cerrar()


async def test_determinista_aunque_las_respuestas_lleguen_desordenadas(tmp_path: Path) -> None:
    huellas = []
    for i in range(3):
        mock = MockLLM(PERFIL, guion=guion_base(), retardo=(0.0, 0.01))
        sim, repo, _ = await correr(tmp_path, mock=mock, rondas=3, nombre_db=f"d{i}.db")
        huellas.append(huella(await eventos_de(repo, sim.run_id)))
        await repo.cerrar()
    assert huellas[0] == huellas[1] == huellas[2]


async def test_instantanea_solo_ve_la_ronda_anterior(tmp_path: Path) -> None:
    registro = RegistroPrompts()
    sim, repo, _ = await correr(tmp_path, registro=registro, rondas=4)
    vistos = [(ll["ronda"], m) for ll in registro.llamadas for m in ll["mensajes"]]
    assert vistos, "algún agente debió recibir mensajes"
    publicaciones = {p.contenido: r for r, ps in sim.publicaciones.items() for p in ps}
    for ronda, mensaje in vistos:
        assert publicaciones[mensaje.contenido] == ronda - 1
    assert all(not ll["mensajes"] for ll in registro.llamadas if ll["ronda"] == 1)
    await repo.cerrar()


async def test_evento_programado_esta_en_el_contexto_desde_su_ronda(tmp_path: Path) -> None:
    evento = EventoExterno("e1", "Se filtra un informe ficticio", -0.6, 0.8)
    registro = RegistroPrompts()
    sim, repo, mock = await correr(tmp_path, registro=registro, rondas=4, eventos={3: [evento]})
    acciones = [e.payload for e in await eventos_de(repo, sim.run_id) if e.type == "AGENT_ACTION"]
    for a in acciones:
        assert ("e1" in a.eventos_en_contexto) == (a.round >= 3)
    prompts_r4 = [c.texto_prompt for c in mock.llamadas if "Ronda 4" in c.texto_prompt]
    assert prompts_r4 and all("Se filtra un informe ficticio" in p for p in prompts_r4)
    await repo.cerrar()


async def test_evento_inyectado_antes_de_ejecutar(tmp_path: Path) -> None:
    repo = await abrir(tmp_path / "i.db")
    sim = Simulacion(
        ConfigCorrida(TEXTO, 10, 2, 1), cliente=MockLLM(PERFIL, guion=guion_base()),
        bus=BusEventos(repo), repositorio=repo, settings=Settings(mock=True),
        perfil=PERFIL, componentes=componentes(),
    )  # fmt: skip
    id_evento = sim.inyectar_evento("Llueve", 0.3, 0.5)
    await sim.ejecutar()
    acciones = [e.payload for e in await eventos_de(repo, sim.run_id) if e.type == "AGENT_ACTION"]
    assert all(id_evento in a.eventos_en_contexto for a in acciones)
    await repo.cerrar()


async def test_respaldo_cuando_un_agente_nunca_responde_bien(tmp_path: Path) -> None:
    def invalido_para_a03(llamada: LlamadaMock) -> Any:
        return "{" if "Agente a03" in llamada.texto_prompt else None

    mock = MockLLM(PERFIL, guion=guion_base(invalido_para_a03))
    sim, repo, _ = await correr(tmp_path, mock=mock, rondas=3)
    acciones = [e.payload for e in await eventos_de(repo, sim.run_id) if e.type == "AGENT_ACTION"]
    a03 = [a for a in acciones if a.agent_id == "a03"]
    assert len(a03) == 3 and all(a.fallback and a.action is Accion.OBSERVAR for a in a03)
    assert not any(a.fallback for a in acciones if a.agent_id != "a03")
    simulacion = await repo.obtener_simulacion(sim.run_id)
    assert simulacion is not None and simulacion["estado"] == "completada"
    await repo.cerrar()


async def test_repeticion_regenera_una_vez_y_marca(tmp_path: Path) -> None:
    def siempre_lo_mismo(llamada: LlamadaMock) -> Any:
        return {
            "pensamiento": "p", "accion": "PUBLICAR",
            "contenido": "El agua del valle no se negocia con nadie",
            "postura_declarada": "EN_CONTRA",
            **_evaluaciones_todas(llamada, "algo"),
        }  # fmt: skip

    mock = MockLLM(PERFIL, guion=guion_base(siempre_lo_mismo))
    sim, repo, _ = await correr(tmp_path, mock=mock, n=10, rondas=2)
    acciones = [e.payload for e in await eventos_de(repo, sim.run_id) if e.type == "AGENT_ACTION"]
    assert not any(a.repetida for a in acciones if a.round == 1)  # no hay con qué compararse
    assert all(a.repetida for a in acciones if a.round == 2)
    turnos_r2 = [c for c in mock.llamadas if c.rol == "agentes" and "Ronda 2" in c.texto_prompt]
    assert len(turnos_r2) == 20  # cada turno de la ronda 2 se regeneró una vez
    await repo.cerrar()


async def test_pausa_detiene_las_llamadas(tmp_path: Path) -> None:
    mock = MockLLM(PERFIL, guion=guion_base())
    mock.pausar()
    tarea = asyncio.create_task(correr(tmp_path, mock=mock, n=10, rondas=1))
    await asyncio.sleep(0.05)
    assert mock.llamadas == [] and not tarea.done()
    mock.reanudar()
    sim, repo, _ = await asyncio.wait_for(tarea, timeout=10)
    assert len([e async for e in repo.eventos_desde(sim.run_id)]) == 1 + 10 + 1 + 1
    await repo.cerrar()


@pytest.mark.parametrize("variante", ["minima", "solo_prompt"])
async def test_variantes_de_control(tmp_path: Path, variante: str) -> None:
    sim, repo, _ = await correr(tmp_path, n=10, rondas=2, regla=ParametrosRegla(variante=variante))  # type: ignore[arg-type]
    simulacion = await repo.obtener_simulacion(sim.run_id)
    assert simulacion is not None and simulacion["estado"] == "completada"
    assert simulacion["config"]["regla"]["variante"] == variante
    await repo.cerrar()


async def test_memorias_y_metricas(tmp_path: Path) -> None:
    sim, repo, _ = await correr(tmp_path, n=10, rondas=3)
    for memoria in sim.memorias.values():
        assert [r for r, *_ in memoria.entradas] == [1, 2, 3]  # type: ignore[attr-defined]
    metricas = await repo.metricas(sim.run_id)
    nombres = {m["nombre"] for m in metricas}
    assert {"entropia", "varianza", "llamadas_llm", "puntaje", "fallbacks"} <= nombres
    assert {m["ronda"] for m in metricas} == {1, 2, 3}
    await repo.cerrar()


async def test_coherencia_con_la_postura_vista_en_el_prompt(tmp_path: Path) -> None:
    """Si el modelo declara siempre la postura que vio, `coherencia_prompt` es 1 aunque la
    regla mueva a algunos agentes en el turno (y la coherencia del resumen quede bajo 1)."""
    vistas: dict[tuple[int, str], str] = {}

    class Registro(RegistroPrompts):
        def __call__(self, **kw: Any) -> PromptSimple:
            vistas[(kw["ronda"], kw["perfil"].id)] = kw["estado"].postura.value
            return super().__call__(**kw)

    def declarar_la_vista(llamada: LlamadaMock) -> dict[str, Any]:
        ronda = int(llamada.texto_prompt.split("Ronda ", 1)[1].split()[0])
        agente = llamada.mensajes[0]["content"].removeprefix("Agente ")
        return {"pensamiento": "p", **_evaluaciones_todas(llamada, "mucho"), "accion": "PUBLICAR",
                "contenido": f"texto {llamada.semilla}",
                "postura_declarada": vistas[(ronda, agente)]}  # fmt: skip

    mock = MockLLM(PERFIL, guion=guion_base(declarar_la_vista))
    sim, repo, _ = await correr(tmp_path, mock=mock, registro=Registro(), n=10, rondas=3)
    metricas = await repo.metricas(sim.run_id)
    await repo.cerrar()
    por_ronda = {m["ronda"]: m["valor"] for m in metricas if m["nombre"] == "coherencia_prompt"}
    assert por_ronda == {1: 1.0, 2: 1.0, 3: 1.0}
    resumen = [m["valor"] for m in metricas if m["nombre"] == "coherencia"]
    assert min(resumen) < 1.0  # con persuasión "mucho", la regla mueve a alguien


async def test_extraccion_fallida_marca_la_corrida(tmp_path: Path) -> None:
    mock = MockLLM(PERFIL, tasa_invalida=1.0)
    sim, repo, _ = await correr(tmp_path, mock=mock)
    eventos = await eventos_de(repo, sim.run_id)
    assert [e.type for e in eventos] == ["ERROR"]
    assert eventos[0].payload.code == "EXTRACCION" and not eventos[0].payload.recoverable
    simulacion = await repo.obtener_simulacion(sim.run_id)
    assert simulacion is not None and simulacion["estado"] == "fallida"
    await repo.cerrar()


async def test_llm_no_disponible_marca_la_corrida(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.llm_client import LLMNoDisponible

    mock = MockLLM(PERFIL, guion=guion_base())
    original = mock._llamar

    async def caido(*args: Any, **kwargs: Any) -> Any:
        if kwargs["rol"] == "agentes":
            raise LLMNoDisponible("servidor caído")
        return await original(*args, **kwargs)

    monkeypatch.setattr(mock, "_llamar", caido)
    sim, repo, _ = await correr(tmp_path, mock=mock, n=10, rondas=2)
    tipos = [e.type for e in await eventos_de(repo, sim.run_id)]
    assert tipos == ["SIMULATION_INIT", "ERROR"]
    simulacion = await repo.obtener_simulacion(sim.run_id)
    assert simulacion is not None and simulacion["estado"] == "fallida"
    await repo.cerrar()


async def test_cancelar_detiene_tras_la_ronda(tmp_path: Path) -> None:
    """La cancelación rige al terminar la ronda en curso: se pide durante la ronda 1."""
    repo = await abrir(tmp_path / "c.db")
    contenedor: dict[str, Simulacion] = {}

    def cancelar_en_ronda_1(llamada: LlamadaMock) -> Any:
        if "Ronda 1" in llamada.texto_prompt:
            contenedor["sim"].cancelar()
        return None

    sim = Simulacion(
        ConfigCorrida(TEXTO, 10, 5, 1),
        cliente=MockLLM(PERFIL, guion=guion_base(cancelar_en_ronda_1)),
        bus=BusEventos(repo), repositorio=repo, settings=Settings(mock=True), perfil=PERFIL,
        componentes=componentes(),
    )  # fmt: skip
    contenedor["sim"] = sim
    await sim.ejecutar()
    simulacion = await repo.obtener_simulacion(sim.run_id)
    assert simulacion is not None and simulacion["estado"] == "cancelada"
    tipos = [e.type for e in await eventos_de(repo, sim.run_id)]
    assert tipos.count("ROUND_SUMMARY") == 1 and "FINAL_REPORT" not in tipos


def test_semilla_derivada_es_estable() -> None:
    assert semilla_derivada(42, 1, "a01") == semilla_derivada(42, 1, "a01")
    assert semilla_derivada(42, 1, "a01") != semilla_derivada(42, 1, "a02")
    assert 0 <= semilla_derivada("x") < 2**31


def _responder_vacio(desde_intento: int | None) -> Any:
    """Responde con RESPONDER y texto vacío (lo que hizo el 7B real). Si `desde_intento` se
    indica, a partir de ese intento corrige y publica."""

    def turno(llamada: LlamadaMock) -> dict[str, Any] | None:
        acciones = llamada.esquema_json["properties"]["accion"]["enum"]
        responder = [a for a in acciones if a.startswith("RESPONDER_")]
        if not responder:
            return None  # ronda 1: sin mensajes, respuesta generada por el mock
        corrige = desde_intento is not None and llamada.intento >= desde_intento
        return {"pensamiento": "p", **_evaluaciones_todas(llamada, "algo"),
                "accion": "PUBLICAR" if corrige else responder[0],
                "contenido": f"Corrijo {llamada.semilla}." if corrige else "",
                "postura_declarada": "NEUTRAL"}  # fmt: skip

    return turno


async def test_responder_sin_texto_se_reintenta_con_correccion(tmp_path: Path) -> None:
    mock = MockLLM(PERFIL, guion=guion_base(_responder_vacio(desde_intento=2)))
    sim, repo, _ = await correr(tmp_path, mock=mock, n=8, rondas=2)
    acciones = [e.payload for e in await eventos_de(repo, sim.run_id) if e.type == "AGENT_ACTION"]
    await repo.cerrar()
    ronda2 = [a for a in acciones if a.round == 2]
    assert ronda2 and all(a.reintentos == 1 and not a.fallback for a in ronda2)
    correcciones = [p for p in mock.prompts_de("agentes") if "RESPONDER requiere contenido" in p]
    assert len(correcciones) == len(ronda2)


async def test_responder_sin_texto_persistente_cae_en_respaldo_sin_detener_la_corrida(
    tmp_path: Path,
) -> None:
    mock = MockLLM(PERFIL, guion=guion_base(_responder_vacio(desde_intento=None)))
    sim, repo, _ = await correr(tmp_path, mock=mock, n=8, rondas=2)
    eventos = await eventos_de(repo, sim.run_id)
    estado = await repo.obtener_simulacion(sim.run_id)
    await repo.cerrar()
    assert estado is not None and estado["estado"] == "completada"
    assert eventos[-1].type == "FINAL_REPORT"
    ronda2 = [e.payload for e in eventos if e.type == "AGENT_ACTION" and e.payload.round == 2]
    assert ronda2 and all(a.fallback and a.action is Accion.OBSERVAR for a in ronda2)


async def test_eventos_quedan_en_el_log_con_su_texto(tmp_path: Path) -> None:
    evento = EventoExterno("ev1", "Se filtra un informe ficticio", -0.6, 0.8)
    sim, repo, _ = await correr(tmp_path, n=8, rondas=4, eventos={3: [evento]})
    eventos = await eventos_de(repo, sim.run_id)
    await repo.cerrar()
    registros = [e for e in eventos if e.type == "INTERVENTION_APPLIED"]
    assert len(registros) == 1
    p = registros[0].payload
    assert (p.tipo, p.intervention_id, p.round, p.origen) == (
        "EVENTO_EXTERNO",
        "ev1",
        3,
        "programada",
    )
    assert "Se filtra un informe ficticio" in p.detalle
    tipos = [(e.type, getattr(e.payload, "round", 0)) for e in eventos]
    assert tipos.index(("INTERVENTION_APPLIED", 3)) < tipos.index(("AGENT_ACTION", 3))
    assert eventos[-1].payload.intervenciones == [p]
