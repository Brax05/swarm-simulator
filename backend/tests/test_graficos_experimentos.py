"""Pruebas de generación de gráficos comparativos de experimentos (M14 / T-015)."""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest

from scripts.graficos_experimentos import (
    ErrorDatosCSV,
    calcular_trayectorias,
    cargar_experimento,
    generar_todos,
    main,
)

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "graficos_experimentos"


def _copiar_fixture_experimento(destino_resultados: Path, nombre: str = "exp_ejemplo") -> Path:
    carpeta = destino_resultados / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    shutil.copy2(FIXTURE_DIR / "corridas.csv", carpeta / "corridas.csv")
    shutil.copy2(FIXTURE_DIR / "rondas.csv", carpeta / "rondas.csv")
    return carpeta


def test_excluye_corridas_no_completadas_en_ambos_csv(tmp_path: Path) -> None:
    """Prueba 1: excluye corridas no completadas (y sus gemelas) en corridas.csv y rondas.csv."""
    carpeta = _copiar_fixture_experimento(tmp_path / "resultados")
    datos = cargar_experimento(carpeta)

    assert datos.n_completadas == 6
    assert "n = 6 corridas completadas" in datos.pie_cajas
    assert "n = 6 corridas completadas" in datos.pie_trayectorias

    run_ids_corridas = {c.run_id for c in datos.corridas}
    assert "ci_fallida" not in run_ids_corridas
    assert run_ids_corridas == {"ci_1", "ci_2", "ci_3", "ct_1", "ct_2", "ct_3"}

    run_ids_rondas = {r.run_id for r in datos.rondas}
    assert "ci_fallida" not in run_ids_rondas
    assert "gem_fallida" not in run_ids_rondas
    # 3 intervenidas * 3 rondas + 3 gemelas * 3 rondas + 3 control * 3 rondas = 27 filas
    assert len(datos.rondas) == 27


def test_genera_ambas_figuras_con_firma_png(tmp_path: Path) -> None:
    """Prueba 2: genera los dos archivos PNG válidos con cabecera \\x89PNG."""
    resultados = tmp_path / "resultados"
    salida = tmp_path / "salida"
    _copiar_fixture_experimento(resultados, "mi_experimento")

    codigo = main(["--resultados", str(resultados), "--salida", str(salida)])
    assert codigo == 0

    archivos = sorted(salida.iterdir())
    assert len(archivos) == 2
    for archivo in archivos:
        contenido = archivo.read_bytes()
        assert contenido.startswith(b"\x89PNG")
        assert len(contenido) > 5_000


@pytest.mark.parametrize(
    ("archivo_objetivo", "columna_eliminada"),
    [
        ("corridas.csv", "varianza_final"),
        ("rondas.csv", "ESCEPTICO"),
    ],
)
def test_columna_faltante_produce_error_con_nombre_de_columna_y_archivo(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    archivo_objetivo: str,
    columna_eliminada: str,
) -> None:
    """Prueba 3: si falta una columna obligatoria, informa columna y archivo sin trazas."""
    resultados = tmp_path / "resultados"
    salida = tmp_path / "salida"
    carpeta = _copiar_fixture_experimento(resultados)
    ruta_csv = carpeta / archivo_objetivo

    with ruta_csv.open(encoding="utf-8", newline="") as f_in:
        lector = csv.DictReader(f_in)
        assert lector.fieldnames is not None
        nuevas_cols = [c for c in lector.fieldnames if c != columna_eliminada]
        filas = [{k: v for k, v in fila.items() if k != columna_eliminada} for fila in lector]

    with ruta_csv.open("w", encoding="utf-8", newline="") as f_out:
        escritor = csv.DictWriter(f_out, fieldnames=nuevas_cols)
        escritor.writeheader()
        escritor.writerows(filas)

    with pytest.raises(ErrorDatosCSV) as info_exc:
        cargar_experimento(carpeta)
    assert columna_eliminada in str(info_exc.value)
    assert archivo_objetivo in str(info_exc.value)

    codigo = main(["--resultados", str(resultados), "--salida", str(salida)])
    capturado = capsys.readouterr()
    assert codigo == 1
    assert columna_eliminada in capturado.err
    assert archivo_objetivo in capturado.err
    assert "Traceback" not in capturado.err


def test_trayectorias_calcula_media_por_ronda_exacta_en_condicion_sin_gemela(
    tmp_path: Path,
) -> None:
    """Prueba 4: media y desviación por ronda coinciden con el cálculo manual del fixture."""
    carpeta = _copiar_fixture_experimento(tmp_path / "resultados")
    datos = cargar_experimento(carpeta)
    trayectorias = calcular_trayectorias(datos.rondas, datos.condiciones)

    serie_control_a_favor = trayectorias["control"].intervenidas["A_FAVOR"]
    assert serie_control_a_favor.rondas == [1, 2, 3]
    assert serie_control_a_favor.medias == pytest.approx([0.30, 0.35, 0.40])
    assert serie_control_a_favor.desviaciones == pytest.approx([0.10, 0.10, 0.10])
    assert trayectorias["control"].gemelas is None


def test_nombres_de_archivos_de_salida(tmp_path: Path) -> None:
    """Prueba 5: los archivos generados se llaman <experimento>-cajas.png y -trayectorias.png."""
    resultados = tmp_path / "resultados"
    salida = tmp_path / "img"
    _copiar_fixture_experimento(resultados, "e6_posicion_ejemplo")

    generados = generar_todos(resultados, salida)
    nombres = [p.name for p in generados]
    assert nombres == [
        "e6_posicion_ejemplo-cajas.png",
        "e6_posicion_ejemplo-trayectorias.png",
    ]
    assert sorted(p.name for p in salida.iterdir()) == sorted(nombres)


def test_gemelas_no_se_mezclan_con_corridas_intervenidas(tmp_path: Path) -> None:
    """Prueba 6: intervenidas (es_gemela=0) y gemelas (es_gemela=1) se promedian por separado."""
    carpeta = _copiar_fixture_experimento(tmp_path / "resultados")
    datos = cargar_experimento(carpeta)
    trayectorias = calcular_trayectorias(datos.rondas, datos.condiciones)

    cond_gemela = trayectorias["con_intervencion"]
    assert cond_gemela.gemelas is not None

    # Intervenidas (ci_1, ci_2, ci_3): medias en r1..r3 -> 0.40, 0.60, 0.70
    assert cond_gemela.intervenidas["A_FAVOR"].rondas == [1, 2, 3]
    assert cond_gemela.intervenidas["A_FAVOR"].medias == pytest.approx([0.40, 0.60, 0.70])
    assert cond_gemela.intervenidas["A_FAVOR"].desviaciones == pytest.approx([0.10, 0.10, 0.10])

    # Gemelas (gem_1, gem_2, gem_3): medias en r1..r3 -> 0.40, 0.30, 0.20
    assert cond_gemela.gemelas["A_FAVOR"].rondas == [1, 2, 3]
    assert cond_gemela.gemelas["A_FAVOR"].medias == pytest.approx([0.40, 0.30, 0.20])
    assert cond_gemela.gemelas["A_FAVOR"].desviaciones == pytest.approx([0.10, 0.10, 0.10])
