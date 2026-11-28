"""Pruebas de rumores (M9B): estados, prefiltro, juez guionado y efecto en la corrida."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.bus import BusEventos
from app.componentes import componentes_por_defecto
from app.config import ParametrosRegla, Settings
from app.llm_mock import LlamadaMock, MockLLM
from app.rumores import SeguimientoRumores, con_rumores
from app.schemas import (
    ADAPTADOR_INTERVENCION,
    Accion,
    ActitudCreencia,
    ActitudPublicacion,
    CreenciaRumor,
    EstadoRumor,
    Rumor,
    RumorUpdate,
)
from app.seleccion import Publicacion
from app.simulator import ConfigCorrida, Simulacion
from tests.test_simulator import (
    EXTRACCION,
    PERFIL,
    TEXTO,
    _cerrar_repositorios,  # noqa: F401 - fixture autouse
    _evaluaciones_todas,
    abrir,
    eventos_de,
)

R1 = Rumor(id="r1", texto="La minera ocultó un informe que muestra agua contaminada",
           veracidad="falso", direccion=-0.8, fuerza=0.6)  # fmt: skip
AGENTES = ["a01", "a02", "a03", "a04"]
E = EstadoRumor


def seguimiento() -> SeguimientoRumores:
    s = SeguimientoRumores()
    s.registrar(R1, AGENTES)
    return s


def cree(actitud: ActitudCreencia = ActitudCreencia.CREE) -> list[CreenciaRumor]:
    return [CreenciaRumor(rumor_id="r1", actitud=actitud)]


# --- Estados y cascada (funciones puras) ----------------------------------------------------


def test_registrar_deja_a_todos_ignorantes_y_no_duplica() -> None:
    s = seguimiento()
    s.registrar(R1.model_copy(update={"texto": "otro texto distinto"}), ["a09"])
    assert s.estados["r1"] == dict.fromkeys(AGENTES, E.IGNORANTE)
    assert s.rumores["r1"].texto == R1.texto


def test_transiciones_de_una_ronda() -> None:
    s = seguimiento()
    [update] = s.cerrar_ronda(
        2,
        recibidos={"a02": {"r1": ["a01"]}, "a03": {"r1": ["a01"]}, "a04": {"r1": ["a01"]}},
        creencias={"a02": cree(), "a03": cree(ActitudCreencia.DUDA)},
        clasificadas={("a04", "r1"): ActitudPublicacion.DESMIENTE},
        guionadas={"a01": ("r1", ActitudPublicacion.AFIRMA)},
    )
    assert s.estados["r1"] == {"a01": E.DIFUSOR, "a02": E.CREYENTE, "a03": E.DUDOSO,
                               "a04": E.RECHAZA}  # fmt: skip
    assert isinstance(update, RumorUpdate) and update.round == 2
    assert update.estados[E.DIFUSOR] == 1 and sum(update.estados.values()) == 4
    assert [(p.agent_id, p.actitud, p.guionada) for p in update.publicaciones] == [
        ("a01", "afirma", True), ("a04", "desmiente", False)
    ]  # fmt: skip
    assert [(a.origen, a.destino) for a in update.aristas_nuevas] == [("a01", "a02")]
    assert s.etiquetas_de(2, "a01") == {"r1": "afirma"} and s.etiquetas_de(1, "a01") == {}


def test_expuesto_sin_pronunciarse_y_difusor_no_retrocede() -> None:
    s = seguimiento()
    s.cerrar_ronda(1, {}, {}, {}, {"a01": ("r1", ActitudPublicacion.AFIRMA)})
    s.cerrar_ronda(2, {"a02": {"r1": ["a01"]}}, {"a01": cree(ActitudCreencia.DUDA)}, {}, {})
    assert s.estados["r1"]["a02"] is E.EXPUESTO
    assert s.estados["r1"]["a01"] is E.DIFUSOR  # una creencia no deshace haberlo difundido


def test_cascada_solo_para_quien_pasa_a_creer() -> None:
    s = seguimiento()
    s.cerrar_ronda(2, {"a02": {"r1": ["a01", "a04"]}}, {"a02": cree()}, {}, {})
    s.cerrar_ronda(3, {"a02": {"r1": ["a03"]}}, {"a02": cree()}, {}, {})  # ya creía: sin arista
    assert [(a.origen, a.destino, a.round) for a in s.aristas] == [
        ("a01", "a02", 2), ("a04", "a02", 2)
    ]  # fmt: skip


def test_creidos_combina_lo_declarado_con_lo_previo() -> None:
    s = seguimiento()
    s.cerrar_ronda(2, {}, {"a02": cree()}, {}, {})
    assert s.creidos("a02") == [R1]
    assert s.creidos("a02", cree(ActitudCreencia.RECHAZA)) == []  # cambió de opinión ahora
    assert s.creidos("a03", cree()) == [R1]
    assert s.creidos("a03") == []


def test_candidatas_por_cada_motivo() -> None:
    s = seguimiento()
    s.cerrar_ronda(
        1, {}, {}, {}, {"a01": ("r1", ActitudPublicacion.AFIRMA)}
    )  # a01 publica el rumor en la ronda 1
    publicaciones = [
        Publicacion("a02", 2, Accion.PUBLICAR, "Dicen que la minera ocultó un informe del agua"),
        Publicacion("a03", 2, Accion.RESPONDER, "No te creo nada.", "a01"),
        Publicacion("a04", 2, Accion.PUBLICAR, "Hoy fui al mercado."),
        Publicacion("a01", 2, Accion.PUBLICAR, "Sigo pensando lo mismo."),
    ]
    candidatas = s.candidatas(2, publicaciones, recibidos={}, directivas={})
    assert {(c.autor_id, c.motivo) for c in candidatas} == {
        ("a02", "similitud"), ("a03", "respuesta"), ("a01", "expuesto")
    }  # fmt: skip
    con_directiva = s.candidatas(2, publicaciones[2:3], {}, {"a04": "Difunde el rumor r1"})
    assert [(c.autor_id, c.motivo) for c in con_directiva] == [("a04", "directiva")]
    recibido = s.candidatas(2, publicaciones[2:3], {"a04": {"r1": ["a01"]}}, {})
    assert [c.motivo for c in recibido] == ["expuesto"]
    assert s.motivos == {"similitud": 1, "respuesta": 1, "expuesto": 2, "directiva": 1}


def test_con_rumores_agrega_el_bloque_sin_modificar_el_original() -> None:
    mensajes = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    nuevos = con_rumores(mensajes, [R1])
    assert mensajes[1]["content"] == "u"
    assert nuevos[1]["content"].startswith("u\n\nRUMORES EN LOS MENSAJES QUE RECIBISTE:")
    assert "[r1]" in nuevos[1]["content"] and "creencia_rumores" in nuevos[1]["content"]
    assert con_rumores(mensajes, []) == mensajes


# --- Corrida completa con juez guionado -----------------------------------------------------

N, RONDAS = 8, 3


def _guion(actitud: str, juez_menciona: bool) -> Any:
    def guion(llamada: LlamadaMock) -> dict[str, Any] | None:
        if llamada.rol == "extraccion":
            return EXTRACCION
        if llamada.rol == "juez":
            return ({"menciona": True, "actitud": "afirma"} if juez_menciona
                    else {"menciona": False, "actitud": None})  # fmt: skip
        propiedades = llamada.esquema_json["properties"]
        creencias = (
            {"creencia_rumores": {r: actitud for r in propiedades["creencia_rumores"]["required"]}}
            if "creencia_rumores" in propiedades
            else {}
        )
        return {"pensamiento": "p", **_evaluaciones_todas(llamada, "algo"), **creencias,
                "accion": "PUBLICAR", "contenido": f"Opinión {llamada.semilla}.",
                "postura_declarada": "NEUTRAL"}  # fmt: skip

    return guion


SEMBRAR = [
    {"tipo": "CREAR_RUMOR", "ronda": 1, "rumor": R1.model_dump()},
    {"tipo": "CONTROLAR", "ronda": 1, "agente": "a01", "modo": "GUION"},
    {"tipo": "PUBLICACION_GUIONADA", "ronda": 1, "agente": "a01", "rumor_id": "r1",
     "contenido": "Me contaron que la minera ocultó un informe del agua contaminada."},
]  # fmt: skip


async def _correr(
    tmp_path: Path, intervenciones: list[dict[str, Any]], actitud: str = "cree",
    juez_menciona: bool = False, nombre: str = "r.db",
) -> tuple[Simulacion, list[Any], MockLLM]:  # fmt: skip
    mock = MockLLM(PERFIL, guion=_guion(actitud, juez_menciona))
    repo = await abrir(tmp_path / nombre)
    config = ConfigCorrida(
        TEXTO, N, RONDAS, 9, ParametrosRegla(),
        intervenciones=[ADAPTADOR_INTERVENCION.validate_python(i) for i in intervenciones],
    )  # fmt: skip
    sim = Simulacion(config, cliente=mock, bus=BusEventos(repo), repositorio=repo,
                     settings=Settings(mock=True), perfil=PERFIL,
                     componentes=componentes_por_defecto())  # fmt: skip
    await sim.ejecutar()
    return sim, await eventos_de(repo, sim.run_id), mock


async def test_rumor_sembrado_por_un_titere_se_cree_y_deja_cascada(tmp_path: Path) -> None:
    sim, eventos, mock = await _correr(tmp_path, SEMBRAR)
    assert sim.grafo is not None
    vecinos = set(sim.grafo.grafo.neighbors("a01"))
    updates = [e.payload for e in eventos if e.type == "RUMOR_UPDATE"]
    assert [u.round for u in updates] == [1, 2, 3]
    assert updates[0].estados[E.DIFUSOR] == 1 and updates[0].publicaciones[0].guionada
    creyentes_r2 = {a.destino for a in updates[1].aristas_nuevas}
    assert creyentes_r2 and creyentes_r2 <= vecinos  # solo quien lo recibió de a01
    assert all(a.origen == "a01" for a in updates[1].aristas_nuevas)

    # Solo los expuestos reciben el campo dinámico y el bloque con el rumor
    turnos = [c for c in mock.llamadas if c.rol == "agentes"]
    con_campo = [c for c in turnos if "creencia_rumores" in c.esquema_json["properties"]]
    assert con_campo and all("RUMORES EN LOS MENSAJES" in c.texto_prompt for c in con_campo)
    assert len(con_campo) < len(mock.prompts_de("agentes"))
    acciones_r2 = [e.payload for e in eventos if e.type == "AGENT_ACTION" and e.payload.round == 2]
    assert {a.agent_id for a in acciones_r2 if a.creencias} == creyentes_r2


async def test_creer_el_rumor_mueve_la_opinion_hacia_su_direccion(tmp_path: Path) -> None:
    _, con, _ = await _correr(tmp_path, SEMBRAR, actitud="cree", nombre="c.db")
    _, sin, _ = await _correr(tmp_path, SEMBRAR, actitud="rechaza", nombre="s.db")
    creyentes = {
        a.destino for e in con if e.type == "RUMOR_UPDATE" for a in e.payload.aristas_nuevas
    }

    def puntaje(eventos: list[Any], agente: str) -> float:
        return [e.payload.score for e in eventos
                if e.type == "AGENT_ACTION" and e.payload.agent_id == agente][-1]  # fmt: skip

    assert creyentes
    for agente in creyentes:  # dirección del rumor: -0,8
        assert puntaje(con, agente) < puntaje(sin, agente)


async def test_juez_etiqueta_publicaciones_de_expuestos(tmp_path: Path) -> None:
    _, eventos, mock = await _correr(tmp_path, SEMBRAR, juez_menciona=True)
    llamadas_juez = mock.prompts_de("juez")
    assert llamadas_juez and all("RUMOR: «La minera ocultó" in p for p in llamadas_juez)
    updates = [e.payload for e in eventos if e.type == "RUMOR_UPDATE"]
    difusores_juez = {p.agent_id for u in updates for p in u.publicaciones if not p.guionada}
    assert difusores_juez  # vecinos que lo recibieron y publicaron (el juez dice "afirma")
    assert updates[-1].estados[E.DIFUSOR] >= len(difusores_juez)


async def test_sin_rumores_no_hay_juez_ni_actualizaciones(tmp_path: Path) -> None:
    _, eventos, mock = await _correr(tmp_path, [])
    assert not [e for e in eventos if e.type == "RUMOR_UPDATE"]
    assert mock.prompts_de("juez") == []


def test_verificador_guionado_desmiente_sin_juez() -> None:
    s = seguimiento()
    [update] = s.cerrar_ronda(
        3, {}, {}, {},
        {"a01": ("r1", ActitudPublicacion.AFIRMA), "a04": ("r1", ActitudPublicacion.DESMIENTE)},
    )  # fmt: skip
    assert s.estados["r1"]["a01"] is E.DIFUSOR and s.estados["r1"]["a04"] is E.RECHAZA
    assert [(p.agent_id, p.actitud) for p in update.publicaciones] == [
        ("a01", "afirma"), ("a04", "desmiente")
    ]  # fmt: skip
