"""Pruebas de selección de mensajes de vecinos (M9 / T-007)."""

from __future__ import annotations

import random

from app.schemas import Accion
from app.seleccion import Publicacion, seleccionar_mensajes


def _pub(
    autor_id: str,
    contenido: str = "Texto",
    *,
    accion: Accion = Accion.PUBLICAR,
    objetivo_id: str | None = None,
    ronda: int = 1,
) -> Publicacion:
    return Publicacion(
        autor_id=autor_id,
        ronda=ronda,
        accion=accion,
        contenido=contenido,
        objetivo_id=objetivo_id,
    )


def test_excluye_propias_y_no_vecinos() -> None:
    pubs = [
        _pub("a01", "Propia"),
        _pub("a02", "Vecino"),
        _pub("a99", "No vecino"),
    ]
    res = seleccionar_mensajes("a01", ["a01", "a02"], pubs, {"a02": 0.5}, k=5, rng=random.Random(1))
    assert [p.autor_id for p in res] == ["a02"]


def test_respuestas_dirigidas_primero_luego_influencia_y_tope_k() -> None:
    pubs = [
        _pub("a02", "Alta influencia"),
        _pub("a03", "Media influencia"),
        _pub("a04", "Baja pero dirigida", accion=Accion.RESPONDER, objetivo_id="a01"),
        _pub("a05", "Sin influencia conocida"),
    ]
    influencia = {"a02": 0.9, "a03": 0.5, "a04": 0.1}
    res = seleccionar_mensajes(
        "a01",
        ["a02", "a03", "a04", "a05"],
        pubs,
        influencia,
        k=3,
        rng=random.Random(42),
    )
    assert [p.autor_id for p in res] == ["a04", "a02", "a03"]

    # Autor sin influencia conocida cuenta como 0 y queda último con k=4.
    res_todos = seleccionar_mensajes(
        "a01",
        ["a02", "a03", "a04", "a05"],
        pubs,
        influencia,
        k=4,
        rng=random.Random(42),
    )
    assert [p.autor_id for p in res_todos] == ["a04", "a02", "a03", "a05"]


def test_una_por_autor_prefiriendo_la_dirigida() -> None:
    pubs = [
        _pub("a02", "General primero"),
        _pub("a02", "Dirigida después", accion=Accion.RESPONDER, objetivo_id="a01"),
        _pub("a03", "Primera de a03"),
        _pub("a03", "Segunda de a03"),
    ]
    res = seleccionar_mensajes(
        "a01",
        ["a02", "a03"],
        pubs,
        {"a02": 0.2, "a03": 0.9},
        k=5,
        rng=random.Random(7),
    )
    assert [(p.autor_id, p.contenido) for p in res] == [
        ("a02", "Dirigida después"),
        ("a03", "Primera de a03"),
    ]


def test_determinismo_independiente_del_orden_de_entrada() -> None:
    vecinos = ["a02", "a03", "a04", "a05", "a06"]
    influencia = dict.fromkeys(vecinos, 0.5)
    pubs_orden_1 = [_pub(v, f"Msg {v}") for v in vecinos]
    pubs_orden_2 = list(reversed(pubs_orden_1))

    res_1 = seleccionar_mensajes(
        "a01", vecinos, pubs_orden_1, influencia, k=3, rng=random.Random(99)
    )
    res_2 = seleccionar_mensajes(
        "a01", vecinos, pubs_orden_2, influencia, k=3, rng=random.Random(99)
    )
    assert [p.autor_id for p in res_1] == [p.autor_id for p in res_2]


def test_semillas_distintas_cambian_desempate_entre_igual_influencia() -> None:
    vecinos = [f"a{i:02d}" for i in range(2, 12)]
    influencia = dict.fromkeys(vecinos, 0.5)
    pubs = [_pub(v, f"Msg {v}") for v in vecinos]

    ordenes = {
        tuple(
            p.autor_id
            for p in seleccionar_mensajes(
                "a01", vecinos, pubs, influencia, k=5, rng=random.Random(s)
            )
        )
        for s in range(10)
    }
    assert len(ordenes) > 1


def test_sin_publicaciones_y_k_cero() -> None:
    assert seleccionar_mensajes("a01", ["a02"], [], {}, k=5, rng=random.Random(1)) == []
    assert seleccionar_mensajes("a01", ["a02"], [_pub("a02")], {}, k=0, rng=random.Random(1)) == []
