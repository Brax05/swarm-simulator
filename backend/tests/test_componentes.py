"""Pruebas de los componentes reales del motor (T-007 + T-008 conectados en M9)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.bus import BusEventos
from app.componentes import MemoriaMotor, componentes_por_defecto
from app.config import ParametrosRegla, Settings
from app.llm_mock import LlamadaMock, MockLLM
from app.schemas import Accion
from app.simulator import ConfigCorrida, Simulacion
from tests.test_simulator import (
    EXTRACCION,
    PERFIL,
    TEXTO,
    _cerrar_repositorios,  # noqa: F401 - fixture autouse: cierra los repositorios
    _evaluaciones_todas,
    abrir,
    eventos_de,
)


def test_memoria_motor_registra_y_es_indistinguible_del_implante() -> None:
    propia, implantada = MemoriaMotor(6), MemoriaMotor(6)
    propia.registrar(1, Accion.PUBLICAR, "Exigimos una auditoría del agua.", None)
    implantada.implantar(1, Accion.PUBLICAR, "Exigimos una auditoría del agua.")
    assert propia.texto() == implantada.texto()
    assert "auditoría del agua" in propia.texto()
    assert [e.origen for e in implantada.entradas] == ["implante"]


def test_memoria_motor_copia_es_independiente() -> None:
    original = MemoriaMotor(6)
    original.registrar(1, Accion.RESPONDER, "No estoy de acuerdo.", "Minera Andalí")
    gemela = original.copia()
    gemela.registrar(2, Accion.OBSERVAR, "", None)
    assert len(original.entradas) == 1 and len(gemela.entradas) == 2
    assert "respondiste a Minera Andalí" in original.texto()


def test_memoria_motor_comprime_lo_antiguo() -> None:
    memoria = MemoriaMotor(2)
    for ronda in range(1, 6):
        memoria.registrar(ronda, Accion.PUBLICAR, f"mensaje de la ronda {ronda}", None)
    lineas = memoria.texto().splitlines()
    assert lineas[0].startswith("Antes:") and len(lineas) == 3
    assert "Ronda 5" in lineas[-1]


def _turno_publica(llamada: LlamadaMock) -> dict[str, Any] | None:
    if llamada.rol == "extraccion":
        return EXTRACCION
    return {
        "pensamiento": "Pienso.",
        **_evaluaciones_todas(llamada, "algo"),
        "accion": "PUBLICAR",
        "contenido": f"Opinión con semilla {llamada.semilla}.",
        "postura_declarada": "NEUTRAL",
    }


async def test_simulacion_completa_con_componentes_reales(tmp_path: Path) -> None:
    mock = MockLLM(PERFIL, guion=_turno_publica)
    repo = await abrir(tmp_path / "real.db")
    sim = Simulacion(
        ConfigCorrida(TEXTO, 10, 3, 7, ParametrosRegla()),
        cliente=mock, bus=BusEventos(repo), repositorio=repo,
        settings=Settings(mock=True), perfil=PERFIL, componentes=componentes_por_defecto(),
    )  # fmt: skip
    await sim.ejecutar()
    tipos = [e.type for e in await eventos_de(repo, sim.run_id)]
    assert tipos.count("ROUND_SUMMARY") == 3 and tipos[-1] == "FINAL_REPORT"
    assert tipos.count("AGENT_ACTION") == 30

    turnos = mock.prompts_de("agentes")
    assert len(turnos) == 30
    # Ronda 1: sin memoria ni mensajes. Desde la ronda 2: memoria propia y mensajes de vecinos.
    assert all("Aún no has participado" in p and "No recibiste mensajes" in p for p in turnos[:10])
    posteriores = turnos[10:]
    assert all("Ronda 1: publicaste" in p for p in posteriores)
    assert all("MENSAJES RECIBIDOS:\n- [a" in p for p in posteriores)
    assert all("Estamos en la ronda" in p and "de 3." in p for p in turnos)
