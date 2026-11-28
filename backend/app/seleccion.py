"""Selección determinista de mensajes de vecinos para cada agente en una ronda (M9)."""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from app.schemas import Accion


@dataclass(frozen=True)
class Publicacion:
    """Publicación emitida por un agente en la ronda anterior."""

    autor_id: str
    ronda: int
    accion: Accion
    contenido: str
    objetivo_id: str | None = None


def seleccionar_mensajes(
    agente_id: str,
    vecinos: Iterable[str],
    publicaciones: Sequence[Publicacion],
    influencia: Mapping[str, float],
    k: int,
    rng: random.Random,
) -> list[Publicacion]:
    """Selecciona hasta `k` publicaciones de vecinos según prioridad y desempate determinista."""
    if k <= 0:
        return []

    conjunto_vecinos = set(vecinos) - {agente_id}
    por_autor: dict[str, Publicacion] = {}
    for pub in publicaciones:
        if pub.autor_id not in conjunto_vecinos:
            continue
        actual = por_autor.get(pub.autor_id)
        if actual is None or actual.objetivo_id != agente_id and pub.objetivo_id == agente_id:
            por_autor[pub.autor_id] = pub

    candidatos: list[tuple[int, float, float, Publicacion]] = []
    for autor_id in sorted(por_autor):
        pub = por_autor[autor_id]
        desempate = rng.random()
        prioridad_dirigida = 0 if pub.objetivo_id == agente_id else 1
        peso_influencia = -float(influencia.get(autor_id, 0.0))
        candidatos.append((prioridad_dirigida, peso_influencia, desempate, pub))

    candidatos.sort(key=lambda item: (item[0], item[1], item[2]))
    return [pub for _, _, _, pub in candidatos[:k]]
