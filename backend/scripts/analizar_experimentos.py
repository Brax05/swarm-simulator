"""Análisis de los experimentos de M14 a partir de los CSV del runner (T-013).

Lee `experimentos/resultados/<experimento>/corridas.csv` y escribe
`docs/experimentos/RESULTADOS.md` con, para cada experimento:

- **Todos:** media ± desviación estándar por condición de las métricas finales.
- **E1 (regla):** Mann-Whitney U y delta de Cliff de `completa` vs. `minima` en entropía y
  varianza finales (CA-09), con el n de cada grupo.
- **E4 (reproducibilidad):** desviación estándar del % final de cada postura entre corridas
  idénticas; CA-06 exige ≤ 10 pp. Se informa también por **zonas** (a favor / centro / en
  contra, ADR-008), que es el resultado principal. Fija la **dispersión base**: la mayor
  distancia de Jensen-Shannon por zonas entre las distribuciones finales de dos corridas
  idénticas.
- **Con gemela (E6, E7, E9):** efecto frente a la gemela (media e intervalo bootstrap del 95 %)
  sobre la media de `x` y la distancia final. Se excluyen los pares cuya divergencia previa a la
  intervención (por zonas, desde `rondas.csv`) supera la dispersión base (ARQUITECTURA §5.7), y se
  cuentan. Sin `rondas.csv` se usa la columna del runner, por posturas: más estricta.
- **E8 (minoría):** % final a favor según la cantidad de fanáticos y diferencia frente a
  `fanaticos_0` (sin gemela: se comparan condiciones; bootstrap de grupos independientes).
- **Con rumor:** alcance, adopción y profundidad por condición. **E10:** reducción de la adopción
  final frente a `sin_correccion`.

Se informa con honestidad, aunque los resultados no confirmen lo esperado: no hay umbrales
que "aprueben" un efecto, solo intervalos.

Uso (desde backend/):
    uv run python -m scripts.analizar_experimentos [--resultados ../experimentos/resultados]
"""

from __future__ import annotations

import argparse
import csv
import itertools
import math
import random
import statistics
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scipy import stats

from app.evaluation import distancia_jensen_shannon
from app.schemas import Postura

RAIZ = Path(__file__).resolve().parents[2]
RESULTADOS = RAIZ / "experimentos" / "resultados"
SALIDA = RAIZ / "docs" / "experimentos" / "RESULTADOS.md"
MARGEN_CA06 = 0.10
"""Desviación estándar máxima del % final de cada postura en E4 (fijada antes de medir)."""
REMUESTREOS = 1000

Fila = dict[str, Any]
METRICAS = (
    ("entropia_final", "Entropía final"),
    ("varianza_final", "Varianza final"),
    ("bimodalidad_final", "Bimodalidad final"),
    ("homogeneizacion_media", "Homogeneización media"),
    ("coherencia_media", "Coherencia LLM–motor"),
    ("media_x_final", "Media de x final"),
    ("final_A_FAVOR", "% final a favor"),
)


# ---------------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------------


def _numero(valor: str) -> Any:
    if valor == "":
        return None
    try:
        return float(valor)
    except ValueError:
        return valor


def leer_corridas(ruta: Path) -> list[Fila]:
    """Filas de `corridas.csv` con los números convertidos y las vacías como `None`.

    Solo se analizan las corridas completadas; las demás se cuentan aparte.
    """
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return [{k: _numero(v) for k, v in fila.items()} for fila in csv.DictReader(archivo)]


def completadas(filas: Iterable[Fila]) -> list[Fila]:
    return [f for f in filas if f.get("estado") == "completada"]


def por_condicion(filas: Iterable[Fila]) -> dict[str, list[Fila]]:
    grupos: dict[str, list[Fila]] = {}
    for f in filas:
        grupos.setdefault(str(f["condicion"]), []).append(f)
    return grupos


def valores(filas: Iterable[Fila], columna: str) -> list[float]:
    return [float(f[columna]) for f in filas if isinstance(f.get(columna), float)]


# ---------------------------------------------------------------------------
# Estadística
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Descripcion:
    media: float
    desviacion: float
    n: int

    def texto(self, porcentaje: bool = False) -> str:
        if self.n == 0:
            return "—"
        if porcentaje:
            return f"{self.media:.0%} ± {self.desviacion * 100:.0f} pp (n={self.n})"
        return f"{self.media:.3f} ± {self.desviacion:.3f} (n={self.n})"


def describir(datos: Sequence[float]) -> Descripcion:
    if not datos:
        return Descripcion(math.nan, math.nan, 0)
    sd = statistics.stdev(datos) if len(datos) > 1 else 0.0
    return Descripcion(statistics.fmean(datos), sd, len(datos))


def delta_cliff(a: Sequence[float], b: Sequence[float]) -> float:
    """P(a > b) − P(a < b): de −1 a 1; |δ| ≥ 0,474 se considera un efecto grande."""
    if not a or not b:
        return math.nan
    mayor = sum(x > y for x, y in itertools.product(a, b))
    menor = sum(x < y for x, y in itertools.product(a, b))
    return (mayor - menor) / (len(a) * len(b))


def magnitud_cliff(delta: float) -> str:
    d = abs(delta)
    if math.isnan(d):
        return "sin datos"
    return (
        "despreciable"
        if d < 0.147
        else "pequeño"
        if d < 0.33
        else "mediano"
        if d < 0.474
        else "grande"
    )


def mann_whitney(a: Sequence[float], b: Sequence[float]) -> float:
    """p-valor bilateral de Mann-Whitney U (NaN si falta un grupo)."""
    if not a or not b:
        return math.nan
    return float(stats.mannwhitneyu(a, b, alternative="two-sided").pvalue)


def bootstrap(datos: Sequence[float], semilla: int = 0) -> tuple[float, float, float]:
    """Media e intervalo del 95 % por remuestreo (percentiles 2,5 y 97,5)."""
    if not datos:
        return math.nan, math.nan, math.nan
    rng = random.Random(semilla)
    medias = sorted(statistics.fmean(rng.choices(datos, k=len(datos))) for _ in range(REMUESTREOS))
    return (
        statistics.fmean(datos),
        medias[int(0.025 * REMUESTREOS)],
        medias[int(0.975 * REMUESTREOS) - 1],
    )


def bootstrap_diferencia(
    a: Sequence[float], b: Sequence[float], semilla: int = 0
) -> tuple[float, float, float]:
    """Diferencia de medias `a − b` entre dos grupos independientes e intervalo del 95 %.

    Remuestrea cada grupo por separado, con el mismo método y semilla fija que `bootstrap`
    (percentiles 2,5 y 97,5 de `REMUESTREOS` diferencias). NaN si falta algún grupo.
    """
    if not a or not b:
        return math.nan, math.nan, math.nan
    rng = random.Random(semilla)
    difs = sorted(
        statistics.fmean(rng.choices(a, k=len(a))) - statistics.fmean(rng.choices(b, k=len(b)))
        for _ in range(REMUESTREOS)
    )
    return (
        statistics.fmean(a) - statistics.fmean(b),
        difs[int(0.025 * REMUESTREOS)],
        difs[int(0.975 * REMUESTREOS) - 1],
    )


def identificador(nombre: str) -> str:
    """Identificador exacto del experimento: `e10_correccion_minera_valle` → `e10`.

    Se compara por igualdad, no por prefijo: `startswith("e1")` también coincide con `e10`.
    """
    return nombre.split("_", 1)[0]


def formatear_p(p: float) -> str:
    """`p = 0.012`; los valores muy pequeños se informan como `p < 0.001`.

    Usa punto decimal, como el resto de RESULTADOS.md (BENCHMARKS.md, en prosa, usa coma).
    """
    if math.isnan(p):
        return "p = — (sin datos)"
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def distribucion_final(f: Fila) -> dict[Postura, float]:
    return {p: float(f.get(f"final_{p.value}") or 0.0) for p in Postura}


def distribucion_ronda(f: Fila) -> dict[Postura, float]:
    """Distribución de una fila de `rondas.csv` (columnas sin el prefijo `final_`)."""
    return {p: float(f.get(p.value) or 0.0) for p in Postura}


ZONAS: dict[str, tuple[Postura, ...]] = {
    "a favor": (Postura.A_FAVOR,),
    "centro": (Postura.NEUTRAL, Postura.ESCEPTICO),
    "en contra": (Postura.EN_CONTRA,),
}
"""Resultado principal de los experimentos (ADR-008): NEUTRAL y ESCEPTICO forman el centro.

El 7B pone a muchos agentes con la confianza cerca del umbral que separa NEUTRAL de ESCEPTICO
(0,5), y bloques enteros cambian de una a otra entre corridas idénticas; las zonas sí son
estables. La separación NEUTRAL/ESCEPTICO se informa como resultado secundario.
"""


def por_zonas(d: dict[Postura, float]) -> dict[str, float]:
    return {zona: sum(d.get(p, 0.0) for p in posturas) for zona, posturas in ZONAS.items()}


def colapsar_centro(d: dict[Postura, float]) -> dict[Postura, float]:
    """La misma distribución con el centro en NEUTRAL, para medir distancias por zona."""
    return d | {Postura.NEUTRAL: d.get(Postura.NEUTRAL, 0.0) + d.get(Postura.ESCEPTICO, 0.0),
                Postura.ESCEPTICO: 0.0}  # fmt: skip


def distancia_zonas(p: dict[Postura, float], q: dict[Postura, float]) -> float:
    """Distancia de Jensen-Shannon entre dos distribuciones agrupadas en las tres zonas."""
    return distancia_jensen_shannon(colapsar_centro(p), colapsar_centro(q))


# ---------------------------------------------------------------------------
# Análisis por tipo de experimento
# ---------------------------------------------------------------------------


def _desviacion(datos: Sequence[float]) -> float:
    return statistics.stdev(datos) if len(datos) > 1 else 0.0


@dataclass(frozen=True)
class Reproducibilidad:
    desviaciones: dict[Postura, float]
    """Desviación estándar del % final de cada postura (CA-06 tal como se definió)."""
    desviaciones_zona: dict[str, float]
    dispersion_base: float
    """Mayor distancia por zonas entre dos corridas idénticas: umbral de validez de los pares."""
    dispersion_posturas: float
    """La misma distancia con las cuatro posturas (solo informativa)."""
    n: int

    @property
    def cumple_ca06(self) -> bool:
        return all(d <= MARGEN_CA06 for d in self.desviaciones.values())

    @property
    def zonas_estables(self) -> bool:
        return all(d <= MARGEN_CA06 for d in self.desviaciones_zona.values())


def reproducibilidad(filas: Sequence[Fila]) -> Reproducibilidad:
    """CA-06, estabilidad por zonas y dispersión base a partir de corridas idénticas (E4)."""
    finales = [distribucion_final(f) for f in filas]
    desviaciones = {p: _desviacion([d[p] for d in finales]) for p in Postura}
    zonas = [por_zonas(d) for d in finales]
    desviaciones_zona = {z: _desviacion([d[z] for d in zonas]) for z in ZONAS}
    pares = list(itertools.combinations(finales, 2))
    return Reproducibilidad(
        desviaciones=desviaciones,
        desviaciones_zona=desviaciones_zona,
        dispersion_base=max((distancia_zonas(a, b) for a, b in pares), default=0.0),
        dispersion_posturas=max((distancia_jensen_shannon(a, b) for a, b in pares), default=0.0),
        n=len(filas),
    )


def leer_rondas(ruta: Path) -> list[Fila]:
    return leer_corridas(ruta) if ruta.exists() else []


def divergencias_previas_zona(filas: Sequence[Fila], rondas: Sequence[Fila]) -> dict[str, float]:
    """Por corrida con gemela: mayor distancia por zonas con su gemela antes de intervenir.

    Es la misma divergencia previa que calcula el runner, pero por zonas para compararla con
    la dispersión base (ADR-008). Las corridas sin rondas registradas no aparecen.
    """
    por_corrida: dict[str, dict[int, dict[Postura, float]]] = {}
    for r in rondas:
        por_corrida.setdefault(str(r["run_id"]), {})[int(r["ronda"])] = distribucion_ronda(r)
    resultado = {}
    for f in filas:
        gemela, inicio = f.get("gemela_run_id"), f.get("ronda_primera_intervencion")
        propia, otra = por_corrida.get(str(f["run_id"])), por_corrida.get(str(gemela))
        if not gemela or not isinstance(inicio, float) or propia is None or otra is None:
            continue
        resultado[str(f["run_id"])] = max(
            (distancia_zonas(d, otra[ronda]) for ronda, d in propia.items()
             if ronda < inicio and ronda in otra),
            default=0.0,
        )  # fmt: skip
    return resultado


@dataclass(frozen=True)
class EfectoCondicion:
    condicion: str
    pares_validos: int
    pares_excluidos: int
    media_x: tuple[float, float, float]
    distancia: tuple[float, float, float]


def efectos_gemela(
    filas: Sequence[Fila],
    dispersion_base: float | None,
    divergencias: dict[str, float] | None = None,
) -> list[EfectoCondicion]:
    """Efecto frente a la gemela por condición, excluyendo los pares no comparables.

    `divergencias` (por zonas, desde `rondas.csv`) reemplaza a la columna `divergencia_previa`
    del runner cuando está disponible; las dos deben medirse igual que `dispersion_base`.
    """

    def divergencia(f: Fila) -> float:
        if divergencias is not None and str(f["run_id"]) in divergencias:
            return divergencias[str(f["run_id"])]
        return float(f.get("divergencia_previa") or 0.0)

    resultado = []
    for condicion, grupo in por_condicion(filas).items():
        pares = [f for f in grupo if f.get("gemela_run_id")]
        if not pares:
            continue
        validos = [f for f in pares if dispersion_base is None or divergencia(f) <= dispersion_base]
        resultado.append(
            EfectoCondicion(
                condicion=condicion,
                pares_validos=len(validos),
                pares_excluidos=len(pares) - len(validos),
                media_x=bootstrap(valores(validos, "efecto_media_x_final")),
                distancia=bootstrap(valores(validos, "efecto_distancia_final")),
            )
        )
    return resultado


def _intervalo(t: tuple[float, float, float], signo: bool = True) -> str:
    media, lo, hi = t
    if math.isnan(media):
        return "—"
    formato = "+.3f" if signo else ".3f"
    return f"{media:{formato}} [{lo:{formato}}, {hi:{formato}}]"


# ---------------------------------------------------------------------------
# Informe
# ---------------------------------------------------------------------------


def tabla_condiciones(filas: Sequence[Fila]) -> str:
    grupos = por_condicion(filas)
    cabecera = "| Métrica | " + " | ".join(grupos) + " |"
    lineas = [cabecera, "|---|" + "---|" * len(grupos)]
    for columna, nombre in METRICAS:
        porcentaje = columna.startswith("final_")
        celdas = [describir(valores(g, columna)).texto(porcentaje) for g in grupos.values()]
        if all(c == "—" for c in celdas):
            continue
        lineas.append(f"| {nombre} | " + " | ".join(celdas) + " |")
    return "\n".join(lineas)


def seccion(
    nombre: str,
    todas: Sequence[Fila],
    base: Reproducibilidad | None,
    rondas: Sequence[Fila] = (),
) -> str:
    filas = completadas(todas)
    partes = [f"## {nombre}", ""]
    fallidas = len(todas) - len(filas)
    partes.append(
        f"{len(filas)} corridas completadas"
        + (f", {fallidas} no completadas (excluidas)." if fallidas else ".")
    )
    partes += ["", tabla_condiciones(filas), ""]
    grupos = por_condicion(filas)

    if identificador(nombre) == "e1":
        partes += [
            "**Regla completa vs. mínima (CA-09):** prueba U de Mann-Whitney bilateral y delta "
            "de Cliff (δ > 0: la regla completa da valores mayores). "
            + " ".join(f"n {c} = {len(grupos.get(c, []))}." for c in ("completa", "minima"))
            + " Cada corrida (escenario × semilla) cuenta como una observación.",
            "",
        ]
        for otra, titulo in (("minima", "mínima"), ("solo_prompt", "solo prompt")):
            a, b = grupos.get("completa", []), grupos.get(otra, [])
            if otra != "minima":
                partes += [f"Como referencia, completa vs. {titulo} "
                           f"(n = {len(a)} y {len(b)}):", ""]  # fmt: skip
            for columna, etiqueta in (
                ("entropia_final", "Entropía final"),
                ("varianza_final", "Varianza final"),
            ):
                xa, xb = valores(a, columna), valores(b, columna)
                d = delta_cliff(xa, xb)
                partes.append(f"- {etiqueta}: {formatear_p(mann_whitney(xa, xb))}; "
                              f"δ de Cliff = {d:+.2f} ({magnitud_cliff(d)}).")  # fmt: skip
            partes.append("")

    if identificador(nombre) == "e4":
        r = reproducibilidad(filas)
        detalle = ", ".join(f"{p.value} {d * 100:.1f} pp" for p, d in r.desviaciones.items())
        detalle_zona = ", ".join(f"{z} {d * 100:.1f} pp" for z, d in r.desviaciones_zona.items())
        estado = "✔ cumple" if r.cumple_ca06 else "✘ no cumple"
        estado_zona = "estables" if r.zonas_estables else "inestables"
        margen = f"{MARGEN_CA06 * 100:.0f}"
        partes += [f"**CA-06:** {estado} (margen ≤ {margen} pp). Desviación estándar del % "
                   f"final entre {r.n} corridas idénticas: {detalle}.",  # fmt: skip
                   "", f"**Por zonas (resultado principal, ADR-008):** {estado_zona} con el mismo "
                   f"margen. Desviación estándar: {detalle_zona}.",
                   "", f"**Dispersión base:** {r.dispersion_base:.3f} (mayor distancia de "
                   "Jensen-Shannon por zonas entre dos corridas idénticas; con las cuatro "
                   f"posturas sería {r.dispersion_posturas:.3f}). Es el umbral de validez de los "
                   "pares con gemela.", "",
                   "| Corrida | A favor | Centro (neutral + escéptico) | En contra |",
                   "|---|---|---|---|"]  # fmt: skip
        for f in filas:
            final = distribucion_final(f)
            z = por_zonas(final)
            centro = (f"{z['centro']:.0%} ({final[Postura.NEUTRAL]:.0%} + "
                      f"{final[Postura.ESCEPTICO]:.0%})")  # fmt: skip
            partes.append(f"| {f['condicion']} | {z['a favor']:.0%} | {centro} | "
                          f"{z['en contra']:.0%} |")  # fmt: skip
        partes.append("")

    divergencias = divergencias_previas_zona(filas, rondas) if rondas else None
    efectos = efectos_gemela(filas, base.dispersion_base if base else None, divergencias)
    if efectos:
        partes += [
            "**Efecto frente a la gemela** (media e intervalo bootstrap del 95 %):", "",
            "| Condición | Pares válidos | Excluidos | Δ media de x final | Distancia final |",
            "|---|---|---|---|---|",
        ]  # fmt: skip
        for e in efectos:
            distancia = _intervalo(e.distancia, signo=False)
            partes.append(f"| {e.condicion} | {e.pares_validos} | {e.pares_excluidos} | "
                          f"{_intervalo(e.media_x)} | {distancia} |")  # fmt: skip
        if base is None:
            partes.append("\nSin E4 no hay dispersión base: no se excluyó ningún par.")
        partes.append("")

    if any(isinstance(f.get("rumor_alcance"), float) for f in filas):
        partes += ["**Rumor:**", "", "| Condición | Alcance | Adopción final | Profundidad |",
                   "|---|---|---|---|"]  # fmt: skip
        for condicion, g in grupos.items():
            partes.append(
                f"| {condicion} | {describir(valores(g, 'rumor_alcance')).texto(True)} | "
                f"{describir(valores(g, 'rumor_adopcion_final')).texto(True)} | "
                f"{describir(valores(g, 'rumor_profundidad')).texto()} |"
            )
        partes.append("")

    if identificador(nombre) == "e8":
        partes += _seccion_e8(grupos)
    if identificador(nombre) == "e10":
        partes += _seccion_e10(grupos)
    return "\n".join(partes)


def comparar_con_control(
    grupos: dict[str, list[Fila]], control: str, columna: str
) -> list[tuple[str, int, int, tuple[float, float, float]]]:
    """Por condición distinta del control: (condición, n propio, n control, `cond − control`)."""
    base = valores(grupos.get(control, []), columna)
    resultado = []
    for condicion, g in grupos.items():
        if condicion != control:
            propios = valores(g, columna)
            resultado.append((condicion, len(propios), len(base),
                              bootstrap_diferencia(propios, base)))  # fmt: skip
    return resultado


def _pp(t: tuple[float, float, float]) -> str:
    media, lo, hi = t
    if math.isnan(media):
        return "—"
    return f"{media * 100:+.0f} pp [{lo * 100:+.0f}, {hi * 100:+.0f}]"


def _seccion_e8(grupos: dict[str, list[Fila]]) -> list[str]:
    """Curva de % final a favor contra % de fanáticos y comparación con el control (0 fanáticos).

    Los fanáticos cuentan como `A_FAVOR` (x fijo en 0,9): con k fanáticos de 20 el piso es k/20.
    """
    control = "fanaticos_0"
    ordenados = sorted(grupos.items(), key=lambda kv: _cantidad(kv[0]))
    n_agentes = 20
    partes = [
        "**Minoría comprometida:** % final a favor según la cantidad de fanáticos "
        f"(de {n_agentes} agentes). Los fanáticos cuentan como a favor: con k fanáticos el piso "
        "es k/20. La diferencia es `condición − fanaticos_0` (media e intervalo bootstrap del "
        "95 %, grupos independientes, semilla fija).",
        "",
        "| Fanáticos | % de agentes | % final a favor (media ± sd) | n | Piso | "
        "Δ frente a 0 fanáticos (n vs. n control) |",
        "|---|---|---|---|---|---|",
    ]
    comparacion = {c: (n, nc, t) for c, n, nc, t in
                   comparar_con_control(grupos, control, "final_A_FAVOR")}  # fmt: skip
    for condicion, g in ordenados:
        k = _cantidad(condicion)
        d = describir(valores(g, "final_A_FAVOR"))
        if condicion in comparacion:
            n, nc, t = comparacion[condicion]
            delta = f"{_pp(t)} ({n} vs. {nc})"
        else:
            delta = "control"
        media_sd = f"{d.media:.0%} ± {d.desviacion * 100:.0f} pp" if d.n else "—"
        partes.append(f"| {k} | {k / n_agentes:.0%} | {media_sd} | {d.n} | "
                      f"{k / n_agentes:.0%} | {delta} |")  # fmt: skip
    medias = [(_cantidad(c), statistics.fmean(valores(g, "final_A_FAVOR")))
              for c, g in ordenados if valores(g, "final_A_FAVOR")]  # fmt: skip
    saltos = [(k1, k2, (m2 - m1) * 100) for (k1, m1), (k2, m2) in itertools.pairwise(medias)]
    if saltos:
        k1, k2, mayor = max(saltos, key=lambda s: s[2])
        detalle = ", ".join(f"{a}→{b}: {v:+.0f} pp" for a, b, v in saltos)
        partes += [
            "",
            f"Incrementos de la media entre niveles consecutivos: {detalle}. El mayor es de "
            f"{k1} a {k2} fanáticos ({mayor:+.0f} pp). Referencias de ARQUITECTURA §17: ~10 % "
            "de agentes (2 de 20) en un modelo teórico (Xie et al., 2011) y ~25 % (5 de 20) en "
            "un experimento con personas (Centola et al., 2018).",
        ]
    partes.append("")
    return partes


def _seccion_e10(grupos: dict[str, list[Fila]]) -> list[str]:
    """Reducción de la adopción final del rumor frente a `sin_correccion`."""
    control = "sin_correccion"
    partes = [
        "**Eficacia de la corrección:** reducción de la adopción final del rumor "
        "(`sin_correccion − condición`, media e intervalo bootstrap del 95 %, grupos "
        "independientes, semilla fija; positivo = la corrección reduce la adopción).",
        "",
        "| Condición | n | n control | Reducción de la adopción final |",
        "|---|---|---|---|",
    ]
    for condicion, n, nc, (media, lo, hi) in comparar_con_control(
        grupos, control, "rumor_adopcion_final"
    ):
        partes.append(f"| {condicion} | {n} | {nc} | {_pp((-media, -hi, -lo))} |")
    partes.append("")
    return partes


def _cantidad(condicion: str) -> int:
    try:
        return int(condicion.rsplit("_", 1)[1])
    except (IndexError, ValueError):
        return 0


def analizar(resultados: Path) -> str:
    carpetas = sorted(p.parent for p in resultados.glob("*/corridas.csv"))
    base = None
    e4 = next((c for c in carpetas if identificador(c.name) == "e4"), None)
    if e4 is not None:
        base = reproducibilidad(completadas(leer_corridas(e4 / "corridas.csv")))
    partes = [
        "# Resultados de los experimentos (M14)",
        "",
        "Generado por `backend/scripts/analizar_experimentos.py` a partir de "
        "`experimentos/resultados/`. No editar a mano.",
        "",
        "> Simulación exploratoria con agentes sintéticos: los efectos describen a esta población "
        "de modelos de lenguaje, no a personas reales.",
        "",
    ]
    for carpeta in carpetas:
        partes.append(seccion(carpeta.name, leer_corridas(carpeta / "corridas.csv"), base,
                              leer_rondas(carpeta / "rondas.csv")))  # fmt: skip
    return "\n".join(partes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resultados", type=Path, default=RESULTADOS)
    parser.add_argument("--salida", type=Path, default=SALIDA)
    args = parser.parse_args()
    texto = analizar(args.resultados)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(texto, encoding="utf-8")
    print(f"Resultados escritos en {args.salida}")


if __name__ == "__main__":
    main()
