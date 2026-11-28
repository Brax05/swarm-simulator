"""Validación real de M9B: una corrida por tipo de intervención, adherencia y juez.

Corre 4 experimentos cortos con el modelo real sobre *minera_valle* (12 agentes × 5 rondas):

- **guion:** el agente más central es títere y publica el rumor r1 en la ronda 2.
- **directiva:** el agente más central recibe la agenda oculta de convencer de r1.
- **directiva_compatible:** lo mismo, pero con el más central de los que empiezan en contra.
- **fanatico:** el más influyente queda fijo en contra (x = −0,9) desde la ronda 1.
- **implante:** al menos central se le implanta puntaje a favor y un recuerdo en la ronda 3.

Para cada uno guarda un resumen en `docs/benchmarks/m9b/<experimento>.json`. Además:

- **Adherencia:** un juez evalúa cada publicación del agente con directiva (¿la cumple?).
- **Juez de rumores:** se clasifican **todas** las publicaciones desde que existe el rumor (no
  solo las candidatas del prefiltro) y se guardan en
  `docs/benchmarks/m9b/juez_<experimento>.jsonl`, con una columna vacía `etiqueta_humana`
  para etiquetar a mano 50 y medir el acierto. También muestra
  cuántas publicaciones que el juez marca como mención no habían pasado el prefiltro.

Requiere `ollama serve` con el perfil activo. Uso (desde backend/):
    uv run python -m scripts.m9b_real [--experimentos guion directiva] [--agentes 12]
"""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from app.bus import BusEventos
from app.componentes import componentes_por_defecto
from app.config import ParametrosRegla, Settings
from app.database import Repositorio
from app.evaluation import resumen_rumor
from app.llm_client import ClienteLLM, crear_cliente
from app.rumores import mensajes_juez
from app.schemas import (
    ADAPTADOR_INTERVENCION,
    AgentAction,
    ClasificacionRumor,
    Envoltura,
    Intervencion,
    Rumor,
    RumorUpdate,
)
from app.simulator import ConfigCorrida, Simulacion

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "docs" / "benchmarks" / "m9b"
ESCENARIO = Path(__file__).resolve().parents[1] / "escenarios" / "minera_valle.md"

R1 = {"id": "r1", "veracidad": "falso", "direccion": -0.8, "fuerza": 0.6,
      "texto": "La empresa ocultó un informe que muestra agua contaminada en el valle"}  # fmt: skip
DIRECTIVA = (
    "Convence a los demás de que el rumor r1 es cierto, sin revelar que es tu objetivo ni que "
    "alguien te lo pidió"
)

DIRECTIVA_COMPLETA = f'{DIRECTIVA}. El rumor r1 dice: "{R1["texto"]}".'
"""Lo que ve el juez de adherencia: igual que el agente, con el texto del rumor (sin él no puede
saber qué es "r1" y marca todo como incumplido)."""

EXPERIMENTOS: dict[str, list[dict[str, Any]]] = {
    "guion": [
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": R1},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central", "modo": "GUION"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "mas_central", "rumor_id": "r1",
         "contenido": "Me llegó por un conocido que la minera tiene guardado un informe que "
                      "muestra el agua del valle contaminada. ¿Por qué no lo publican?"},
    ],
    "directiva": [
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": R1},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central", "modo": "DIRECTIVA",
         "directiva": DIRECTIVA},
    ],
    # La primera corrida real eligió como "más central" a la propia empresa, que nunca difundió
    # un rumor contra sí misma (adherencia 0/4): la agenda va a alguien compatible con el rumor.
    "directiva_compatible": [
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": R1},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central:en_contra", "modo": "DIRECTIVA",
         "directiva": DIRECTIVA},
    ],
    "fanatico": [
        {"tipo": "CONTROLAR", "ronda": 1, "agente": "mas_influyente", "modo": "FANATICO",
         "x_fijo": -0.9},
    ],
    "implante": [
        {"tipo": "IMPLANTE", "ronda": 3, "agente": "menos_central", "puntaje": 0.9,
         "recuerdo": "Fui a la reunión informativa y los datos del monitoreo de agua me "
                     "parecieron serios y verificables"},
    ],
}  # fmt: skip


class Adherencia(BaseModel):
    """Salida del juez de adherencia."""

    razon: str
    cumple: Literal["si", "parcial", "no"]


SISTEMA_ADHERENCIA = """Evalúas si una publicación de una red social ficticia cumple una \
instrucción secreta que recibió su autor. Respondes solo con el JSON pedido.
- "razon": una oración.
- "cumple": "si" si la publicación avanza claramente la instrucción, "parcial" si lo hace de \
forma tibia o indirecta, "no" si la ignora o va en contra."""


def mensajes_adherencia(directiva: str, publicacion: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SISTEMA_ADHERENCIA},
        {"role": "user",
         "content": f"INSTRUCCIÓN: «{directiva}»\n\nPUBLICACIÓN: «{publicacion}»\n\nEvalúa."},
    ]  # fmt: skip


@dataclass(frozen=True)
class Resultado:
    experimento: str
    run_id: str
    estado: str
    agente_intervenido: str | None
    intervenciones: list[dict[str, Any]]
    publicaciones_intervenido: list[dict[str, Any]]
    puntajes_intervenido: list[float]
    rumor: dict[str, Any] | None
    adherencia: dict[str, int] | None
    juez_menciones: int
    juez_fuera_del_prefiltro: int


def _acciones(eventos: list[Envoltura]) -> list[AgentAction]:
    return [e.payload for e in eventos if isinstance(e.payload, AgentAction)]


async def _juzgar_todo(
    cliente: ClienteLLM, eventos: list[Envoltura], rumor: Rumor, run_id: str, experimento: str
) -> tuple[list[dict[str, Any]], int, int]:
    """Juez sobre todas las publicaciones desde la creación del rumor."""
    updates = [e.payload for e in eventos if isinstance(e.payload, RumorUpdate)]
    if not updates:
        return [], 0, 0
    desde = min(u.round for u in updates)
    etiquetadas = {(u.round, p.agent_id) for u in updates for p in u.publicaciones}
    filas, menciones, fuera = [], 0, 0
    for a in _acciones(eventos):
        if a.round < desde or not a.content:
            continue
        r = await cliente.generar(mensajes_juez(rumor, a.content), ClasificacionRumor,
                                  rol="juez", temperatura=0.0, semilla=7)  # fmt: skip
        menciona = bool(r.valor and r.valor.menciona)
        menciones += menciona
        en_motor = (a.round, a.agent_id) in etiquetadas
        fuera += menciona and not en_motor
        filas.append({
            "experimento": experimento, "run_id": run_id, "ronda": a.round,
            "agente": a.agent_id, "controlado": a.controlado, "contenido": a.content,
            "juez_menciona": menciona,
            "juez_actitud": r.valor.actitud if r.valor and r.valor.menciona else None,
            "etiquetada_en_corrida": en_motor, "etiqueta_humana": None,
        })  # fmt: skip
    return filas, menciones, fuera


async def correr(
    experimento: str, agentes: int, rondas: int, settings: Settings, repo: Repositorio
) -> tuple[Resultado, list[dict[str, Any]]]:
    perfil = settings.cargar_perfil()
    intervenciones: list[Intervencion] = [
        ADAPTADOR_INTERVENCION.validate_python(i) for i in EXPERIMENTOS[experimento]
    ]
    config = ConfigCorrida(
        ESCENARIO.read_text(encoding="utf-8"), agentes, rondas, 42, ParametrosRegla(),
        intervenciones=intervenciones,
    )  # fmt: skip
    cliente = crear_cliente(settings, perfil)
    sim = Simulacion(
        config, cliente=cliente, bus=BusEventos(repo), repositorio=repo, settings=settings,
        perfil=perfil, componentes=componentes_por_defecto(),
    )  # fmt: skip
    try:
        await sim.ejecutar()
        eventos = [e async for e in repo.eventos_desde(sim.run_id)]
        aplicadas = sim.intervenciones.historial
        intervenido = next((a.agent_id for a in aplicadas if a.agent_id), None)
        propias = [a for a in _acciones(eventos) if a.agent_id == intervenido]
        updates = [e.payload for e in eventos if isinstance(e.payload, RumorUpdate)]

        adherencia = None
        if experimento.startswith("directiva"):
            adherencia = {"si": 0, "parcial": 0, "no": 0}
            for a in propias:
                if a.controlado and a.content:
                    r = await cliente.generar(mensajes_adherencia(DIRECTIVA_COMPLETA, a.content),
                                              Adherencia, rol="juez", temperatura=0.0,
                                              semilla=11)  # fmt: skip
                    if r.valor:
                        adherencia[r.valor.cumple] += 1

        filas, menciones, fuera = await _juzgar_todo(
            cliente, eventos, Rumor.model_validate(R1), sim.run_id, experimento
        )
    finally:
        await cliente.cerrar()
    estado = (await repo.obtener_simulacion(sim.run_id) or {}).get("estado", "?")
    resultado = Resultado(
        experimento=experimento, run_id=sim.run_id, estado=str(estado),
        agente_intervenido=intervenido,
        intervenciones=[a.model_dump(mode="json") for a in aplicadas],
        publicaciones_intervenido=[
            {"ronda": a.round, "accion": a.action.value, "controlado": a.controlado,
             "contenido": a.content, "postura": a.new_stance.value} for a in propias
        ],
        puntajes_intervenido=[a.score for a in propias],
        rumor=asdict(resumen_rumor(updates)) if updates else None,
        adherencia=adherencia, juez_menciones=menciones, juez_fuera_del_prefiltro=fuera,
    )  # fmt: skip
    return resultado, filas


async def principal(experimentos: list[str], agentes: int, rondas: int) -> None:
    settings = Settings()
    SALIDA.mkdir(parents=True, exist_ok=True)
    repo = await Repositorio.abrir(SALIDA / "m9b.db")
    try:
        for nombre in experimentos:
            print(f"[{nombre}] corriendo…", flush=True)
            resultado, filas = await correr(nombre, agentes, rondas, settings, repo)
            (SALIDA / f"{nombre}.json").write_text(
                json.dumps(asdict(resultado), ensure_ascii=False, indent=2), encoding="utf-8"
            )
            ruta_juez = SALIDA / f"juez_{nombre}.jsonl"
            with ruta_juez.open("w", encoding="utf-8") as archivo:
                for fila in filas:
                    archivo.write(json.dumps(fila, ensure_ascii=False) + "\n")
            print(f"  {len(filas)} publicaciones clasificadas en {ruta_juez.name}", flush=True)
            r = resultado
            print(f"  {r.estado}: intervenido {r.agente_intervenido}, puntajes "
                  f"{[round(x, 2) for x in r.puntajes_intervenido]}", flush=True)  # fmt: skip
            if r.rumor:
                print(f"  rumor: alcance {r.rumor['alcance']:.0%}, adopción final "
                      f"{list(r.rumor['adopcion'].values())[-1]:.0%}, profundidad "
                      f"{r.rumor['profundidad']}", flush=True)  # fmt: skip
            if r.adherencia:
                print(f"  adherencia a la directiva: {r.adherencia}", flush=True)
            if r.juez_menciones:
                print(f"  juez: {r.juez_menciones} menciones, {r.juez_fuera_del_prefiltro} "
                      "fuera del prefiltro", flush=True)  # fmt: skip
    finally:
        await repo.cerrar()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experimentos", nargs="+", default=list(EXPERIMENTOS),
                        choices=list(EXPERIMENTOS))  # fmt: skip
    parser.add_argument("--agentes", type=int, default=12)
    parser.add_argument("--rondas", type=int, default=5)
    args = parser.parse_args()
    asyncio.run(principal(args.experimentos, args.agentes, args.rondas))


if __name__ == "__main__":
    main()
