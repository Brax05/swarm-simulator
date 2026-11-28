"""El generador de E6–E10 produce experimentos válidos y coherentes con el plan (M14)."""

from __future__ import annotations

from pathlib import Path

import yaml

from app.intervenciones import cargar_intervenciones
from app.schemas import CrearRumor, PublicacionGuionada
from scripts.generar_experimentos import ESCENARIOS, EXPERIMENTOS, generar


def test_genera_experimentos_validos(tmp_path: Path) -> None:
    escritos = generar(tmp_path)
    experimentos = sorted(tmp_path.glob("*.yaml"))
    assert len(experimentos) == len(EXPERIMENTOS) * len(ESCENARIOS)
    for ruta in experimentos:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
        assert datos["rondas"] == 8 and datos["agentes"] == 20
        for condicion in datos["condiciones"]:
            if "intervenciones" in condicion:
                cargar_intervenciones(tmp_path / condicion["intervenciones"])
    assert all(p.exists() for p in escritos)


def test_correccion_desmiente_y_el_rumor_es_del_escenario(tmp_path: Path) -> None:
    generar(tmp_path)
    for e in ESCENARIOS:
        base = tmp_path / "intervenciones" / "e10_correccion"
        temprana = cargar_intervenciones(base / f"{e.nombre}_correccion_temprana.yaml")
        [rumor] = [i.rumor for i in temprana if isinstance(i, CrearRumor)]
        assert rumor.texto == e.rumor and rumor.veracidad == "falso"
        desmentidos = [i for i in temprana if isinstance(i, PublicacionGuionada)
                       and i.actitud_rumor == "desmiente"]  # fmt: skip
        assert [(d.ronda, d.agente) for d in desmentidos] == [(3, "institucional")]
        tardia = cargar_intervenciones(base / f"{e.nombre}_correccion_tardia.yaml")
        assert any(isinstance(i, PublicacionGuionada) and i.actitud_rumor == "desmiente"
                   and i.ronda == 5 for i in tardia)  # fmt: skip


def test_minoria_comprometida_sin_gemela_y_con_control(tmp_path: Path) -> None:
    generar(tmp_path)
    datos = yaml.safe_load((tmp_path / "e8_minoria_minera_valle.yaml").read_text("utf-8"))
    assert datos["gemela"] is False and len(datos["semillas"]) == 2
    condiciones = {c["id"]: c for c in datos["condiciones"]}
    assert "intervenciones" not in condiciones["fanaticos_0"]
    seis = cargar_intervenciones(tmp_path / condiciones["fanaticos_6"]["intervenciones"])
    assert len(seis) == 6
