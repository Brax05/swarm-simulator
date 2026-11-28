"""E2E del Replay (M13): una corrida real exportada se importa y se reproduce por el WebSocket,
igual que lo hace el frontend, y llega idéntica, evento por evento."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.cli import main as cli_main
from app.config import Settings
from app.main import crear_app
from app.schemas import ADAPTADOR_ENVOLTURA

FIXTURES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "pruebas" / "fixtures"


@pytest.mark.parametrize("fixture", ["corrida_real_minera.jsonl", "corrida_real_rumor.jsonl"])
def test_replay_de_una_corrida_real_llega_identica(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fixture: str
) -> None:
    monkeypatch.setattr("app.replay.ESPERA_MAXIMA_S", 0.0)  # sin esperas: no se prueba el ritmo
    base = tmp_path / "e2e.db"
    monkeypatch.setenv("SIM_DB_PATH", str(base))
    archivo = FIXTURES / fixture
    assert cli_main(["importar", str(archivo)]) == 0
    originales = [json.loads(linea) for linea in archivo.read_text(encoding="utf-8").splitlines()]
    run_id = originales[0]["run_id"]

    app = crear_app(Settings(db_path=base, mock=True))
    with TestClient(app) as cliente:
        assert cliente.get("/api/simulaciones").json()[0]["run_id"] == run_id
        with cliente.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps({"type": "REPLAY", "run_id": run_id, "velocidad": 10}))
            inicio = ws.receive_json()
            assert inicio["type"] == "REPLAY_STATUS" and inicio["payload"]["estado"] == "iniciado"
            recibidos = []
            while True:
                mensaje = ws.receive_json()
                if mensaje["type"] == "REPLAY_STATUS":
                    break
                recibidos.append(mensaje)
    final = {"estado": "terminado", "run_id": run_id, "eventos": len(originales)}
    assert mensaje["payload"] == final

    # Comparadas con el protocolo actual: una corrida anterior a M9B no trae los campos
    # opcionales nuevos (controlado, creencias), que el Replay envía con su valor por defecto.
    def normalizar(e: dict[str, object]) -> object:
        return ADAPTADOR_ENVOLTURA.validate_python(e)

    assert [normalizar(e) for e in recibidos] == [normalizar(e) for e in originales]
