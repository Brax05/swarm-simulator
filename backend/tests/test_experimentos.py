"""Pruebas del runner de experimentos (T-013), todas con MockLLM."""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts.experimentos import (
    COLUMNAS_CORRIDAS,
    ErrorExperimento,
    cargar_experimento,
    ejecutar,
)

INTERVENCIONES = Path(__file__).resolve().parents[2] / "experimentos" / "intervenciones"


def escribir(carpeta: Path, **cambios: Any) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "intervenciones").mkdir(exist_ok=True)
    (carpeta / "intervenciones" / "rumor.yaml").write_text(
        (INTERVENCIONES / "rumor_central.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    datos: dict[str, Any] = {
        "nombre": "prueba", "agentes": 6, "rondas": 3,
        "escenarios": ["minera_valle", "huelga_reparto"], "semillas": [1, 2],
        "condiciones": [{"id": "a"}, {"id": "b", "regla": {"variante": "minima"}}],
    } | cambios  # fmt: skip
    ruta = carpeta / "exp.yaml"
    ruta.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")
    return ruta


def filas(ruta: Path) -> list[dict[str, str]]:
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def corridas_en_base(carpeta: Path) -> int:
    with sqlite3.connect(carpeta / "corridas.db") as conn:
        return int(conn.execute("SELECT COUNT(*) FROM simulations").fetchone()[0])


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"condiciones": [{"id": "a"}, {"id": "a"}]}, "repetidas"),
        ({"condiciones": [{"id": "a", "otro": 1}]}, "otro"),
        ({"escenarios": ["no_existe"]}, "no_existe"),
        ({"condiciones": [{"id": "a", "intervenciones": "falta.yaml"}]}, "falta.yaml"),
        ({"condiciones": [{"id": "a", "regla": {"variante": "rara"}}]}, "regla"),
        ({"condiciones": [{"id": "a", "settings": {"inexistente": 1}}]}, "inexistente"),
    ],
)
def test_validacion_con_errores_claros(
    tmp_path: Path, cambios: dict[str, Any], mensaje: str
) -> None:
    with pytest.raises(ErrorExperimento, match=mensaje):
        cargar_experimento(escribir(tmp_path, **cambios))


async def test_grilla_completa_en_orden(tmp_path: Path) -> None:
    ruta = escribir(tmp_path / "def")
    assert await ejecutar(ruta, mock=True, resultados=tmp_path / "res") == 8
    carpeta = tmp_path / "res" / "prueba"
    corridas = filas(carpeta / "corridas.csv")
    assert list(corridas[0]) == COLUMNAS_CORRIDAS
    assert [(f["condicion"], f["escenario"], f["semilla"]) for f in corridas] == [
        (c, e, s) for c in "ab" for e in ("minera_valle", "huelga_reparto") for s in "12"
    ]
    assert all(f["estado"] == "completada" for f in corridas)
    assert (carpeta / "experimento.yaml").exists() and corridas_en_base(carpeta) == 8


async def test_reanuda_solo_lo_que_falta(tmp_path: Path) -> None:
    ruta = escribir(tmp_path / "def")
    resultados = tmp_path / "res"
    await ejecutar(ruta, mock=True, resultados=resultados)
    archivo = resultados / "prueba" / "corridas.csv"
    lineas = archivo.read_text(encoding="utf-8").splitlines()
    archivo.write_text("\n".join(lineas[:-3]) + "\n", encoding="utf-8")
    assert await ejecutar(ruta, mock=True, resultados=resultados) == 3
    corridas = filas(archivo)
    claves = [(f["condicion"], f["escenario"], f["semilla"]) for f in corridas]
    assert len(claves) == len(set(claves)) == 8
    assert corridas_en_base(resultados / "prueba") == 11  # 8 + las 3 repetidas
    assert await ejecutar(ruta, mock=True, resultados=resultados) == 0


async def test_gemela_solo_con_intervenciones(tmp_path: Path) -> None:
    rumor = {"id": "rumor", "intervenciones": "intervenciones/rumor.yaml"}
    ruta = escribir(tmp_path / "def", gemela=True, escenarios=["minera_valle"], semillas=[1],
                    condiciones=[{"id": "control"}, rumor])  # fmt: skip
    await ejecutar(ruta, mock=True, resultados=tmp_path / "res")
    carpeta = tmp_path / "res" / "prueba"
    control, rumor = filas(carpeta / "corridas.csv")
    assert control["gemela_run_id"] == "" and rumor["gemela_run_id"] != ""
    assert rumor["efecto_media_x_final"] != "" and rumor["divergencia_previa"] != ""
    assert rumor["ronda_primera_intervencion"] == "2"
    rondas = filas(carpeta / "rondas.csv")
    gemelas = [r for r in rondas if r["es_gemela"] == "1"]
    assert {r["run_id"] for r in gemelas} == {rumor["gemela_run_id"]} and len(gemelas) == 3
    assert len(rondas) == 3 * 3  # control, intervenida y gemela


async def test_condiciones_llegan_al_motor(tmp_path: Path) -> None:
    ruta = escribir(tmp_path / "def", escenarios=["minera_valle"], semillas=[1], condiciones=[
        {"id": "minima", "regla": {"variante": "minima"},
         "settings": {"umbral_repeticion": 1.01}, "modelo_agentes": "qwen2.5:3b"},
    ])  # fmt: skip
    await ejecutar(ruta, mock=True, resultados=tmp_path / "res")
    with sqlite3.connect(tmp_path / "res" / "prueba" / "corridas.db") as conn:
        [config_json] = conn.execute("SELECT config FROM simulations").fetchone()
    config = json.loads(config_json)
    assert config["regla"]["variante"] == "minima"
    assert config["settings"]["umbral_repeticion"] == 1.01
    assert config["perfil"]["modelos"]["agentes"] == "qwen2.5:3b"


async def test_sin_rumor_ni_gemela_las_columnas_quedan_vacias(tmp_path: Path) -> None:
    ruta = escribir(tmp_path / "def", escenarios=["minera_valle"], semillas=[1],
                    condiciones=[{"id": "a"}])  # fmt: skip
    await ejecutar(ruta, mock=True, resultados=tmp_path / "res")
    [fila] = filas(tmp_path / "res" / "prueba" / "corridas.csv")
    for columna in ("rumor_alcance", "rumor_profundidad", "gemela_run_id", "efecto_media_x_final"):
        assert fila[columna] == ""
    assert fila["entropia_final"] != ""


async def test_solo_listar_no_ejecuta(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ruta = escribir(tmp_path / "def")
    assert await ejecutar(ruta, mock=True, solo_listar=True, resultados=tmp_path / "res") == 0
    assert "8 por hacer" in capsys.readouterr().out
    assert not (tmp_path / "res" / "prueba" / "corridas.db").exists()


async def test_rehacer_borra_lo_anterior(tmp_path: Path) -> None:
    ruta = escribir(tmp_path / "def", escenarios=["minera_valle"], semillas=[1])
    await ejecutar(ruta, mock=True, resultados=tmp_path / "res")
    assert await ejecutar(ruta, mock=True, rehacer=True, resultados=tmp_path / "res") == 2


def test_experimentos_del_repo_son_validos() -> None:
    carpeta = INTERVENCIONES.parent
    definiciones = sorted(carpeta.glob("e*.yaml"))
    assert len(definiciones) == 15  # E1–E5 y E6–E10 en dos escenarios
    for ruta in definiciones:
        cargar_experimento(ruta)
