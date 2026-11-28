"""Pruebas de la Agent Factory (M6)."""

import statistics

import networkx as nx
import pytest

from app.agent_factory import (
    CONFIANZA_INICIAL,
    OpcionesPoblacion,
    construir_payload_init,
    crear_poblacion,
    es_institucional,
    reescalar_sesgos,
)
from app.config import ParametrosRegla
from app.graph_builder import ActorGrafo, ResultadoGrafo
from app.schemas import Origen, Postura, TipoRelacion

REGLA = ParametrosRegla()


def grafo_estrella(posturas: list[float], roles: list[str] | None = None) -> ResultadoGrafo:
    """a01 al centro, conectado con todos; el resto en un anillo (grado ≥ 2)."""
    n = len(posturas)
    roles = roles or [f"rol {i % 3}" for i in range(n)]
    actores = [
        ActorGrafo(
            id=f"a{i + 1:02d}",
            nombre=f"Actor {i + 1}",
            rol=roles[i],
            descripcion="d",
            objetivo="o",
            postura_sugerida=posturas[i],
            cita="",
            origen=Origen.EXTRAIDO if i < n // 2 else Origen.INFERIDO,
        )
        for i in range(n)
    ]
    g: nx.Graph[str] = nx.Graph()
    for a in actores:
        g.add_node(a.id)
    for a in actores[1:]:
        g.add_edge("a01", a.id, tipo=TipoRelacion.CONFLICTO, peso=0.8, sintetica=False)
    for i in range(1, n):
        siguiente = 1 + i % (n - 1)
        x, y = actores[i].id, actores[siguiente].id
        if x != y and not g.has_edge(x, y):
            g.add_edge(x, y, tipo=TipoRelacion.INFORMACION, peso=0.3, sintetica=True)
    return ResultadoGrafo(actores=actores, grafo=g, advertencias=["aviso del grafo"])


POSTURAS = [0.9, 0.7, -0.8, -0.6, 0.1, -0.2, 0.5, -0.9, 0.0, 0.3, -0.4, 0.8]


def test_misma_semilla_mismos_perfiles() -> None:
    g = grafo_estrella(POSTURAS)
    assert crear_poblacion(g, 42, REGLA).perfiles == crear_poblacion(g, 42, REGLA).perfiles


def test_semilla_distinta_cambia_los_perfiles() -> None:
    g = grafo_estrella(POSTURAS)
    assert crear_poblacion(g, 1, REGLA).perfiles != crear_poblacion(g, 2, REGLA).perfiles


def test_rangos_y_orden() -> None:
    g = grafo_estrella(POSTURAS)
    p = crear_poblacion(g, 7, REGLA)
    assert [x.id for x in p.perfiles] == [a.id for a in g.actores]
    for perfil in p.perfiles:  # PerfilAgente ya valida los rangos al construirse
        assert 0.6 <= perfil.apertura <= 1.6
        assert 0.5 <= perfil.temperatura <= 1.0
    assert [x.origen for x in p.perfiles] == [a.origen for a in g.actores]


def test_sesgo_sigue_a_la_postura_sugerida() -> None:
    g = grafo_estrella(POSTURAS)
    p = crear_poblacion(g, 3, REGLA)
    diferencias = [
        abs(x.sesgo_inicial - a.postura_sugerida)
        for x, a in zip(p.perfiles, g.actores, strict=True)
    ]
    assert statistics.mean(diferencias) < 0.15 and max(diferencias) < 0.5


def test_estado_inicial() -> None:
    p = crear_poblacion(grafo_estrella(POSTURAS), 3, REGLA)
    for perfil in p.perfiles:
        estado = p.estados[perfil.id]
        assert estado.puntaje == perfil.sesgo_inicial
        assert estado.confianza == CONFIANZA_INICIAL
    centrales = [p.estados[x.id].postura for x in p.perfiles if abs(x.sesgo_inicial) <= REGLA.tau]
    assert all(c is Postura.NEUTRAL for c in centrales)  # confianza 0,6 ≥ 0,5


def test_el_nodo_central_tiene_mas_influencia_en_promedio() -> None:
    g = grafo_estrella(POSTURAS)
    centrales, otros = [], []
    for semilla in range(30):
        p = crear_poblacion(g, semilla, REGLA)
        centrales.append(p.perfiles[0].influencia)
        otros.append(statistics.mean(x.influencia for x in p.perfiles[1:]))
    assert statistics.mean(centrales) > statistics.mean(otros) + 0.1


def test_actores_institucionales_son_mas_tercos() -> None:
    roles_inst = ["empresa minera"] * 12
    roles_civ = ["vecinos"] * 12
    inst = [crear_poblacion(grafo_estrella(POSTURAS, roles_inst), s, REGLA) for s in range(20)]
    civ = [crear_poblacion(grafo_estrella(POSTURAS, roles_civ), s, REGLA) for s in range(20)]
    media_inst = statistics.mean(x.terquedad for p in inst for x in p.perfiles)
    media_civ = statistics.mean(x.terquedad for p in civ for x in p.perfiles)
    assert media_inst == pytest.approx(media_civ * 1.3, rel=0.05)


@pytest.mark.parametrize(
    "rol,esperado",
    [("Empresa minera", True), ("Municipalidad", True), ("Rectoría", True),
     ("Gobernación Regional", True), ("Sindicato", False), ("prensa local", False)],
)  # fmt: skip
def test_es_institucional(rol: str, esperado: bool) -> None:
    assert es_institucional(rol) is esperado


def test_reescalar_conserva_el_orden() -> None:
    sesgos = [0.1, 0.3, 0.2, 0.25]
    nuevos = reescalar_sesgos(sesgos)
    assert sorted(range(4), key=lambda i: sesgos[i]) == sorted(range(4), key=lambda i: nuevos[i])
    assert min(nuevos) == pytest.approx(-0.9) and max(nuevos) == pytest.approx(0.9)
    assert reescalar_sesgos([0.2, 0.2]) == [0.2, 0.2]


def test_advierte_poblacion_homogenea() -> None:
    homogenea = [0.6, 0.65, 0.7, 0.62, 0.68, 0.66]
    p = crear_poblacion(grafo_estrella(homogenea), 1, REGLA)
    assert any("poco diversa" in a for a in p.advertencias)
    assert any("misma zona" in a for a in p.advertencias)
    assert not any("reescalados" in a for a in p.advertencias)


def test_forzar_diversidad() -> None:
    homogenea = [0.6, 0.65, 0.7, 0.62, 0.68, 0.66]
    p = crear_poblacion(
        grafo_estrella(homogenea), 1, REGLA, OpcionesPoblacion(forzar_diversidad=True)
    )
    sesgos = [x.sesgo_inicial for x in p.perfiles]
    assert min(sesgos) == pytest.approx(-0.9) and max(sesgos) == pytest.approx(0.9)
    assert any("reescalados" in a for a in p.advertencias)


def test_poblacion_diversa_sin_advertencias() -> None:
    assert crear_poblacion(grafo_estrella(POSTURAS), 1, REGLA).advertencias == []


def test_payload_init() -> None:
    g = grafo_estrella(POSTURAS)
    p = crear_poblacion(g, 5, REGLA)
    init = construir_payload_init(g, p, rondas=5, semilla=5, config={"x": 1})
    assert [n.id for n in init.nodes] == [x.id for x in p.perfiles]
    assert len(init.links) == g.grafo.number_of_edges()
    assert any(link.sintetica for link in init.links)
    assert init.nodes[0].postura is p.estados["a01"].postura
    assert init.advertencias == ["aviso del grafo"]
    assert init.rondas == 5 and init.config == {"x": 1}
