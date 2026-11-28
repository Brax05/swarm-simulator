"""Gate de M9: CA-02 (robustez) y CA-04 (eventos) con el modelo real.

Ejecuta N corridas consecutivas de 20 agentes × 5 rondas, rotando los 3 escenarios ficticios,
cada una con un evento externo en la ronda 3. Por corrida mide:

- **CA-02:** fallos de esquema tras reintentos (deben ser 0), tasa de reintento, respaldos y
  repeticiones.
- **CA-04:** fracción de turnos de la ronda 4 con el evento en su contexto (debe ser 100 %) y
  el cambio de la distribución de posturas entre las rondas 2 y 4.
- Duración por ronda y coherencia LLM–motor.

Guarda cada corrida en `docs/benchmarks/ca02/<n>.json` (se puede retomar) y al final escribe
la sección de M9 de `docs/BENCHMARKS.md`. Requiere `ollama serve` con el perfil activo.

Uso (desde backend/):
    uv run python -m scripts.ca02 [--corridas 10] [--agentes 20] [--rondas 5]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

from app.bus import BusEventos
from app.componentes import componentes_por_defecto
from app.config import ParametrosRegla, Settings
from app.database import Repositorio
from app.evaluation import coherencia
from app.llm_client import crear_cliente
from app.schemas import Envoltura, Postura
from app.simulator import ConfigCorrida, EventoExterno, Simulacion

RAIZ = Path(__file__).resolve().parents[2]
ESCENARIOS = Path(__file__).resolve().parents[1] / "escenarios"
DIRECTORIO = RAIZ / "docs" / "benchmarks" / "ca02"
BENCHMARKS = RAIZ / "docs" / "BENCHMARKS.md"
MARCA_INICIO = "<!-- ca02:inicio -->"
MARCA_FIN = "<!-- ca02:fin -->"
RONDA_EVENTO = 3

# Un evento ficticio por escenario, en contra de la propuesta central (dirección negativa).
EVENTOS = {
    "minera_valle": "Un laboratorio independiente informa que encontró trazas de metales en un "
    "pozo del valle cercano a los sondajes de Quebrada Alta.",
    "reforma_universidad": "Un informe interno filtrado muestra que la reforma eliminaría 40 "
    "cátedras de ciencias básicas sin plan de reubicación para los docentes.",
    "huelga_reparto": "Un estudio de la Alcaldía de Puerto Brisa concluye que los repartidores "
    "ganan en promedio menos del salario mínimo por hora trabajada.",
}
NOMBRES = tuple(EVENTOS)


@dataclass(frozen=True)
class ResultadoCorrida:
    numero: int
    escenario: str
    semilla: int
    run_id: str
    estado: str
    turnos: int
    llamadas_llm: int
    reintentos_llm: int
    fallos_llm: int
    respaldos: int
    repetidas: int
    duracion_ronda_media_s: float
    duracion_ronda_max_s: float
    duracion_total_s: float
    coherencia: float | None
    coherencia_prompt: float | None
    evento_en_contexto_r4: float | None
    distribucion_r2: dict[str, float]
    distribucion_r4: dict[str, float]

    @property
    def tasa_reintentos(self) -> float:
        return self.reintentos_llm / self.llamadas_llm if self.llamadas_llm else 0.0

    @property
    def cumple_ca02(self) -> bool:
        return self.estado == "completada" and self.fallos_llm == 0

    @property
    def cumple_ca04(self) -> bool:
        return self.evento_en_contexto_r4 == 1.0


def evaluar_corrida(
    numero: int,
    escenario: str,
    semilla: int,
    run_id: str,
    estado: str,
    eventos: Sequence[Envoltura],
    metricas: Sequence[dict[str, Any]],
    duracion_total_s: float,
) -> ResultadoCorrida:
    """Resume una corrida a partir de sus eventos y métricas guardadas."""
    acciones = [e.payload for e in eventos if e.type == "AGENT_ACTION"]
    resumenes = {e.payload.round: e.payload for e in eventos if e.type == "ROUND_SUMMARY"}
    totales: dict[str, float] = {}
    for f in metricas:
        if f["agent_id"] is None:
            totales[f["nombre"]] = totales.get(f["nombre"], 0.0) + f["valor"]
    duraciones = [r.duracion_s for r in resumenes.values()]
    ronda4 = [a for a in acciones if a.round == RONDA_EVENTO + 1]
    con_evento = [a for a in ronda4 if a.eventos_en_contexto]

    def distribucion(ronda: int) -> dict[str, float]:
        r = resumenes.get(ronda)
        return {p.value: round(r.distribucion[p], 4) for p in Postura} if r else {}

    return ResultadoCorrida(
        numero=numero,
        escenario=escenario,
        semilla=semilla,
        run_id=run_id,
        estado=estado,
        turnos=len(acciones),
        llamadas_llm=int(totales.get("llamadas_llm", 0)),
        reintentos_llm=int(totales.get("reintentos_llm", 0)),
        fallos_llm=int(totales.get("fallos_llm", 0)),
        respaldos=int(totales.get("fallbacks", 0)),
        repetidas=int(totales.get("repetidas", 0)),
        duracion_ronda_media_s=round(statistics.mean(duraciones), 2) if duraciones else 0.0,
        duracion_ronda_max_s=round(max(duraciones), 2) if duraciones else 0.0,
        duracion_total_s=round(duracion_total_s, 1),
        coherencia=coherencia(
            [a.declared_stance for a in acciones],
            [a.new_stance for a in acciones],
        ),
        coherencia_prompt=coherencia(
            [a.declared_stance for a in acciones], [a.old_stance for a in acciones]
        ),
        evento_en_contexto_r4=len(con_evento) / len(ronda4) if ronda4 else None,
        distribucion_r2=distribucion(RONDA_EVENTO - 1),
        distribucion_r4=distribucion(RONDA_EVENTO + 1),
    )


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.0%}"


def seccion_markdown(resultados: Sequence[ResultadoCorrida], modelo: str, fecha: str) -> str:
    filas = [
        "| # | Escenario | Estado | Fallos de esquema | Reintentos | Respaldos | Repetidas | "
        "Ronda media / máx. | Coherencia (vs. prompt) | Evento en R4 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in resultados:
        filas.append(
            f"| {r.numero} | {r.escenario} | {r.estado} | {r.fallos_llm} | "
            f"{r.reintentos_llm} ({r.tasa_reintentos:.1%}) | {r.respaldos} | {r.repetidas} | "
            f"{r.duracion_ronda_media_s:.1f} s / {r.duracion_ronda_max_s:.1f} s | "
            f"{_pct(r.coherencia)} ({_pct(r.coherencia_prompt)}) | "
            f"{_pct(r.evento_en_contexto_r4)} |"
        )
    llamadas = sum(r.llamadas_llm for r in resultados)
    reintentos = sum(r.reintentos_llm for r in resultados)
    coherencias = [r.coherencia for r in resultados if r.coherencia is not None]
    coherencias_prompt = [
        r.coherencia_prompt for r in resultados if r.coherencia_prompt is not None
    ]
    ca02 = all(r.cumple_ca02 for r in resultados)
    ca04 = all(r.cumple_ca04 for r in resultados)
    medias = [r.duracion_ronda_media_s for r in resultados]
    resumen = [
        "",
        f"**CA-02:** {'✔ cumple' if ca02 else '✘ no cumple'}: {len(resultados)} corridas, "
        f"{sum(r.fallos_llm for r in resultados)} fallos de esquema tras reintentos, "
        f"{reintentos} reintentos en {llamadas} llamadas "
        f"({reintentos / llamadas if llamadas else 0:.1%}).",
        f"**CA-04:** {'✔ cumple' if ca04 else '✘ no cumple'}: el evento de la ronda "
        f"{RONDA_EVENTO} está en el contexto del "
        f"{min((r.evento_en_contexto_r4 or 0) for r in resultados):.0%} (mínimo) de los turnos "
        "de la ronda siguiente. " + cambio_posturas(resultados),
        f"**Ronda de 20 agentes:** media {statistics.mean(medias):.1f} s "
        f"(objetivo < 120 s). **Coherencia LLM–motor:** media "
        f"{statistics.mean(coherencias):.0%} contra la postura calculada tras la regla y "
        f"{statistics.mean(coherencias_prompt):.0%} contra la que el agente vio en su prompt."
        if coherencias and coherencias_prompt and medias
        else "",
    ]
    encabezado = (
        f"Medido el {fecha} con `scripts/ca02.py`: {len(resultados)} corridas consecutivas de "
        f"20 agentes × 5 rondas, rotando los 3 escenarios, con `{modelo}` como agentes y un "
        f"evento ficticio en contra de la propuesta en la ronda {RONDA_EVENTO}. Detalle por "
        "corrida en `docs/benchmarks/ca02/`."
    )
    return "\n".join([MARCA_INICIO, encabezado, "", *filas, *resumen, MARCA_FIN])


def cambio_posturas(resultados: Sequence[ResultadoCorrida]) -> str:
    """Cambio medio de cada postura entre la ronda anterior al evento y la siguiente (CA-04)."""
    validos = [r for r in resultados if r.distribucion_r2 and r.distribucion_r4]
    if not validos:
        return ""
    partes = []
    for postura in Postura:
        delta = statistics.mean(
            r.distribucion_r4[postura.value] - r.distribucion_r2[postura.value] for r in validos
        )
        partes.append(f"{postura.value} {delta * 100:+.0f} pp")
    return (
        f"Cambio medio de posturas entre las rondas {RONDA_EVENTO - 1} y {RONDA_EVENTO + 1}: "
        + ", ".join(partes)
        + "."
    )


def reemplazar_seccion(texto: str, seccion: str) -> str:
    if MARCA_INICIO in texto:
        antes, resto = texto.split(MARCA_INICIO, 1)
        _, despues = resto.split(MARCA_FIN, 1)
        return antes + seccion + despues
    return texto.replace(
        "### Simulación completa (M9)\n\nPor medir.", f"### Simulación completa (M9)\n\n{seccion}"
    )


async def correr_una(
    numero: int, agentes: int, rondas: int, settings: Settings, repo: Repositorio
) -> ResultadoCorrida:
    escenario = NOMBRES[(numero - 1) % len(NOMBRES)]
    semilla = 100 + numero
    perfil = settings.cargar_perfil()
    evento = EventoExterno("ev1", EVENTOS[escenario], -0.6, 0.8)
    config = ConfigCorrida(
        (ESCENARIOS / f"{escenario}.md").read_text(encoding="utf-8"), agentes, rondas, semilla,
        ParametrosRegla(), eventos_programados={RONDA_EVENTO: [evento]},
    )  # fmt: skip
    cliente = crear_cliente(settings, perfil)
    sim = Simulacion(
        config, cliente=cliente, bus=BusEventos(repo), repositorio=repo, settings=settings,
        perfil=perfil, componentes=componentes_por_defecto(),
    )  # fmt: skip
    inicio = time.perf_counter()
    try:
        await sim.ejecutar()
    finally:
        await cliente.cerrar()
    total = time.perf_counter() - inicio
    estado = (await repo.obtener_simulacion(sim.run_id) or {}).get("estado", "desconocido")
    eventos = [e async for e in repo.eventos_desde(sim.run_id)]
    return evaluar_corrida(
        numero, escenario, semilla, sim.run_id, str(estado), eventos,
        await repo.metricas(sim.run_id), total,
    )  # fmt: skip


def cargar(numero: int) -> ResultadoCorrida | None:
    ruta = DIRECTORIO / f"{numero:02d}.json"
    if not ruta.exists():
        return None
    return ResultadoCorrida(**json.loads(ruta.read_text(encoding="utf-8")))


async def principal(corridas: int, agentes: int, rondas: int, rehacer: bool) -> None:
    settings = Settings()
    DIRECTORIO.mkdir(parents=True, exist_ok=True)
    repo = await Repositorio.abrir(DIRECTORIO / "ca02.db")
    resultados: list[ResultadoCorrida] = []
    try:
        for n in range(1, corridas + 1):
            previo = None if rehacer else cargar(n)
            if previo is None:
                print(f"[{n}/{corridas}] {NOMBRES[(n - 1) % len(NOMBRES)]}…", flush=True)
                previo = await correr_una(n, agentes, rondas, settings, repo)
                (DIRECTORIO / f"{n:02d}.json").write_text(
                    json.dumps(asdict(previo), ensure_ascii=False, indent=2), encoding="utf-8"
                )
            r = previo
            print(
                f"    {r.estado}: fallos {r.fallos_llm}, reintentos {r.reintentos_llm}, "
                f"ronda {r.duracion_ronda_media_s:.1f} s, coherencia {_pct(r.coherencia)} "
                f"({_pct(r.coherencia_prompt)} vs. prompt), "
                f"evento en R4 {_pct(r.evento_en_contexto_r4)}",
                flush=True,
            )
            resultados.append(r)
    finally:
        await repo.cerrar()
    modelo = settings.cargar_perfil().modelos.para("agentes")
    seccion = seccion_markdown(resultados, modelo, date.today().isoformat())
    BENCHMARKS.write_text(
        reemplazar_seccion(BENCHMARKS.read_text(encoding="utf-8"), seccion), encoding="utf-8"
    )
    print("\n" + seccion)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corridas", type=int, default=10)
    parser.add_argument("--agentes", type=int, default=20)
    parser.add_argument("--rondas", type=int, default=5)
    parser.add_argument("--rehacer", action="store_true", help="repetir corridas ya guardadas")
    args = parser.parse_args()
    asyncio.run(principal(args.corridas, args.agentes, args.rondas, args.rehacer))


if __name__ == "__main__":
    main()
