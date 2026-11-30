"""Generación de gráficos comparativos de los experimentos de M14 desde CSV (T-015).

A partir de `corridas.csv` y `rondas.csv` de cada carpeta de resultados genera:
- `<experimento>-cajas.png`: cajas y puntos individuales por condición (`entropia_final`,
  `varianza_final` y `final_A_FAVOR` en escala de 0 a 100 %).
- `<experimento>-trayectorias.png`: media ± 1 desviación estándar por ronda y postura para las
  corridas intervenidas (`es_gemela = 0`), más la media de las gemelas (`es_gemela = 1`) en
  línea discontinua cuando la condición tiene gemelas.

Este script solo representa los datos de los CSV; no calcula pruebas estadísticas ni emite
interpretaciones.

Uso (desde backend/):
    uv run python -m scripts.graficos_experimentos \\
        [--resultados ../experimentos/resultados] [--salida ../docs/img/experimentos]
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
RESULTADOS = RAIZ / "experimentos" / "resultados"
SALIDA = RAIZ / "docs" / "img" / "experimentos"

DPI = 150

ORDEN_POSTURAS: tuple[str, ...] = (
    "A_FAVOR",
    "EN_CONTRA",
    "NEUTRAL",
    "ESCEPTICO",
)

# Paleta Okabe-Ito accesible para daltonismo, fija en todas las figuras.
PALETA_POSTURAS: dict[str, str] = {
    "A_FAVOR": "#009E73",
    "EN_CONTRA": "#D55E00",
    "NEUTRAL": "#0072B2",
    "ESCEPTICO": "#E69F00",
}

ETIQUETAS_POSTURAS: dict[str, str] = {
    "A_FAVOR": "A favor",
    "EN_CONTRA": "En contra",
    "NEUTRAL": "Neutral",
    "ESCEPTICO": "Escéptico",
}

TEXTO = "#191919"
TEXTO_SEC = "#595959"
REJILLA = "#E5E7EB"

COLOR_METRICA_CAJA: dict[str, str] = {
    "entropia_final": "#56B4E9",
    "varianza_final": "#CC79A7",
    "final_A_FAVOR": PALETA_POSTURAS["A_FAVOR"],
}

PANELES_CAJAS: tuple[tuple[str, str, str, bool], ...] = (
    ("entropia_final", "Entropía final", "Entropía (0–1)", False),
    ("varianza_final", "Varianza final", "Varianza", False),
    ("final_A_FAVOR", "Postura final a favor", "Porcentaje a favor (%)", True),
)

COLUMNAS_CORRIDAS: tuple[str, ...] = (
    "condicion",
    "run_id",
    "estado",
    "gemela_run_id",
    "entropia_final",
    "varianza_final",
    "final_A_FAVOR",
)

COLUMNAS_RONDAS: tuple[str, ...] = (
    "condicion",
    "run_id",
    "es_gemela",
    "ronda",
    "A_FAVOR",
    "EN_CONTRA",
    "NEUTRAL",
    "ESCEPTICO",
)


class ErrorDatosCSV(ValueError):
    """Error de validación al leer un archivo CSV de experimentos."""


@dataclass(frozen=True)
class FilaCorrida:
    condicion: str
    run_id: str
    estado: str
    gemela_run_id: str | None
    entropia_final: float | None
    varianza_final: float | None
    final_a_favor: float | None

    def valor_metrica(self, nombre: str) -> float | None:
        if nombre == "entropia_final":
            return self.entropia_final
        if nombre == "varianza_final":
            return self.varianza_final
        if nombre == "final_A_FAVOR":
            return self.final_a_favor * 100.0 if self.final_a_favor is not None else None
        raise KeyError(nombre)


@dataclass(frozen=True)
class FilaRonda:
    condicion: str
    run_id: str
    es_gemela: int
    ronda: int
    posturas: dict[str, float]


@dataclass(frozen=True)
class SeriePostura:
    rondas: list[int]
    medias: list[float]
    desviaciones: list[float]


@dataclass(frozen=True)
class TrayectoriasCondicion:
    condicion: str
    intervenidas: dict[str, SeriePostura]
    gemelas: dict[str, SeriePostura] | None


@dataclass(frozen=True)
class DatosExperimento:
    nombre: str
    fuente_corridas: Path
    fuente_rondas: Path
    n_completadas: int
    condiciones: list[str]
    corridas: list[FilaCorrida]
    rondas: list[FilaRonda]
    pie_cajas: str
    pie_trayectorias: str


# ---------------------------------------------------------------------------
# Lectura y filtrado
# ---------------------------------------------------------------------------


def _validar_columnas(
    columnas: Sequence[str] | None, requeridas: Sequence[str], ruta: Path
) -> None:
    presentes = set(columnas or ())
    for col in requeridas:
        if col not in presentes:
            raise ErrorDatosCSV(f"Falta la columna necesaria '{col}' en el archivo '{ruta}'.")


def _leer_flotante_opcional(valor: str | None, columna: str, ruta: Path) -> float | None:
    if valor is None:
        return None
    limpio = valor.strip()
    if limpio == "":
        return None
    try:
        return float(limpio)
    except ValueError as exc:
        raise ErrorDatosCSV(
            f"Valor numérico inválido '{valor}' en la columna '{columna}' de '{ruta}'."
        ) from exc


def _leer_flotante_obligatorio(valor: str | None, columna: str, ruta: Path) -> float:
    convertido = _leer_flotante_opcional(valor, columna, ruta)
    if convertido is None:
        raise ErrorDatosCSV(f"Celda vacía inesperada en la columna '{columna}' de '{ruta}'.")
    return convertido


def _leer_entero_obligatorio(valor: str | None, columna: str, ruta: Path) -> int:
    return int(_leer_flotante_obligatorio(valor, columna, ruta))


def _ruta_fuente_legible(ruta: Path) -> str:
    resuelta = ruta.resolve()
    try:
        return resuelta.relative_to(RAIZ).as_posix()
    except ValueError:
        return f"{ruta.parent.name}/{ruta.name}"


def construir_pie(ruta_csv: Path, n_completadas: int) -> str:
    return f"Fuente: {_ruta_fuente_legible(ruta_csv)} · n = {n_completadas} corridas completadas"


def leer_corridas_csv(ruta: Path) -> list[FilaCorrida]:
    """Lee todas las filas de `corridas.csv`, validando columnas y convirtiendo tipos."""
    if not ruta.exists():
        raise ErrorDatosCSV(f"No existe el archivo requerido '{ruta}'.")
    with ruta.open(encoding="utf-8", newline="") as archivo:
        lector = csv.DictReader(archivo)
        _validar_columnas(lector.fieldnames, COLUMNAS_CORRIDAS, ruta)
        filas: list[FilaCorrida] = []
        for cruda in lector:
            gemela = (cruda.get("gemela_run_id") or "").strip() or None
            filas.append(
                FilaCorrida(
                    condicion=(cruda.get("condicion") or "").strip(),
                    run_id=(cruda.get("run_id") or "").strip(),
                    estado=(cruda.get("estado") or "").strip(),
                    gemela_run_id=gemela,
                    entropia_final=_leer_flotante_opcional(
                        cruda.get("entropia_final"), "entropia_final", ruta
                    ),
                    varianza_final=_leer_flotante_opcional(
                        cruda.get("varianza_final"), "varianza_final", ruta
                    ),
                    final_a_favor=_leer_flotante_opcional(
                        cruda.get("final_A_FAVOR"), "final_A_FAVOR", ruta
                    ),
                )
            )
    return filas


def leer_rondas_csv(ruta: Path, run_ids_permitidos: set[str]) -> list[FilaRonda]:
    """Lee `rondas.csv` conservando solo `run_id` de corridas completadas o sus gemelas."""
    if not ruta.exists():
        raise ErrorDatosCSV(f"No existe el archivo requerido '{ruta}'.")
    with ruta.open(encoding="utf-8", newline="") as archivo:
        lector = csv.DictReader(archivo)
        _validar_columnas(lector.fieldnames, COLUMNAS_RONDAS, ruta)
        filas: list[FilaRonda] = []
        for cruda in lector:
            run_id = (cruda.get("run_id") or "").strip()
            if run_id not in run_ids_permitidos:
                continue
            posturas = {
                p: _leer_flotante_obligatorio(cruda.get(p), p, ruta) for p in ORDEN_POSTURAS
            }
            filas.append(
                FilaRonda(
                    condicion=(cruda.get("condicion") or "").strip(),
                    run_id=run_id,
                    es_gemela=_leer_entero_obligatorio(cruda.get("es_gemela"), "es_gemela", ruta),
                    ronda=_leer_entero_obligatorio(cruda.get("ronda"), "ronda", ruta),
                    posturas=posturas,
                )
            )
    return filas


def cargar_experimento(carpeta: Path) -> DatosExperimento:
    """Carga y filtra `corridas.csv` y `rondas.csv` de la carpeta de un experimento."""
    ruta_corridas = carpeta / "corridas.csv"
    ruta_rondas = carpeta / "rondas.csv"
    todas_corridas = leer_corridas_csv(ruta_corridas)
    corridas_ok = [c for c in todas_corridas if c.estado == "completada"]

    condiciones = list(dict.fromkeys(c.condicion for c in corridas_ok))
    run_ids_validos: set[str] = set()
    for corrida in corridas_ok:
        run_ids_validos.add(corrida.run_id)
        if corrida.gemela_run_id is not None:
            run_ids_validos.add(corrida.gemela_run_id)

    rondas_ok = leer_rondas_csv(ruta_rondas, run_ids_validos)
    n_ok = len(corridas_ok)
    return DatosExperimento(
        nombre=carpeta.name,
        fuente_corridas=ruta_corridas,
        fuente_rondas=ruta_rondas,
        n_completadas=n_ok,
        condiciones=condiciones,
        corridas=corridas_ok,
        rondas=rondas_ok,
        pie_cajas=construir_pie(ruta_corridas, n_ok),
        pie_trayectorias=construir_pie(ruta_rondas, n_ok),
    )


# ---------------------------------------------------------------------------
# Agregación de trayectorias (sin pruebas estadísticas ni emparejamientos)
# ---------------------------------------------------------------------------


def _calcular_series_grupo(filas_grupo: Sequence[FilaRonda]) -> dict[str, SeriePostura]:
    rondas_ordenadas = sorted({f.ronda for f in filas_grupo})
    series: dict[str, SeriePostura] = {}
    for postura in ORDEN_POSTURAS:
        medias: list[float] = []
        desviaciones: list[float] = []
        for num_ronda in rondas_ordenadas:
            valores_ronda = [f.posturas[postura] for f in filas_grupo if f.ronda == num_ronda]
            medias.append(statistics.fmean(valores_ronda))
            desviaciones.append(statistics.stdev(valores_ronda) if len(valores_ronda) > 1 else 0.0)
        series[postura] = SeriePostura(
            rondas=rondas_ordenadas,
            medias=medias,
            desviaciones=desviaciones,
        )
    return series


def calcular_trayectorias(
    rondas: Sequence[FilaRonda],
    condiciones: Sequence[str] | None = None,
) -> dict[str, TrayectoriasCondicion]:
    """Calcula medias y DE por ronda separando intervenidas (`es_gemela=0`) y gemelas (`1`)."""
    orden_condiciones = (
        list(condiciones)
        if condiciones is not None
        else list(dict.fromkeys(r.condicion for r in rondas))
    )
    resultado: dict[str, TrayectoriasCondicion] = {}
    for cond in orden_condiciones:
        intervenidas_filas = [r for r in rondas if r.condicion == cond and r.es_gemela == 0]
        gemelas_filas = [r for r in rondas if r.condicion == cond and r.es_gemela == 1]
        intervenidas = (
            _calcular_series_grupo(intervenidas_filas)
            if intervenidas_filas
            else {p: SeriePostura([], [], []) for p in ORDEN_POSTURAS}
        )
        gemelas = _calcular_series_grupo(gemelas_filas) if gemelas_filas else None
        resultado[cond] = TrayectoriasCondicion(
            condicion=cond,
            intervenidas=intervenidas,
            gemelas=gemelas,
        )
    return resultado


# ---------------------------------------------------------------------------
# Estilo común y renderizado
# ---------------------------------------------------------------------------


def _estilizar_eje(ax: Axes) -> None:
    ax.set_facecolor("white")
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(REJILLA)
    ax.tick_params(colors=TEXTO_SEC, labelsize=8.5)
    ax.grid(axis="y", color=REJILLA, linewidth=0.8, zorder=0)


def _agregar_pie_figura(fig: Figure, texto_pie: str) -> None:
    fig.text(
        0.015,
        0.016,
        texto_pie,
        fontsize=8.0,
        color=TEXTO_SEC,
    )


def _posiciones_puntos(centro_x: float, cantidad: int) -> list[float]:
    if cantidad <= 1:
        return [centro_x] * cantidad
    amplitud = 0.11
    return [centro_x - amplitud + (2.0 * amplitud * i) / (cantidad - 1) for i in range(cantidad)]


def graficar_cajas(datos: DatosExperimento, ruta_salida: Path) -> Path:
    """Genera `<experimento>-cajas.png` con 3 paneles: entropía, varianza y % a favor."""
    fig, ejes = plt.subplots(1, 3, figsize=(9.6, 5.2), dpi=DPI, squeeze=False)
    fig.patch.set_facecolor("white")

    condiciones = datos.condiciones
    posiciones_base = list(range(1, len(condiciones) + 1))

    for idx_panel, (clave_metrica, titulo_panel, etiqueta_y, es_porcentaje) in enumerate(
        PANELES_CAJAS
    ):
        ax = ejes[0][idx_panel]
        _estilizar_eje(ax)
        color = COLOR_METRICA_CAJA[clave_metrica]

        datos_no_vacios: list[list[float]] = []
        posiciones_no_vacias: list[int] = []
        for pos, cond in zip(posiciones_base, condiciones, strict=True):
            vals = [
                v
                for c in datos.corridas
                if c.condicion == cond and (v := c.valor_metrica(clave_metrica)) is not None
            ]
            if vals:
                datos_no_vacios.append(vals)
                posiciones_no_vacias.append(pos)
                xs = _posiciones_puntos(float(pos), len(vals))
                ax.scatter(
                    xs,
                    vals,
                    color=color,
                    s=34,
                    alpha=0.88,
                    edgecolors="white",
                    linewidths=0.6,
                    zorder=3,
                )

        if datos_no_vacios:
            cajas = ax.boxplot(
                datos_no_vacios,
                positions=posiciones_no_vacias,
                widths=0.48,
                patch_artist=True,
                showfliers=False,
                zorder=2,
            )
            for parche in cajas["boxes"]:
                parche.set_facecolor(color)
                parche.set_alpha(0.22)
                parche.set_edgecolor(color)
                parche.set_linewidth(1.2)
            for mediana in cajas["medians"]:
                mediana.set_color(TEXTO)
                mediana.set_linewidth(1.8)
            for bigote in cajas["whiskers"]:
                bigote.set_color(color)
                bigote.set_linewidth(1.1)
            for tope in cajas["caps"]:
                tope.set_color(color)
                tope.set_linewidth(1.1)

        ax.set_title(titulo_panel, fontsize=10.5, fontweight="bold", color=TEXTO, pad=8)
        ax.set_ylabel(etiqueta_y, fontsize=9.0, color=TEXTO)
        ax.set_xticks(posiciones_base)
        ax.set_xticklabels(condiciones, rotation=28, ha="right", fontsize=8.5, color=TEXTO)
        ax.set_xlim(0.4, max(1.6, len(condiciones) + 0.6))

        if es_porcentaje:
            ax.set_ylim(-3.0, 103.0)
            ax.set_yticks([0, 20, 40, 60, 80, 100])
            ax.set_yticklabels(["0 %", "20 %", "40 %", "60 %", "80 %", "100 %"])

    fig.suptitle(
        f"{datos.nombre} — Métricas finales por condición",
        fontsize=12.0,
        fontweight="bold",
        color=TEXTO,
        y=0.97,
    )

    elementos_leyenda = [
        Patch(
            facecolor="#9CA3AF",
            edgecolor="#4B5563",
            alpha=0.35,
            label="Caja intercuartílica (Q1–Q3)",
        ),
        Line2D([0], [0], color=TEXTO, linewidth=1.8, label="Mediana"),
        Line2D(
            [0],
            [0],
            marker="o",
            color="none",
            markerfacecolor="#4B5563",
            markeredgecolor="white",
            markersize=6.5,
            label="Corrida individual",
        ),
    ]
    fig.legend(
        handles=elementos_leyenda,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.915),
        ncol=3,
        frameon=False,
        fontsize=8.5,
    )
    _agregar_pie_figura(fig, datos.pie_cajas)
    fig.tight_layout(rect=(0.0, 0.05, 1.0, 0.85))

    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta_salida, dpi=DPI, facecolor="white")
    plt.close(fig)
    return ruta_salida


def graficar_trayectorias(datos: DatosExperimento, ruta_salida: Path) -> Path:
    """Genera `<experimento>-trayectorias.png` con un panel por condición."""
    trayectorias = calcular_trayectorias(datos.rondas, datos.condiciones)
    condiciones = datos.condiciones
    num_conds = max(1, len(condiciones))
    n_cols = min(3, num_conds)
    n_filas = math.ceil(num_conds / n_cols)

    ancho = 8.8 if n_cols <= 2 else 9.8
    alto = 5.2 if n_filas == 1 else 4.0 * n_filas + 1.0
    fig, ejes = plt.subplots(
        n_filas,
        n_cols,
        figsize=(ancho, alto),
        dpi=DPI,
        squeeze=False,
        sharey=True,
    )
    fig.patch.set_facecolor("white")

    hay_gemelas = any(t.gemelas is not None for t in trayectorias.values())

    for idx, cond in enumerate(condiciones):
        fila_idx, col_idx = divmod(idx, n_cols)
        ax = ejes[fila_idx][col_idx]
        _estilizar_eje(ax)

        datos_cond = trayectorias[cond]
        rondas_vista: list[int] = []

        for postura in ORDEN_POSTURAS:
            color = PALETA_POSTURAS[postura]
            serie = datos_cond.intervenidas[postura]
            if serie.rondas:
                rondas_vista = serie.rondas
                bajo = [
                    max(0.0, m - s) for m, s in zip(serie.medias, serie.desviaciones, strict=True)
                ]
                alto_b = [
                    min(1.0, m + s) for m, s in zip(serie.medias, serie.desviaciones, strict=True)
                ]
                ax.plot(
                    serie.rondas,
                    serie.medias,
                    color=color,
                    linestyle="-",
                    linewidth=2.0,
                    marker="o",
                    markersize=3.8,
                    zorder=3,
                )
                ax.fill_between(
                    serie.rondas,
                    bajo,
                    alto_b,
                    color=color,
                    alpha=0.16,
                    linewidth=0.0,
                    zorder=2,
                )

            if datos_cond.gemelas is not None:
                serie_gem = datos_cond.gemelas[postura]
                if serie_gem.rondas:
                    ax.plot(
                        serie_gem.rondas,
                        serie_gem.medias,
                        color=color,
                        linestyle="--",
                        linewidth=1.8,
                        zorder=3,
                    )

        ax.set_title(cond, fontsize=10.5, fontweight="bold", color=TEXTO, pad=7)
        ax.set_xlabel("Ronda", fontsize=9.0, color=TEXTO)
        if col_idx == 0:
            ax.set_ylabel("Proporción (0–1)", fontsize=9.0, color=TEXTO)
        if rondas_vista:
            ax.set_xticks(rondas_vista)
        ax.set_ylim(-0.03, 1.03)
        ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])

    for idx_vacio in range(len(condiciones), n_filas * n_cols):
        fila_idx, col_idx = divmod(idx_vacio, n_cols)
        ejes[fila_idx][col_idx].set_visible(False)

    fig.suptitle(
        f"{datos.nombre} — Trayectorias medias de posturas por ronda",
        fontsize=12.0,
        fontweight="bold",
        color=TEXTO,
        y=0.975 if n_filas > 1 else 0.97,
    )

    handles_leyenda: list[Line2D] = [
        Line2D(
            [0],
            [0],
            color=PALETA_POSTURAS[p],
            linewidth=2.2,
            label=ETIQUETAS_POSTURAS[p],
        )
        for p in ORDEN_POSTURAS
    ]
    if hay_gemelas:
        handles_leyenda.extend(
            [
                Line2D(
                    [0],
                    [0],
                    color=TEXTO,
                    linestyle="-",
                    linewidth=2.0,
                    label="Con intervención (media ± 1 DE)",
                ),
                Line2D(
                    [0],
                    [0],
                    color=TEXTO,
                    linestyle="--",
                    linewidth=1.8,
                    label="Gemela, sin intervención (media)",
                ),
            ]
        )
    else:
        handles_leyenda.append(
            Line2D(
                [0],
                [0],
                color=TEXTO,
                linestyle="-",
                linewidth=2.0,
                label="Media por ronda (± 1 DE)",
            )
        )

    fig.legend(
        handles=handles_leyenda,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.935 if n_filas > 1 else 0.915),
        ncol=3 if hay_gemelas else 5,
        frameon=False,
        fontsize=8.3,
    )
    _agregar_pie_figura(fig, datos.pie_trayectorias)

    techo_layout = 0.86 if (hay_gemelas and n_filas == 1) else (0.89 if n_filas > 1 else 0.86)
    fig.tight_layout(rect=(0.0, 0.045, 1.0, techo_layout))

    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta_salida, dpi=DPI, facecolor="white")
    plt.close(fig)
    return ruta_salida


def generar_graficos_experimento(
    carpeta: Path, directorio_salida: Path
) -> tuple[Path, Path] | None:
    """Genera las dos figuras de un experimento; devuelve `None` si no hay corridas completadas."""
    datos = cargar_experimento(carpeta)
    if datos.n_completadas == 0:
        return None
    ruta_cajas = directorio_salida / f"{datos.nombre}-cajas.png"
    ruta_trayectorias = directorio_salida / f"{datos.nombre}-trayectorias.png"
    graficar_cajas(datos, ruta_cajas)
    graficar_trayectorias(datos, ruta_trayectorias)
    return ruta_cajas, ruta_trayectorias


def generar_todos(resultados: Path, salida: Path) -> list[Path]:
    """Recorre todas las carpetas con `corridas.csv` en `resultados` y genera sus gráficos."""
    salida.mkdir(parents=True, exist_ok=True)
    carpetas = sorted(p.parent for p in resultados.glob("*/corridas.csv"))
    generados: list[Path] = []
    for carpeta in carpetas:
        par = generar_graficos_experimento(carpeta, salida)
        if par is not None:
            generados.extend(par)
    return generados


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resultados", type=Path, default=RESULTADOS)
    parser.add_argument("--salida", type=Path, default=SALIDA)
    args = parser.parse_args(argv)
    try:
        archivos = generar_todos(args.resultados, args.salida)
    except ErrorDatosCSV as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Generadas {len(archivos)} figuras en {args.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
