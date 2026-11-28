"""Distribución de sesgos iniciales en los escenarios reales (gate de M6).

Para cada escenario de `escenarios/` extrae el grafo con el modelo real (rol `extraccion` del
perfil activo), crea la población y grafica el sesgo inicial de cada agente, para revisarlo a
ojo: que haya bandos, que el centro no esté vacío y que la postura de cada actor sea plausible.

Requiere `ollama serve` con el perfil activo. Uso (desde backend/):
    uv run python -m scripts.poblaciones_escenarios [--agentes 12] [--semilla 42]
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
from dataclasses import dataclass
from pathlib import Path

from app.agent_factory import crear_poblacion, es_institucional
from app.config import ParametrosRegla, Settings
from app.graph_builder import construir_grafo
from app.llm_client import crear_cliente
from app.schemas import Origen, PerfilAgente
from app.stance import zona

RAIZ = Path(__file__).resolve().parents[2]
ESCENARIOS = Path(__file__).resolve().parents[1] / "escenarios"
SALIDA_POR_DEFECTO = RAIZ / "docs" / "img" / "sesgos_escenarios.png"
NOMBRES = ("minera_valle", "reforma_universidad", "huelga_reparto")


@dataclass(frozen=True)
class Resultado:
    escenario: str
    perfiles: list[PerfilAgente]
    advertencias: list[str]


async def poblar(nombre: str, n: int, semilla: int, regla: ParametrosRegla) -> Resultado:
    texto = (ESCENARIOS / f"{nombre}.md").read_text(encoding="utf-8")
    cliente = crear_cliente(Settings(mock=False))
    try:
        grafo = await construir_grafo(texto, n, cliente, semilla=semilla)
    finally:
        await cliente.cerrar()
    poblacion = crear_poblacion(grafo, semilla, regla)
    return Resultado(nombre, poblacion.perfiles, grafo.advertencias + poblacion.advertencias)


def resumen(r: Resultado, tau: float) -> str:
    sesgos = [p.sesgo_inicial for p in r.perfiles]
    zonas = [zona(s, tau) for s in sesgos]
    conteo = {z: zonas.count(z) for z in (-1, 0, 1)}
    return (
        f"{r.escenario}: {len(sesgos)} agentes, media {statistics.mean(sesgos):+.2f}, "
        f"desv. {statistics.pstdev(sesgos):.2f}, zonas en contra/centro/a favor "
        f"{conteo[-1]}/{conteo[0]}/{conteo[1]}"
    )


def graficar(resultados: list[Resultado], tau: float, salida: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    # Paleta categórica validada (slots 1-2). El origen va además en el relleno (lleno /
    # hueco) y lo institucional en la forma, para no depender solo del color.
    colores = {Origen.EXTRAIDO: "#257de0", Origen.INFERIDO: "#f47230"}
    texto, texto_secundario, rejilla, zona_neutra = "#191919", "#666666", "#e6e6e6", "#f2f2f2"
    filas = max(len(r.perfiles) for r in resultados)
    fig, ejes = plt.subplots(
        len(resultados), 1, figsize=(8.5, 0.32 * filas * len(resultados) + 1.6), dpi=150
    )
    for ax, r in zip(ejes, resultados, strict=True):
        perfiles = sorted(r.perfiles, key=lambda p: p.sesgo_inicial)
        ax.axvspan(-tau, tau, color=zona_neutra, zorder=0)
        ax.axvline(0, color=rejilla, linewidth=0.8, zorder=1)
        for y, p in enumerate(perfiles):
            color = colores[p.origen]
            ax.scatter(
                p.sesgo_inicial, y, s=46, zorder=3, linewidths=1.6,
                marker="s" if es_institucional(p.rol) else "o",
                facecolors=color if p.origen is Origen.EXTRAIDO else "white",
                edgecolors=color,
            )  # fmt: skip
        ax.set_yticks(range(len(perfiles)))
        ax.set_yticklabels([p.nombre[:38] for p in perfiles], fontsize=7.5, color=texto)
        ax.set_xlim(-1.05, 1.05)
        ax.set_ylim(-0.7, len(perfiles) - 0.3)
        ax.set_title(r.escenario.replace("_", " "), loc="left", fontsize=10, color=texto)
        ax.tick_params(axis="x", colors=texto_secundario, labelsize=8)
        ax.tick_params(axis="y", length=0)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(rejilla)
        ax.grid(axis="x", color=rejilla, linewidth=0.6, zorder=0)
    ejes[-1].set_xlabel(
        "Sesgo inicial (−1 en contra · 0 neutral · +1 a favor)", color=texto_secundario
    )
    leyenda = [
        Line2D([], [], marker="o", linestyle="", markersize=7, color=colores[Origen.EXTRAIDO],
               label="Extraído del texto"),
        Line2D([], [], marker="o", linestyle="", markersize=7, markerfacecolor="white",
               markeredgewidth=1.6, color=colores[Origen.INFERIDO], label="Inferido"),
        Line2D([], [], marker="s", linestyle="", markersize=7, markerfacecolor="white",
               markeredgecolor=texto_secundario, label="Institucional (forma cuadrada)"),
    ]  # fmt: skip
    fig.legend(
        handles=leyenda, loc="upper center", ncol=3, frameon=False, fontsize=8,
        labelcolor=texto, bbox_to_anchor=(0.5, 1.0),
    )  # fmt: skip
    tau_texto = f"{tau:.2f}".replace(".", ",")
    fig.text(
        0.01, 0.005, f"Banda gris: zona neutral (|sesgo| < τ = {tau_texto}).",
        fontsize=7.5, color=texto_secundario,
    )  # fmt: skip
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    salida.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(salida)
    print(f"Gráfico guardado en {salida}")


async def principal(n: int, semilla: int, salida: Path) -> None:
    regla = ParametrosRegla()
    resultados = [await poblar(nombre, n, semilla, regla) for nombre in NOMBRES]
    for r in resultados:
        print(resumen(r, regla.tau))
        for a in r.advertencias:
            print(f"  · {a}")
    graficar(resultados, regla.tau, salida)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agentes", type=int, default=12)
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    args = parser.parse_args()
    asyncio.run(principal(args.agentes, args.semilla, args.salida))


if __name__ == "__main__":
    main()
