"""Progreso de la batería de experimentos de M14: barras, corridas hechas y tiempo restante.

Lee las definiciones (`experimentos/*.yaml`) para saber cuántas corridas tiene cada experimento
y `experimentos/resultados/<nombre>/corridas.csv` para saber cuántas van. No toca la GPU ni
interfiere con el runner: se puede abrir y cerrar cuando se quiera.

El tiempo restante se estima con la duración real por ronda de las corridas ya hechas
(se cuenta el doble cuando la condición corre además su gemela).

Uso (desde backend/):
    uv run python -m scripts.progreso            # una vez
    uv run python -m scripts.progreso --seguir   # se actualiza cada 30 s (Ctrl+C para salir)
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from scripts.experimentos import RAIZ, cargar_experimento, clave, grilla


def raiz_principal(desde: Path = RAIZ) -> Path:
    """La carpeta principal del repositorio, aunque esto se ejecute desde otro worktree.

    La batería escribe sus resultados en la carpeta principal; un worktree (por ejemplo, el de
    Claude o el de Gemini) no los tiene, y el progreso se vería siempre en 0.
    """
    try:
        comun = subprocess.run(
            ["git", "-C", str(desde), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, check=True, timeout=5,
        ).stdout.strip()  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return desde
    return Path(comun).parent if comun else desde


PRINCIPAL = raiz_principal()
EXPERIMENTOS = PRINCIPAL / "experimentos"
RESULTADOS = EXPERIMENTOS / "resultados"
REGISTRO = PRINCIPAL / "backend" / "data" / "bateria.log"
ORDEN = (
    "e1_regla", "e5_sensibilidad", "e2_repeticion", "e3_modelo",
    "e6_posicion_minera_valle", "e6_posicion_huelga_reparto",
    "e7_credibilidad_minera_valle", "e7_credibilidad_huelga_reparto",
    "e8_minoria_minera_valle", "e8_minoria_huelga_reparto",
    "e9_implante_minera_valle", "e9_implante_huelga_reparto",
    "e10_correccion_minera_valle", "e10_correccion_huelga_reparto",
)  # fmt: skip
"""Orden de la batería (el mismo de `backend/data/bateria.sh`)."""
SEGUNDOS_POR_RONDA_INICIAL = 45.0
"""Estimación mientras no haya ninguna corrida terminada (20 agentes con el 7B, ADR-002)."""


@dataclass(frozen=True)
class EstadoExperimento:
    nombre: str
    total: int
    hechas: int
    fallidas: int
    rondas_pendientes: float
    """Rondas que faltan, contando el doble las corridas con gemela."""

    @property
    def terminado(self) -> bool:
        return self.hechas >= self.total


@dataclass(frozen=True)
class EstadoBateria:
    experimentos: list[EstadoExperimento]
    segundos_por_ronda: float
    medido: bool
    """Si `segundos_por_ronda` sale de corridas reales o es la estimación inicial."""

    @property
    def total(self) -> int:
        return sum(e.total for e in self.experimentos)

    @property
    def hechas(self) -> int:
        return sum(e.hechas for e in self.experimentos)

    @property
    def segundos_restantes(self) -> float:
        return sum(e.rondas_pendientes for e in self.experimentos) * self.segundos_por_ronda


def _filas(ruta: Path) -> list[dict[str, str]]:
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def estado_bateria(
    orden: tuple[str, ...] = ORDEN,
    experimentos: Path = EXPERIMENTOS,
    resultados: Path = RESULTADOS,
) -> EstadoBateria:
    estados = []
    segundos = rondas = 0.0
    for nombre in orden:
        exp = cargar_experimento(experimentos / f"{nombre}.yaml")
        ruta = resultados / nombre / "corridas.csv"
        filas = _filas(ruta)
        hechas = {clave(f["condicion"], f["escenario"], f["semilla"]) for f in filas}
        for f in filas:
            if (
                f.get("estado") == "completada"
                and f.get("duracion_s")
                and f.get("rondas_completadas")
            ):
                segundos += float(f["duracion_s"])
                rondas += float(f["rondas_completadas"])
        pendientes = [(c, e, s) for c, e, s in grilla(exp) if clave(c.id, e, s) not in hechas]
        rondas_pendientes = sum(
            exp.rondas * (2 if exp.gemela and c.intervenciones else 1) for c, _, _ in pendientes
        )
        estados.append(
            EstadoExperimento(
                nombre=nombre,
                total=len(grilla(exp)),
                hechas=len(grilla(exp)) - len(pendientes),
                fallidas=sum(f.get("estado") != "completada" for f in filas),
                rondas_pendientes=rondas_pendientes,
            )
        )
    medido = rondas > 0
    por_ronda = segundos / rondas if medido else SEGUNDOS_POR_RONDA_INICIAL
    return EstadoBateria(estados, por_ronda, medido)


def ultimo_inicio_en_registro(registro: Path = REGISTRO) -> tuple[str, datetime] | None:
    """El experimento que la batería empezó último, según `bateria.log`."""
    if not registro.exists():
        return None
    ultimo = None
    for linea in registro.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"=== (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) · (\S+)", linea)
        if m:
            ultimo = (m.group(2), datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))
    return ultimo


# ---------------------------------------------------------------------------
# Presentación
# ---------------------------------------------------------------------------


def barra(fraccion: float, ancho: int = 28) -> str:
    llenos = round(max(0.0, min(1.0, fraccion)) * ancho)
    return "█" * llenos + "░" * (ancho - llenos)


def duracion(segundos: float) -> str:
    minutos = round(segundos / 60)
    if minutos < 60:
        return f"{minutos} min"
    return f"{minutos // 60} h {minutos % 60:02d} min"


DIAS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")


def informe(
    estado: EstadoBateria,
    ahora: datetime,
    en_curso: str | None = None,
    corrida_desde: datetime | None = None,
    corriendo: bool = True,
) -> str:
    total, hechas = estado.total, estado.hechas
    restante = estado.segundos_restantes
    fin = ahora + timedelta(seconds=restante)
    fuente = "medido" if estado.medido else "estimado, sin corridas aún"
    lineas = [
        f"Batería de experimentos (M14) · {hechas}/{total} corridas ({hechas / total:.0%})",
        barra(hechas / total, 46),
    ]
    if not restante:
        lineas.append("Terminada.")
    else:
        cuando = f"{DIAS[fin.weekday()]} {fin:%d %H:%M}"
        ritmo = f"{estado.segundos_por_ronda:.0f} s por ronda, {fuente}"
        lineas.append(f"Faltan ~{duracion(restante)} · terminaría ~{cuando} ({ritmo})")
        if not corriendo:
            lineas.append("⚠ La batería no está corriendo. Para seguir donde quedó: "
                          "backend/data/bateria.sh")  # fmt: skip
        elif corrida_desde is not None:
            transcurrido = max(0.0, (ahora - corrida_desde).total_seconds())
            lineas.append(f"Corrida actual en marcha hace {duracion(transcurrido)}")
    lineas.append("")
    ancho_nombre = max(len(e.nombre) for e in estado.experimentos)
    for e in estado.experimentos:
        marca = "✔" if e.terminado else "▶ en curso" if e.nombre == en_curso else ""
        fallas = f"  ({e.fallidas} no completadas)" if e.fallidas else ""
        lineas.append(f"{e.nombre:<{ancho_nombre}}  {barra(e.hechas / e.total, 20)}  "
                      f"{e.hechas:>3}/{e.total:<3} {marca}{fallas}".rstrip())  # fmt: skip
    return "\n".join(lineas)


def bateria_corriendo() -> bool:
    """Si hay un proceso del runner de experimentos vivo (Linux: lee /proc)."""
    for cmdline in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if b"scripts.experimentos" in cmdline.read_bytes():
                return True
        except OSError:
            continue
    return False


def mostrar() -> str:
    estado = estado_bateria()
    ultimo = ultimo_inicio_en_registro()
    en_curso = ultimo[0] if ultimo else None
    if en_curso is None:
        en_curso = next((e.nombre for e in estado.experimentos if not e.terminado), None)
    # La corrida actual empezó cuando se escribió la anterior (o al empezar el experimento).
    desde = ultimo[1] if ultimo else None
    csv_actual = RESULTADOS / str(en_curso) / "corridas.csv"
    if csv_actual.exists():
        escrito = datetime.fromtimestamp(csv_actual.stat().st_mtime)
        desde = max(desde, escrito) if desde else escrito
    return informe(estado, datetime.now(), en_curso, desde, bateria_corriendo())


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--seguir", nargs="?", type=int, const=30, default=None, metavar="SEG",
                        help="actualiza cada SEG segundos (30 por defecto)")  # fmt: skip
    args = parser.parse_args()
    if args.seguir is None:
        print(mostrar())
        return
    try:
        while True:
            pie = (f"\n\nResultados en {RESULTADOS}\n"
                   f"Se actualiza cada {args.seguir} s · Ctrl+C para salir")  # fmt: skip
            print("\033[2J\033[H" + mostrar() + pie, flush=True)
            time.sleep(args.seguir)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
