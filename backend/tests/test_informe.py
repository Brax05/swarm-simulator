"""Pruebas de exportación y carga del informe final con gráficos PNG (M11 / T-012)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pytest
from PIL import Image

from app.analyst import AVISO, AgenteResumen, ResumenCorrida
from app.informe import GRAFICOS, _recortar, _separar_alturas, cargar_exportado, exportar
from app.schemas import FinalReport, Postura, RoundSummary

RUTA_FIXTURE = Path("tests/fixtures/informe_real_minera.json")


def _cargar_fixture() -> tuple[ResumenCorrida, FinalReport]:
    bruto = json.loads(RUTA_FIXTURE.read_text(encoding="utf-8"))
    return (
        ResumenCorrida.model_validate(bruto["resumen"]),
        FinalReport.model_validate(bruto["informe"]),
    )


def test_exportar_fixture_crea_json_y_4_png_validos(tmp_path: Path) -> None:
    resumen, informe = _cargar_fixture()
    destino = tmp_path / "reportes" / resumen.run_id

    rutas = exportar(resumen, informe, destino)
    assert len(rutas) == 5
    assert [r.name for r in rutas] == ["informe.json", *GRAFICOS]

    for ruta_png in rutas[1:]:
        assert ruta_png.exists()
        assert ruta_png.stat().st_size > 10_000
        with Image.open(ruta_png) as img:
            assert img.format == "PNG"
            assert img.width > 1000


def test_ida_y_vuelta_y_aviso_en_nivel_superior(tmp_path: Path) -> None:
    resumen, informe = _cargar_fixture()
    destino = tmp_path / "salida"
    rutas = exportar(resumen, informe, destino)

    crudo = json.loads(rutas[0].read_text(encoding="utf-8"))
    assert crudo["version"] == 1
    assert crudo["aviso"] == informe.aviso
    assert crudo["graficos"] == list(GRAFICOS)

    resumen_leido, informe_leido = cargar_exportado(rutas[0])
    assert resumen_leido == resumen
    assert informe_leido == informe

    # También acepta pasar directamente la carpeta contenedora
    resumen_dir, informe_dir = cargar_exportado(destino)
    assert resumen_dir == resumen
    assert informe_dir == informe


def test_corrida_minima_una_ronda_sin_lideres_ni_homogeneizacion(tmp_path: Path) -> None:
    resumen_min = ResumenCorrida(
        run_id="2026-11-28T16-00-00_min1",
        semilla=1,
        rondas_totales=1,
        rondas_completadas=1,
        config={},
        agentes=[
            AgenteResumen(
                id="a01",
                nombre="Agente Uno",
                rol="comunidad",
                origen="extraido",
                puntaje_inicial=0.0,
                trayectoria=[0.1],
                postura_final=Postura.NEUTRAL,
                respuestas_recibidas=0,
                influencia_efectiva=0.0,
            ),
            AgenteResumen(
                id="a02",
                nombre="Agente Dos",
                rol="municipio",
                origen="extraido",
                puntaje_inicial=0.5,
                trayectoria=[0.5],
                postura_final=Postura.A_FAVOR,
                respuestas_recibidas=0,
                influencia_efectiva=0.0,
            ),
        ],
        distribucion_inicial={
            Postura.A_FAVOR: 0.5,
            Postura.NEUTRAL: 0.5,
            Postura.ESCEPTICO: 0.0,
            Postura.EN_CONTRA: 0.0,
        },
        rondas=[
            RoundSummary(
                round=1,
                distribucion={
                    Postura.A_FAVOR: 0.5,
                    Postura.NEUTRAL: 0.5,
                    Postura.ESCEPTICO: 0.0,
                    Postura.EN_CONTRA: 0.0,
                },
                entropia=0.5,
                varianza=0.04,
                bimodalidad=None,
                homogeneizacion=None,
                coherencia=1.0,
                duracion_s=2.0,
            )
        ],
        medias=[0.3],
        lideres=[],
        puntos_inflexion=[],
        efectos_eventos=[],
        consensos=[],
        intervenciones=[],
        rumores={},
        calidad={"turnos": 2.0},
    )
    informe_min = FinalReport(resumen="Corrida mínima.", aviso=AVISO)

    rutas = exportar(resumen_min, informe_min, tmp_path / "minima")
    assert all(r.exists() for r in rutas)


def test_figuras_matplotlib_se_cierran_siempre(tmp_path: Path) -> None:
    resumen, informe = _cargar_fixture()
    abiertas_antes = list(plt.get_fignums())
    exportar(resumen, informe, tmp_path / "cierre")
    abiertas_despues = list(plt.get_fignums())
    assert abiertas_despues == abiertas_antes


def test_cargar_exportado_rechaza_version_distinta_o_datos_invalidos(tmp_path: Path) -> None:
    resumen, informe = _cargar_fixture()
    exportar(resumen, informe, tmp_path / "valido")
    base = json.loads((tmp_path / "valido" / "informe.json").read_text(encoding="utf-8"))

    # Versión distinta de 1
    ruta_v2 = tmp_path / "v2.json"
    ruta_v2.write_text(json.dumps({**base, "version": 2}), encoding="utf-8")
    with pytest.raises(ValueError, match="Versión de informe incompatible"):
        cargar_exportado(ruta_v2)

    # Resumen inválido
    ruta_mal_resumen = tmp_path / "mal_resumen.json"
    ruta_mal_resumen.write_text(
        json.dumps({**base, "resumen": {"run_id": 123}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Datos de informe exportado inválidos"):
        cargar_exportado(ruta_mal_resumen)

    # JSON malformado, no-objeto y claves faltantes
    ruta_roto = tmp_path / "roto.json"
    ruta_roto.write_text("{malformado", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON malformado"):
        cargar_exportado(ruta_roto)

    ruta_lista = tmp_path / "lista.json"
    ruta_lista.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ValueError, match="objeto JSON"):
        cargar_exportado(ruta_lista)

    ruta_sin_claves = tmp_path / "sin_claves.json"
    ruta_sin_claves.write_text(json.dumps({"version": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="resumen"):
        cargar_exportado(ruta_sin_claves)


def test_helpers_recortar_y_separar_alturas() -> None:
    assert _recortar("Corto", 10) == "Corto"
    assert len(_recortar("Nombre extremadamente largo de organización", 15)) <= 15
    assert _separar_alturas([], 5.0, 0.0, 100.0) == []
    sep = _separar_alturas([95.0, 96.0], 8.0, 0.0, 98.0)
    assert sep[1] - sep[0] >= 7.9
