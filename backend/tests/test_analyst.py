"""Pruebas del analista (M11): resumen calculado, narrativa acotada e informe con aviso."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.analyst import (
    AVISO,
    LIMITACION_NARRATIVA,
    informe_final,
    modelo_narrativa,
    resumir,
    texto_resumen,
)
from app.bus import BusEventos
from app.componentes import componentes_por_defecto
from app.config import ParametrosRegla, Settings
from app.llm_mock import LlamadaMock, MockLLM
from app.schemas import ADAPTADOR_ENVOLTURA, Envoltura, FinalReport
from app.simulator import ConfigCorrida, EventoExterno, Simulacion
from tests.test_simulator import (
    EXTRACCION,
    PERFIL,
    TEXTO,
    _cerrar_repositorios,  # noqa: F401 - fixture autouse
    _evaluaciones_todas,
    abrir,
    eventos_de,
)

FIXTURE = (
    Path(__file__).resolve().parents[2] / "frontend/src/pruebas/fixtures/corrida_real_minera.jsonl"
)


def _real() -> list[Envoltura]:
    lineas = FIXTURE.read_text(encoding="utf-8").splitlines()
    return [e for e in map(ADAPTADOR_ENVOLTURA.validate_json, lineas) if e.type != "FINAL_REPORT"]


def _guion(analista: Any) -> Any:
    """Todos responden a a01 si lo recibieron y se dejan convencer "mucho" por él."""

    def guion(llamada: LlamadaMock) -> dict[str, Any] | None:
        if llamada.rol == "extraccion":
            return EXTRACCION
        if llamada.rol == "analista":
            return analista(llamada) if callable(analista) else analista
        acciones = llamada.esquema_json["properties"]["accion"]["enum"]
        responder = "RESPONDER_a01" in acciones
        evaluaciones = _evaluaciones_todas(llamada, "poco")
        if "evaluaciones" in evaluaciones and "a01" in evaluaciones["evaluaciones"]:
            evaluaciones["evaluaciones"]["a01"] = "mucho"
        return {
            "pensamiento": "p",
            **evaluaciones,
            "accion": "RESPONDER_a01" if responder else "PUBLICAR",
            "contenido": f"Texto {llamada.semilla}.",
            "postura_declarada": "NEUTRAL",
        }

    return guion


def _narrativa(llamada: LlamadaMock) -> dict[str, Any]:
    props = llamada.esquema_json["properties"]
    datos: dict[str, Any] = {"resumen": "La empresa concentró el debate.", "consensos": [],
                             "limitaciones": ["Pocas rondas."]}  # fmt: skip
    if "lideres" in props:
        datos["lideres"] = {i: f"Influyó {i}." for i in props["lideres"]["required"]}
    if "puntos_inflexion" in props:
        datos["puntos_inflexion"] = {k: "Cambió." for k in props["puntos_inflexion"]["required"]}
    return datos


async def _correr(tmp_path: Path, analista: Any) -> tuple[list[Envoltura], MockLLM]:
    mock = MockLLM(PERFIL, guion=_guion(analista))
    repo = await abrir(tmp_path / "a.db")
    evento = EventoExterno("ev1", "Un evento", -0.7, 0.9)
    config = ConfigCorrida(TEXTO, 8, 3, 4, ParametrosRegla(), eventos_programados={2: [evento]})
    sim = Simulacion(config, cliente=mock, bus=BusEventos(repo), repositorio=repo,
                     settings=Settings(mock=True), perfil=PERFIL,
                     componentes=componentes_por_defecto())  # fmt: skip
    await sim.ejecutar()
    return await eventos_de(repo, sim.run_id), mock


async def test_lider_evidente_y_narrativa_en_el_informe(tmp_path: Path) -> None:
    eventos, mock = await _correr(tmp_path, _narrativa)
    informe = eventos[-1].payload
    assert isinstance(informe, FinalReport) and informe.aviso == AVISO
    assert informe.lideres[0].agent_id == "a01"
    assert informe.lideres[0].motivo.startswith("Influyó a01. (")  # narrativa + cifras calculadas
    assert informe.resumen.startswith("La empresa concentró el debate. Distribución final")
    assert "Pocas rondas." in informe.limitaciones
    assert LIMITACION_NARRATIVA in informe.limitaciones
    assert [i.tipo for i in informe.intervenciones] == ["EVENTO_EXTERNO"]
    # El analista solo vio el resumen calculado, no el log
    [prompt] = mock.prompts_de("analista")
    assert "RESUMEN CALCULADO" in prompt and "Texto " not in prompt


async def test_si_el_analista_falla_el_informe_sale_igual(tmp_path: Path) -> None:
    eventos, mock = await _correr(tmp_path, {"no": "sirve"})
    informe = eventos[-1].payload
    assert isinstance(informe, FinalReport) and informe.aviso == AVISO
    assert len(mock.prompts_de("analista")) > 1  # reintentó antes de rendirse
    assert any("sin narrativa" in limitacion for limitacion in informe.limitaciones)
    assert informe.lideres and informe.resumen.startswith("Distribución final tras 3 rondas")


def test_resumen_de_la_corrida_real() -> None:
    r = resumir(_real())
    assert (len(r.agentes), r.rondas_completadas, r.calidad["turnos"]) == (20, 5, 100.0)
    assert r.lideres[0] == "a01"  # la empresa: la que más respuestas recibió
    assert r.agente("a01").respuestas_recibidas == max(a.respuestas_recibidas for a in r.agentes)
    assert r.puntos_inflexion[0].round == 3  # la ronda del evento
    assert all(len(a.trayectoria) == 5 for a in r.agentes)
    assert r.medias[2] < r.medias[1]  # el evento empujó en contra
    texto = texto_resumen(r)
    assert "Inflexión en la ronda 3" in texto and "Líder a01 (Minera Andalí" in texto


def test_narrativa_no_puede_inventar_agentes_ni_rondas() -> None:
    modelo = modelo_narrativa(["a01", "a03"], [3])
    base: dict[str, Any] = {"resumen": "r", "consensos": [], "limitaciones": ["l"],
            "lideres": {"a01": "x", "a03": "y"}, "puntos_inflexion": {"ronda_3": "z"}}  # fmt: skip
    modelo.model_validate(base)
    cambios: list[dict[str, Any]] = [
        {"lideres": {"a01": "x", "a03": "y", "a99": "inventado"}},
        {"lideres": {"a01": "x"}},
        {"puntos_inflexion": {"ronda_3": "z", "ronda_4": "inventada"}},
        {"limitaciones": []},
    ]
    for cambio in cambios:
        with pytest.raises(ValidationError):
            modelo.model_validate(base | cambio)
    sin_nada = modelo_narrativa([], [])
    assert set(sin_nada.model_json_schema()["properties"]) == {"resumen", "consensos",
                                                               "limitaciones"}  # fmt: skip


def test_informe_sin_narrativa_usa_lo_calculado() -> None:
    r = resumir(_real())
    informe = informe_final(r, None)
    assert informe.aviso == AVISO
    assert [lider.agent_id for lider in informe.lideres] == r.lideres
    assert informe.puntos_inflexion[0].descripcion.startswith("Mayor cambio")


def test_sin_narrativa_pedida_no_se_reporta_como_falla() -> None:
    r = resumir(_real())
    limitaciones = informe_final(r, None, narrativa_pedida=False).limitaciones
    assert not any("sin narrativa" in limitacion for limitacion in limitaciones)
