"""Análisis de los experimentos de M14 a partir de los CSV del runner (T-013).

Lee `experimentos/resultados/<experimento>/corridas.csv` y escribe
`docs/experimentos/RESULTADOS.md` con, para cada experimento:

- **Todos:** media ± desviación estándar por condición de las métricas finales.
- **E1 (regla):** Mann-Whitney U y delta de Cliff de `completa` vs. `minima` en entropía y
  varianza finales (CA-09).
- **E4 (reproducibilidad):** desviación estándar del % final de cada postura entre corridas
  idénticas; CA-06 exige ≤ 10 pp. También fija la **dispersión base**: la mayor distancia de
  Jensen-Shannon entre las distribuciones finales de dos corridas idénticas.
- **Con gemela (E6, E7, E9):** efecto frente a la gemela (media e intervalo bootstrap del 95 %)
  sobre la media de `x` y la distancia final. Se excluyen los pares cuya divergencia previa a la
  intervención supera la dispersión base (README §5.7), y se cuentan.
- **E8 (minoría):** % final a favor según la cantidad de fanáticos.
- **Con rumor:** alcance, adopción y profundidad por condición (E10: eficacia de la corrección).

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


def distribucion_final(f: Fila) -> dict[Postura, float]:
    return {p: float(f.get(f"final_{p.value}") or 0.0) for p in Postura}


# ---------------------------------------------------------------------------
# Análisis por tipo de experimento
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Reproducibilidad:
    desviaciones: dict[Postura, float]
    dispersion_base: float
    n: int

    @property
    def cumple_ca06(self) -> bool:
        return all(d <= MARGEN_CA06 for d in self.desviaciones.values())


def reproducibilidad(filas: Sequence[Fila]) -> Reproducibilidad:
    """CA-06 y dispersión base a partir de corridas idénticas (E4)."""
    desviaciones = {
        p: statistics.stdev(valores(filas, f"final_{p.value}")) if len(filas) > 1 else 0.0
        for p in Postura
    }
    distancias = [
        distancia_jensen_shannon(distribucion_final(a), distribucion_final(b))
        for a, b in itertools.combinations(filas, 2)
    ]
    return Reproducibilidad(desviaciones, max(distancias, default=0.0), len(filas))


@dataclass(frozen=True)
class EfectoCondicion:
    condicion: str
    pares_validos: int
    pares_excluidos: int
    media_x: tuple[float, float, float]
    distancia: tuple[float, float, float]


def efectos_gemela(filas: Sequence[Fila], dispersion_base: float | None) -> list[EfectoCondicion]:
    """Efecto frente a la gemela por condición, excluyendo los pares no comparables."""
    resultado = []
    for condicion, grupo in por_condicion(filas).items():
        pares = [f for f in grupo if f.get("gemela_run_id")]
        if not pares:
            continue
        validos = [
            f for f in pares
            if dispersion_base is None or (f.get("divergencia_previa") or 0.0) <= dispersion_base
        ]  # fmt: skip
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


def seccion(nombre: str, todas: Sequence[Fila], base: Reproducibilidad | None) -> str:
    filas = completadas(todas)
    partes = [f"## {nombre}", ""]
    fallidas = len(todas) - len(filas)
    partes.append(
        f"{len(filas)} corridas completadas"
        + (f", {fallidas} no completadas (excluidas)." if fallidas else ".")
    )
    partes += ["", tabla_condiciones(filas), ""]
    grupos = por_condicion(filas)

    if nombre.startswith("e1"):
        a, b = grupos.get("completa", []), grupos.get("minima", [])
        partes.append("**Regla completa vs. mínima (CA-09):**")
        partes.append("")
        for columna, etiqueta in (
            ("entropia_final", "Entropía final"),
            ("varianza_final", "Varianza final"),
        ):
            xa, xb = valores(a, columna), valores(b, columna)
            d = delta_cliff(xa, xb)
            partes.append(f"- {etiqueta}: U de Mann-Whitney p = {mann_whitney(xa, xb):.3f}; "
                          f"δ de Cliff = {d:+.2f} ({magnitud_cliff(d)}).")  # fmt: skip
        partes.append("")

    if nombre.startswith("e4"):
        r = reproducibilidad(filas)
        detalle = ", ".join(f"{p.value} {d * 100:.1f} pp" for p, d in r.desviaciones.items())
        estado = "✔ cumple" if r.cumple_ca06 else "✘ no cumple"
        margen = f"{MARGEN_CA06 * 100:.0f}"
        partes += [f"**CA-06:** {estado} (margen ≤ {margen} pp). Desviación estándar del % "
                   f"final entre {r.n} corridas idénticas: {detalle}.",  # fmt: skip
                   "", f"**Dispersión base:** {r.dispersion_base:.3f} (mayor distancia de "
                   "Jensen-Shannon entre dos corridas idénticas). Es el umbral de validez de los "
                   "pares con gemela.", ""]  # fmt: skip

    efectos = efectos_gemela(filas, base.dispersion_base if base else None)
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

    if nombre.startswith("e8"):
        partes += ["**Minoría comprometida:** % final a favor según la cantidad de fanáticos.", ""]
        for condicion, g in sorted(grupos.items(), key=lambda kv: _cantidad(kv[0])):
            partes.append(f"- {_cantidad(condicion)} fanáticos: "
                          f"{describir(valores(g, 'final_A_FAVOR')).texto(True)}")  # fmt: skip
        partes.append("")
    return "\n".join(partes)


def _cantidad(condicion: str) -> int:
    try:
        return int(condicion.rsplit("_", 1)[1])
    except (IndexError, ValueError):
        return 0


def analizar(resultados: Path) -> str:
    carpetas = sorted(p.parent for p in resultados.glob("*/corridas.csv"))
    base = None
    e4 = next((c for c in carpetas if c.name.startswith("e4")), None)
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
        partes.append(seccion(carpeta.name, leer_corridas(carpeta / "corridas.csv"), base))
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
