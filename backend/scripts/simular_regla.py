"""Simulación numérica de la regla de opinión, sin LLM (M4).

Primera evidencia para CA-09: muestra que la regla mínima (DeGroot, v1.1) converge al consenso
y que la regla completa conserva la diversidad (y con apertura baja, los bandos).

La persuasión de cada mensaje se sortea en lugar de pedírsela al LLM, y cada agente recibe
hasta `k` mensajes de sus vecinos por ronda, igual que en el simulador real.

Uso (desde backend/):
    uv run python -m scripts.simular_regla [--salida ../docs/img/regla_sin_llm.png]
"""

from __future__ import annotations

import argparse
import random
import statistics
from dataclasses import dataclass
from pathlib import Path

import networkx as nx

from app.config import ParametrosRegla
from app.schemas import Origen, PerfilAgente, Postura
from app.stance import MensajeRecibido, actualizar_puntaje

SALIDA_POR_DEFECTO = Path(__file__).resolve().parents[2] / "docs" / "img" / "regla_sin_llm.png"


@dataclass(frozen=True)
class Escenario:
    nombre: str
    variante: str
    apertura: float


ESCENARIOS = (
    Escenario("Regla mínima (v1.1, DeGroot)", "minima", 2.0),
    Escenario("Regla completa, apertura alta (ε = 2,0)", "completa", 2.0),
    Escenario("Regla completa, apertura baja (ε = 0,6)", "completa", 0.6),
)


def poblacion(n: int, apertura: float, rng: random.Random) -> list[PerfilAgente]:
    """Dos bandos de igual tamaño alrededor de ±0,8."""
    perfiles = []
    for i in range(n):
        signo = 1 if i < n // 2 else -1
        perfiles.append(
            PerfilAgente(
                id=f"a{i + 1:02d}",
                nombre=f"Agente {i + 1}",
                rol="sintetico",
                objetivo="",
                descripcion="",
                sesgo_inicial=max(-1.0, min(1.0, signo * 0.8 + rng.gauss(0, 0.1))),
                susceptibilidad=0.4,
                terquedad=0.3,
                apertura=apertura,
                influencia=rng.uniform(0.3, 1.0),
                temperatura=0.7,
                origen=Origen.INFERIDO,
            )
        )
    return perfiles


def red_conexa(n: int, p: float, semilla: int) -> nx.Graph:
    for intento in range(100):
        g = nx.erdos_renyi_graph(n, p, seed=semilla + intento)
        if nx.is_connected(g):
            return g
    raise RuntimeError("No se obtuvo una red conexa")


def simular(
    variante: str,
    apertura: float,
    *,
    n: int = 30,
    rondas: int = 50,
    k: int = 5,
    semilla: int = 0,
) -> list[float]:
    """Varianza de los puntajes al inicio y tras cada ronda (`rondas + 1` valores)."""
    rng = random.Random(semilla)
    perfiles = poblacion(n, apertura, rng)
    red = red_conexa(n, 0.25, semilla)
    params = ParametrosRegla(variante=variante)  # type: ignore[arg-type]
    x = [p.sesgo_inicial for p in perfiles]
    varianzas = [statistics.pvariance(x)]
    for ronda in range(1, rondas + 1):
        nuevos = []
        for i, perfil in enumerate(perfiles):
            vecinos = list(red.neighbors(i))
            autores = rng.sample(vecinos, min(k, len(vecinos)))
            mensajes = [
                MensajeRecibido(
                    autor_id=perfiles[j].id,
                    x_autor=x[j],
                    influencia_autor=perfiles[j].influencia,
                    persuasion=rng.uniform(0.25, 1.0),
                )
                for j in autores
            ]
            resultado = actualizar_puntaje(
                perfil, x[i], mensajes, [], ronda, params, postura_declarada=Postura.NEUTRAL
            )
            nuevos.append(resultado.x_nuevo)
        x = nuevos  # actualización sincrónica, como en el simulador (ARQUITECTURA §5.2)
        varianzas.append(statistics.pvariance(x))
    return varianzas


def graficar(salida: Path, semillas: int = 10, rondas: int = 50) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Paleta categórica validada (slots 1-3, orden fijo); el texto usa tintas de texto, no el
    # color de la serie. Los slots 2 y 3 tienen contraste < 3:1, por eso cada línea lleva
    # etiqueta directa además de la leyenda.
    colores = ("#257de0", "#f47230", "#00b894")
    texto, texto_secundario, rejilla = "#191919", "#666666", "#e6e6e6"
    cortos = ("Mínima (v1.1)", "Completa, ε = 2,0", "Completa, ε = 0,6")
    fig, ax = plt.subplots(figsize=(8.5, 4.5), dpi=150)
    for escenario, color, corto in zip(ESCENARIOS, colores, cortos, strict=True):
        series = [
            simular(escenario.variante, escenario.apertura, rondas=rondas, semilla=s)
            for s in range(semillas)
        ]
        media = [statistics.mean(v) for v in zip(*series, strict=True)]
        for serie in series:
            ax.plot(serie, color=color, alpha=0.15, linewidth=1)
        ax.plot(media, color=color, linewidth=2, label=escenario.nombre)
        ax.annotate(
            f"{corto}  {media[-1]:.2f}".replace(".", ","),
            xy=(rondas, media[-1]), xytext=(6, 0), textcoords="offset points",
            va="center", fontsize=8.5, color=texto,
        )  # fmt: skip
    ax.set_xlabel("Ronda", color=texto_secundario)
    ax.set_ylabel("Varianza de la opinión", color=texto_secundario)
    ax.set_title(
        "Dos bandos iniciales (±0,8), 30 agentes, sin LLM", loc="left", fontsize=11, color=texto
    )
    ax.set_xlim(0, rondas)
    ax.set_ylim(bottom=0)
    ax.tick_params(colors=texto_secundario, labelsize=8.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(rejilla)
    ax.grid(axis="y", color=rejilla, linewidth=0.8)
    ax.legend(
        frameon=False, fontsize=8.5, loc="center right", bbox_to_anchor=(1.0, 0.62),
        labelcolor=texto,
    )  # fmt: skip
    fig.text(
        0.01, 0.01,
        f"Líneas gruesas: media de {semillas} semillas; finas: cada semilla.",
        fontsize=8, color=texto_secundario,
    )  # fmt: skip
    fig.tight_layout(rect=(0, 0.03, 0.83, 1))
    salida.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(salida)
    print(f"Gráfico guardado en {salida}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    parser.add_argument("--semillas", type=int, default=10)
    args = parser.parse_args()
    for escenario in ESCENARIOS:
        finales = [
            simular(escenario.variante, escenario.apertura, semilla=s)[-1]
            for s in range(args.semillas)
        ]
        print(f"{escenario.nombre}: varianza final media {statistics.mean(finales):.4f}")
    graficar(args.salida, args.semillas)


if __name__ == "__main__":
    main()
