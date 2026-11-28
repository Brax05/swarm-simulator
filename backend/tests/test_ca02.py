"""Pruebas del script del gate de M9 (CA-02 y CA-04) con MockLLM."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from app.config import Settings
from app.database import Repositorio
from scripts.ca02 import (
    MARCA_FIN,
    MARCA_INICIO,
    NOMBRES,
    ResultadoCorrida,
    correr_una,
    reemplazar_seccion,
    seccion_markdown,
)


async def test_correr_una_con_mock_mide_ca02_y_ca04(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "ca02.db")
    try:
        r = await correr_una(2, 8, 4, Settings(mock=True), repo)
    finally:
        await repo.cerrar()
    assert r.escenario == NOMBRES[1] and r.semilla == 102
    assert r.estado == "completada" and r.turnos > 0
    assert r.fallos_llm == 0 and r.cumple_ca02
    assert r.evento_en_contexto_r4 == 1.0 and r.cumple_ca04
    assert set(r.distribucion_r2) == set(r.distribucion_r4) and len(r.distribucion_r2) == 4
    assert r.coherencia is not None and 0 <= r.coherencia <= 1
    assert r.coherencia_prompt is not None and 0 <= r.coherencia_prompt <= 1


def _resultado(**cambios: object) -> ResultadoCorrida:
    base = ResultadoCorrida(
        numero=1, escenario="minera_valle", semilla=101, run_id="r", estado="completada",
        turnos=100, llamadas_llm=100, reintentos_llm=2, fallos_llm=0, respaldos=0, repetidas=1,
        duracion_ronda_media_s=23.0, duracion_ronda_max_s=29.0, duracion_total_s=180.0,
        coherencia=0.6, coherencia_prompt=0.7, evento_en_contexto_r4=1.0, distribucion_r2={},
        distribucion_r4={},
    )  # fmt: skip
    return replace(base, **cambios)  # type: ignore[arg-type]


def test_seccion_informa_si_cumple() -> None:
    texto = seccion_markdown([_resultado(), _resultado(numero=2)], "qwen2.5:3b", "2026-11-28")
    assert texto.startswith(MARCA_INICIO) and texto.endswith(MARCA_FIN)
    assert "**CA-02:** ✔ cumple" in texto and "4 reintentos en 200 llamadas (2.0%)" in texto
    assert "**CA-04:** ✔ cumple" in texto and "media 23.0 s" in texto
    assert "60% (70%)" in texto and "70% contra la que el agente vio" in texto


def test_seccion_informa_si_no_cumple() -> None:
    fallida = _resultado(numero=2, fallos_llm=1, evento_en_contexto_r4=0.9)
    texto = seccion_markdown([_resultado(), fallida], "qwen2.5:3b", "2026-11-28")
    assert "**CA-02:** ✘ no cumple" in texto and "**CA-04:** ✘ no cumple" in texto
    assert "90% (mínimo)" in texto


def test_reemplazar_seccion_inserta_y_luego_reemplaza() -> None:
    doc = "# B\n\n### Simulación completa (M9)\n\nPor medir.\n\n### Otra\n"
    primera = reemplazar_seccion(doc, f"{MARCA_INICIO}\nviejo\n{MARCA_FIN}")
    segunda = reemplazar_seccion(primera, f"{MARCA_INICIO}\nnuevo\n{MARCA_FIN}")
    assert "Por medir." not in primera and "viejo" not in segunda and "nuevo" in segunda
    assert segunda.count(MARCA_INICIO) == 1 and "### Otra" in segunda


def test_cambio_de_posturas_por_el_evento() -> None:
    from scripts.ca02 import cambio_posturas

    antes = {"A_FAVOR": 0.4, "NEUTRAL": 0.3, "ESCEPTICO": 0.0, "EN_CONTRA": 0.3}
    despues = {"A_FAVOR": 0.2, "NEUTRAL": 0.2, "ESCEPTICO": 0.2, "EN_CONTRA": 0.4}
    texto = cambio_posturas([_resultado(distribucion_r2=antes, distribucion_r4=despues)])
    assert texto.endswith("A_FAVOR -20 pp, EN_CONTRA +10 pp, NEUTRAL -10 pp, ESCEPTICO +20 pp.")
    assert cambio_posturas([_resultado()]) == ""
