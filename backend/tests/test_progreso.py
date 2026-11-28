"""Pruebas del progreso de la batería con las definiciones reales y resultados sintéticos."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import pytest

from scripts.experimentos import COLUMNAS_CORRIDAS
from scripts.progreso import (
    EXPERIMENTOS,
    SEGUNDOS_POR_RONDA_INICIAL,
    barra,
    duracion,
    estado_bateria,
    informe,
    raiz_principal,
    ultimo_inicio_en_registro,
)

ORDEN = ("e1_regla", "e6_posicion_minera_valle")


def escribir_corridas(carpeta: Path, filas: list[dict[str, object]]) -> None:
    carpeta.mkdir(parents=True)
    with (carpeta / "corridas.csv").open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_CORRIDAS)
        escritor.writeheader()
        for f in filas:
            escritor.writerow({k: f.get(k, "") for k in COLUMNAS_CORRIDAS})


def test_sin_resultados_usa_la_estimacion_inicial(tmp_path: Path) -> None:
    estado = estado_bateria(ORDEN, EXPERIMENTOS, tmp_path)
    assert (estado.total, estado.hechas, estado.medido) == (27 + 6, 0, False)
    # E1: 27 corridas × 5 rondas; E6: 6 corridas × 8 rondas × 2 (cada una con su gemela).
    assert estado.segundos_restantes == pytest.approx((135 + 96) * SEGUNDOS_POR_RONDA_INICIAL)


def test_cuenta_las_hechas_y_mide_la_duracion_por_ronda(tmp_path: Path) -> None:
    base = {"experimento": "e1_regla", "escenario": "minera_valle", "duracion_s": 200,
            "rondas_completadas": 5}  # fmt: skip
    escribir_corridas(tmp_path / "e1_regla", [
        base | {"condicion": "completa", "semilla": 1, "estado": "completada"},
        base | {"condicion": "completa", "semilla": 2, "estado": "completada"},
        base | {"condicion": "minima", "semilla": 1, "estado": "fallida"},
    ])  # fmt: skip
    estado = estado_bateria(ORDEN, EXPERIMENTOS, tmp_path)
    e1 = estado.experimentos[0]
    assert (e1.hechas, e1.fallidas, e1.terminado) == (3, 1, False)
    assert estado.medido and estado.segundos_por_ronda == pytest.approx(40.0)  # 400 s / 10 rondas
    assert estado.segundos_restantes == pytest.approx((24 * 5 + 96) * 40.0)

    texto = informe(estado, datetime(2026, 11, 28, 22, 0), en_curso="e1_regla",
                    corrida_desde=datetime(2026, 11, 28, 21, 57))  # fmt: skip
    assert "3/33 corridas (9%)" in texto
    assert "Faltan ~2 h 24 min · terminaría ~dom 29 00:24 (40 s por ronda, medido)" in texto
    assert "Corrida actual en marcha hace 3 min" in texto
    assert "▶ en curso  (1 no completadas)" in texto


def test_avisa_si_la_bateria_se_detuvo(tmp_path: Path) -> None:
    estado = estado_bateria(ORDEN, EXPERIMENTOS, tmp_path)
    assert "no está corriendo" in informe(estado, datetime(2026, 11, 28), corriendo=False)


def test_registro_y_formatos(tmp_path: Path) -> None:
    registro = tmp_path / "bateria.log"
    registro.write_text(
        "=== 2026-11-28 18:44:57 · e1_regla\n[1/27] completa/minera_valle/1: completada\n"
        "=== 2026-11-28 20:51:02 · e5_sensibilidad\n",
        encoding="utf-8",
    )
    assert ultimo_inicio_en_registro(registro) == (
        "e5_sensibilidad",
        datetime(2026, 11, 28, 20, 51, 2),
    )
    assert ultimo_inicio_en_registro(tmp_path / "no_existe.log") is None
    assert barra(0.5, 10) == "█████░░░░░"
    assert (duracion(150), duracion(3 * 3600 + 300)) == ("2 min", "3 h 05 min")


def test_fuera_de_un_repositorio_usa_la_carpeta_dada(tmp_path: Path) -> None:
    assert raiz_principal(tmp_path) == tmp_path
