"""Interfaz de línea de comandos para simular sin interfaz web (PLAN M9 §8).

Uso (desde backend/):

    uv run python -m app.cli simular --escenario escenarios/minera_valle.md \\
        --agentes 20 --rondas 5 --semilla 42 [--variante completa|minima|solo_prompt] \\
        [--evento "3:Se filtra una auditoría ambiental:-0.6:0.8"] [--mock] \\
        [--intervenciones ../experimentos/intervenciones/rumor_central.yaml] [--gemela]
    uv run python -m app.cli listar
    uv run python -m app.cli eventos RUN_ID [--desde 0] [--json]
    uv run python -m app.cli informe RUN_ID [--narrativa] [--json] [--exportar [CARPETA]]
    uv run python -m app.cli importar ARCHIVO.jsonl

`--evento` es `ronda:texto:dirección:intensidad` (dirección en [-1, 1], intensidad en [0, 1]) y
se puede repetir. Sin `--mock` hace falta `ollama serve` con el perfil activo (`SIM_PERFIL`).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.analyst import informe_final, narrar, resumir, texto_resumen
from app.bus import BusEventos
from app.componentes import componentes_por_defecto
from app.config import ParametrosRegla, Settings
from app.database import Repositorio
from app.informe import exportar
from app.intervenciones import ErrorIntervencion, cargar_intervenciones
from app.llm_client import crear_cliente
from app.schemas import (
    ADAPTADOR_ENVOLTURA,
    Envoltura,
    EstadoRumor,
    Intervencion,
    Postura,
    SimulationInit,
)
from app.simulator import ConfigCorrida, EventoExterno, Simulacion

CARPETA_REPORTES = Path(__file__).resolve().parents[2] / "reportes"
ORDEN_POSTURAS = (Postura.A_FAVOR, Postura.NEUTRAL, Postura.ESCEPTICO, Postura.EN_CONTRA)
MAX_CONTENIDO = 90


class ErrorArgumento(ValueError):
    """Argumento de la CLI mal formado."""


def parsear_evento(texto: str, numero: int) -> tuple[int, EventoExterno]:
    """`"3:Se filtra un informe:-0.6:0.8"` → (3, EventoExterno). El texto puede tener `:`."""
    try:
        ronda_txt, resto = texto.split(":", 1)
        descripcion, direccion_txt, intensidad_txt = resto.rsplit(":", 2)
        ronda, direccion, intensidad = int(ronda_txt), float(direccion_txt), float(intensidad_txt)
    except ValueError as error:
        raise ErrorArgumento(
            f"Evento inválido {texto!r}: el formato es ronda:texto:dirección:intensidad"
        ) from error
    if ronda < 1 or not descripcion.strip():
        raise ErrorArgumento(f"Evento inválido {texto!r}: ronda ≥ 1 y texto no vacío")
    if not -1 <= direccion <= 1 or not 0 <= intensidad <= 1:
        raise ErrorArgumento(
            f"Evento inválido {texto!r}: dirección en [-1, 1] e intensidad en [0, 1]"
        )
    return ronda, EventoExterno(f"ev{numero}", descripcion.strip(), direccion, intensidad)


def eventos_programados(textos: Sequence[str]) -> dict[int, list[EventoExterno]]:
    programados: dict[int, list[EventoExterno]] = defaultdict(list)
    for i, texto in enumerate(textos, start=1):
        ronda, evento = parsear_evento(texto, i)
        programados[ronda].append(evento)
    return dict(programados)


def _recortar(texto: str, maximo: int = MAX_CONTENIDO) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= maximo else texto[: maximo - 1] + "…"


def _porcentajes(distribucion: dict[Postura, float]) -> str:
    return " · ".join(f"{p.value} {distribucion.get(p, 0.0):.0%}" for p in ORDEN_POSTURAS)


def formatear(evento: Envoltura, nombres: dict[str, str]) -> str | None:
    """Una línea de progreso por evento. Llena `nombres` con el SIMULATION_INIT."""
    p: Any = evento.payload
    if evento.type == "SIMULATION_INIT":
        nombres.update({n.id: n.nombre for n in p.nodes})
        iniciales: dict[Postura, float] = defaultdict(float)
        for n in p.nodes:
            iniciales[n.postura] += 1 / len(p.nodes)
        return (
            f"Corrida {evento.run_id}: {len(p.nodes)} agentes, {len(p.links)} relaciones, "
            f"{p.rondas} rondas.\nPosturas iniciales: {_porcentajes(iniciales)}"
        )
    if evento.type == "AGENT_ACTION":
        nombre = _recortar(nombres.get(p.agent_id, p.agent_id), 28)
        accion = p.action.value
        if p.target_id:
            accion += f" → {_recortar(nombres.get(p.target_id, p.target_id), 20)}"
        cambio = (
            p.new_stance.value
            if p.old_stance == p.new_stance
            else f"{p.old_stance.value} → {p.new_stance.value}"
        )
        marcas = "".join(
            m for m, activa in ((" [respaldo]", p.fallback), (" [repetida]", p.repetida)) if activa
        )
        linea = f"  R{p.round} {p.agent_id} {nombre:<28} {accion:<12} {cambio}{marcas}"
        return linea + (f"\n      «{_recortar(p.content)}»" if p.content else "")
    if evento.type == "ROUND_SUMMARY":
        extras = [f"entropía {p.entropia:.2f}"]
        if p.coherencia is not None:
            extras.append(f"coherencia {p.coherencia:.0%}")
        if p.homogeneizacion is not None:
            extras.append(f"homogeneización {p.homogeneizacion:.2f}")
        return (
            f"── Ronda {p.round} ({p.duracion_s:.1f} s): {_porcentajes(p.distribucion)}\n"
            f"   {' · '.join(extras)}"
        )
    if evento.type == "INTERVENTION_APPLIED":
        return f"  ⚑ R{p.round} intervención {p.intervention_id} ({p.origen}): {p.detalle}"
    if evento.type == "RUMOR_UPDATE":
        estados = " · ".join(
            f"{e.value.lower()} {p.estados[e]}" for e in EstadoRumor if p.estados.get(e)
        )
        cascada = f" · contagios nuevos: {len(p.aristas_nuevas)}" if p.aristas_nuevas else ""
        return f"   rumor {p.rumor_id} (R{p.round}): {estados}{cascada}"
    if evento.type == "FINAL_REPORT":
        return f"\nInforme: {p.resumen}\n{p.aviso}"
    if evento.type == "ERROR":
        return f"ERROR {p.code}: {p.message}"
    return None


def resumen_metricas(filas: Sequence[dict[str, Any]]) -> str:
    """Totales de la corrida a partir de las métricas guardadas por ronda."""
    totales: dict[str, float] = defaultdict(float)
    duraciones: list[float] = []
    for f in filas:
        if f["agent_id"] is None:
            totales[f["nombre"]] += f["valor"]
            if f["nombre"] == "duracion_s":
                duraciones.append(f["valor"])
    llamadas = totales["llamadas_llm"]
    tasa = totales["reintentos_llm"] / llamadas if llamadas else 0.0
    lineas = [
        f"Llamadas al LLM: {llamadas:.0f} · reintentos {totales['reintentos_llm']:.0f} "
        f"({tasa:.1%}) · fallos de esquema {totales['fallos_llm']:.0f} · "
        f"respaldos {totales['fallbacks']:.0f} · repetidas {totales['repetidas']:.0f}"
    ]
    if duraciones:
        lineas.append(
            f"Duración por ronda: media {sum(duraciones) / len(duraciones):.1f} s, "
            f"máxima {max(duraciones):.1f} s"
        )
    return "\n".join(lineas)


async def _mostrar(sim: Simulacion, suscripcion: Any) -> bool:
    """Ejecuta `sim` mostrando su progreso. Devuelve si hubo un ERROR."""
    nombres: dict[str, str] = {}
    hubo_error = False
    tarea = asyncio.create_task(sim.ejecutar())
    while not (tarea.done() and suscripcion.cola.empty()):
        try:
            evento = await asyncio.wait_for(suscripcion.cola.get(), timeout=0.5)
        except TimeoutError:
            continue
        hubo_error |= evento.type == "ERROR"
        linea = formatear(evento, nombres)
        if linea:
            print(linea, flush=True)
    await tarea
    return hubo_error


async def simular(
    args: argparse.Namespace, texto: str, intervenciones: list[Intervencion] | None = None
) -> int:
    settings = Settings(mock=True) if args.mock else Settings()
    perfil = settings.cargar_perfil()
    config = ConfigCorrida(
        texto, args.agentes, args.rondas, args.semilla,
        ParametrosRegla(variante=args.variante),
        eventos_programados=eventos_programados(args.evento),
        intervenciones=intervenciones or [],
    )  # fmt: skip
    cliente = crear_cliente(settings, perfil)
    repo = await Repositorio.abrir(settings.db_path)
    bus = BusEventos(repo)
    suscripcion = bus.suscribir()
    sim = Simulacion(
        config, cliente=cliente, bus=bus, repositorio=repo, settings=settings, perfil=perfil,
        componentes=componentes_por_defecto(),
    )  # fmt: skip
    try:
        hubo_error = await _mostrar(sim, suscripcion)
        print("\n" + resumen_metricas(await repo.metricas(sim.run_id)))
        print(f"Ver de nuevo sin LLM: uv run python -m app.cli eventos {sim.run_id}")
        if args.gemela and not hubo_error:
            gemela = sim.gemela()
            print(f"\n=== Gemela de {sim.run_id} (misma población, sin intervenciones) ===")
            hubo_error = await _mostrar(gemela, suscripcion)
            print("\n" + resumen_metricas(await repo.metricas(gemela.run_id)))
            print(f"Par: intervenida {sim.run_id} · gemela {gemela.run_id}")
    finally:
        bus.desuscribir(suscripcion)
        await cliente.cerrar()
        await repo.cerrar()
    return 1 if hubo_error else 0


async def listar(settings: Settings) -> int:
    repo = await Repositorio.abrir(settings.db_path)
    try:
        filas = await repo.listar_simulaciones()
    finally:
        await repo.cerrar()
    if not filas:
        print("No hay simulaciones guardadas.")
    for f in filas:
        print(f"{f['run_id']}  {f['creado_en']}  {f['estado']:<10} semilla {f['semilla']:<6} "
              f"{f['eventos']} eventos")  # fmt: skip
    return 0


async def eventos(settings: Settings, run_id: str, desde: int, como_json: bool = False) -> int:
    repo = await Repositorio.abrir(settings.db_path)
    nombres: dict[str, str] = {}
    try:
        if await repo.obtener_simulacion(run_id) is None:
            print(f"No existe la simulación {run_id}.", file=sys.stderr)
            return 1
        async for evento in repo.eventos_desde(run_id, desde):
            if como_json:  # una envoltura por línea, tal como la envía el WebSocket
                print(evento.model_dump_json())
                continue
            linea = formatear(evento, nombres)
            if linea:
                print(f"#{evento.seq} {linea}")
    finally:
        await repo.cerrar()
    return 0


async def informe(
    settings: Settings,
    run_id: str,
    con_narrativa: bool,
    como_json: bool,
    carpeta: Path | None = None,
) -> int:
    """Rehace el resumen calculado de una corrida guardada y, si se pide, la narrativa."""
    repo = await Repositorio.abrir(settings.db_path)
    try:
        if await repo.obtener_simulacion(run_id) is None:
            print(f"No existe la simulación {run_id}.", file=sys.stderr)
            return 1
        eventos = [e async for e in repo.eventos_desde(run_id) if e.type != "FINAL_REPORT"]
    finally:
        await repo.cerrar()
    if not any(e.type == "SIMULATION_INIT" for e in eventos):
        print(f"La simulación {run_id} no llegó a crear su población.", file=sys.stderr)
        return 1
    resumen = resumir(eventos)
    narrativa = None
    if con_narrativa:
        cliente = crear_cliente(settings, settings.cargar_perfil())
        try:
            narrativa = await narrar(cliente, resumen, semilla=resumen.semilla)
        finally:
            await cliente.cerrar()
    final = informe_final(resumen, narrativa, narrativa_pedida=con_narrativa)
    escritos = exportar(resumen, final, carpeta) if carpeta is not None else []
    if como_json:
        datos = {
            "resumen": resumen.model_dump(mode="json"),
            "informe": final.model_dump(mode="json"),
        }
        print(json.dumps(datos, ensure_ascii=False))
        return 0
    print(texto_resumen(resumen))
    print(f"\nInforme: {final.resumen}")
    for lider in final.lideres:
        print(f"  Líder {lider.agent_id}: {lider.motivo}")
    for punto in final.puntos_inflexion:
        print(f"  Ronda {punto.round}: {punto.descripcion}")
    for limitacion in final.limitaciones:
        print(f"  Limitación: {limitacion}")
    perfil = resumen.config.get("perfil", {})
    print(f"Hardware: perfil {perfil.get('nombre', '?')}, medido el {perfil.get('medido_en', '?')} "
          "(docs/BENCHMARKS.md).")  # fmt: skip
    for ruta in escritos:
        print(f"Exportado: {ruta}")
    print(final.aviso)
    return 0


def leer_jsonl(texto: str, nombre: str) -> list[Envoltura]:
    """Valida una corrida exportada con `eventos --json`: una sola corrida, seq 1, 2, 3…"""
    envolturas = []
    for n, linea in enumerate(texto.splitlines(), start=1):
        if not linea.strip():
            continue
        try:
            envolturas.append(ADAPTADOR_ENVOLTURA.validate_json(linea))
        except ValidationError as error:
            raise ErrorArgumento(f"{nombre}, línea {n}: no es una envoltura válida") from error
    if not envolturas:
        raise ErrorArgumento(f"{nombre} está vacío")
    if len({e.run_id for e in envolturas}) != 1:
        raise ErrorArgumento(f"{nombre} mezcla eventos de varias corridas")
    if [e.seq for e in envolturas] != list(range(1, len(envolturas) + 1)):
        raise ErrorArgumento(f"{nombre}: los seq deben ser 1, 2, 3… sin huecos")
    if not isinstance(envolturas[0].payload, SimulationInit):
        raise ErrorArgumento(f"{nombre}: el primer evento debe ser SIMULATION_INIT")
    return envolturas


async def importar(settings: Settings, envolturas: list[Envoltura], origen: str) -> int:
    """Carga una corrida exportada para verla con Replay (por ejemplo, la demo sin GPU)."""
    run_id = envolturas[0].run_id
    init = envolturas[0].payload
    assert isinstance(init, SimulationInit)
    repo = await Repositorio.abrir(settings.db_path)
    try:
        if await repo.obtener_simulacion(run_id) is not None:
            print(f"La corrida {run_id} ya está en {settings.db_path}.", file=sys.stderr)
            return 1
        config = init.config | {"importada_de": origen}
        await repo.crear_simulacion(run_id, f"(importada de {origen})", init.semilla, config)
        await repo.importar_eventos(envolturas)
        terminada = envolturas[-1].type == "FINAL_REPORT"
        await repo.actualizar_estado(run_id, "completada" if terminada else "cancelada")
    finally:
        await repo.cerrar()
    print(f"Importada {run_id}: {len(envolturas)} eventos en {settings.db_path}.")
    return 0


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )  # fmt: skip
    sub = parser.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("simular", help="ejecuta una simulación y muestra el progreso")
    s.add_argument("--escenario", required=True, help="archivo de texto con el escenario")
    s.add_argument("--agentes", type=int, default=20)
    s.add_argument("--rondas", type=int, default=5)
    s.add_argument("--semilla", type=int, default=42)
    s.add_argument("--variante", choices=["completa", "minima", "solo_prompt"], default="completa")
    s.add_argument("--evento", action="append", default=[], help="ronda:texto:dirección:intensidad")
    s.add_argument("--mock", action="store_true", help="usar MockLLM en vez de Ollama")
    s.add_argument("--intervenciones", type=Path, help="archivo YAML de experimento (M9B)")
    s.add_argument(
        "--gemela", action="store_true", help="correr después la gemela sin intervenciones"
    )
    sub.add_parser("listar", help="lista las simulaciones guardadas")
    e = sub.add_parser("eventos", help="muestra los eventos guardados de una corrida (sin LLM)")
    e.add_argument("run_id")
    e.add_argument("--desde", type=int, default=0, help="mostrar solo eventos con seq mayor")
    e.add_argument("--json", action="store_true", help="una envoltura JSON por línea (JSONL)")
    m = sub.add_parser("importar", help="carga una corrida exportada con eventos --json")
    m.add_argument("archivo", type=Path)
    i = sub.add_parser("informe", help="resumen calculado de una corrida guardada (M11)")
    i.add_argument("run_id")
    i.add_argument("--narrativa", action="store_true", help="pedir la narrativa al analista (LLM)")
    i.add_argument("--json", action="store_true", help="resumen e informe en JSON")
    i.add_argument(
        "--exportar", nargs="?", const="", metavar="CARPETA",
        help="escribe informe.json y los gráficos (por defecto en reportes/RUN_ID)",
    )  # fmt: skip
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    try:
        if args.comando == "simular":
            texto = Path(args.escenario).read_text(encoding="utf-8")
            intervenciones = (
                cargar_intervenciones(args.intervenciones) if args.intervenciones else []
            )
            return asyncio.run(simular(args, texto, intervenciones))
        if args.comando == "listar":
            return asyncio.run(listar(Settings()))
        if args.comando == "importar":
            texto = args.archivo.read_text(encoding="utf-8")
            envolturas = leer_jsonl(texto, args.archivo.name)
            return asyncio.run(importar(Settings(), envolturas, args.archivo.name))
        if args.comando == "informe":
            carpeta = None
            if args.exportar is not None:
                carpeta = Path(args.exportar) if args.exportar else CARPETA_REPORTES / args.run_id
            return asyncio.run(informe(Settings(), args.run_id, args.narrativa, args.json, carpeta))
        return asyncio.run(eventos(Settings(), args.run_id, args.desde, args.json))
    except (ErrorArgumento, ErrorIntervencion) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
