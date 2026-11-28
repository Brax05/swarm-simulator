"""Pruebas de intervenciones (M9B): esquemas, y luego su aplicación en el motor."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas import (
    ADAPTADOR_COMANDO,
    ADAPTADOR_ENVOLTURA,
    ADAPTADOR_INTERVENCION,
    ClasificacionRumor,
    ControlarAgente,
    CrearRumor,
    EstadoRumor,
    Implante,
    Intervenir,
    InterventionApplied,
    ModoControl,
    PublicacionGuionada,
    RumorUpdate,
    StartSimulation,
    crear_envoltura,
)

RUMOR = {"id": "r1", "texto": "La empresa ocultó un informe del agua", "veracidad": "falso",
         "direccion": -0.8}  # fmt: skip


# --- Esquemas ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "datos",
    [
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "GUION"},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central", "modo": "DIRECTIVA",
         "directiva": "Convence a los demás de que el rumor r1 es cierto"},
        {"tipo": "CONTROLAR", "ronda": 1, "agente": "rol:municipio", "modo": "FANATICO",
         "x_fijo": -0.9},
        {"tipo": "LIBERAR", "ronda": 4, "agente": "a07"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07",
         "contenido": "Me dijeron que hay un informe oculto.", "rumor_id": "r1"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 3, "agente": "a07", "accion": "RESPONDER",
         "objetivo": "a01", "contenido": "¿Por qué no publican el informe?"},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03", "puntaje": 0.9},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03",
         "recuerdo": "Vi camiones descargando de noche junto al río"},
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR},
    ],
)  # fmt: skip
def test_intervenciones_validas(datos: dict[str, Any]) -> None:
    intervencion = ADAPTADOR_INTERVENCION.validate_python(datos)
    assert intervencion.tipo == datos["tipo"] and intervencion.origen == "programada"


@pytest.mark.parametrize(
    "datos",
    [
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "DIRECTIVA"},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "GUION",
         "directiva": "algo secreto"},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "GUION", "x_fijo": 0.5},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "cualquiera", "modo": "GUION"},
        {"tipo": "CONTROLAR", "ronda": 0, "agente": "a07", "modo": "GUION"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07", "accion": "RESPONDER",
         "contenido": "Sin destinatario"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07", "objetivo": "a01",
         "contenido": "Publicar no lleva destinatario"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07", "accion": "OBSERVAR",
         "contenido": "x"},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03"},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03", "puntaje": 1.5},
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR | {"id": "R 1"}},
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR | {"direccion": -2}},
        {"tipo": "OTRA", "ronda": 2},
    ],
)  # fmt: skip
def test_intervenciones_invalidas(datos: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ADAPTADOR_INTERVENCION.validate_python(datos)


def test_start_simulation_acepta_intervenciones_y_gemela() -> None:
    comando = ADAPTADOR_COMANDO.validate_python(
        {
            "type": "START_SIMULATION", "texto_semilla": "x" * 60, "agentes": 20, "rondas": 8,
            "semilla": 42, "gemela": True,
            "intervenciones": [
                {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR},
                {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central", "modo": "FANATICO"},
            ],
        }
    )  # fmt: skip
    assert isinstance(comando, StartSimulation) and comando.gemela
    assert [type(i) for i in comando.intervenciones] == [CrearRumor, ControlarAgente]
    sin_nada = StartSimulation(texto_semilla="x" * 60, agentes=20, rondas=5, semilla=1)
    assert sin_nada.intervenciones == [] and not sin_nada.gemela


def test_comando_intervenir_en_vivo() -> None:
    comando = ADAPTADOR_COMANDO.validate_python(
        {"type": "INTERVENE", "intervencion": {"tipo": "IMPLANTE", "ronda": 1, "agente": "a02",
                                                "puntaje": -0.5}}
    )  # fmt: skip
    assert isinstance(comando, Intervenir) and isinstance(comando.intervencion, Implante)


def test_clasificacion_exige_actitud_si_menciona() -> None:
    assert ClasificacionRumor(menciona=False).actitud is None
    assert (
        ClasificacionRumor.model_validate({"menciona": True, "actitud": "desmiente"}).actitud
        == "desmiente"
    )
    with pytest.raises(ValidationError):
        ClasificacionRumor(menciona=True)


def test_eventos_nuevos_se_envuelven_y_validan() -> None:
    aplicada = InterventionApplied(
        intervention_id="i1", tipo="CONTROLAR", agent_id="a07", round=2, origen="programada",
        detalle="a07 pasa a modo DIRECTIVA",
    )  # fmt: skip
    estados = dict.fromkeys(EstadoRumor, 0) | {EstadoRumor.IGNORANTE: 18, EstadoRumor.DIFUSOR: 2}
    update = RumorUpdate(rumor_id="r1", round=3, estados=estados)
    payloads: list[InterventionApplied | RumorUpdate] = [aplicada, update]
    for seq, payload in enumerate(payloads, start=1):
        envoltura = crear_envoltura("run", seq, 1.0, payload)
        assert ADAPTADOR_ENVOLTURA.validate_json(envoltura.model_dump_json()) == envoltura
    with pytest.raises(ValidationError):
        RumorUpdate(rumor_id="r1", round=3, estados={EstadoRumor.IGNORANTE: 20})


def test_modo_control_en_publicacion_guionada_por_defecto_publica() -> None:
    p = PublicacionGuionada(ronda=2, agente="a01", contenido="Hola")
    assert p.accion == "PUBLICAR" and p.objetivo is None
    assert ModoControl("FANATICO") is ModoControl.FANATICO


# --- Aplicación en el motor (MockLLM + componentes reales) ---------------------------------

from pathlib import Path  # noqa: E402

from app.bus import BusEventos  # noqa: E402
from app.componentes import componentes_por_defecto  # noqa: E402
from app.config import ParametrosRegla, Settings  # noqa: E402
from app.database import Repositorio  # noqa: E402
from app.llm_mock import LlamadaMock, MockLLM  # noqa: E402
from app.schemas import Envoltura, Intervencion  # noqa: E402
from app.simulator import ConfigCorrida, Simulacion  # noqa: E402
from tests.test_simulator import (  # noqa: E402
    EXTRACCION,
    PERFIL,
    TEXTO,
    _cerrar_repositorios,  # noqa: F401 - fixture autouse
    _evaluaciones_todas,
    abrir,
    eventos_de,
)

N, RONDAS = 8, 4
DIRECTIVA = "Siembra la duda sobre los informes de la empresa sin revelar tu agenda"


def _turno(nivel: str = "algo") -> Any:
    def guion(llamada: LlamadaMock) -> dict[str, Any] | None:
        if llamada.rol == "extraccion":
            return EXTRACCION
        return {
            "pensamiento": "p",
            **_evaluaciones_todas(llamada, nivel),
            "accion": "PUBLICAR",
            "contenido": f"Opinión {llamada.semilla}.",
            "postura_declarada": "NEUTRAL",
        }

    return guion


async def _correr(
    tmp_path: Path, intervenciones: list[dict[str, Any]], *, nivel: str = "algo"
) -> tuple[Simulacion, list[Envoltura], MockLLM]:  # fmt: skip
    mock = MockLLM(PERFIL, guion=_turno(nivel))
    repo = await abrir(tmp_path / "i.db")
    bus = BusEventos(repo)
    config = ConfigCorrida(
        TEXTO, N, RONDAS, 5, ParametrosRegla(),
        intervenciones=[ADAPTADOR_INTERVENCION.validate_python(i) for i in intervenciones],
    )  # fmt: skip
    sim = Simulacion(config, cliente=mock, bus=bus, repositorio=repo,
                     settings=Settings(mock=True), perfil=PERFIL,
                     componentes=componentes_por_defecto())  # fmt: skip
    await sim.ejecutar()
    eventos = await eventos_de(repo, sim.run_id)
    return sim, eventos, mock


def _acciones(eventos: list[Envoltura], agente: str) -> list[Any]:
    return [e.payload for e in eventos if e.type == "AGENT_ACTION" and e.payload.agent_id == agente]


def _aplicadas(eventos: list[Envoltura]) -> list[InterventionApplied]:
    return [e.payload for e in eventos if isinstance(e.payload, InterventionApplied)]


async def test_titere_publica_su_guion_sin_llamar_al_llm(tmp_path: Path) -> None:
    _, eventos, mock = await _correr(tmp_path, [
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a03", "modo": "GUION"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a03",
         "contenido": "Me contaron que hay un informe oculto."},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 4, "agente": "a03", "accion": "RESPONDER",
         "objetivo": "a01", "contenido": "¿Por qué no lo publican?"},
    ])  # fmt: skip
    acciones = {a.round: a for a in _acciones(eventos, "a03")}
    assert acciones[1].controlado is None
    assert acciones[2].content == "Me contaron que hay un informe oculto."
    assert acciones[3].action == "OBSERVAR"  # sin guion en esa ronda
    assert (acciones[4].action, acciones[4].target_id) == ("RESPONDER", "a01")
    assert all(acciones[r].controlado == "GUION" for r in (2, 3, 4))
    assert len({acciones[r].score for r in (2, 3, 4)}) == 1  # la regla no lo mueve
    # 8 agentes × 4 rondas, menos los 3 turnos del títere
    assert len(mock.prompts_de("agentes")) == N * RONDAS - 3


async def test_fanatico_no_cambia_aunque_lo_convenzan(tmp_path: Path) -> None:
    _, eventos, mock = await _correr(
        tmp_path, [{"tipo": "CONTROLAR", "ronda": 1, "agente": "a01", "modo": "FANATICO",
                    "x_fijo": -0.9}], nivel="mucho",
    )  # fmt: skip
    acciones = _acciones(eventos, "a01")
    assert [a.score for a in acciones] == [-0.9] * RONDAS
    assert all(a.controlado == "FANATICO" for a in acciones)
    otros = [a.score for e in ("a02", "a05") for a in _acciones(eventos, e)]
    assert len(set(otros)) > 1  # a los demás la persuasión sí los mueve
    assert sum("Mantén tu postura actual" in p for p in mock.prompts_de("agentes")) == RONDAS


async def test_directiva_solo_aparece_en_el_prompt_de_su_agente(tmp_path: Path) -> None:
    sim, _, mock = await _correr(tmp_path, [
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a04", "modo": "DIRECTIVA",
         "directiva": DIRECTIVA},
    ])  # fmt: skip
    assert sim.poblacion is not None
    nombre = next(p.nombre for p in sim.poblacion.perfiles if p.id == "a04")
    con_directiva = [p for p in mock.prompts_de("agentes") if DIRECTIVA in p]
    assert len(con_directiva) == RONDAS - 1  # rondas 2, 3 y 4
    assert all(f"Eres {nombre} (" in p for p in con_directiva)
    sin_directiva = [p for p in mock.prompts_de("agentes") if DIRECTIVA not in p]
    assert len(sin_directiva) == N * RONDAS - (RONDAS - 1)


async def test_implante_cambia_puntaje_y_recuerdo_antes_de_su_ronda(tmp_path: Path) -> None:
    recuerdo = "Vi camiones descargando de noche junto al río"
    sim, eventos, mock = await _correr(tmp_path, [
        {"tipo": "IMPLANTE", "ronda": 3, "agente": "a02", "puntaje": -0.95, "recuerdo": recuerdo},
    ])  # fmt: skip
    acciones = {a.round: a for a in _acciones(eventos, "a02")}
    assert acciones[3].old_stance == "EN_CONTRA"  # la instantánea de la ronda 3 ya lo incluye
    assert acciones[3].controlado is None  # un implante no es control: sigue libre
    assert sim.poblacion is not None
    nombre = next(p.nombre for p in sim.poblacion.perfiles if p.id == "a02")
    propios = [p for p in mock.prompts_de("agentes") if f"Eres {nombre} (" in p]
    assert [recuerdo in p for p in propios] == [False, False, True, True]
    otros = [p for p in mock.prompts_de("agentes") if f"Eres {nombre} (" not in p]
    assert not any(recuerdo in p for p in otros)
    assert "implante" not in propios[2].lower()  # el agente no sabe que fue modificado


async def test_liberar_devuelve_la_regla_normal(tmp_path: Path) -> None:
    _, eventos, _ = await _correr(tmp_path, [
        {"tipo": "CONTROLAR", "ronda": 1, "agente": "a01", "modo": "FANATICO", "x_fijo": 0.9},
        {"tipo": "LIBERAR", "ronda": 3, "agente": "a01"},
    ], nivel="mucho")  # fmt: skip
    acciones = {a.round: a for a in _acciones(eventos, "a01")}
    assert acciones[1].score == acciones[2].score == 0.9
    assert acciones[3].controlado is None and acciones[3].score != 0.9


async def test_auditoria_y_selectores(tmp_path: Path) -> None:
    sim, eventos, _ = await _correr(tmp_path, [
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central", "modo": "DIRECTIVA",
         "directiva": "Convence a los demás de que el rumor r1 es cierto"},
        {"tipo": "IMPLANTE", "ronda": 3, "agente": "mas_influyente", "puntaje": 0.1},
    ])  # fmt: skip
    aplicadas = _aplicadas(eventos)
    assert [(a.intervention_id, a.tipo, a.round) for a in aplicadas] == [
        ("i1", "CREAR_RUMOR", 2),
        ("i2", "CONTROLAR", 2),
        ("i3", "IMPLANTE", 3),
    ]
    assert sim.grafo is not None and sim.poblacion is not None
    centralidad = sim.grafo.centralidad()
    assert aplicadas[1].agent_id == max(sorted(centralidad), key=lambda i: centralidad[i])
    assert aplicadas[2].agent_id == max(sim.poblacion.perfiles, key=lambda p: p.influencia).id
    # Cada INTERVENTION_APPLIED va antes de las acciones de su ronda
    tipos = [(e.type, getattr(e.payload, "round", 0)) for e in eventos]
    primera_r2 = tipos.index(("AGENT_ACTION", 2))
    assert tipos.index(("INTERVENTION_APPLIED", 2)) < primera_r2
    assert "r1" in aplicadas[0].detalle and "DIRECTIVA" in aplicadas[1].detalle
    directiva = sim.intervenciones.directiva_para(aplicadas[1].agent_id or "")
    assert directiva is not None and str(RUMOR["texto"]) in directiva


async def test_intervencion_en_vivo_rige_desde_la_ronda_siguiente(tmp_path: Path) -> None:
    """Se envía desde dentro de un turno de la ronda 2 (sin carreras): rige en la 3."""
    enviada: list[str] = []
    base = _turno()

    def guion(llamada: LlamadaMock) -> dict[str, Any] | None:
        if not enviada and "Estamos en la ronda 2 de" in llamada.texto_prompt:
            enviada.append(sim.intervenir(ADAPTADOR_INTERVENCION.validate_python(
                {"tipo": "IMPLANTE", "ronda": 1, "agente": "a05", "puntaje": 0.95})))  # fmt: skip
        return base(llamada)

    repo = await abrir(tmp_path / "v.db")
    sim = Simulacion(ConfigCorrida(TEXTO, N, RONDAS, 5), cliente=MockLLM(PERFIL, guion=guion),
                     bus=BusEventos(repo), repositorio=repo, settings=Settings(mock=True),
                     perfil=PERFIL, componentes=componentes_por_defecto())  # fmt: skip
    await sim.ejecutar()
    aplicadas = _aplicadas(await eventos_de(repo, sim.run_id))
    assert enviada == ["i1"] and len(aplicadas) == 1
    assert (aplicadas[0].round, aplicadas[0].origen) == (3, "en_vivo")
    acciones = {a.round: a for a in _acciones(await eventos_de(repo, sim.run_id), "a05")}
    assert acciones[3].old_stance == "A_FAVOR"


async def test_agente_inexistente_hace_fallar_la_corrida(tmp_path: Path) -> None:
    sim, eventos, _ = await _correr(
        tmp_path, [{"tipo": "IMPLANTE", "ronda": 2, "agente": "a99", "puntaje": 0.5}]
    )
    assert [e.type for e in eventos] == ["ERROR"]
    assert eventos[0].payload.code == "INTERVENCION"  # type: ignore[union-attr]
    assert "a99" in eventos[0].payload.message  # type: ignore[union-attr]


def test_intervenir_sin_poblacion_es_un_error() -> None:
    from app.intervenciones import ErrorIntervencion

    sim = Simulacion(ConfigCorrida(TEXTO, N, 2, 1), cliente=MockLLM(PERFIL),
                     bus=None, repositorio=None, settings=Settings(mock=True),  # type: ignore[arg-type]
                     perfil=PERFIL, componentes=componentes_por_defecto())  # fmt: skip
    with pytest.raises(ErrorIntervencion):
        sim.intervenir(ADAPTADOR_INTERVENCION.validate_python(
            {"tipo": "LIBERAR", "ronda": 1, "agente": "a01"}))  # fmt: skip
    _ = Intervencion, Repositorio  # usados solo como tipos en este archivo


def test_resolver_selectores() -> None:
    from app.intervenciones import ErrorIntervencion, resolver_agente
    from app.schemas import Origen, PerfilAgente

    def perfil(i: str, rol: str, influencia: float) -> PerfilAgente:
        return PerfilAgente(
            id=i, nombre=i, rol=rol, objetivo="", descripcion="", sesgo_inicial=0,
            susceptibilidad=0.5, terquedad=0.3, apertura=1, influencia=influencia,
            temperatura=0.7, origen=Origen.EXTRAIDO,
        )  # fmt: skip

    perfiles = [perfil("a01", "Municipio", 0.2), perfil("a02", "municipio rural", 0.9),
                perfil("a03", "sindicato", 0.5)]  # fmt: skip
    centralidad = {"a01": 0.5, "a02": 0.1, "a03": 0.5}
    assert resolver_agente("a03", perfiles, centralidad) == "a03"
    assert resolver_agente("mas_central", perfiles, centralidad) == "a01"  # empate → menor id
    assert resolver_agente("menos_central", perfiles, centralidad) == "a02"
    assert resolver_agente("mas_influyente", perfiles, centralidad) == "a02"
    assert resolver_agente("rol:MUNICIPIO", perfiles, centralidad) == "a01"  # el más central
    with pytest.raises(ErrorIntervencion, match="rol"):
        resolver_agente("rol:prensa", perfiles, centralidad)
