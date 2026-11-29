"""Benchmark de hardware (M3): mide configuraciones de inferencia y elige la mejor.

Por cada configuración (modelo × paralelo × num_ctx × tipo de KV cache):

1. Lanza `ollama serve` con las variables de esa configuración.
2. Hace peticiones de calentamiento (carga el modelo) y luego N peticiones medidas con los
   prompts reales de turno (T-002) y el esquema de decisión por turno (ADR-005).
3. Mide latencia p50/p95, tokens/s, turnos por minuto, VRAM pico (nvidia-smi cada 200 ms),
   % del modelo en GPU (`/api/ps`) y validez de la salida.
4. Detiene el servidor y guarda un JSON por configuración en docs/benchmarks/.

Al final aplica la regla de decisión del plan (M3), escribe la tabla en docs/BENCHMARKS.md y
actualiza el perfil con la configuración ganadora.

Uso (desde backend/, sin otro Ollama corriendo en el puerto):
    uv run python -m scripts.benchmark                       # matriz completa
    uv run python -m scripts.benchmark --modelos qwen2.5:3b --paralelo 2 --peticiones 6
Es reanudable: salta las configuraciones que ya tienen resultado (usar --rehacer para repetir).
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import math
import os
import statistics
import subprocess
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import yaml

from app.config import DIR_PERFILES, Endpoint, ModelosPorRol, PerfilHardware, cargar_perfil
from app.llm_client import LLMNoDisponible, OllamaCliente
from app.schemas import modelo_decision_turno

RAIZ = Path(__file__).resolve().parents[2]
DIR_PROMPTS = Path(__file__).resolve().parent / "prompts_benchmark"
DIR_RESULTADOS = RAIZ / "docs" / "benchmarks"
DIR_LOGS = RAIZ / "backend" / "data" / "benchmark_logs"
ARCHIVO_BENCHMARKS = RAIZ / "docs" / "BENCHMARKS.md"
MARCA_INICIO = "<!-- benchmark-inferencia:inicio -->"
MARCA_FIN = "<!-- benchmark-inferencia:fin -->"

# Regla de decisión del benchmark (M3; resultado en docs/DECISIONES.md, ADR-002)
LIMITE_VRAM_MIB = 5700
LIMITE_P95_S = 15.0
FRACCION_PREFERIR_7B = 0.6

PROMPTS = ("turno_inicio", "turno_medio", "turno_final")


@dataclass(frozen=True)
class Config:
    modelo: str
    paralelo: int
    num_ctx: int
    kv: str

    @property
    def clave(self) -> str:
        return f"{self.modelo.replace(':', '-')}_p{self.paralelo}_ctx{self.num_ctx}_{self.kv}"


@dataclass
class Medicion:
    config: Config
    fecha: str
    peticiones: int
    validas_primer_intento: int = 0
    fallos_finales: int = 0
    reintentos: int = 0
    latencia_p50_s: float = 0.0
    latencia_p95_s: float = 0.0
    tokens_por_s: float = 0.0
    turnos_por_min: float = 0.0
    tokens_prompt_medio: float = 0.0
    tokens_salida_medio: float = 0.0
    vram_base_mib: int = 0
    vram_pico_mib: int = 0
    pct_gpu: int = 0
    duracion_s: float = 0.0
    abortada: bool = False
    error: str | None = None
    entorno: dict[str, str] = field(default_factory=dict)

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> Medicion:
        return cls(**(datos | {"config": Config(**datos["config"])}))


# ---------------------------------------------------------------------------
# Funciones puras (probadas sin GPU)
# ---------------------------------------------------------------------------


def percentil(valores: list[float], p: float) -> float:
    """Percentil con interpolación lineal (p en [0, 100])."""
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p / 100
    bajo, alto = math.floor(k), math.ceil(k)
    return ordenados[bajo] + (ordenados[alto] - ordenados[bajo]) * (k - bajo)


def motivos_rechazo(m: Medicion) -> list[str]:
    """Por qué una medición no cumple la regla de decisión (vacío = cumple)."""
    motivos = []
    if m.abortada:
        motivos.append(f"abortada ({m.error})")
    if m.pct_gpu < 100:
        motivos.append(f"solo {m.pct_gpu} % en GPU")
    if m.vram_pico_mib >= LIMITE_VRAM_MIB:
        motivos.append(f"VRAM {m.vram_pico_mib} MiB ≥ {LIMITE_VRAM_MIB}")
    if m.latencia_p95_s >= LIMITE_P95_S:
        motivos.append(f"p95 {m.latencia_p95_s:.1f} s ≥ {LIMITE_P95_S:.0f}")
    if m.fallos_finales:
        motivos.append(f"{m.fallos_finales} fallos de esquema")
    return motivos


def es_modelo_grande(modelo: str) -> bool:
    return modelo.endswith(":7b")


def elegir(mediciones: list[Medicion]) -> tuple[Medicion | None, str]:
    """Aplica la regla de M3: más turnos/min entre las que cumplen; se prefiere el 7B si
    rinde al menos el 60 % de la mejor configuración del 3B (la calidad del texto importa)."""
    validas = [m for m in mediciones if not motivos_rechazo(m)]
    if not validas:
        return None, "Ninguna configuración cumple la regla de decisión."
    mejor_grande = max(
        (m for m in validas if es_modelo_grande(m.config.modelo)),
        key=lambda m: m.turnos_por_min,
        default=None,
    )
    mejor_chico = max(
        (m for m in validas if not es_modelo_grande(m.config.modelo)),
        key=lambda m: m.turnos_por_min,
        default=None,
    )
    if mejor_grande and mejor_chico:
        umbral = FRACCION_PREFERIR_7B * mejor_chico.turnos_por_min
        if mejor_grande.turnos_por_min >= umbral:
            return mejor_grande, (
                f"El 7B rinde {mejor_grande.turnos_por_min:.1f} turnos/min, "
                f"≥ 60 % del mejor 3B ({mejor_chico.turnos_por_min:.1f}); se prefiere por calidad."
            )
        return mejor_chico, (
            f"El mejor 7B ({mejor_grande.turnos_por_min:.1f} turnos/min) no alcanza el 60 % "
            f"del mejor 3B ({mejor_chico.turnos_por_min:.1f})."
        )
    unica = mejor_grande or mejor_chico
    assert unica is not None
    return unica, "Única familia de modelos que cumple la regla."


def tabla_markdown(mediciones: list[Medicion], ganadora: Medicion | None, razon: str) -> str:
    """Sección de resultados para docs/BENCHMARKS.md."""
    lineas = [
        MARCA_INICIO,
        f"Medido el {date.today().isoformat()} con `scripts/benchmark.py`. "
        "Cada fila: peticiones medidas con los 3 prompts de turno de T-002 y el esquema por "
        "turno (ADR-005), temperatura 0,7, flash attention activado.",
        "",
        "| Modelo | Paralelo | num_ctx | KV | Turnos/min | Lat. p50 | Lat. p95 | tok/s "
        "| VRAM pico | GPU | Válidas 1er int. | Cumple |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for m in sorted(mediciones, key=lambda m: -m.turnos_por_min):
        c = m.config
        motivos = motivos_rechazo(m)
        marca = (
            "**✔ elegida**"
            if m is ganadora
            else ("✔" if not motivos else "✘ " + "; ".join(motivos))
        )
        lineas.append(
            f"| {c.modelo} | {c.paralelo} | {c.num_ctx} | {c.kv} | {m.turnos_por_min:.1f} "
            f"| {m.latencia_p50_s:.1f} s | {m.latencia_p95_s:.1f} s | {m.tokens_por_s:.1f} "
            f"| {m.vram_pico_mib} MiB | {m.pct_gpu} % | {m.validas_primer_intento}/{m.peticiones} "
            f"| {marca} |"
        )
    lineas += [
        "",
        f"**Regla de decisión:** VRAM pico < {LIMITE_VRAM_MIB} MiB, 100 % en GPU, p95 < "
        f"{LIMITE_P95_S:.0f} s y 0 fallos de esquema; entre las que cumplen, más turnos/min "
        "(prefiriendo el 7B si rinde ≥ 60 % del mejor 3B).",
        "",
        f"**Resultado:** {razon}",
        MARCA_FIN,
    ]
    return "\n".join(lineas)


def reemplazar_seccion(texto: str, seccion: str) -> str:
    """Inserta o reemplaza la sección entre marcas en BENCHMARKS.md."""
    if MARCA_INICIO in texto:
        antes, resto = texto.split(MARCA_INICIO, 1)
        _, despues = resto.split(MARCA_FIN, 1)
        return antes + seccion + despues
    return texto.replace("### Inferencia (M3)\n\nPor medir.", f"### Inferencia (M3)\n\n{seccion}")


def perfil_con_ganadora(perfil: PerfilHardware, m: Medicion) -> PerfilHardware:
    """Perfil actualizado con la configuración elegida y la fecha de medición.

    El benchmark mide turnos de agente, así que solo fija los roles de muchas llamadas
    (`agentes`, `juez`). `extraccion` y `analista` se llaman una vez por corrida y se eligen
    por calidad (ADR-002): se conservan tal como estén en el perfil.
    """
    c = m.config
    entorno = dict(perfil.entorno_servidor) | {
        "OLLAMA_NUM_PARALLEL": str(c.paralelo),
        "OLLAMA_KV_CACHE_TYPE": c.kv,
        "OLLAMA_FLASH_ATTENTION": "1",
        "OLLAMA_MAX_LOADED_MODELS": "1",
    }
    return perfil.model_copy(
        update={
            "endpoints": [perfil.endpoints[0].model_copy(update={"paralelo": c.paralelo})],
            "modelos": perfil.modelos.model_copy(update={"agentes": c.modelo, "juez": c.modelo}),
            "num_ctx": c.num_ctx,
            "entorno_servidor": entorno,
            "medido_en": date.fromisoformat(m.fecha),
        }
    )


def parsear_vram(salida: str) -> int:
    """MiB usados según `nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits`."""
    return sum(int(linea.strip()) for linea in salida.strip().splitlines() if linea.strip())


# ---------------------------------------------------------------------------
# Medición real
# ---------------------------------------------------------------------------


def leer_vram() -> int:
    salida = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    return parsear_vram(salida)


class MuestreadorVRAM(threading.Thread):
    """Lee la VRAM usada cada 200 ms y guarda el pico."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.pico = 0
        self._parar = threading.Event()

    def run(self) -> None:
        while not self._parar.is_set():
            self.pico = max(self.pico, leer_vram())
            self._parar.wait(0.2)

    def detener(self) -> int:
        self._parar.set()
        self.join()
        return self.pico


def servidor_activo(url: str) -> bool:
    try:
        return httpx.get(f"{url}/api/version", timeout=1).status_code == 200
    except httpx.HTTPError:
        return False


def lanzar_servidor(c: Config, puerto: int) -> tuple[subprocess.Popen[bytes], dict[str, str]]:
    entorno = {
        "OLLAMA_HOST": f"127.0.0.1:{puerto}",
        "OLLAMA_NUM_PARALLEL": str(c.paralelo),
        "OLLAMA_MAX_LOADED_MODELS": "1",
        "OLLAMA_FLASH_ATTENTION": "1",
        "OLLAMA_KV_CACHE_TYPE": c.kv,
    }
    DIR_LOGS.mkdir(parents=True, exist_ok=True)
    log = (DIR_LOGS / f"{c.clave}.log").open("wb")
    proceso = subprocess.Popen(
        ["ollama", "serve"], env=os.environ | entorno, stdout=log, stderr=subprocess.STDOUT
    )
    url = f"http://127.0.0.1:{puerto}"
    for _ in range(100):
        if servidor_activo(url):
            return proceso, entorno
        if proceso.poll() is not None:
            break
        time.sleep(0.2)
    proceso.terminate()
    raise RuntimeError(f"ollama serve no arrancó; ver {DIR_LOGS / (c.clave + '.log')}")


def detener_servidor(proceso: subprocess.Popen[bytes]) -> None:
    proceso.terminate()
    try:
        proceso.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proceso.kill()
        proceso.wait()
    time.sleep(2)  # dar tiempo a que se libere la VRAM


def cargar_prompts() -> list[dict[str, Any]]:
    return [json.loads((DIR_PROMPTS / f"{n}.json").read_text(encoding="utf-8")) for n in PROMPTS]


async def medir(c: Config, puerto: int, peticiones: int, calentamiento: int) -> Medicion:
    url = f"http://127.0.0.1:{puerto}"
    medicion = Medicion(config=c, fecha=date.today().isoformat(), peticiones=peticiones)
    perfil = PerfilHardware(
        nombre="benchmark",
        descripcion=c.clave,
        endpoints=[Endpoint(url=url, paralelo=c.paralelo)],
        modelos=ModelosPorRol(agentes=c.modelo),
        num_ctx=c.num_ctx,
    )
    prompts = cargar_prompts()
    medicion.vram_base_mib = leer_vram()
    proceso, medicion.entorno = lanzar_servidor(c, puerto)
    cliente = OllamaCliente(perfil, timeout_s=180, max_reintentos=2)
    muestreador = MuestreadorVRAM()
    try:
        muestreador.start()

        async def pedir(i: int) -> Any:
            p = prompts[i % len(prompts)]
            return await cliente.generar(
                p["messages"],
                modelo_decision_turno(p["ids_mensajes"]),
                rol="agentes",
                temperatura=0.7,
                semilla=1000 + i,
            )

        for i in range(calentamiento):
            await pedir(i)
        async with httpx.AsyncClient(timeout=5) as http:
            ps = (await http.get(f"{url}/api/ps")).json().get("models", [])
        if ps and ps[0].get("size"):
            medicion.pct_gpu = round(100 * ps[0].get("size_vram", 0) / ps[0]["size"])

        inicio = time.perf_counter()
        resultados = await asyncio.wait_for(
            asyncio.gather(*(pedir(i) for i in range(peticiones))), timeout=900
        )
        medicion.duracion_s = time.perf_counter() - inicio

        latencias = [r.latencia_s for r in resultados]
        medicion.validas_primer_intento = sum(r.valido and r.intentos == 1 for r in resultados)
        medicion.fallos_finales = sum(not r.valido for r in resultados)
        medicion.reintentos = sum(r.intentos - 1 for r in resultados)
        medicion.latencia_p50_s = round(percentil(latencias, 50), 2)
        medicion.latencia_p95_s = round(percentil(latencias, 95), 2)
        medicion.tokens_por_s = round(statistics.mean(r.tokens_por_s for r in resultados), 1)
        medicion.turnos_por_min = round(60 * peticiones / medicion.duracion_s, 1)
        medicion.tokens_prompt_medio = round(statistics.mean(r.tokens_prompt for r in resultados))
        medicion.tokens_salida_medio = round(statistics.mean(r.tokens_salida for r in resultados))
    except (TimeoutError, LLMNoDisponible, httpx.HTTPError) as error:
        medicion.abortada = True
        medicion.error = f"{type(error).__name__}: {error}"[:300]
    finally:
        medicion.vram_pico_mib = muestreador.detener() if muestreador.is_alive() else 0
        await cliente.cerrar()
        detener_servidor(proceso)
    return medicion


# ---------------------------------------------------------------------------
# Programa
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--perfil", default="laptop-6gb", help="perfil a actualizar con la ganadora"
    )
    parser.add_argument("--modelos", nargs="+", default=["qwen2.5:7b", "qwen2.5:3b"])
    parser.add_argument("--paralelo", nargs="+", type=int, default=[1, 2, 3])
    parser.add_argument("--num-ctx", nargs="+", type=int, default=[2048, 3072])
    parser.add_argument("--kv", nargs="+", default=["f16", "q8_0"])
    parser.add_argument("--peticiones", type=int, default=30)
    parser.add_argument("--calentamiento", type=int, default=3)
    parser.add_argument("--puerto", type=int, default=11434)
    parser.add_argument("--rehacer", action="store_true", help="repetir configuraciones ya medidas")
    parser.add_argument(
        "--no-escribir", action="store_true", help="no tocar BENCHMARKS.md ni el perfil"
    )
    parser.add_argument(
        "--actualizar-perfil",
        action="store_true",
        help="escribir la ganadora en el perfil (por defecto no: la elección final también "
        "considera la calidad medida en M9, ADR-002)",
    )
    args = parser.parse_args()

    if servidor_activo(f"http://127.0.0.1:{args.puerto}"):
        raise SystemExit(
            f"Ya hay un servidor en el puerto {args.puerto}. Detenlo antes del benchmark."
        )

    DIR_RESULTADOS.mkdir(parents=True, exist_ok=True)
    configs = [
        Config(modelo, p, ctx, kv)
        for modelo, p, ctx, kv in itertools.product(
            args.modelos, args.paralelo, args.num_ctx, args.kv
        )
    ]
    mediciones: list[Medicion] = []
    for n, c in enumerate(configs, 1):
        archivo = DIR_RESULTADOS / f"{c.clave}.json"
        if archivo.exists() and not args.rehacer:
            mediciones.append(Medicion.desde_dict(json.loads(archivo.read_text(encoding="utf-8"))))
            print(f"[{n}/{len(configs)}] {c.clave}: ya medida, se reutiliza")
            continue
        print(f"[{n}/{len(configs)}] {c.clave}: midiendo…", flush=True)
        m = asyncio.run(medir(c, args.puerto, args.peticiones, args.calentamiento))
        archivo.write_text(
            json.dumps(asdict(m), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        mediciones.append(m)
        estado = (
            m.error
            if m.abortada
            else (
                f"{m.turnos_por_min} turnos/min, p95 {m.latencia_p95_s} s, "
                f"VRAM {m.vram_pico_mib} MiB, GPU {m.pct_gpu} %, "
                f"válidas {m.validas_primer_intento}/{m.peticiones}"
            )
        )
        print(f"    {estado}", flush=True)

    ganadora, razon = elegir(mediciones)
    print(f"\n{razon}")
    if ganadora:
        print(f"Elegida: {ganadora.config.clave}")
    if args.no_escribir:
        return

    texto = ARCHIVO_BENCHMARKS.read_text(encoding="utf-8")
    ARCHIVO_BENCHMARKS.write_text(
        reemplazar_seccion(texto, tabla_markdown(mediciones, ganadora, razon)), encoding="utf-8"
    )
    if ganadora and not args.actualizar_perfil:
        print(f"Perfil {args.perfil} sin cambios (usa --actualizar-perfil para escribirla).")
    elif ganadora:
        perfil = perfil_con_ganadora(cargar_perfil(args.perfil), ganadora)
        cabecera = (
            f"# Configuración elegida por scripts/benchmark.py el {ganadora.fecha} "
            "(ver docs/BENCHMARKS.md).\n"
        )
        datos = perfil.model_dump(mode="json")
        (DIR_PERFILES / f"{args.perfil}.yaml").write_text(
            cabecera + yaml.safe_dump(datos, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        print(f"Perfil {args.perfil} actualizado.")


if __name__ == "__main__":
    main()
