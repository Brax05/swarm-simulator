"""Extracción de actores y construcción del grafo (ARQUITECTURA §5, PLAN M5).

Pipeline:

1. **Extracción** (LLM, rol `extraccion`): actores con cita textual y relaciones tipadas.
2. **Normalización:** nombres duplicados, relaciones inválidas y relaciones repetidas.
3. **Origen:** un actor es `extraido` si su cita aparece en el texto (coincidencia ≥ 0,8) y
   `inferido` si no.
4. **Completar hasta N** con actores plausibles (marcados `inferido`), o recortar si sobran.
5. **Grafo** no dirigido de NetworkX con ids estables `a01…aNN`.
6. **Garantías:** grafo conexo y grado mínimo 2, con aristas sintéticas marcadas.
"""

from __future__ import annotations

import difflib
import random
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field

import networkx as nx

from app.llm_client import ClienteLLM
from app.prompts import mensajes_completar, mensajes_extraccion
from app.schemas import (
    ActorExtraido,
    Extraccion,
    Origen,
    PosturaSugerida,
    RelacionExtraida,
    TipoRelacion,
    lado_postura,
)

UMBRAL_CITA = 0.8
"""Fracción de la cita que debe aparecer seguida en el texto para considerar al actor extraído."""
PESO_SINTETICO = 0.3
INTENTOS_COMPLETAR = 2
ARTICULOS = re.compile(r"^(el|la|los|las|un|una)\s+")


class ErrorExtraccion(Exception):
    """El LLM no produjo una extracción válida; la simulación no puede empezar."""


ORDEN_LADOS = (-1, 1, 0)
"""Desempate al repartir cuotas: primero los polos, para que haya bandos."""


def cuotas_postura(existentes: Sequence[PosturaSugerida], faltan: int) -> dict[int, int]:
    """Cuántos actores nuevos pedir por lado (-1, 0, 1) para equilibrar la población.

    Reparto voraz: cada actor nuevo va al lado con menos actores hasta ese momento. Sin esto,
    el modelo tiende a proponer actores inferidos casi todos del mismo lado (gate de M6).
    """
    conteo = dict.fromkeys(ORDEN_LADOS, 0)
    for p in existentes:
        conteo[lado_postura(p)] += 1
    cuotas = dict.fromkeys(ORDEN_LADOS, 0)
    for _ in range(faltan):
        lado = min(ORDEN_LADOS, key=lambda x: conteo[x])
        conteo[lado] += 1
        cuotas[lado] += 1
    return cuotas


@dataclass(frozen=True)
class ActorGrafo:
    """Actor normalizado, con id estable y origen verificado."""

    id: str
    nombre: str
    rol: str
    descripcion: str
    objetivo: str
    postura_sugerida: float
    cita: str
    origen: Origen


@dataclass
class ResultadoGrafo:
    actores: list[ActorGrafo]
    grafo: nx.Graph[str]
    """Nodos = ids de actor; aristas con atributos `tipo`, `peso` y `sintetica`."""
    advertencias: list[str] = field(default_factory=list)
    componentes_originales: int = 1
    aristas_sinteticas: int = 0
    llamadas_llm: int = 0

    def actor(self, id_: str) -> ActorGrafo:
        return next(a for a in self.actores if a.id == id_)

    def centralidad(self) -> dict[str, float]:
        """Centralidad de vector propio (grado normalizado si no converge)."""
        try:
            valores: dict[str, float] = nx.eigenvector_centrality_numpy(self.grafo, weight="peso")
        except (nx.NetworkXException, ValueError):
            valores = nx.degree_centrality(self.grafo)
        return valores


# ---------------------------------------------------------------------------
# Normalización (funciones puras)
# ---------------------------------------------------------------------------


def clave_nombre(nombre: str) -> str:
    """Clave para detectar el mismo actor con distinta grafía: minúsculas, sin tildes, sin
    artículo inicial, sin puntuación y con espacios simples."""
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    limpio = re.sub(r"[^\w\s]", " ", sin_tildes.casefold())
    limpio = re.sub(r"\s+", " ", limpio).strip()
    return ARTICULOS.sub("", limpio)


def cita_en_texto(cita: str, texto: str, umbral: float = UMBRAL_CITA) -> bool:
    """True si al menos `umbral` de la cita aparece seguida en el texto (ignorando tildes,
    mayúsculas y puntuación)."""
    c, t = clave_nombre(cita), clave_nombre(texto)
    if not c:
        return False
    coincidencia = difflib.SequenceMatcher(None, c, t, autojunk=False).find_longest_match(
        0, len(c), 0, len(t)
    )
    return coincidencia.size / len(c) >= umbral


def deduplicar(actores: Sequence[ActorExtraido]) -> tuple[list[ActorExtraido], list[str]]:
    """Primera aparición de cada actor según `clave_nombre`; devuelve también advertencias."""
    vistos: dict[str, ActorExtraido] = {}
    advertencias = []
    for actor in actores:
        clave = clave_nombre(actor.nombre)
        if not clave:
            advertencias.append(f"Actor sin nombre utilizable descartado: {actor.nombre!r}")
        elif clave in vistos:
            advertencias.append(
                f"Actor duplicado fusionado: {actor.nombre!r} = {vistos[clave].nombre!r}"
            )
        else:
            vistos[clave] = actor
    return list(vistos.values()), advertencias


def normalizar_relaciones(
    relaciones: Sequence[RelacionExtraida], claves_validas: set[str]
) -> tuple[dict[tuple[str, str], RelacionExtraida], list[str]]:
    """Relaciones por par no ordenado de claves. Descarta extremos inexistentes y lazos; ante
    repetidas conserva la de mayor peso."""
    resultado: dict[tuple[str, str], RelacionExtraida] = {}
    advertencias = []
    for r in relaciones:
        a, b = clave_nombre(r.origen), clave_nombre(r.destino)
        if a not in claves_validas or b not in claves_validas:
            advertencias.append(
                f"Relación con actor inexistente descartada: {r.origen} → {r.destino}"
            )
            continue
        if a == b:
            advertencias.append(f"Relación de un actor consigo mismo descartada: {r.origen}")
            continue
        par = (min(a, b), max(a, b))
        if par not in resultado or r.peso > resultado[par].peso:
            resultado[par] = r
    return resultado, advertencias


# ---------------------------------------------------------------------------
# Garantías estructurales (funciones puras sobre el grafo)
# ---------------------------------------------------------------------------


def _agregar_sintetica(grafo: nx.Graph[str], a: str, b: str) -> None:
    grafo.add_edge(a, b, tipo=TipoRelacion.INFORMACION, peso=PESO_SINTETICO, sintetica=True)


def asegurar_conexo(grafo: nx.Graph[str]) -> int:
    """Une cada componente al principal por sus nodos de mayor grado. Devuelve aristas agregadas."""
    componentes = sorted(nx.connected_components(grafo), key=lambda c: (-len(c), min(c)))
    principal = componentes[0]
    agregadas = 0
    for componente in componentes[1:]:
        a = max(sorted(principal), key=lambda n: grafo.degree(n))
        b = max(sorted(componente), key=lambda n: grafo.degree(n))
        _agregar_sintetica(grafo, a, b)
        principal = principal | componente
        agregadas += 1
    return agregadas


def asegurar_grado_minimo(
    grafo: nx.Graph[str], roles: dict[str, str], rng: random.Random, minimo: int = 2
) -> int:
    """Conecta los nodos con grado < `minimo` al nodo más central de un rol distinto (los
    empates se sortean con `rng`). Devuelve aristas agregadas."""
    agregadas = 0
    if grafo.number_of_nodes() <= minimo:
        return 0
    for nodo in sorted(grafo.nodes):
        while grafo.degree(nodo) < minimo:
            candidatos = [
                n for n in grafo.nodes
                if n != nodo and not grafo.has_edge(nodo, n) and roles[n] != roles[nodo]
            ] or [n for n in grafo.nodes if n != nodo and not grafo.has_edge(nodo, n)]  # fmt: skip
            if not candidatos:
                break
            mejor = max(grafo.degree(n) for n in candidatos)
            elegido = rng.choice(sorted(n for n in candidatos if grafo.degree(n) == mejor))
            _agregar_sintetica(grafo, nodo, elegido)
            agregadas += 1
    return agregadas


# ---------------------------------------------------------------------------
# Pipeline con LLM
# ---------------------------------------------------------------------------


async def _pedir_extraccion(
    cliente: ClienteLLM, mensajes: list[dict[str, str]], semilla: int
) -> Extraccion:
    resultado = await cliente.generar(
        mensajes, Extraccion, rol="extraccion", temperatura=0.2, semilla=semilla
    )
    if resultado.valor is None:
        raise ErrorExtraccion(f"El LLM no produjo una extracción válida: {resultado.errores}")
    return resultado.valor


def _seleccionar(
    actores: list[tuple[ActorExtraido, Origen]],
    relaciones: dict[tuple[str, str], RelacionExtraida],
    n: int,
) -> list[tuple[ActorExtraido, Origen]]:
    """Si hay más de `n`, conserva los de más relaciones (extraídos primero ante empate)."""
    if len(actores) <= n:
        return actores
    grado = {clave_nombre(a.nombre): 0 for a, _ in actores}
    for a, b in relaciones:
        grado[a] += 1
        grado[b] += 1
    orden = sorted(
        range(len(actores)),
        key=lambda i: (
            -grado[clave_nombre(actores[i][0].nombre)],
            actores[i][1] != Origen.EXTRAIDO,
            i,
        ),
    )
    return [actores[i] for i in sorted(orden[:n])]


async def construir_grafo(
    texto: str, n_agentes: int, cliente: ClienteLLM, semilla: int
) -> ResultadoGrafo:
    """Extrae actores de `texto` y devuelve un grafo conexo de `n_agentes` nodos."""
    advertencias: list[str] = []
    llamadas = 1
    extraccion = await _pedir_extraccion(cliente, mensajes_extraccion(texto), semilla)

    candidatos, avisos = deduplicar(extraccion.actores)
    advertencias += avisos
    actores = [
        (a, Origen.EXTRAIDO if cita_en_texto(a.cita, texto) else Origen.INFERIDO)
        for a in candidatos
    ]
    for a, origen in actores:
        if origen is Origen.INFERIDO:
            advertencias.append(
                f"Cita no encontrada en el texto; actor marcado inferido: {a.nombre}"
            )
    relaciones_crudas = list(extraccion.relaciones)

    for intento in range(INTENTOS_COMPLETAR):
        if len(actores) >= n_agentes:
            break
        faltan = n_agentes - len(actores)
        llamadas += 1
        cuotas = cuotas_postura([a.postura_sugerida for a, _ in actores], faltan)
        extra = await _pedir_extraccion(
            cliente,
            mensajes_completar(
                texto, [(a.nombre, a.postura_sugerida.value) for a, _ in actores], cuotas
            ),
            semilla + 1 + intento,
        )
        nuevos, avisos = deduplicar([a for a, _ in actores] + list(extra.actores))
        advertencias += avisos
        existentes = {clave_nombre(a.nombre) for a, _ in actores}
        actores += [
            (a, Origen.INFERIDO) for a in nuevos if clave_nombre(a.nombre) not in existentes
        ]
        relaciones_crudas += extra.relaciones
    if len(actores) < n_agentes:
        advertencias.append(
            f"Solo se obtuvieron {len(actores)} actores de {n_agentes} pedidos; "
            "la simulación seguirá con esa cantidad."
        )

    claves = {clave_nombre(a.nombre) for a, _ in actores}
    relaciones, avisos = normalizar_relaciones(relaciones_crudas, claves)
    advertencias += avisos
    actores = _seleccionar(actores, relaciones, n_agentes)

    finales = [
        ActorGrafo(
            id=f"a{i:02d}",
            nombre=a.nombre,
            rol=a.rol,
            descripcion=a.descripcion,
            objetivo=a.objetivo,
            postura_sugerida=a.valor_postura,
            cita=a.cita,
            origen=origen,
        )
        for i, (a, origen) in enumerate(actores, start=1)
    ]
    id_por_clave = {clave_nombre(a.nombre): a.id for a in finales}

    grafo: nx.Graph[str] = nx.Graph()
    for final in finales:
        grafo.add_node(final.id, nombre=final.nombre, rol=final.rol, origen=final.origen)
    for (ca, cb), r in relaciones.items():
        if ca in id_por_clave and cb in id_por_clave:
            grafo.add_edge(
                id_por_clave[ca], id_por_clave[cb], tipo=r.tipo, peso=r.peso, sintetica=False
            )

    componentes = nx.number_connected_components(grafo) if finales else 0
    rng = random.Random(semilla)
    sinteticas = asegurar_conexo(grafo) if finales else 0
    sinteticas += asegurar_grado_minimo(grafo, {a.id: a.rol for a in finales}, rng)
    if componentes > 1:
        advertencias.append(f"El grafo extraído tenía {componentes} componentes; se conectaron.")

    return ResultadoGrafo(
        actores=finales,
        grafo=grafo,
        advertencias=advertencias,
        componentes_originales=componentes,
        aristas_sinteticas=sinteticas,
        llamadas_llm=llamadas,
    )
