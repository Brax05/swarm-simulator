"""Runner de experimentos (M14, T-013): grilla de condiciones × escenarios × semillas.

Lee un experimento en YAML (formato en el modelo `Experimento` de este archivo; ejemplos en
`experimentos/`), ejecuta cada corrida con el motor directamente (sin WebSocket) y escribe en
`experimentos/resultados/<nombre>/`:

- `corridas.csv`: una fila por corrida, con las métricas finales y, si hubo gemela, el efecto;
- `rondas.csv`: una fila por corrida y ronda, gemelas incluidas;
- `experimento.yaml`: copia de la definición usada;
- `corridas.db`: el log completo de todas las corridas (para Replay o informes).

Es **reanudable**: una corrida cuya clave (`condicion/escenario/semilla`) ya está en
`corridas.csv` no se vuelve a ejecutar. Analiza después con `scripts/analizar_experimentos.py`.

Uso (desde backend/):
    uv run python -m scripts.experimentos ../experimentos/e4_reproducibilidad.yaml \\
        [--solo-listar] [--mock] [--rehacer]
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import shutil
import statistics
import time
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.analyst import ResumenCorrida, resumir
from app.bus import BusEventos
from app.componentes import componentes_por_defecto
from app.config import ParametrosRegla, PerfilHardware, Settings
from app.database import Repositorio
from app.evaluation import divergencia_previa, efecto_vs_gemela, resumen_rumor
from app.intervenciones import ErrorIntervencion, cargar_intervenciones
from app.llm_client import crear_cliente
from app.schemas import Envoltura, InterventionApplied, Postura, RumorUpdate
from app.simulator import ConfigCorrida, EventoExterno, Simulacion

RAIZ = Path(__file__).resolve().parents[2]
ESCENARIOS = RAIZ / "backend" / "escenarios"
RESULTADOS = RAIZ / "experimentos" / "resultados"

COLUMNAS_CORRIDAS = [
    "experimento", "condicion", "escenario", "semilla", "run_id", "estado", "duracion_s",
    "rondas_completadas", "final_A_FAVOR", "final_EN_CONTRA", "final_NEUTRAL", "final_ESCEPTICO",
    "entropia_final", "varianza_final", "bimodalidad_final", "homogeneizacion_media",
    "coherencia_media", "media_x_final", "llamadas_llm", "reintentos", "respaldos",
    "rumor_alcance", "rumor_adopcion_final", "rumor_profundidad", "gemela_run_id",
    "efecto_media_x_final", "efecto_distancia_final", "divergencia_previa",
    "ronda_primera_intervencion",
]  # fmt: skip
COLUMNAS_RONDAS = [
    "experimento", "condicion", "escenario", "semilla", "run_id", "es_gemela", "ronda",
    "A_FAVOR", "EN_CONTRA", "NEUTRAL", "ESCEPTICO", "entropia", "varianza", "homogeneizacion",
    "media_x",
]  # fmt: skip

Fila = dict[str, Any]


class ErrorExperimento(ValueError):
    """Definición de experimento inválida."""


# ---------------------------------------------------------------------------
# Definición
# ---------------------------------------------------------------------------


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evento(_Estricto):
    ronda: int = Field(ge=1)
    texto: str = Field(min_length=5, max_length=500)
    direccion: float = Field(ge=-1, le=1)
    intensidad: float = Field(ge=0, le=1)


class Condicion(_Estricto):
    id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    regla: dict[str, Any] | None = None
    eventos: list[Evento] = Field(default_factory=list)
    intervenciones: str | None = None
    """Ruta relativa a la carpeta del YAML del experimento."""
    settings: dict[str, Any] | None = None
    modelo_agentes: str | None = None


class Experimento(_Estricto):
    nombre: str = Field(pattern=r"^[a-z0-9_]{1,60}$")
    descripcion: str = ""
    agentes: int = Field(ge=2, le=100)
    rondas: int = Field(ge=1, le=20)
    escenarios: list[str] = Field(min_length=1)
    semillas: list[int] = Field(min_length=1)
    gemela: bool = False
    condiciones: list[Condicion] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids_unicos(self) -> Experimento:
        ids = [c.id for c in self.condiciones]
        repetidos = sorted({i for i in ids if ids.count(i) > 1})
        if repetidos:
            raise ValueError(f"condiciones repetidas: {', '.join(repetidos)}")
        return self


def cargar_experimento(ruta: Path) -> Experimento:
    """Lee y valida el YAML: campos, escenarios existentes y archivos de intervenciones."""
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
        experimento = Experimento.model_validate(datos)
    except (OSError, yaml.YAMLError) as error:
        raise ErrorExperimento(f"No se pudo leer {ruta}: {error}") from error
    except ValidationError as error:
        detalle = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
        raise ErrorExperimento(f"{ruta.name}: {detalle}") from error
    for escenario in experimento.escenarios:
        if not (ESCENARIOS / f"{escenario}.md").exists():
            raise ErrorExperimento(f"{ruta.name}: no existe el escenario {escenario!r}")
    for c in experimento.condiciones:
        if c.intervenciones is not None:
            archivo = ruta.parent / c.intervenciones
            if not archivo.exists():
                raise ErrorExperimento(f"{ruta.name}, condición {c.id}: no existe {archivo}")
            try:
                cargar_intervenciones(archivo)
            except ErrorIntervencion as error:
                raise ErrorExperimento(f"{ruta.name}, condición {c.id}: {error}") from error
        if c.regla is not None:
            try:
                ParametrosRegla.model_validate(c.regla)
            except ValidationError as error:
                raise ErrorExperimento(f"{ruta.name}, condición {c.id}: regla inválida") from error
        if c.settings is not None:
            desconocidos = set(c.settings) - set(Settings.model_fields)
            if desconocidos:
                raise ErrorExperimento(
                    f"{ruta.name}, condición {c.id}: settings desconocidos {sorted(desconocidos)}"
                )
    return experimento


def grilla(exp: Experimento) -> list[tuple[Condicion, str, int]]:
    """Corridas en orden: condición → escenario → semilla."""
    return [(c, e, s) for c in exp.condiciones for e in exp.escenarios for s in exp.semillas]


def clave(condicion: str, escenario: str, semilla: int | str) -> str:
    return f"{condicion}/{escenario}/{semilla}"


# ---------------------------------------------------------------------------
# Ejecución de una corrida
# ---------------------------------------------------------------------------


async def _ejecutar(sim: Simulacion, repo: Repositorio) -> tuple[str, list[Envoltura]]:
    await sim.ejecutar()
    datos = await repo.obtener_simulacion(sim.run_id)
    estado = str((datos or {}).get("estado", "desconocido"))
    return estado, [e async for e in repo.eventos_desde(sim.run_id)]


def _resumir(eventos: list[Envoltura]) -> ResumenCorrida | None:
    sin_informe = [e for e in eventos if e.type != "FINAL_REPORT"]
    if not any(e.type == "SIMULATION_INIT" for e in sin_informe):
        return None  # la corrida falló antes de tener población
    return resumir(sin_informe)


def _filas_rondas(base: Fila, run_id: str, es_gemela: bool, r: ResumenCorrida) -> list[Fila]:
    filas = []
    for ronda, media in zip(r.rondas, r.medias, strict=True):
        fila = base | {"run_id": run_id, "es_gemela": int(es_gemela), "ronda": ronda.round,
                       "entropia": ronda.entropia, "varianza": ronda.varianza,
                       "homogeneizacion": ronda.homogeneizacion, "media_x": media}  # fmt: skip
        fila |= {p.value: round(ronda.distribucion[p], 4) for p in Postura}
        filas.append(fila)
    return filas


def fila_corrida(
    base: Fila,
    run_id: str,
    estado: str,
    duracion_s: float,
    r: ResumenCorrida | None,
    eventos: list[Envoltura],
    llamadas_llm: int,
) -> Fila:
    """Fila de `corridas.csv` (sin las columnas de gemela)."""
    fila: Fila = dict.fromkeys(COLUMNAS_CORRIDAS, None) | base
    fila |= {"run_id": run_id, "estado": estado, "duracion_s": round(duracion_s, 1)}
    if r is None or not r.rondas:
        return fila
    ultima = r.rondas[-1]
    homogeneizaciones = [x.homogeneizacion for x in r.rondas if x.homogeneizacion is not None]
    coherencia = r.calidad.get("coherencia_media", -1.0)
    fila |= {
        "rondas_completadas": r.rondas_completadas,
        "entropia_final": round(ultima.entropia, 4),
        "varianza_final": round(ultima.varianza, 4),
        "bimodalidad_final": ultima.bimodalidad,
        "homogeneizacion_media": (
            round(statistics.fmean(homogeneizaciones), 4) if homogeneizaciones else None
        ),
        "coherencia_media": coherencia if coherencia >= 0 else None,
        "media_x_final": r.medias[-1],
        "llamadas_llm": llamadas_llm,
        "reintentos": int(r.calidad["reintentos"]),
        "respaldos": int(r.calidad["respaldos"]),
    }
    fila |= {f"final_{p.value}": round(ultima.distribucion[p], 4) for p in Postura}
    actualizaciones = [e.payload for e in eventos if isinstance(e.payload, RumorUpdate)]
    if actualizaciones:
        primero = min(u.rumor_id for u in actualizaciones)
        m = resumen_rumor([u for u in actualizaciones if u.rumor_id == primero])
        adopcion = list(m.adopcion.values())
        fila |= {"rumor_alcance": round(m.alcance, 4),
                 "rumor_adopcion_final": round(adopcion[-1], 4) if adopcion else None,
                 "rumor_profundidad": m.profundidad}  # fmt: skip
    rondas_intervencion = [
        e.payload.round for e in eventos
        if isinstance(e.payload, InterventionApplied) and e.payload.tipo != "EVENTO_EXTERNO"
    ]  # fmt: skip
    if rondas_intervencion:
        fila["ronda_primera_intervencion"] = min(rondas_intervencion)
    return fila


def efecto_frente_a_gemela(
    fila: Fila, r: ResumenCorrida, gemela: ResumenCorrida, gemela_run_id: str
) -> Fila:
    """Completa las columnas de gemela: efecto en la última ronda y divergencia previa."""
    efectos = efecto_vs_gemela(
        r.rondas, gemela.rondas,
        {x.round: m for x, m in zip(r.rondas, r.medias, strict=True)},
        {x.round: m for x, m in zip(gemela.rondas, gemela.medias, strict=True)},
    )  # fmt: skip
    fila = fila | {"gemela_run_id": gemela_run_id}
    if efectos:
        fila |= {"efecto_media_x_final": round(efectos[-1].delta_media, 4),
                 "efecto_distancia_final": round(efectos[-1].distancia, 4)}  # fmt: skip
        ronda = fila.get("ronda_primera_intervencion")
        if ronda is not None:
            fila["divergencia_previa"] = round(divergencia_previa(efectos, int(ronda)), 4)
    return fila


async def correr(
    exp: Experimento,
    condicion: Condicion,
    escenario: str,
    semilla: int,
    carpeta_yaml: Path,
    settings: Settings,
    perfil: PerfilHardware,
    repo: Repositorio,
) -> tuple[Fila, list[Fila]]:
    """Ejecuta una corrida (y su gemela, si corresponde) y devuelve sus filas."""
    ajustes = settings.model_copy(update=condicion.settings or {})
    perfil_c = perfil
    if condicion.modelo_agentes:
        modelos = perfil.modelos.model_copy(update={"agentes": condicion.modelo_agentes})
        perfil_c = perfil.model_copy(update={"modelos": modelos})
    intervenciones = (
        cargar_intervenciones(carpeta_yaml / condicion.intervenciones)
        if condicion.intervenciones
        else []
    )
    eventos_programados: dict[int, list[EventoExterno]] = {}
    for n, ev in enumerate(condicion.eventos, start=1):
        eventos_programados.setdefault(ev.ronda, []).append(
            EventoExterno(f"ev{n}", ev.texto, ev.direccion, ev.intensidad)
        )
    config = ConfigCorrida(
        (ESCENARIOS / f"{escenario}.md").read_text(encoding="utf-8"),
        exp.agentes, exp.rondas, semilla, ParametrosRegla(**(condicion.regla or {})),
        eventos_programados=eventos_programados, intervenciones=intervenciones,
    )  # fmt: skip
    base: Fila = {"experimento": exp.nombre, "condicion": condicion.id, "escenario": escenario,
                  "semilla": semilla}  # fmt: skip
    cliente = crear_cliente(ajustes, perfil_c)
    try:
        sim = Simulacion(
            config, cliente=cliente, bus=BusEventos(repo), repositorio=repo, settings=ajustes,
            perfil=perfil_c, componentes=componentes_por_defecto(),
        )  # fmt: skip
        inicio = time.perf_counter()
        estado, eventos = await _ejecutar(sim, repo)
        duracion = time.perf_counter() - inicio
        metricas = await repo.metricas(sim.run_id)
        llamadas = int(sum(m["valor"] for m in metricas if m["nombre"] == "llamadas_llm"))
        resumen = _resumir(eventos)
        fila = fila_corrida(base, sim.run_id, estado, duracion, resumen, eventos, llamadas)
        rondas = _filas_rondas(base, sim.run_id, False, resumen) if resumen else []
        if exp.gemela and intervenciones and estado == "completada" and resumen is not None:
            gemela = sim.gemela()
            _, eventos_gemela = await _ejecutar(gemela, repo)
            resumen_gemela = _resumir(eventos_gemela)
            if resumen_gemela is not None:
                fila = efecto_frente_a_gemela(fila, resumen, resumen_gemela, gemela.run_id)
                rondas += _filas_rondas(base, gemela.run_id, True, resumen_gemela)
    finally:
        await cliente.cerrar()
    return fila, rondas


# ---------------------------------------------------------------------------
# Archivos y ejecución del experimento
# ---------------------------------------------------------------------------


def claves_hechas(ruta: Path) -> set[str]:
    if not ruta.exists():
        return set()
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return {
            clave(f["condicion"], f["escenario"], f["semilla"]) for f in csv.DictReader(archivo)
        }


def anexar(ruta: Path, columnas: list[str], filas: list[Fila]) -> None:
    nuevo = not ruta.exists()
    with ruta.open("a", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=columnas)
        if nuevo:
            escritor.writeheader()
        for fila in filas:
            escritor.writerow({k: "" if fila.get(k) is None else fila[k] for k in columnas})


async def ejecutar(
    ruta: Path, *, mock: bool = False, rehacer: bool = False, solo_listar: bool = False,
    resultados: Path = RESULTADOS,
) -> int:  # fmt: skip
    """Ejecuta las corridas que faltan. Devuelve cuántas ejecutó."""
    exp = cargar_experimento(ruta)
    carpeta = resultados / exp.nombre
    if rehacer and carpeta.exists():
        shutil.rmtree(carpeta)
    hechas = claves_hechas(carpeta / "corridas.csv")
    pendientes = [(c, e, s) for c, e, s in grilla(exp) if clave(c.id, e, s) not in hechas]
    total = len(grilla(exp))
    print(f"{exp.nombre}: {total} corridas, {total - len(pendientes)} hechas, "
          f"{len(pendientes)} por hacer.", flush=True)  # fmt: skip
    if solo_listar:
        for c, e, s in pendientes:
            print(f"  {clave(c.id, e, s)}")
        return 0
    carpeta.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ruta, carpeta / "experimento.yaml")
    settings = Settings(mock=True) if mock else Settings()
    perfil = settings.cargar_perfil()
    repo = await Repositorio.abrir(carpeta / "corridas.db")
    try:
        for n, (c, e, s) in enumerate(pendientes, start=1):
            hecha = total - len(pendientes) + n
            inicio = time.perf_counter()
            fila, rondas = await correr(exp, c, e, s, ruta.parent, settings, perfil, repo)
            anexar(carpeta / "corridas.csv", COLUMNAS_CORRIDAS, [fila])
            anexar(carpeta / "rondas.csv", COLUMNAS_RONDAS, rondas)
            minutos = (time.perf_counter() - inicio) / 60
            gemela = " (+ gemela)" if fila.get("gemela_run_id") else ""
            print(f"[{hecha}/{total}] {clave(c.id, e, s)}: {fila['estado']}{gemela} "
                  f"en {minutos:.1f} min".replace(".", ","), flush=True)  # fmt: skip
    finally:
        await repo.cerrar()
    return len(pendientes)


def main() -> None:
    formato = argparse.RawDescriptionHelpFormatter
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=formato)
    parser.add_argument("experimento", type=Path)
    parser.add_argument("--solo-listar", action="store_true", help="muestra lo que falta")
    parser.add_argument("--mock", action="store_true", help="usa MockLLM (para probar)")
    parser.add_argument("--rehacer", action="store_true", help="borra resultados y empieza de 0")
    parser.add_argument("--resultados", type=Path, default=RESULTADOS)
    args = parser.parse_args()
    try:
        asyncio.run(ejecutar(args.experimento, mock=args.mock, rehacer=args.rehacer,
                             solo_listar=args.solo_listar, resultados=args.resultados))  # fmt: skip
    except ErrorExperimento as error:
        raise SystemExit(f"✘ {error}") from error


if __name__ == "__main__":
    main()
