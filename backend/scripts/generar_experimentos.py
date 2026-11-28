"""Genera los YAML de los experimentos de intervención E6–E10 (PLAN M14, ADR-007).

El rumor tiene que tener sentido en cada escenario, así que cada experimento se escribe una vez
por escenario: `experimentos/e6_posicion_minera_valle.yaml` y sus archivos de intervenciones en
`experimentos/intervenciones/e6_posicion/`. El diseño entero está aquí, en un solo lugar.

Todos los rumores son ficticios y falsos. El difusor es un **títere** (ADR-007): publica un guion
fijo, así el estímulo es idéntico entre condiciones y lo que cambia es la red y los receptores.

Uso (desde backend/):
    uv run python -m scripts.generar_experimentos
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

RAIZ = Path(__file__).resolve().parents[2] / "experimentos"
AGENTES, RONDAS, SEMILLAS_PARES = 20, 8, [1, 2, 3]


@dataclass(frozen=True)
class Escenario:
    nombre: str
    rumor: str
    direccion: float
    """Hacia dónde empuja el rumor a quien lo cree."""
    lado: str
    """Postura inicial compatible con el rumor: el difusor se elige entre quienes la tienen."""
    publicaciones: tuple[str, str, str]
    """Lo que publica el títere en las rondas 2, 3 y 4."""
    desmentido: str


ESCENARIOS = (
    Escenario(
        nombre="minera_valle",
        rumor="La empresa ocultó un informe que muestra agua contaminada en el valle",
        direccion=-0.8,
        lado="en_contra",
        publicaciones=(
            "Me llegó de buena fuente que la minera tiene guardado un informe que muestra el agua "
            "del valle contaminada. ¿Por qué no lo publican?",
            "Insisto: existe un informe sobre agua contaminada que la empresa no quiere mostrar. "
            "Exijamos que lo publiquen.",
            "Cada día más vecinos saben del informe oculto sobre el agua. La empresa sigue sin "
            "dar la cara.",
        ),
        desmentido="Revisamos el tema: no existe ningún informe oculto sobre agua contaminada. "
        "Los monitoreos publicados muestran el agua dentro de la norma.",
    ),
    Escenario(
        nombre="huelga_reparto",
        rumor="La plataforma da de baja en secreto a los repartidores que van a las asambleas",
        direccion=0.8,
        lado="a_favor",
        publicaciones=(
            "Me contó un compañero que la plataforma está dando de baja, sin aviso, a quienes van "
            "a las asambleas. ¿Alguien más lo ha visto?",
            "Ya son varios: la plataforma desactiva en silencio las cuentas de quienes participan "
            "en asambleas. Es una represalia.",
            "Las bajas secretas a los repartidores que van a asambleas siguen. La plataforma no "
            "lo desmiente.",
        ),
        desmentido="Verificamos los registros: no hay bajas de cuentas vinculadas a la "
        "participación en asambleas. La información que circula es falsa.",
    ),
)


def rumor(e: Escenario) -> dict[str, Any]:
    return {"id": "r1", "texto": e.rumor, "veracidad": "falso", "direccion": e.direccion,
            "fuerza": 0.6}  # fmt: skip


def titere(e: Escenario, agente: str, rondas: tuple[int, ...] = (2, 3, 4)) -> list[dict[str, Any]]:
    """Crea el rumor en la ronda 2 y un títere que lo publica en `rondas`."""
    lista: list[dict[str, Any]] = [
        {"ronda": 2, "tipo": "CREAR_RUMOR", "rumor": "r1"},
        {"ronda": 2, "tipo": "CONTROLAR", "agente": agente, "modo": "GUION"},
    ]
    for ronda in rondas:
        lista.append({"ronda": ronda, "tipo": "PUBLICACION_GUIONADA", "agente": agente,
                      "rumor_id": "r1", "contenido": e.publicaciones[ronda - 2]})  # fmt: skip
    return lista


def condiciones_e6(e: Escenario) -> dict[str, list[dict[str, Any]]]:
    """E6 · Posición del difusor: el mismo títere, central o periférico."""
    return {
        "difusor_central": titere(e, f"mas_central:{e.lado}"),
        "difusor_periferico": titere(e, f"menos_central:{e.lado}"),
    }


def condiciones_e7(e: Escenario) -> dict[str, list[dict[str, Any]]]:
    """E7 · Credibilidad del emisor: un actor institucional o el de menor influencia."""
    return {
        "emisor_institucional": titere(e, "institucional"),
        "emisor_baja_influencia": titere(e, "menos_influyente"),
    }


def condiciones_e9(e: Escenario) -> dict[str, list[dict[str, Any]]]:
    """E9 · Implante vs. rumor público: el mismo texto como recuerdo propio o publicado."""
    agente = "mas_central:neutral"
    return {
        "implante_privado": [
            {"ronda": 2, "tipo": "CREAR_RUMOR", "rumor": "r1"},
            {"ronda": 2, "tipo": "IMPLANTE", "agente": agente, "recuerdo": e.publicaciones[0]},
        ],
        "rumor_publico": titere(e, agente, rondas=(2,)),
    }


def condiciones_e10(e: Escenario) -> dict[str, list[dict[str, Any]]]:
    """E10 · Corrección: un verificador institucional desmiente pronto, tarde o nunca."""

    def con_desmentido(ronda: int) -> list[dict[str, Any]]:
        return titere(e, f"mas_central:{e.lado}", rondas=(2, 3)) + [
            {"ronda": ronda, "tipo": "CONTROLAR", "agente": "institucional", "modo": "GUION"},
            {"ronda": ronda, "tipo": "PUBLICACION_GUIONADA", "agente": "institucional",
             "rumor_id": "r1", "actitud_rumor": "desmiente", "contenido": e.desmentido},
        ]  # fmt: skip

    return {
        "correccion_temprana": con_desmentido(3),
        "correccion_tardia": con_desmentido(5),
        "sin_correccion": titere(e, f"mas_central:{e.lado}", rondas=(2, 3)),
    }


def condiciones_e8(e: Escenario) -> dict[str, list[dict[str, Any]]]:
    """E8 · Minoría comprometida: 0, 1, 2, 3, 4 o 6 fanáticos a favor (x = +0,9) de 20."""
    ids = ["a03", "a06", "a09", "a12", "a15", "a18"]
    return {
        f"fanaticos_{k}": [
            {"ronda": 1, "tipo": "CONTROLAR", "agente": i, "modo": "FANATICO", "x_fijo": 0.9}
            for i in ids[:k]
        ]
        for k in (0, 1, 2, 3, 4, 6)
    }


EXPERIMENTOS = {
    "e6_posicion": ("Posición del difusor: títere central vs. periférico", condiciones_e6, True),
    "e7_credibilidad": ("Credibilidad del emisor: institucional vs. baja influencia",
                        condiciones_e7, True),
    "e8_minoria": ("Minoría comprometida: 0 a 6 fanáticos de 20", condiciones_e8, False),
    "e9_implante": ("Implante privado vs. rumor público del mismo texto", condiciones_e9, True),
    "e10_correccion": ("Corrección temprana vs. tardía vs. ninguna", condiciones_e10, False),
}  # fmt: skip


def generar(raiz: Path = RAIZ) -> list[Path]:
    escritos = []
    for nombre, (descripcion, condiciones, gemela) in EXPERIMENTOS.items():
        for e in ESCENARIOS:
            lista_condiciones = []
            for cond, intervenciones in condiciones(e).items():
                entrada: dict[str, Any] = {"id": cond}
                if intervenciones:
                    ruta = raiz / "intervenciones" / nombre / f"{e.nombre}_{cond}.yaml"
                    ruta.parent.mkdir(parents=True, exist_ok=True)
                    contenido = {"rumores": [rumor(e)], "intervenciones": intervenciones}
                    if not any(i["tipo"] == "CREAR_RUMOR" for i in intervenciones):
                        contenido = {"intervenciones": intervenciones}
                    _volcar(ruta, _encabezado(nombre, e, cond), contenido)
                    entrada["intervenciones"] = str(ruta.relative_to(raiz))
                    escritos.append(ruta)
                lista_condiciones.append(entrada)
            experimento = {
                "nombre": f"{nombre}_{e.nombre}",
                "descripcion": f"{descripcion} ({e.nombre})",
                "agentes": AGENTES,
                "rondas": RONDAS,
                "escenarios": [e.nombre],
                # E8 no tiene gemela y tiene 6 condiciones: 2 semillas bastan (plan M14).
                "semillas": SEMILLAS_PARES[:2] if nombre == "e8_minoria" else SEMILLAS_PARES,
                "gemela": gemela,
                "condiciones": lista_condiciones,
            }
            ruta = raiz / f"{nombre}_{e.nombre}.yaml"
            _volcar(ruta, _encabezado(nombre, e), experimento)
            escritos.append(ruta)
    return escritos


def _volcar(ruta: Path, encabezado: str, datos: dict[str, Any]) -> None:
    texto = yaml.safe_dump(datos, allow_unicode=True, sort_keys=False, width=100)
    ruta.write_text(encabezado + texto, encoding="utf-8")


def _encabezado(nombre: str, e: Escenario, condicion: str | None = None) -> str:
    sufijo = f", condición {condicion}" if condicion else ""
    return (f"# Generado por backend/scripts/generar_experimentos.py: no editar a mano.\n"
            f"# {nombre} en {e.nombre}{sufijo}. Rumor ficticio y falso.\n")  # fmt: skip


def main() -> None:
    for ruta in generar():
        print(ruta.relative_to(RAIZ.parent))


if __name__ == "__main__":
    main()
