"""Exportación del informe: JSON y gráficos PNG estáticos (ARQUITECTURA §10, PLAN M11 / T-012)."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from app.analyst import ResumenCorrida  # noqa: E402
from app.schemas import FinalReport, Postura, RoundSummary  # noqa: E402

VERSION_INFORME = 1
GRAFICOS: tuple[str, ...] = (
    "posturas.png",
    "entropia_varianza.png",
    "trayectorias.png",
    "homogeneizacion.png",
)

DPI = 150
ANCHO_PULGADAS = 8.5

TEXTO = "#191919"
TEXTO_SEC = "#666666"
REJILLA = "#e6e6e6"
COLOR_METRICA = "#257de0"

ORDEN_POSTURAS: tuple[Postura, ...] = (
    Postura.A_FAVOR,
    Postura.NEUTRAL,
    Postura.ESCEPTICO,
    Postura.EN_CONTRA,
)

COLOR_POSTURA: dict[Postura, str] = {
    Postura.A_FAVOR: "#10B981",
    Postura.NEUTRAL: "#64748B",
    Postura.ESCEPTICO: "#F59E0B",
    Postura.EN_CONTRA: "#EF4444",
}

ETIQUETA_POSTURA: dict[Postura, str] = {
    Postura.A_FAVOR: "A_FAVOR",
    Postura.NEUTRAL: "NEUTRAL",
    Postura.ESCEPTICO: "ESCEPTICO",
    Postura.EN_CONTRA: "EN_CONTRA",
}


def _recortar(texto: str, maximo: int) -> str:
    limpio = texto.strip()
    if len(limpio) <= maximo:
        return limpio
    return f"{limpio[: maximo - 1].rstrip()}…"


def _separar_alturas(
    valores: list[float],
    separacion_min: float,
    minimo: float,
    maximo: float,
) -> list[float]:
    """Ajusta coordenadas Y ordenadas para impedir superposición de etiquetas directas."""
    if not valores:
        return []
    orden = sorted(range(len(valores)), key=lambda idx: valores[idx])
    ajustados = [max(minimo, min(maximo, valores[i])) for i in orden]

    for i in range(1, len(ajustados)):
        if ajustados[i] - ajustados[i - 1] < separacion_min:
            ajustados[i] = min(maximo, ajustados[i - 1] + separacion_min)

    for i in range(len(ajustados) - 2, -1, -1):
        if ajustados[i + 1] - ajustados[i] < separacion_min:
            ajustados[i] = max(minimo, ajustados[i + 1] - separacion_min)

    resultado = [0.0] * len(valores)
    for pos_ordenada, idx_orig in enumerate(orden):
        resultado[idx_orig] = ajustados[pos_ordenada]
    return resultado


def _estilizar_eje(ax: Axes) -> None:
    ax.set_facecolor("white")
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(REJILLA)
    ax.tick_params(colors=TEXTO_SEC, labelsize=8.5)
    ax.grid(axis="y", color=REJILLA, linewidth=0.8)


def _agregar_pie(fig: Figure, run_id: str, fecha_iso: str) -> None:
    fecha_corta = fecha_iso[:10]
    fig.text(
        0.015,
        0.015,
        f"{fecha_corta} · {run_id} · Simulación exploratoria: no es una predicción",
        fontsize=7.8,
        color=TEXTO_SEC,
    )


def _rondas_ordenadas(resumen: ResumenCorrida) -> list[RoundSummary]:
    return sorted(resumen.rondas, key=lambda r: r.round)


def _graficar_posturas(
    resumen: ResumenCorrida,
    salida: Path,
    fecha_iso: str,
) -> None:
    rondas = _rondas_ordenadas(resumen)
    xs = [0, *(r.round for r in rondas)]
    series_pct: list[list[float]] = []
    for postura in ORDEN_POSTURAS:
        inicial = float(resumen.distribucion_inicial.get(postura, 0.0)) * 100.0
        valores = [inicial, *(float(r.distribucion.get(postura, 0.0)) * 100.0 for r in rondas)]
        series_pct.append(valores)

    fig, ax = plt.subplots(figsize=(ANCHO_PULGADAS, 4.6), dpi=DPI, facecolor="white")
    try:
        _estilizar_eje(ax)
        colores = [COLOR_POSTURA[p] for p in ORDEN_POSTURAS]
        etiquetas = [ETIQUETA_POSTURA[p] for p in ORDEN_POSTURAS]
        # linewidth=1.35 pt a 150 dpi produce ~2 px de separación blanca entre áreas.
        ax.stackplot(
            xs,
            *series_pct,
            labels=etiquetas,
            colors=colores,
            edgecolor="white",
            linewidth=1.35,
            alpha=0.92,
        )

        # Etiquetas directas a la derecha para posturas con valor final > 0
        candidatas_texto: list[str] = []
        candidatas_y: list[float] = []
        acumulado = 0.0
        for postura, serie in zip(ORDEN_POSTURAS, series_pct, strict=True):
            final_pct = serie[-1]
            centro_y = acumulado + final_pct / 2.0
            acumulado += final_pct
            redondeado = round(final_pct)
            if redondeado > 0:
                candidatas_texto.append(f"{ETIQUETA_POSTURA[postura]} {redondeado} %")
                candidatas_y.append(centro_y)

        ys_ajustadas = _separar_alturas(candidatas_y, separacion_min=7.0, minimo=4.0, maximo=96.0)
        x_fin = xs[-1]
        for texto_etq, y_orig, y_dest in zip(
            candidatas_texto, candidatas_y, ys_ajustadas, strict=True
        ):
            ax.annotate(
                texto_etq,
                xy=(x_fin, y_orig),
                xytext=(x_fin + max(0.06, 0.025 * max(1, x_fin)), y_dest),
                va="center",
                ha="left",
                fontsize=8.5,
                color=TEXTO,
                arrowprops=(
                    {"arrowstyle": "-", "color": REJILLA, "lw": 0.8}
                    if abs(y_dest - y_orig) > 1.5
                    else None
                ),
                annotation_clip=False,
            )

        ax.set_title(
            "Distribución de posturas por ronda",
            loc="left",
            fontsize=11,
            fontweight="bold",
            color=TEXTO,
            pad=26,
        )
        ax.set_xlabel("Ronda", color=TEXTO_SEC, fontsize=9)
        ax.set_ylabel("Porcentaje de agentes (%)", color=TEXTO_SEC, fontsize=9)
        ax.set_xlim(0, max(1, xs[-1]))
        ax.set_xticks(xs if xs[-1] > 0 else [0, 1])
        ax.set_ylim(0, 100)
        ax.legend(
            loc="lower left",
            bbox_to_anchor=(0.0, 1.01),
            ncol=4,
            frameon=False,
            fontsize=8,
            labelcolor=TEXTO,
            handlelength=1.4,
            columnspacing=1.2,
        )
        _agregar_pie(fig, resumen.run_id, fecha_iso)
        fig.subplots_adjust(left=0.09, right=0.77, bottom=0.15, top=0.82)
        fig.savefig(salida, dpi=DPI, facecolor="white")
    finally:
        plt.close(fig)


def _graficar_entropia_varianza(
    resumen: ResumenCorrida,
    salida: Path,
    fecha_iso: str,
) -> None:
    rondas = _rondas_ordenadas(resumen)
    xs = [r.round for r in rondas]
    entropias = [r.entropia for r in rondas]
    varianzas = [r.varianza for r in rondas]

    fig, (ax_ent, ax_var) = plt.subplots(
        2,
        1,
        figsize=(ANCHO_PULGADAS, 5.4),
        dpi=DPI,
        sharex=True,
        facecolor="white",
    )
    try:
        for ax in (ax_ent, ax_var):
            _estilizar_eje(ax)

        ax_ent.set_title(
            "Diversidad (entropía) y dispersión (varianza) por ronda",
            loc="left",
            fontsize=11,
            fontweight="bold",
            color=TEXTO,
        )
        ax_ent.set_ylabel("Entropía (0–1)", color=TEXTO_SEC, fontsize=9)
        ax_ent.set_ylim(0, 1.05)

        max_var = max(varianzas, default=0.5)
        ax_var.set_ylabel("Varianza de x", color=TEXTO_SEC, fontsize=9)
        ax_var.set_xlabel("Ronda", color=TEXTO_SEC, fontsize=9)
        ax_var.set_ylim(0, max(0.25, max_var * 1.2))

        if xs:
            # markersize=4.2 pt a 150 dpi corresponde a ~8.75 px (>= 8 px).
            ax_ent.plot(
                xs,
                entropias,
                color=COLOR_METRICA,
                linewidth=2.0,
                marker="o",
                markersize=4.5,
                label="Entropía normalizada",
            )
            ax_var.plot(
                xs,
                varianzas,
                color=COLOR_METRICA,
                linewidth=2.0,
                marker="o",
                markersize=4.5,
                label="Varianza poblacional",
            )
            ax_ent.annotate(
                f"Entropía {entropias[-1]:.2f}",
                xy=(xs[-1], entropias[-1]),
                xytext=(8, 0),
                textcoords="offset points",
                va="center",
                fontsize=8.5,
                color=TEXTO,
                annotation_clip=False,
            )
            ax_var.annotate(
                f"Varianza {varianzas[-1]:.3f}",
                xy=(xs[-1], varianzas[-1]),
                xytext=(8, 0),
                textcoords="offset points",
                va="center",
                fontsize=8.5,
                color=TEXTO,
                annotation_clip=False,
            )
            if len(xs) == 1:
                ax_var.set_xlim(xs[0] - 0.5, xs[0] + 0.5)
            else:
                ax_var.set_xlim(xs[0], xs[-1])
            ax_var.set_xticks(xs)

        _agregar_pie(fig, resumen.run_id, fecha_iso)
        fig.subplots_adjust(left=0.10, right=0.80, bottom=0.13, top=0.90, hspace=0.22)
        fig.savefig(salida, dpi=DPI, facecolor="white")
    finally:
        plt.close(fig)


def _graficar_trayectorias(
    resumen: ResumenCorrida,
    salida: Path,
    fecha_iso: str,
) -> None:
    fig, ax = plt.subplots(figsize=(ANCHO_PULGADAS, 5.0), dpi=DPI, facecolor="white")
    try:
        _estilizar_eje(ax)
        max_ronda = max(
            [1, resumen.rondas_completadas, *(len(a.trayectoria) for a in resumen.agentes)]
        )

        # Banda gris clara para la zona neutral (|x| < 0.33)
        ax.axhspan(-0.33, 0.33, color="#f2f4f7", zorder=0)
        ax.text(
            0.08,
            0.26,
            "zona neutral (|x| < 0,33)",
            fontsize=7.8,
            color=TEXTO_SEC,
            zorder=1,
        )

        conjunto_lideres = set(resumen.lideres)
        lideres_etiquetas: list[tuple[int, float, str]] = []

        for agente in resumen.agentes:
            ys = [agente.puntaje_inicial, *agente.trayectoria]
            xs = list(range(len(ys)))
            color = COLOR_POSTURA[agente.postura_final]
            es_lider = agente.id in conjunto_lideres
            ax.plot(
                xs,
                ys,
                color=color,
                linewidth=2.5 if es_lider else 1.2,
                alpha=1.0 if es_lider else 0.5,
                zorder=4 if es_lider else 2,
            )
            if es_lider:
                lideres_etiquetas.append((xs[-1], ys[-1], _recortar(agente.nombre, 28)))

        # Marcas verticales punteadas para eventos e intervenciones
        por_ronda_interv: dict[int, list[str]] = defaultdict(list)
        for interv in resumen.intervenciones:
            por_ronda_interv[interv.round].append(interv.intervention_id)
        for ev in resumen.efectos_eventos:
            if ev.id not in por_ronda_interv[ev.round]:
                por_ronda_interv[ev.round].append(ev.id)

        for ronda_ev, ids_ev in sorted(por_ronda_interv.items()):
            ax.axvline(
                ronda_ev,
                color=TEXTO_SEC,
                linestyle=":",
                linewidth=1.2,
                zorder=3,
            )
            etiqueta_corta = _recortar(", ".join(ids_ev), 16)
            ax.text(
                ronda_ev,
                1.03,
                etiqueta_corta,
                ha="center",
                va="bottom",
                fontsize=8,
                color=TEXTO_SEC,
                clip_on=False,
            )

        # Etiquetas directas de líderes sin colisiones
        if lideres_etiquetas:
            ys_orig = [item[1] for item in lideres_etiquetas]
            ys_sep = _separar_alturas(ys_orig, separacion_min=0.14, minimo=-0.95, maximo=0.95)
            desplazamiento_x = max(0.06, 0.025 * max_ronda)
            for (x_fin, y_orig, nombre_lider), y_dest in zip(
                lideres_etiquetas, ys_sep, strict=True
            ):
                ax.annotate(
                    nombre_lider,
                    xy=(x_fin, y_orig),
                    xytext=(x_fin + desplazamiento_x, y_dest),
                    va="center",
                    ha="left",
                    fontsize=8,
                    color=TEXTO,
                    arrowprops=(
                        {"arrowstyle": "-", "color": REJILLA, "lw": 0.8}
                        if abs(y_dest - y_orig) > 0.03
                        else None
                    ),
                    annotation_clip=False,
                )

        manejadores = [
            Line2D([0], [0], color=COLOR_POSTURA[p], lw=2.2, label=ETIQUETA_POSTURA[p])
            for p in ORDEN_POSTURAS
        ]
        ax.legend(
            handles=manejadores,
            loc="lower left",
            bbox_to_anchor=(0.0, 1.07),
            ncol=4,
            frameon=False,
            fontsize=8,
            labelcolor=TEXTO,
            handlelength=1.5,
            columnspacing=1.2,
        )

        ax.set_title(
            "Trayectorias individuales de opinión y líderes emergentes",
            loc="left",
            fontsize=11,
            fontweight="bold",
            color=TEXTO,
            pad=36,
        )
        ax.set_xlabel("Ronda", color=TEXTO_SEC, fontsize=9)
        ax.set_ylabel("Puntaje de opinión (x)", color=TEXTO_SEC, fontsize=9)
        ax.set_xlim(0, max_ronda)
        ax.set_xticks(list(range(0, max_ronda + 1)))
        ax.set_ylim(-1.05, 1.05)

        _agregar_pie(fig, resumen.run_id, fecha_iso)
        fig.subplots_adjust(left=0.09, right=0.69, bottom=0.14, top=0.80)
        fig.savefig(salida, dpi=DPI, facecolor="white")
    finally:
        plt.close(fig)


def _graficar_homogeneizacion(
    resumen: ResumenCorrida,
    salida: Path,
    fecha_iso: str,
) -> None:
    rondas = _rondas_ordenadas(resumen)
    max_ronda = max([1, resumen.rondas_completadas, *(r.round for r in rondas)])
    pares = [(r.round, r.homogeneizacion) for r in rondas if r.homogeneizacion is not None]

    fig, ax = plt.subplots(figsize=(ANCHO_PULGADAS, 4.2), dpi=DPI, facecolor="white")
    try:
        _estilizar_eje(ax)

        # Línea horizontal de referencia en 0.5
        ax.axhline(0.5, color=TEXTO_SEC, linestyle=":", linewidth=1.2, zorder=2)
        ax.text(
            max_ronda,
            0.52,
            "umbral de alerta",
            ha="right",
            va="bottom",
            fontsize=8,
            color=TEXTO_SEC,
        )

        if pares:
            xs_h = [p[0] for p in pares]
            ys_h = [float(p[1]) for p in pares]
            ax.plot(
                xs_h,
                ys_h,
                color=COLOR_METRICA,
                linewidth=2.0,
                marker="o",
                markersize=4.5,
                zorder=3,
            )
            ax.annotate(
                f"Homogeneización {ys_h[-1]:.2f}",
                xy=(xs_h[-1], ys_h[-1]),
                xytext=(8, 0),
                textcoords="offset points",
                va="center",
                fontsize=8.5,
                color=TEXTO,
                annotation_clip=False,
            )
        else:
            ax.text(
                (1 + max_ronda) / 2.0,
                0.25,
                "Sin datos suficientes de homogeneización en esta corrida",
                ha="center",
                va="center",
                fontsize=8.5,
                color=TEXTO_SEC,
            )

        ax.set_title(
            "Homogeneización léxica entre publicaciones por ronda",
            loc="left",
            fontsize=11,
            fontweight="bold",
            color=TEXTO,
        )
        ax.set_xlabel("Ronda", color=TEXTO_SEC, fontsize=9)
        ax.set_ylabel("Similitud media TF-IDF (0–1)", color=TEXTO_SEC, fontsize=9)
        if max_ronda == 1:
            ax.set_xlim(0.5, 1.5)
            ax.set_xticks([1])
        else:
            ax.set_xlim(1, max_ronda)
            ax.set_xticks(list(range(1, max_ronda + 1)))
        ax.set_ylim(0, 1.05)

        _agregar_pie(fig, resumen.run_id, fecha_iso)
        fig.subplots_adjust(left=0.09, right=0.77, bottom=0.16, top=0.88)
        fig.savefig(salida, dpi=DPI, facecolor="white")
    finally:
        plt.close(fig)


def exportar(resumen: ResumenCorrida, informe: FinalReport, carpeta: Path) -> list[Path]:
    """Escribe `informe.json` y los 4 PNG en `carpeta` (la crea). Devuelve las rutas escritas."""
    carpeta.mkdir(parents=True, exist_ok=True)
    generado = datetime.now(UTC).isoformat()

    ruta_json = carpeta / "informe.json"
    documento: dict[str, Any] = {
        "version": VERSION_INFORME,
        "generado": generado,
        "aviso": informe.aviso,
        "resumen": resumen.model_dump(mode="json"),
        "informe": informe.model_dump(mode="json"),
        "graficos": list(GRAFICOS),
    }
    ruta_json.write_text(
        json.dumps(documento, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    ruta_posturas = carpeta / GRAFICOS[0]
    ruta_ent_var = carpeta / GRAFICOS[1]
    ruta_tray = carpeta / GRAFICOS[2]
    ruta_homog = carpeta / GRAFICOS[3]

    _graficar_posturas(resumen, ruta_posturas, generado)
    _graficar_entropia_varianza(resumen, ruta_ent_var, generado)
    _graficar_trayectorias(resumen, ruta_tray, generado)
    _graficar_homogeneizacion(resumen, ruta_homog, generado)

    return [ruta_json, ruta_posturas, ruta_ent_var, ruta_tray, ruta_homog]


def cargar_exportado(ruta: Path) -> tuple[ResumenCorrida, FinalReport]:
    """Lee un `informe.json` (o su carpeta contenedora) y valida los modelos exportados."""
    archivo = ruta / "informe.json" if ruta.is_dir() else ruta
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise ValueError(f"JSON malformado en {archivo}: {err}") from err

    if not isinstance(datos, dict):
        raise ValueError(f"El contenido de {archivo} debe ser un objeto JSON")

    version = datos.get("version")
    if version != VERSION_INFORME:
        raise ValueError(
            f"Versión de informe incompatible: {version!r} (se esperaba {VERSION_INFORME})"
        )

    if "resumen" not in datos or "informe" not in datos:
        raise ValueError("El archivo exportado debe contener las claves 'resumen' e 'informe'")

    try:
        resumen = ResumenCorrida.model_validate(datos["resumen"])
        informe = FinalReport.model_validate(datos["informe"])
    except ValidationError as err:
        raise ValueError(f"Datos de informe exportado inválidos: {err}") from err

    return resumen, informe
