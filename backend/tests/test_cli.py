"""Pruebas de la CLI (M9): análisis de eventos, formato de progreso y corrida con MockLLM."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cli import (
    ErrorArgumento,
    eventos_programados,
    formatear,
    main,
    parsear_evento,
    resumen_metricas,
)
from app.schemas import Accion, AgentAction, Postura, crear_envoltura

ESCENARIO = Path(__file__).resolve().parents[1] / "escenarios" / "minera_valle.md"


def test_parsear_evento_admite_dos_puntos_en_el_texto() -> None:
    ronda, evento = parsear_evento("3:Se filtra: un informe ficticio:-0.6:0.8", 1)
    assert ronda == 3 and evento.id == "ev1"
    assert evento.texto == "Se filtra: un informe ficticio"
    assert (evento.direccion, evento.intensidad) == (-0.6, 0.8)


@pytest.mark.parametrize(
    "texto", ["sin formato", "x:texto:0:1", "0:texto:0:1", "2: :0:1", "2:texto:-2:0.5", "2:t:0:3"]
)
def test_parsear_evento_invalido(texto: str) -> None:
    with pytest.raises(ErrorArgumento):
        parsear_evento(texto, 1)


def test_eventos_programados_agrupa_por_ronda_con_ids_unicos() -> None:
    programados = eventos_programados(["3:uno:0.5:0.5", "2:dos:-1:1", "3:tres:0:0.2"])
    assert sorted(programados) == [2, 3]
    assert [e.id for e in programados[3]] == ["ev1", "ev3"]


def _accion(**cambios: object) -> AgentAction:
    base: dict[str, object] = {
        "round": 2, "agent_id": "a01", "action": Accion.RESPONDER, "target_id": "a02",
        "thought": "t", "content": "Texto  con\nespacios", "old_stance": Postura.NEUTRAL,
        "new_stance": Postura.EN_CONTRA, "score": -0.4, "declared_stance": Postura.EN_CONTRA,
    }  # fmt: skip
    return AgentAction.model_validate(base | cambios)


def test_formatear_accion_con_nombres_cambio_y_marcas() -> None:
    nombres = {"a01": "Asociación de Regantes", "a02": "Minera Andalí"}
    linea = formatear(crear_envoltura("r", 5, 0.0, _accion(fallback=True)), nombres)
    assert linea is not None
    assert "Asociación de Regantes" in linea and "RESPONDER → Minera Andalí" in linea
    assert "NEUTRAL → EN_CONTRA" in linea and "[respaldo]" in linea
    assert "«Texto con espacios»" in linea


def test_formatear_observar_sin_contenido_ni_cambio() -> None:
    accion = _accion(action=Accion.OBSERVAR, target_id=None, content="",
                     new_stance=Postura.NEUTRAL)  # fmt: skip
    linea = formatear(crear_envoltura("r", 5, 0.0, accion), {})
    assert linea is not None and "«" not in linea and "→" not in linea


def test_resumen_metricas_suma_por_ronda() -> None:
    filas = [
        {"ronda": r, "agent_id": None, "nombre": n, "valor": v}
        for r in (1, 2)
        for n, v in (("llamadas_llm", 10), ("reintentos_llm", 1), ("fallos_llm", 0),
                     ("fallbacks", 0), ("repetidas", 1), ("duracion_s", 20.0 * r))
    ] + [{"ronda": 1, "agent_id": "a01", "nombre": "puntaje", "valor": 0.3}]  # fmt: skip
    texto = resumen_metricas(filas)
    assert "Llamadas al LLM: 20" in texto and "reintentos 2 (10.0%)" in texto
    assert "media 30.0 s, máxima 40.0 s" in texto


def test_simular_listar_y_eventos_con_mock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SIM_DB_PATH", str(tmp_path / "cli.db"))
    codigo = main(["simular", "--escenario", str(ESCENARIO), "--agentes", "6", "--rondas", "2",
                   "--mock", "--evento", "2:Se filtra un informe ficticio:-0.6:0.8"])  # fmt: skip
    salida = capsys.readouterr().out
    assert codigo == 0
    assert "── Ronda 1" in salida and "── Ronda 2" in salida and "Informe:" in salida
    agentes = int(salida.split(" agentes,", 1)[0].rsplit(" ", 1)[1])
    assert f"Llamadas al LLM: {agentes * 2} " in salida  # un turno por agente y ronda
    run_id = salida.split("Corrida ", 1)[1].split(":", 1)[0]

    assert main(["listar"]) == 0
    assert run_id in capsys.readouterr().out

    assert main(["eventos", run_id, "--desde", "1"]) == 0
    lineas = capsys.readouterr().out.splitlines()
    assert lineas[0].startswith("#2 ") and any("── Ronda 2" in x for x in lineas)

    assert main(["eventos", run_id, "--json"]) == 0
    envolturas = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert [e["seq"] for e in envolturas] == list(range(1, len(envolturas) + 1))
    assert envolturas[0]["type"] == "SIMULATION_INIT" and envolturas[-1]["type"] == "FINAL_REPORT"

    assert main(["informe", run_id]) == 0
    texto = capsys.readouterr().out
    assert "Corrida de" in texto and "Informe: Distribución final tras 2 rondas" in texto
    assert "sin narrativa" not in texto and texto.rstrip().endswith("predicción.")
    assert main(["informe", run_id, "--json", "--narrativa"]) == 0
    datos = json.loads(capsys.readouterr().out)
    assert set(datos) == {"resumen", "informe"} and datos["resumen"]["run_id"] == run_id

    carpeta = tmp_path / "reporte"
    assert main(["informe", run_id, "--exportar", str(carpeta)]) == 0
    salida_export = capsys.readouterr().out
    assert "Hardware: perfil laptop-6gb" in salida_export
    nombres = {p.name for p in carpeta.iterdir()}
    assert {"informe.json", "posturas.png", "trayectorias.png"} <= nombres

    assert main(["informe", "no-existe"]) == 1
    assert main(["eventos", "no-existe"]) == 1


def test_evento_mal_formado_sale_con_codigo_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["simular", "--escenario", str(ESCENARIO), "--mock", "--evento", "malo"]) == 2
    assert "Evento inválido" in capsys.readouterr().err


FIXTURES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "pruebas" / "fixtures"


def test_importar_corrida_exportada_es_identica(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SIM_DB_PATH", str(tmp_path / "demo.db"))
    archivo = FIXTURES / "corrida_real_rumor.jsonl"
    assert main(["importar", str(archivo)]) == 0
    run_id = json.loads(archivo.read_text(encoding="utf-8").splitlines()[0])["run_id"]
    assert run_id in capsys.readouterr().out
    assert main(["eventos", run_id, "--json"]) == 0
    reexportado = capsys.readouterr().out.splitlines()
    originales = archivo.read_text(encoding="utf-8").splitlines()
    assert [json.loads(x) for x in reexportado] == [json.loads(x) for x in originales]
    assert main(["listar"]) == 0
    assert "completada" in capsys.readouterr().out
    assert main(["importar", str(archivo)]) == 1  # ya existe


@pytest.mark.parametrize(
    ("contenido", "mensaje"),
    [("", "vacío"), ("no es json", "línea 1"), ("__saltar__", "seq")],
)
def test_importar_rechaza_archivos_invalidos(
    tmp_path: Path, contenido: str, mensaje: str, capsys: pytest.CaptureFixture[str]
) -> None:
    if contenido == "__saltar__":  # falta el evento 2
        lineas = (FIXTURES / "corrida_real_rumor.jsonl").read_text(encoding="utf-8").splitlines()
        contenido = "\n".join([lineas[0], *lineas[2:]])
    ruta = tmp_path / "malo.jsonl"
    ruta.write_text(contenido, encoding="utf-8")
    assert main(["importar", str(ruta)]) == 2
    assert mensaje in capsys.readouterr().err
