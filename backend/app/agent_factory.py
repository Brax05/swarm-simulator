"""Población sintética heterogénea a partir de los actores (ARQUITECTURA §5.1, PLAN M6).

Convierte cada actor del grafo en un `PerfilAgente` con parámetros sorteados de distribuciones
fijas, reproducibles con la semilla de la corrida:

| Parámetro       | Regla                                                                  |
|-----------------|------------------------------------------------------------------------|
| sesgo_inicial   | postura sugerida + N(0; 0,1), acotado a [-1, 1]                        |
| susceptibilidad | Beta(2, 3)                                                             |
| terquedad       | Beta(2, 4); ×1,3 para actores institucionales (acotado a 1)            |
| apertura        | U(0,6; 1,6)                                                            |
| influencia      | 0,6 · centralidad normalizada + 0,4 · Beta(2, 2)                       |
| temperatura     | U(0,5; 1,0)                                                            |
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.config import ParametrosRegla
from app.graph_builder import ResultadoGrafo, clave_nombre
from app.schemas import (
    EnlaceInit,
    EstadoAgente,
    NodoInit,
    PerfilAgente,
    SimulationInit,
)
from app.stance import acotar, discretizar, zona

ROLES_INSTITUCIONALES = (
    "empresa",
    "gobierno",
    "municipio",
    "municipalidad",
    "alcaldia",
    "gobernacion",
    "rector",
    "agencia",
    "ministerio",
    "acreditador",
    "plataforma",
)
"""Fragmentos de rol (sin tildes) que marcan a un actor institucional, más terco."""
FACTOR_TERQUEDAD_INSTITUCIONAL = 1.3
CONFIANZA_INICIAL = 0.6
DESVIACION_MINIMA_SESGOS = 0.3
RANGO_DIVERSIDAD_FORZADA = 0.9
SEMILLA_FABRICA = 0xFAC


@dataclass(frozen=True)
class OpcionesPoblacion:
    forzar_diversidad: bool = False
    """Reescala los sesgos a [-0,9; 0,9] conservando el orden si la población es homogénea."""
    roles_institucionales: tuple[str, ...] = ROLES_INSTITUCIONALES


@dataclass
class Poblacion:
    perfiles: list[PerfilAgente]
    estados: dict[str, EstadoAgente]
    advertencias: list[str] = field(default_factory=list)


def es_institucional(rol: str, fragmentos: Sequence[str] = ROLES_INSTITUCIONALES) -> bool:
    clave = clave_nombre(rol)
    return any(f in clave for f in fragmentos)


def reescalar_sesgos(
    sesgos: Sequence[float], rango: float = RANGO_DIVERSIDAD_FORZADA
) -> list[float]:
    """Reescala linealmente a [-rango, rango] conservando el orden. Si todos son iguales, no
    hay orden que conservar y se devuelven sin cambios."""
    minimo, maximo = min(sesgos), max(sesgos)
    if maximo == minimo:
        return list(sesgos)
    return [-rango + 2 * rango * (s - minimo) / (maximo - minimo) for s in sesgos]


def crear_poblacion(
    grafo: ResultadoGrafo,
    semilla: int,
    regla: ParametrosRegla,
    opciones: OpcionesPoblacion | None = None,
) -> Poblacion:
    """Perfiles y estados iniciales de todos los actores del grafo, en el orden de sus ids."""
    opciones = opciones or OpcionesPoblacion()
    rng = np.random.default_rng([semilla, SEMILLA_FABRICA])
    actores = grafo.actores
    n = len(actores)
    advertencias: list[str] = []

    centralidad = grafo.centralidad()
    maximo = max(centralidad.values(), default=0.0) or 1.0

    sesgos = [acotar(a.postura_sugerida + float(rng.normal(0, 0.1)), -1.0, 1.0) for a in actores]
    if n > 1 and statistics.pstdev(sesgos) < DESVIACION_MINIMA_SESGOS:
        advertencias.append(
            f"Población poco diversa: desviación de los sesgos {statistics.pstdev(sesgos):.2f} "
            f"< {DESVIACION_MINIMA_SESGOS}."
        )
        if opciones.forzar_diversidad:
            sesgos = reescalar_sesgos(sesgos)
            advertencias.append("Sesgos reescalados a [-0,9; 0,9] (forzar_diversidad).")
    if n > 1 and len({zona(s, regla.tau) for s in sesgos}) == 1:
        advertencias.append(
            "Todos los agentes empiezan en la misma zona de opinión: la simulación puede "
            "tener poca dinámica."
        )

    susceptibilidad = rng.beta(2, 3, n)
    terquedad = rng.beta(2, 4, n)
    apertura = rng.uniform(0.6, 1.6, n)
    ruido_influencia = rng.beta(2, 2, n)
    temperatura = rng.uniform(0.5, 1.0, n)

    perfiles: list[PerfilAgente] = []
    estados: dict[str, EstadoAgente] = {}
    for i, actor in enumerate(actores):
        factor = (
            FACTOR_TERQUEDAD_INSTITUCIONAL
            if es_institucional(actor.rol, opciones.roles_institucionales)
            else 1.0
        )
        influencia = 0.6 * centralidad.get(actor.id, 0.0) / maximo + 0.4 * float(
            ruido_influencia[i]
        )
        perfil = PerfilAgente(
            id=actor.id,
            nombre=actor.nombre[:120],
            rol=actor.rol[:120],
            objetivo=actor.objetivo[:400],
            descripcion=actor.descripcion[:600],
            sesgo_inicial=round(sesgos[i], 4),
            susceptibilidad=round(float(susceptibilidad[i]), 4),
            terquedad=round(min(1.0, float(terquedad[i]) * factor), 4),
            apertura=round(float(apertura[i]), 4),
            influencia=round(acotar(influencia, 0.0, 1.0), 4),
            temperatura=round(float(temperatura[i]), 4),
            origen=actor.origen,
        )
        perfiles.append(perfil)
        estados[perfil.id] = EstadoAgente(
            puntaje=perfil.sesgo_inicial,
            confianza=CONFIANZA_INICIAL,
            postura=discretizar(
                perfil.sesgo_inicial, CONFIANZA_INICIAL, regla.tau, regla.umbral_confianza
            ),
        )
    return Poblacion(perfiles=perfiles, estados=estados, advertencias=advertencias)


def construir_payload_init(
    grafo: ResultadoGrafo,
    poblacion: Poblacion,
    *,
    rondas: int,
    semilla: int,
    config: dict[str, Any],
) -> SimulationInit:
    """Payload de `SIMULATION_INIT`: topología, estados y advertencias (ARQUITECTURA §6.1)."""
    ids = {p.id for p in poblacion.perfiles}
    nodos = [
        NodoInit(
            id=p.id,
            nombre=p.nombre,
            rol=p.rol,
            postura=poblacion.estados[p.id].postura,
            puntaje=poblacion.estados[p.id].puntaje,
            influencia=p.influencia,
            origen=p.origen,
        )
        for p in poblacion.perfiles
    ]
    enlaces = [
        EnlaceInit(
            origen=a,
            destino=b,
            tipo=datos["tipo"],
            peso=datos["peso"],
            sintetica=datos.get("sintetica", False),
        )
        for a, b, datos in sorted(grafo.grafo.edges(data=True))
        if a in ids and b in ids
    ]
    return SimulationInit(
        nodes=nodos,
        links=enlaces,
        rondas=rondas,
        semilla=semilla,
        config=config,
        advertencias=grafo.advertencias + poblacion.advertencias,
    )
