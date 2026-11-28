"""Métricas por ronda: entropía, polarización, homogeneización y más (ARQUITECTURA §10, PLAN M8).

Funciones puras, sin LLM. Las usan el simulador (`ROUND_SUMMARY`), el informe final (M11) y
los experimentos (M14).
"""

from __future__ import annotations

import functools
import itertools
import math
import statistics
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scipy import stats
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.schemas import (
    ActitudPublicacion,
    AgentAction,
    EstadoRumor,
    Postura,
    RoundSummary,
    RumorUpdate,
)

ARCHIVO_STOPWORDS = Path(__file__).resolve().parent / "data" / "stopwords_es.txt"
UMBRAL_BIMODALIDAD = 5 / 9
"""Un coeficiente de bimodalidad mayor que ~0,555 sugiere una distribución bimodal."""


@functools.cache
def stopwords_es() -> tuple[str, ...]:
    """Stopwords en español (T-003). Excluye a propósito las negaciones y los cuantificadores."""
    return tuple(ARCHIVO_STOPWORDS.read_text(encoding="utf-8").split())


def _vectorizador() -> TfidfVectorizer:
    return TfidfVectorizer(stop_words=list(stopwords_es()))


def distribucion_posturas(posturas: Iterable[Postura]) -> dict[Postura, float]:
    """Fracción de agentes por postura, con las cuatro posturas siempre presentes."""
    conteo = Counter(posturas)
    total = sum(conteo.values())
    if total == 0:
        raise ValueError("No hay posturas para calcular la distribución")
    return {p: conteo[p] / total for p in Postura}


def entropia(distribucion: dict[Postura, float]) -> float:
    """Entropía de Shannon en base 2, normalizada por log₂(4): 0 = todos iguales, 1 = uniforme."""
    h = -sum(p * math.log2(p) for p in distribucion.values() if p > 0)
    return h / math.log2(len(Postura))


def varianza_puntajes(puntajes: Sequence[float]) -> float:
    """Varianza poblacional de los puntajes `x`."""
    return statistics.pvariance(puntajes) if len(puntajes) > 1 else 0.0


def coeficiente_bimodalidad(puntajes: Sequence[float]) -> float | None:
    """BC = (g² + 1) / (k + 3(n−1)² / ((n−2)(n−3))), con g = asimetría y k = curtosis en exceso
    (estimadores corregidos). BC > 5/9 sugiere bimodalidad. `None` si n < 4 o sin varianza."""
    n = len(puntajes)
    if n < 4 or varianza_puntajes(puntajes) == 0:
        return None
    g = float(stats.skew(puntajes, bias=False))
    k = float(stats.kurtosis(puntajes, fisher=True, bias=False))
    return (g**2 + 1) / (k + 3 * (n - 1) ** 2 / ((n - 2) * (n - 3)))


def homogeneizacion(textos: Sequence[str]) -> float | None:
    """Similitud coseno media entre pares de textos (TF-IDF). Los textos vacíos (OBSERVAR) se
    excluyen. `None` si quedan menos de 2 o ninguno tiene palabras de contenido."""
    utiles = [t for t in textos if t.strip()]
    if len(utiles) < 2:
        return None
    try:
        matriz = _vectorizador().fit_transform(utiles)
    except ValueError:  # vocabulario vacío: solo stopwords
        return None
    similitudes = cosine_similarity(matriz)
    pares = itertools.combinations(range(len(utiles)), 2)
    return float(statistics.mean(similitudes[i, j] for i, j in pares))


def similitud_maxima(texto: str, previos: Sequence[str]) -> float:
    """Mayor similitud coseno (TF-IDF) entre `texto` y alguno de `previos`; 0 si no hay con qué
    comparar. La usa el simulador para la penalización de repetición."""
    utiles = [t for t in previos if t.strip()]
    if not texto.strip() or not utiles:
        return 0.0
    try:
        matriz = _vectorizador().fit_transform([texto, *utiles])
    except ValueError:
        return 0.0
    return float(cosine_similarity(matriz[0], matriz[1:]).max())


def coherencia(declaradas: Sequence[Postura], calculadas: Sequence[Postura]) -> float | None:
    """Fracción de turnos en que la postura declarada por el LLM coincide con la calculada."""
    if len(declaradas) != len(calculadas):
        raise ValueError("Las listas de posturas deben tener el mismo largo")
    if not declaradas:
        return None
    return sum(d == c for d, c in zip(declaradas, calculadas, strict=True)) / len(declaradas)


def validez_esquema(intentos: Sequence[int], validas: Sequence[bool]) -> dict[str, float]:
    """Robustez de la salida estructurada a partir de los intentos de cada llamada.

    - `primer_intento`: fracción de llamadas válidas al primer intento.
    - `tasa_reintentos`: reintentos promedio por llamada.
    - `fallos_finales`: llamadas que agotaron los reintentos.
    """
    if len(intentos) != len(validas):
        raise ValueError("intentos y validas deben tener el mismo largo")
    if not intentos:
        return {"primer_intento": 0.0, "tasa_reintentos": 0.0, "fallos_finales": 0.0}
    return {
        "primer_intento": sum(v and i == 1 for i, v in zip(intentos, validas, strict=True))
        / len(intentos),
        "tasa_reintentos": sum(i - 1 for i in intentos) / len(intentos),
        "fallos_finales": float(sum(not v for v in validas)),
    }


def distancia_jensen_shannon(p: dict[Postura, float], q: dict[Postura, float]) -> float:
    """Distancia de Jensen-Shannon en base 2, en [0, 1]: 0 = distribuciones iguales."""
    a = [p.get(k, 0.0) for k in Postura]
    b = [q.get(k, 0.0) for k in Postura]
    m = [(x + y) / 2 for x, y in zip(a, b, strict=True)]

    def kl(u: list[float], v: list[float]) -> float:
        return sum(x * math.log2(x / y) for x, y in zip(u, v, strict=True) if x > 0)

    return math.sqrt(max(0.0, (kl(a, m) + kl(b, m)) / 2))


def sensibilidad_evento(
    dist_antes: dict[Postura, float],
    dist_despues: dict[Postura, float],
    xs_antes: Sequence[float],
    xs_despues: Sequence[float],
) -> dict[str, float]:
    """Cambio provocado por un evento: distancia entre distribuciones y media de |Δx| por agente
    (las listas de puntajes van en el mismo orden de agentes)."""
    if len(xs_antes) != len(xs_despues):
        raise ValueError("Los puntajes antes y después deben corresponder a los mismos agentes")
    cambio = (
        statistics.mean(abs(d - a) for a, d in zip(xs_antes, xs_despues, strict=True))
        if xs_antes
        else 0.0
    )
    return {
        "jensen_shannon": distancia_jensen_shannon(dist_antes, dist_despues),
        "cambio_medio": cambio,
    }


def resumen_ronda(
    ronda: int,
    posturas: Sequence[Postura],
    puntajes: Sequence[float],
    contenidos: Sequence[str],
    declaradas: Sequence[Postura],
    calculadas: Sequence[Postura],
    duracion_s: float,
) -> RoundSummary:
    """Payload completo de `ROUND_SUMMARY` (ARQUITECTURA §6.1)."""
    distribucion = distribucion_posturas(posturas)
    return RoundSummary(
        round=ronda,
        distribucion=distribucion,
        entropia=round(entropia(distribucion), 6),
        varianza=round(varianza_puntajes(puntajes), 6),
        bimodalidad=_redondear(coeficiente_bimodalidad(puntajes)),
        homogeneizacion=_redondear(homogeneizacion(contenidos)),
        coherencia=_redondear(coherencia(declaradas, calculadas)),
        duracion_s=round(duracion_s, 3),
    )


def _redondear(valor: float | None) -> float | None:
    return None if valor is None else round(valor, 6)


def a_filas(resumen: RoundSummary) -> list[tuple[str | None, str, float]]:
    """Filas `(agent_id, nombre, valor)` para guardar un resumen en la tabla `metrics` (M7)."""
    filas: list[tuple[str | None, str, float]] = [
        (None, f"distribucion_{p.value}", v) for p, v in resumen.distribucion.items()
    ]
    datos: dict[str, Any] = resumen.model_dump()
    for nombre in ("entropia", "varianza", "bimodalidad", "homogeneizacion", "coherencia",
                   "duracion_s"):  # fmt: skip
        if datos[nombre] is not None:
            filas.append((None, nombre, float(datos[nombre])))
    return filas


# ---------------------------------------------------------------------------
# Rumores e intervenciones (M9B, ARQUITECTURA §10)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ResumenRumor:
    alcance: float
    """Fracción de agentes que lo recibieron alguna vez (salieron de IGNORANTE)."""
    adopcion: dict[int, float]
    """Ronda → fracción de agentes en CREYENTE o DIFUSOR."""
    reproduccion: dict[int, float | None]
    """Ronda → nuevos creyentes por difusor de la ronda anterior (> 1 crece, < 1 se apaga);
    `None` si en la ronda anterior no había difusores."""
    profundidad: int
    """Saltos máximos de la cascada desde quien lo originó."""
    vida: int
    """Rondas entre la primera y la última publicación que lo afirma."""
    activo_al_final: bool
    """Si en la última ronda alguien todavía lo afirmó (la vida puede seguir)."""


def resumen_rumor(actualizaciones: Sequence[RumorUpdate]) -> ResumenRumor:
    """Métricas de un rumor a partir de sus `RUMOR_UPDATE`, en orden de ronda."""
    if not actualizaciones:
        raise ValueError("Se necesita al menos una actualización del rumor")
    ordenadas = sorted(actualizaciones, key=lambda u: u.round)
    total = sum(ordenadas[0].estados.values())
    final = ordenadas[-1].estados
    creen = (EstadoRumor.CREYENTE, EstadoRumor.DIFUSOR)
    adopcion = {u.round: sum(u.estados[e] for e in creen) / total for u in ordenadas}

    reproduccion: dict[int, float | None] = {}
    difusores_previos = 0
    for u in ordenadas:
        nuevos = len({a.destino for a in u.aristas_nuevas})
        reproduccion[u.round] = nuevos / difusores_previos if difusores_previos else None
        difusores_previos = u.estados[EstadoRumor.DIFUSOR]

    profundidad_de: dict[str, int] = {}
    for u in ordenadas:
        for a in u.aristas_nuevas:
            nivel = profundidad_de.get(a.origen, 0) + 1
            profundidad_de[a.destino] = max(profundidad_de.get(a.destino, 0), nivel)

    rondas_afirma = [
        u.round
        for u in ordenadas
        if any(p.actitud is ActitudPublicacion.AFIRMA for p in u.publicaciones)
    ]
    return ResumenRumor(
        alcance=1 - final[EstadoRumor.IGNORANTE] / total,
        adopcion=adopcion,
        reproduccion=reproduccion,
        profundidad=max(profundidad_de.values(), default=0),
        vida=rondas_afirma[-1] - rondas_afirma[0] + 1 if rondas_afirma else 0,
        activo_al_final=bool(rondas_afirma) and rondas_afirma[-1] == ordenadas[-1].round,
    )


def medias_por_ronda(acciones: Iterable[AgentAction]) -> dict[int, float]:
    """Ronda → media del puntaje `x` de los agentes al cerrar esa ronda."""
    por_ronda: dict[int, list[float]] = {}
    for a in acciones:
        por_ronda.setdefault(a.round, []).append(a.score)
    return {r: statistics.fmean(v) for r, v in sorted(por_ronda.items())}


@dataclass(frozen=True)
class EfectoRonda:
    round: int
    distancia: float
    """Jensen-Shannon entre la distribución de posturas de la corrida y la de su gemela."""
    delta_media: float
    """Media de `x` en la corrida menos media de `x` en la gemela."""


def efecto_vs_gemela(
    corrida: Sequence[RoundSummary],
    gemela: Sequence[RoundSummary],
    medias_corrida: Mapping[int, float],
    medias_gemela: Mapping[int, float],
) -> list[EfectoRonda]:
    """Efecto de la intervención ronda a ronda, en las rondas presentes en ambas corridas."""
    por_ronda = {r.round: r for r in gemela}
    efectos = []
    for r in sorted(corrida, key=lambda s: s.round):
        g = por_ronda.get(r.round)
        if g is None or r.round not in medias_corrida or r.round not in medias_gemela:
            continue
        efectos.append(
            EfectoRonda(
                round=r.round,
                distancia=distancia_jensen_shannon(r.distribucion, g.distribucion),
                delta_media=medias_corrida[r.round] - medias_gemela[r.round],
            )
        )
    return efectos


def divergencia_previa(efectos: Sequence[EfectoRonda], ronda_intervencion: int) -> float:
    """Mayor distancia entre la corrida y su gemela **antes** de la intervención.

    Debe quedar bajo la dispersión base del experimento de reproducibilidad (E4); si no, el par
    no sirve para medir el efecto (ARQUITECTURA §5.7).
    """
    return max((e.distancia for e in efectos if e.round < ronda_intervencion), default=0.0)
