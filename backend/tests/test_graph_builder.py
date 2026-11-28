"""Pruebas del Graph Builder (M5)."""

import json
import random
from pathlib import Path
from typing import Any

import networkx as nx
import pytest

from app.config import Settings, cargar_perfil
from app.graph_builder import (
    ErrorExtraccion,
    asegurar_conexo,
    asegurar_grado_minimo,
    cita_en_texto,
    clave_nombre,
    construir_grafo,
    cuotas_postura,
    deduplicar,
    normalizar_relaciones,
)
from app.llm_client import crear_cliente
from app.llm_mock import LlamadaMock, MockLLM
from app.prompts import mensajes_completar
from app.schemas import ActorExtraido, Origen, PosturaSugerida, RelacionExtraida

PERFIL = cargar_perfil("laptop-6gb")
ESCENARIOS = Path(__file__).resolve().parents[1] / "escenarios"

TEXTO = (
    "La empresa Minera Andalí presentó el proyecto Quebrada Alta en el Valle de Quillahue. "
    "El Sindicato de Mineros respalda la iniciativa por los empleos. La Asociación de Regantes "
    "rechaza la faena porque teme por el río. El Colectivo Torcaza coordina marchas con los "
    "regantes. La Municipalidad de Quillahue se inclina a favor por el fondo de compensación."
)


def actor(nombre: str, rol: str, cita: str, postura: str = "dividido") -> dict[str, Any]:
    return {
        "nombre": nombre,
        "rol": rol,
        "descripcion": f"{nombre}.",
        "objetivo": "Algo.",
        "postura_sugerida": postura,
        "cita": cita,
    }


def rel(
    origen: str, destino: str, tipo: str = "alianza", intensidad: str = "media"
) -> dict[str, Any]:
    return {"origen": origen, "destino": destino, "tipo": tipo, "intensidad": intensidad}


EXTRACCION = {
    "actores": [
        actor("Minera Andalí", "empresa",
              "La empresa Minera Andalí presentó el proyecto", "muy_a_favor"),
        actor("Sindicato de Mineros", "sindicato",
              "El Sindicato de Mineros respalda la iniciativa", "a_favor"),
        actor("Asociación de Regantes", "agricultores",
              "La Asociación de Regantes rechaza la faena", "muy_en_contra"),
        actor("Colectivo Torcaza", "ambiental",
              "El Colectivo Torcaza coordina marchas", "muy_en_contra"),
        actor("Municipalidad de Quillahue", "municipio",
              "La Municipalidad de Quillahue se inclina a favor", "a_favor"),
        actor("la minera andali", "empresa", "Minera Andalí presentó", "muy_a_favor"),
        actor("Cámara de Turismo", "comercio", "La Cámara de Turismo pide una pausa", "dividido"),
    ],
    "relaciones": [
        rel("Sindicato de Mineros", "Minera Andalí", "dependencia", "media"),
        rel("Asociación de Regantes", "Minera Andalí", "conflicto", "media"),
        rel("Minera Andalí", "Asociación de Regantes", "conflicto", "fuerte"),
        rel("Colectivo Torcaza", "Asociación de Regantes", "alianza", "fuerte"),
        rel("Fantasma", "Minera Andalí", "conflicto", "media"),
        rel("Colectivo Torcaza", "Colectivo Torcaza", "alianza", "media"),
    ],
}  # fmt: skip


def completar(nombres: list[str], conectar_a: str = "Minera Andalí") -> dict[str, Any]:
    return {
        "actores": [
            actor(n, f"rol {i % 3}", "", ("en_contra", "dividido", "a_favor")[i % 3])
            for i, n in enumerate(nombres)
        ],
        "relaciones": [rel(n, conectar_a, "informacion", "debil") for n in nombres],
    }


def guion_con(extraccion: dict[str, Any], *completados: dict[str, Any]) -> Any:
    pendientes = list(completados)

    def guion(llamada: LlamadaMock) -> dict[str, Any] | None:
        if "Propón exactamente" in llamada.texto_prompt:
            return (
                pendientes.pop(0)
                if pendientes
                else {"actores": [actor("X", "x", "")], "relaciones": []}
            )
        return extraccion

    return guion


# ---------------------------------------------------------------------------
# Funciones puras
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "a,b",
    [
        ("Minera Andalí", "la minera andali"),
        ("Municipalidad  de Quillahue", "municipalidad de quillahue."),
        ("El Observador", "observador"),
    ],
)
def test_clave_nombre_unifica_grafias(a: str, b: str) -> None:
    assert clave_nombre(a) == clave_nombre(b)


def test_clave_nombre_distingue_actores_distintos() -> None:
    assert clave_nombre("Sindicato del Sur") != clave_nombre("Sindicato del Norte")


def test_cita_en_texto() -> None:
    assert cita_en_texto("El Sindicato de Mineros respalda la iniciativa", TEXTO)
    assert cita_en_texto("el sindicato de mineros respalda la iniciativa!", TEXTO)
    assert cita_en_texto("La Asociacion de Regantes rechaza la faena porque teme", TEXTO)
    assert not cita_en_texto("La Cámara de Turismo pide una pausa", TEXTO)
    assert not cita_en_texto("", TEXTO)


def test_deduplicar_conserva_la_primera_aparicion() -> None:
    actores = [ActorExtraido.model_validate(a) for a in EXTRACCION["actores"]]
    unicos, avisos = deduplicar(actores)
    assert [a.nombre for a in unicos].count("Minera Andalí") == 1
    assert "la minera andali" not in [a.nombre for a in unicos]
    assert len(unicos) == 6 and any("duplicado" in a for a in avisos)


def test_normalizar_relaciones() -> None:
    claves = {clave_nombre(a["nombre"]) for a in EXTRACCION["actores"]}
    relaciones = [RelacionExtraida.model_validate(r) for r in EXTRACCION["relaciones"]]
    resultado, avisos = normalizar_relaciones(relaciones, claves)
    assert len(resultado) == 3
    a, b = sorted([clave_nombre("Minera Andalí"), clave_nombre("Asociación de Regantes")])
    par = (a, b)
    assert resultado[par].peso == 0.9  # se conserva la de mayor peso
    assert any("inexistente" in a for a in avisos)
    assert any("consigo mismo" in a for a in avisos)


def test_asegurar_conexo() -> None:
    g = nx.Graph([("a01", "a02"), ("a02", "a03"), ("a04", "a05")])
    g.add_node("a06")
    agregadas = asegurar_conexo(g)
    assert nx.is_connected(g) and agregadas == 2
    assert all(g.edges[e]["sintetica"] for e in g.edges if "sintetica" in g.edges[e])


def test_asegurar_grado_minimo_prefiere_rol_distinto() -> None:
    g: nx.Graph[str] = nx.path_graph(["a01", "a02", "a03", "a04"])
    for e in g.edges:
        g.edges[e]["sintetica"] = False
    roles = {"a01": "x", "a02": "x", "a03": "y", "a04": "x"}
    asegurar_grado_minimo(g, roles, random.Random(0))
    assert min(dict(g.degree).values()) >= 2
    # a01 (rol x) se une a a03, el único candidato de otro rol.
    assert g.has_edge("a01", "a03") and g.edges["a01", "a03"]["sintetica"]
    # a04 ya es vecino del único nodo de otro rol: se acepta uno del mismo rol.
    assert any(g.edges[e]["sintetica"] for e in g.edges("a04"))


def test_grado_minimo_con_dos_nodos_no_hace_nada() -> None:
    g = nx.Graph([("a01", "a02")])
    assert asegurar_grado_minimo(g, {"a01": "x", "a02": "y"}, random.Random(0)) == 0


# ---------------------------------------------------------------------------
# Pipeline con MockLLM
# ---------------------------------------------------------------------------


async def test_pipeline_completo_hasta_n() -> None:
    nuevos = [f"Grupo Inferido {i}" for i in range(4)]
    mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION, completar(nuevos)))
    r = await construir_grafo(TEXTO, 10, mock, semilla=7)

    assert len(r.actores) == 10 and r.llamadas_llm == 2
    assert [a.id for a in r.actores] == [f"a{i:02d}" for i in range(1, 11)]
    origen = {a.nombre: a.origen for a in r.actores}
    assert origen["Minera Andalí"] is Origen.EXTRAIDO
    assert origen["Cámara de Turismo"] is Origen.INFERIDO  # cita inventada
    assert all(origen[n] is Origen.INFERIDO for n in nuevos)
    assert [a.origen for a in r.actores[:5]] == [Origen.EXTRAIDO] * 5  # extraídos primero
    assert nx.is_connected(r.grafo)
    assert min(dict(r.grafo.degree).values()) >= 2
    assert r.componentes_originales > 1 and r.aristas_sinteticas > 0
    assert any("Cita no encontrada" in a for a in r.advertencias)
    assert set(r.grafo.nodes) == {a.id for a in r.actores}


async def test_aristas_conservan_tipo_y_peso() -> None:
    mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION))
    r = await construir_grafo(TEXTO, 6, mock, semilla=1)
    ids = {a.nombre: a.id for a in r.actores}
    arista = r.grafo.edges[ids["Minera Andalí"], ids["Asociación de Regantes"]]
    assert arista == {"tipo": "conflicto", "peso": 0.9, "sintetica": False}


async def test_recorta_cuando_sobran_actores() -> None:
    mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION))
    r = await construir_grafo(TEXTO, 4, mock, semilla=1)
    nombres = {a.nombre for a in r.actores}
    assert len(r.actores) == 4 and r.llamadas_llm == 1
    # Se conservan los de más relaciones; la Cámara (sin relaciones) queda fuera.
    assert {"Minera Andalí", "Asociación de Regantes"} <= nombres
    assert "Cámara de Turismo" not in nombres


async def test_advierte_si_no_logra_completar() -> None:
    pocos = {"actores": EXTRACCION["actores"][:3], "relaciones": EXTRACCION["relaciones"][:1]}
    mock = MockLLM(PERFIL, guion=guion_con(pocos, completar(["Uno"]), completar(["Dos"])))
    r = await construir_grafo(TEXTO, 10, mock, semilla=1)
    assert len(r.actores) == 5 and r.llamadas_llm == 3
    assert any("Solo se obtuvieron 5" in a for a in r.advertencias)


async def test_completado_no_repite_actores_existentes() -> None:
    repetido = completar(["Minera Andali", "Grupo Nuevo"])
    mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION, repetido, completar(["Otro Grupo"])))
    r = await construir_grafo(TEXTO, 8, mock, semilla=1)
    claves = [clave_nombre(a.nombre) for a in r.actores]
    assert len(claves) == len(set(claves)) == 8


async def test_extraccion_invalida_es_error() -> None:
    mock = MockLLM(PERFIL, tasa_invalida=1.0)
    with pytest.raises(ErrorExtraccion):
        await construir_grafo(TEXTO, 10, mock, semilla=1)


async def test_es_determinista() -> None:
    nuevos = [f"Grupo {i}" for i in range(6)]
    grafos: list[list[tuple[str, str, bool]]] = []
    for _ in range(2):
        mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION, completar(nuevos)))
        r = await construir_grafo(TEXTO, 12, mock, semilla=11)
        grafos.append(sorted(r.grafo.edges(data="sintetica")))
    assert grafos[0] == grafos[1]


async def test_centralidad() -> None:
    mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION))
    r = await construir_grafo(TEXTO, 6, mock, semilla=1)
    c = r.centralidad()
    assert set(c) == set(r.grafo.nodes) and all(v >= 0 for v in c.values())
    periferico = next(a.id for a in r.actores if a.nombre == "Cámara de Turismo")
    assert c[periferico] < max(c.values())
    assert r.actor("a01").nombre == "Minera Andalí"


async def test_centralidad_usa_el_grado_si_falla_la_espectral(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION))
    r = await construir_grafo(TEXTO, 6, mock, semilla=1)

    def falla(*_: Any, **__: Any) -> dict[str, float]:
        raise nx.NetworkXException("sin convergencia")

    monkeypatch.setattr(nx, "eigenvector_centrality_numpy", falla)
    assert r.centralidad() == nx.degree_centrality(r.grafo)


# ---------------------------------------------------------------------------
# CA-01 con el modelo real (excluida del CI)
# ---------------------------------------------------------------------------


@pytest.mark.gpu
@pytest.mark.parametrize("escenario", ["minera_valle", "reforma_universidad", "huelga_reparto"])
async def test_ca01_escenarios_reales(escenario: str) -> None:
    texto = (ESCENARIOS / f"{escenario}.md").read_text(encoding="utf-8")
    esperado = json.loads(
        (ESCENARIOS / "esperado" / f"{escenario}.json").read_text(encoding="utf-8")
    )
    cliente = crear_cliente(Settings(mock=False))
    try:
        r = await construir_grafo(texto, 12, cliente, semilla=42)
    finally:
        await cliente.cerrar()
    assert len(r.actores) >= 10
    assert len({a.rol for a in r.actores}) >= 3
    assert nx.is_connected(r.grafo) and min(dict(r.grafo.degree).values()) >= 2
    extraidos = {clave_nombre(a.nombre) for a in r.actores if a.origen is Origen.EXTRAIDO}
    esperados = {clave_nombre(a["nombre"]) for a in esperado["actores"]}
    recall = len(extraidos & esperados) / len(esperados)
    print(f"\n{escenario}: {len(r.actores)} actores, recall {recall:.0%}, {r.advertencias}")
    assert recall >= 0.6


# --- Postura verbal y cuotas de completado (ADR-006) ---------------------------------------


def test_postura_numerica_se_rechaza() -> None:
    with pytest.raises(ValueError):
        ActorExtraido.model_validate(actor("X", "r", "", 2))  # type: ignore[arg-type]


def test_postura_verbal_tiene_valor_simetrico() -> None:
    def valor(p: str) -> float:
        return ActorExtraido.model_validate(actor("X", "r", "", p)).valor_postura

    assert valor("dividido") == 0.0
    assert valor("muy_a_favor") == -valor("muy_en_contra") > valor("a_favor") > 0


P = PosturaSugerida


@pytest.mark.parametrize(
    ("existentes", "faltan", "esperado"),
    [
        ([], 3, {-1: 1, 1: 1, 0: 1}),
        ([P.A_FAVOR] * 4 + [P.EN_CONTRA], 4, {-1: 2, 1: 0, 0: 2}),
        ([P.MUY_A_FAVOR, P.A_FAVOR, P.DIVIDIDO], 2, {-1: 2, 1: 0, 0: 0}),
        ([P.EN_CONTRA, P.A_FAVOR, P.DIVIDIDO], 0, {-1: 0, 1: 0, 0: 0}),
    ],
)
def test_cuotas_equilibran_los_lados(
    existentes: list[PosturaSugerida], faltan: int, esperado: dict[int, int]
) -> None:
    cuotas = cuotas_postura(existentes, faltan)
    assert cuotas == esperado and sum(cuotas.values()) == faltan


def test_prompt_de_completado_pide_las_cuotas() -> None:
    mensajes = mensajes_completar("texto", [("Minera", "muy_a_favor")], {-1: 2, 1: 0, 0: 1})
    pedido = mensajes[-1]["content"]
    assert "Minera (muy_a_favor)" in pedido
    assert "exactamente 3 actores nuevos" in pedido
    assert "en contra: 2" in pedido and "divididos o neutrales: 1" in pedido
    assert "a favor" not in pedido.split("actores nuevos")[-1]


async def test_completado_usa_cuotas_segun_lo_extraido() -> None:
    mock = MockLLM(PERFIL, guion=guion_con(EXTRACCION, completar(["Uno", "Dos", "Tres"])))
    await construir_grafo(TEXTO, 9, mock, semilla=1)
    pedido = mock.prompts_de("extraccion")[1]
    # extraídos: 3 a favor, 2 en contra, 1 dividido → los 3 nuevos quedan 3 / 3 / 3
    assert pedido.endswith("relaciones: en contra: 1; divididos o neutrales: 2.")
