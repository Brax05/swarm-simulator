"""Pruebas del análisis de experimentos (M14) con CSV sintéticos de resultado conocido."""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import pytest

from scripts.analizar_experimentos import (
    analizar,
    bootstrap,
    bootstrap_diferencia,
    delta_cliff,
    divergencias_previas_zona,
    efectos_gemela,
    formatear_p,
    identificador,
    leer_corridas,
    magnitud_cliff,
    reproducibilidad,
)

COLUMNAS = [
    "experimento", "condicion", "escenario", "semilla", "run_id", "estado", "duracion_s",
    "rondas_completadas", "final_A_FAVOR", "final_EN_CONTRA", "final_NEUTRAL", "final_ESCEPTICO",
    "entropia_final", "varianza_final", "bimodalidad_final", "homogeneizacion_media",
    "coherencia_media", "media_x_final", "llamadas_llm", "reintentos", "respaldos",
    "rumor_alcance", "rumor_adopcion_final", "rumor_profundidad", "gemela_run_id",
    "efecto_media_x_final", "efecto_distancia_final", "divergencia_previa",
    "ronda_primera_intervencion",
]  # fmt: skip


def fila(condicion: str, semilla: int = 1, **valores: Any) -> dict[str, Any]:
    base: dict[str, Any] = dict.fromkeys(COLUMNAS, "")
    base |= {"experimento": "x", "condicion": condicion, "escenario": "minera_valle",
             "semilla": semilla, "run_id": f"r{condicion}{semilla}", "estado": "completada",
             "final_A_FAVOR": 0.3, "final_EN_CONTRA": 0.3, "final_NEUTRAL": 0.4,
             "final_ESCEPTICO": 0.0, "entropia_final": 0.8, "varianza_final": 0.2,
             "media_x_final": 0.0}  # fmt: skip
    return base | valores


def escribir(carpeta: Path, filas: list[dict[str, Any]]) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    with (carpeta / "corridas.csv").open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS)
        escritor.writeheader()
        escritor.writerows(filas)
    return carpeta / "corridas.csv"


def test_delta_de_cliff_y_magnitud() -> None:
    assert delta_cliff([3, 4, 5], [1, 2]) == 1.0
    assert delta_cliff([1, 2], [3, 4, 5]) == -1.0
    assert delta_cliff([1, 2], [1, 2]) == 0.0
    assert math.isnan(delta_cliff([], [1]))
    assert [magnitud_cliff(d) for d in (0.1, 0.2, 0.4, 0.9)] == [
        "despreciable", "pequeño", "mediano", "grande"
    ]  # fmt: skip


def test_bootstrap_es_determinista_y_contiene_la_media() -> None:
    datos = [0.1, 0.2, 0.3, 0.4, 0.5]
    media, lo, hi = bootstrap(datos)
    assert media == pytest.approx(0.3) and lo <= media <= hi
    assert bootstrap(datos) == (media, lo, hi)
    assert all(math.isnan(v) for v in bootstrap([]))


def test_lectura_convierte_numeros_y_vacios(tmp_path: Path) -> None:
    ruta = escribir(tmp_path / "e", [fila("a", rumor_alcance="")])
    [leida] = leer_corridas(ruta)
    assert leida["entropia_final"] == 0.8 and leida["rumor_alcance"] is None
    assert leida["condicion"] == "a"


def test_reproducibilidad_ca06_y_dispersion_base() -> None:
    estables = [fila(f"rep{i}", final_A_FAVOR=0.30 + 0.01 * i, final_NEUTRAL=0.40 - 0.01 * i)
                for i in range(5)]  # fmt: skip
    r = reproducibilidad(estables)
    assert r.cumple_ca06 and r.n == 5 and 0 < r.dispersion_base < 0.1
    inestables = [fila("a", final_A_FAVOR=0.0, final_NEUTRAL=0.7),
                  fila("b", final_A_FAVOR=0.6, final_NEUTRAL=0.1)]  # fmt: skip
    assert not reproducibilidad(inestables).cumple_ca06


def test_reproducibilidad_por_zonas_ignora_el_vaiven_neutral_esceptico() -> None:
    # El caso de E4: el centro se reparte distinto entre NEUTRAL y ESCEPTICO, las zonas no.
    corridas = [fila("rep1", final_A_FAVOR=0.35, final_EN_CONTRA=0.3, final_NEUTRAL=0.35,
                     final_ESCEPTICO=0.0),
                fila("rep2", final_A_FAVOR=0.35, final_EN_CONTRA=0.3, final_NEUTRAL=0.05,
                     final_ESCEPTICO=0.30)]  # fmt: skip
    r = reproducibilidad(corridas)
    assert not r.cumple_ca06 and r.zonas_estables
    assert r.desviaciones_zona == pytest.approx({"a favor": 0.0, "centro": 0.0, "en contra": 0.0})
    assert r.dispersion_base == pytest.approx(0.0, abs=1e-9)
    assert r.dispersion_posturas > 0.3


def test_divergencia_previa_por_zonas_desde_rondas() -> None:
    def ronda(run_id: str, n: int, **d: float) -> dict[str, Any]:
        return {"run_id": run_id, "ronda": float(n), "A_FAVOR": 0.3, "EN_CONTRA": 0.3,
                "NEUTRAL": 0.4, "ESCEPTICO": 0.0} | d  # fmt: skip

    rondas = [
        ronda("r1", 1),
        ronda("g1", 1, NEUTRAL=0.1, ESCEPTICO=0.3),  # solo cambia el centro
        ronda("r1", 2),
        ronda("g1", 2, A_FAVOR=0.4, NEUTRAL=0.3),
        ronda("r1", 3, A_FAVOR=1.0, EN_CONTRA=0.0, NEUTRAL=0.0),
        ronda("g1", 3),  # ya intervino
    ]
    corrida = {"run_id": "r1", "gemela_run_id": "g1", "ronda_primera_intervencion": 3.0}
    sin_gemela = {"run_id": "r2", "gemela_run_id": None, "ronda_primera_intervencion": None}
    divergencias = divergencias_previas_zona([corrida, sin_gemela], rondas)
    assert set(divergencias) == {"r1"}
    assert 0.0 < divergencias["r1"] < 0.2  # solo cuenta la ronda 2: la 1 no difiere por zonas


def test_efectos_usan_la_divergencia_por_zonas_si_esta() -> None:
    filas = [fila("central", 1, run_id="r1", gemela_run_id="g1", efecto_media_x_final=0.1,
                  efecto_distancia_final=0.1, divergencia_previa=0.5)]  # fmt: skip
    [con_columna] = efectos_gemela(filas, dispersion_base=0.05)
    [con_zonas] = efectos_gemela(filas, dispersion_base=0.05, divergencias={"r1": 0.01})
    assert (con_columna.pares_excluidos, con_zonas.pares_excluidos) == (1, 0)


def test_efectos_excluyen_pares_con_divergencia_previa() -> None:
    filas = [
        fila("central", 1, gemela_run_id="g1", efecto_media_x_final=-0.30,
             efecto_distancia_final=0.20, divergencia_previa=0.01),
        fila("central", 2, gemela_run_id="g2", efecto_media_x_final=-0.20,
             efecto_distancia_final=0.10, divergencia_previa=0.02),
        fila("central", 3, gemela_run_id="g3", efecto_media_x_final=+0.90,
             efecto_distancia_final=0.90, divergencia_previa=0.50),
        fila("control", 1),
    ]  # fmt: skip
    [efecto] = efectos_gemela(filas, dispersion_base=0.05)
    assert (efecto.condicion, efecto.pares_validos, efecto.pares_excluidos) == ("central", 2, 1)
    assert efecto.media_x[0] == pytest.approx(-0.25)
    [sin_base] = efectos_gemela(filas, dispersion_base=None)
    assert sin_base.pares_excluidos == 0


def test_informe_completo(tmp_path: Path) -> None:
    resultados = tmp_path / "resultados"
    escribir(resultados / "e4_reproducibilidad",
             [fila(f"rep{i}", final_A_FAVOR=0.3 + 0.01 * i, final_NEUTRAL=0.4 - 0.01 * i)
              for i in range(5)])  # fmt: skip
    escribir(resultados / "e1_regla",
             [fila("completa", s, entropia_final=0.9 + s / 100, varianza_final=0.2)
              for s in range(5)]
             + [fila("minima", s, entropia_final=0.3 + s / 100, varianza_final=0.01)
                for s in range(5)]
             + [fila("minima", 9, estado="fallida")])  # fmt: skip
    escribir(
        resultados / "e8_minoria_minera_valle",
        [fila(f"fanaticos_{k}", final_A_FAVOR=0.1 * k) for k in (0, 1, 2, 6)],
    )
    escribir(resultados / "e10_correccion_minera_valle",
             [fila("sin_correccion", rumor_alcance=0.9, rumor_adopcion_final=0.6,
                   rumor_profundidad=2),
              fila("correccion_temprana", rumor_alcance=0.5, rumor_adopcion_final=0.1,
                   rumor_profundidad=1)])  # fmt: skip
    texto = analizar(resultados)
    assert "## e1_regla" in texto and "1 no completadas (excluidas)" in texto
    assert "δ de Cliff = +1.00 (grande)" in texto
    assert "**CA-06:** ✔ cumple" in texto and "**Dispersión base:**" in texto
    assert "**Por zonas (resultado principal, ADR-008):** estables" in texto
    assert "| rep0 | 30% | 40% (40% + 0%) | 30% |" in texto
    assert "| 6 | 30% | 60% ± 0 pp | 1 | 30% |" in texto
    assert "| correccion_temprana | 50% ± 0 pp (n=1) | 10% ± 0 pp (n=1)" in texto
    assert texto.index("## e10") < texto.index("## e1_regla") < texto.index("## e4")


def test_identificador_compara_el_experimento_exacto() -> None:
    assert identificador("e10_correccion_minera_valle") == "e10"
    assert identificador("e1_regla") == "e1"
    assert identificador("e4_reproducibilidad") == "e4"


def test_e10_no_recibe_el_bloque_de_e1(tmp_path: Path) -> None:
    # Regresión: `startswith("e1")` también coincidía con `e10_*` y dejaba "p = nan".
    resultados = tmp_path / "resultados"
    escribir(resultados / "e10_correccion_minera_valle",
             [fila("sin_correccion", s, rumor_alcance=0.9, rumor_adopcion_final=0.5)
              for s in (1, 2)]
             + [fila("correccion_temprana", s, rumor_alcance=0.9, rumor_adopcion_final=0.1)
                for s in (1, 2)])  # fmt: skip
    texto = analizar(resultados)
    assert "CA-09" not in texto and "nan" not in texto and "sin datos" not in texto
    assert "| correccion_temprana | 2 | 2 | +40 pp [+40, +40] |" in texto


def test_formato_de_p_valores() -> None:
    assert formatear_p(0.00004) == "p < 0,001"
    assert formatear_p(0.0024) == "p = 0,002"
    assert formatear_p(math.nan) == "p = — (sin datos)"


def test_bootstrap_de_diferencia_es_determinista() -> None:
    a, b = [0.5, 0.6, 0.7], [0.1, 0.2, 0.3]
    media, lo, hi = bootstrap_diferencia(a, b)
    assert media == pytest.approx(0.4) and lo <= media <= hi and lo > 0
    assert bootstrap_diferencia(a, b) == (media, lo, hi)
    assert all(math.isnan(v) for v in bootstrap_diferencia([], b))


def test_e8_compara_con_el_control(tmp_path: Path) -> None:
    resultados = tmp_path / "resultados"
    escribir(resultados / "e8_minoria_minera_valle",
             [fila(f"fanaticos_{k}", s, final_A_FAVOR=0.2 + 0.05 * k)
              for k in (0, 2, 6) for s in (1, 2)])  # fmt: skip
    texto = analizar(resultados)
    assert "| 6 | 30% | 50% ± 0 pp | 2 | 30% | +30 pp [+30, +30] (2 vs. 2) |" in texto
    assert "| 0 | 0% | 20% ± 0 pp | 2 | 0% | control |" in texto
    assert "Xie et al., 2011" in texto
