"""Pruebas de la API: REST, WebSocket, Replay y reconexión (M10)."""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession

from app.config import Settings, cargar_perfil
from app.llm_mock import MockLLM
from app.main import crear_app
from app.replay import ESPERA_MAXIMA_S, espera_entre, reproducir
from app.schemas import ADAPTADOR_ENVOLTURA
from tests.test_simulator import TEXTO, componentes, guion_base

PERFIL = cargar_perfil("laptop-6gb")


def inicio(agentes: int = 10, rondas: int = 2, **extra: Any) -> str:
    datos = {"type": "START_SIMULATION", "texto_semilla": TEXTO, "agentes": agentes,
             "rondas": rondas, "semilla": 7} | extra  # fmt: skip
    return json.dumps(datos)


@pytest.fixture
def mock() -> MockLLM:
    return MockLLM(PERFIL, guion=guion_base())


@pytest.fixture
def cliente(tmp_path: Path, mock: MockLLM) -> Iterator[TestClient]:
    app = crear_app(
        Settings(db_path=tmp_path / "api.db", mock=True),
        cliente=mock,
        fabrica_componentes=componentes,
    )
    with TestClient(app) as c:
        yield c


def recibir_hasta(ws: WebSocketTestSession, tipo: str, limite: int = 500) -> list[dict[str, Any]]:
    """Mensajes recibidos hasta el primero del tipo indicado (incluido)."""
    mensajes = []
    for _ in range(limite):
        mensaje = ws.receive_json()
        mensajes.append(mensaje)
        if mensaje["type"] == tipo:
            return mensajes
    raise AssertionError(f"No llegó {tipo}")


def huella_guardada(eventos: list[dict[str, Any]]) -> str:
    """Mismo cálculo que Repositorio.hash_eventos, sobre envolturas recibidas por el socket."""
    datos = [[e["seq"], e["type"], e["ts"], e["payload"]] for e in eventos]
    return hashlib.sha256(
        json.dumps(datos, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


# ---------------------------------------------------------------------------
# REST
# ---------------------------------------------------------------------------


def test_salud_y_escenarios(cliente: TestClient) -> None:
    salud = cliente.get("/api/salud").json()
    assert salud["perfil"] == "laptop-6gb" and salud["max_agentes"] == 30
    assert "qwen2.5:7b" in salud["modelos"] and salud["simulacion_activa"] is None
    escenarios = cliente.get("/api/escenarios").json()
    assert {e["id"] for e in escenarios} >= {
        "minera_valle",
        "reforma_universidad",
        "huelga_reparto",
    }
    assert all(len(e["texto"]) > 200 and not e["texto"].startswith("#") for e in escenarios)


def test_simulacion_inexistente(cliente: TestClient) -> None:
    assert cliente.get("/api/simulaciones").json() == []
    assert cliente.get("/api/simulaciones/no-existe").status_code == 404


# ---------------------------------------------------------------------------
# WebSocket: flujo completo y contrato
# ---------------------------------------------------------------------------


def test_flujo_completo_por_websocket(cliente: TestClient) -> None:
    with cliente.websocket_connect("/ws") as ws:
        ws.send_text(inicio())
        mensajes = recibir_hasta(ws, "FINAL_REPORT")
    tipos = [m["type"] for m in mensajes]
    assert tipos[0] == "SIMULATION_INIT"
    assert tipos.count("AGENT_ACTION") == 20 and tipos.count("ROUND_SUMMARY") == 2
    seqs = [m["seq"] for m in mensajes]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs) and seqs[0] == 1
    for m in mensajes:  # contrato: todo mensaje valida como envoltura del protocolo
        ADAPTADOR_ENVOLTURA.validate_python(m)
    run_id = mensajes[0]["run_id"]
    detalle = cliente.get(f"/api/simulaciones/{run_id}").json()
    assert detalle["estado"] == "completada" and len(detalle["agentes"]) == 10
    assert detalle["metricas"]
    eventos = cliente.get(f"/api/simulaciones/{run_id}/eventos?desde=5").json()
    assert eventos[0]["seq"] == 6


@pytest.mark.parametrize(
    "texto,codigo",
    [
        ("no es json", "COMANDO_INVALIDO"),
        (json.dumps({"type": "BORRAR_TODO"}), "COMANDO_INVALIDO"),
        (json.dumps({"type": "PAUSE_RESUME", "pausar": True}), "SIN_SIMULACION"),
        (
            json.dumps(
                {"type": "INJECT_EVENT", "texto": "Algo pasa", "direccion": 0, "intensidad": 0.5}
            ),
            "SIN_SIMULACION",
        ),  # fmt: skip
        (inicio(agentes=31), "FUERA_DEL_PERFIL"),
    ],
)
def test_errores_de_comando_no_cierran_la_conexion(
    cliente: TestClient, texto: str, codigo: str
) -> None:
    with cliente.websocket_connect("/ws") as ws:
        ws.send_text(texto)
        error = ws.receive_json()
        assert error["type"] == "COMMAND_ERROR" and error["payload"]["code"] == codigo
        assert error["payload"]["recoverable"] is True
        ws.send_text("{}")  # la conexión sigue viva
        assert ws.receive_json()["type"] == "COMMAND_ERROR"


def test_segundo_inicio_mientras_hay_una_en_curso(tmp_path: Path) -> None:
    lento = MockLLM(PERFIL, guion=guion_base(), retardo=(0.01, 0.02))
    app = crear_app(Settings(db_path=tmp_path / "x.db", mock=True), cliente=lento,
                    fabrica_componentes=componentes)  # fmt: skip
    with TestClient(app) as c, c.websocket_connect("/ws") as ws:
        ws.send_text(inicio())
        assert ws.receive_json()["type"] == "SIMULATION_INIT"
        ws.send_text(inicio())
        mensajes = recibir_hasta(ws, "COMMAND_ERROR")
        assert mensajes[-1]["payload"]["code"] == "SIMULACION_EN_CURSO"
        recibir_hasta(ws, "FINAL_REPORT")


def test_componentes_no_disponibles(tmp_path: Path, mock: MockLLM) -> None:
    def sin_componentes() -> Any:
        raise ImportError("T-007 aún no integrada")

    app = crear_app(Settings(db_path=tmp_path / "y.db", mock=True), cliente=mock,
                    fabrica_componentes=sin_componentes)  # fmt: skip
    with TestClient(app) as c, c.websocket_connect("/ws") as ws:
        ws.send_text(inicio())
        error = ws.receive_json()
        assert error["payload"]["code"] == "COMPONENTES_NO_DISPONIBLES"


def test_pausa_e_inyeccion_durante_la_corrida(tmp_path: Path) -> None:
    lento = MockLLM(PERFIL, guion=guion_base(), retardo=(0.01, 0.02))
    app = crear_app(Settings(db_path=tmp_path / "p.db", mock=True), cliente=lento,
                    fabrica_componentes=componentes)  # fmt: skip
    with TestClient(app) as c, c.websocket_connect("/ws") as ws:
        ws.send_text(inicio(rondas=3))
        recibir_hasta(ws, "SIMULATION_INIT")
        ws.send_text(json.dumps({"type": "INJECT_EVENT", "texto": "Se filtra un informe",
                                 "direccion": -0.5, "intensidad": 0.7}))  # fmt: skip
        ws.send_text(json.dumps({"type": "PAUSE_RESUME", "pausar": True}))
        ws.send_text(json.dumps({"type": "PAUSE_RESUME", "pausar": False}))
        mensajes = recibir_hasta(ws, "FINAL_REPORT")
    acciones = [m["payload"] for m in mensajes if m["type"] == "AGENT_ACTION"]
    assert any("e1" in a["eventos_en_contexto"] for a in acciones)
    assert all("e1" in a["eventos_en_contexto"] for a in acciones if a["round"] == 3)


# ---------------------------------------------------------------------------
# Varios clientes, reconexión y Replay
# ---------------------------------------------------------------------------


def test_dos_clientes_reciben_lo_mismo(cliente: TestClient) -> None:
    with cliente.websocket_connect("/ws") as a, cliente.websocket_connect("/ws") as b:
        a.send_text(inicio())
        run_id = a.receive_json()["run_id"]
        # b se une a la corrida en curso desde el principio
        b.send_text(json.dumps({"type": "RESUME_FROM_SEQ", "run_id": run_id, "seq": 0}))
        recibidos_a = [{"seq": 1}] + recibir_hasta(a, "FINAL_REPORT")
        recibidos_b = recibir_hasta(b, "FINAL_REPORT")
    assert [m["seq"] for m in recibidos_a] == [m["seq"] for m in recibidos_b]


def test_cliente_no_unido_no_recibe_eventos_en_vivo(cliente: TestClient) -> None:
    with cliente.websocket_connect("/ws") as a, cliente.websocket_connect("/ws") as mirón:
        a.send_text(inicio())
        recibir_hasta(a, "FINAL_REPORT")
        mirón.send_text("{}")
        assert mirón.receive_json()["type"] == "COMMAND_ERROR"  # no tenía eventos pendientes


def test_reconexion_sin_huecos_ni_duplicados(tmp_path: Path) -> None:
    lento = MockLLM(PERFIL, guion=guion_base(), retardo=(0.005, 0.01))
    app = crear_app(Settings(db_path=tmp_path / "r.db", mock=True), cliente=lento,
                    fabrica_componentes=componentes)  # fmt: skip
    with TestClient(app) as c:
        with c.websocket_connect("/ws") as ws:
            ws.send_text(inicio(rondas=3))
            primeros = [ws.receive_json() for _ in range(12)]
        run_id, ultimo = primeros[0]["run_id"], primeros[-1]["seq"]
        with c.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps({"type": "RESUME_FROM_SEQ", "run_id": run_id, "seq": ultimo}))
            resto = recibir_hasta(ws, "FINAL_REPORT")
        total = c.get(f"/api/simulaciones/{run_id}/eventos").json()
    seqs = [m["seq"] for m in primeros + resto]
    assert seqs == list(range(1, len(total) + 1))  # sin huecos, duplicados ni desorden


def test_replay_identico_y_sin_llamar_al_llm(cliente: TestClient, mock: MockLLM) -> None:
    with cliente.websocket_connect("/ws") as ws:
        ws.send_text(inicio())
        originales = recibir_hasta(ws, "FINAL_REPORT")
    run_id = originales[0]["run_id"]
    llamadas_antes = len(mock.llamadas)

    with cliente.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"type": "REPLAY", "run_id": run_id, "velocidad": 10}))
        mensajes = recibir_hasta(ws, "REPLAY_STATUS")
        assert mensajes[0]["payload"]["estado"] == "iniciado"
        reproducidos = recibir_hasta(ws, "REPLAY_STATUS")

    fin = reproducidos.pop()
    assert fin["payload"] == {"estado": "terminado", "run_id": run_id, "eventos": len(originales)}
    assert len(mock.llamadas) == llamadas_antes  # CA-05: 0 llamadas al LLM
    assert reproducidos == originales
    assert huella_guardada(reproducidos) == huella_guardada(originales)


def test_replay_solo_llega_a_quien_lo_pide(cliente: TestClient) -> None:
    with cliente.websocket_connect("/ws") as ws:
        ws.send_text(inicio())
        run_id = recibir_hasta(ws, "FINAL_REPORT")[0]["run_id"]
    with cliente.websocket_connect("/ws") as pide, cliente.websocket_connect("/ws") as otro:
        pide.send_text(json.dumps({"type": "REPLAY", "run_id": run_id, "velocidad": 10}))
        recibir_hasta(pide, "REPLAY_STATUS")
        recibir_hasta(pide, "REPLAY_STATUS")
        otro.send_text("{}")  # si el replay le hubiera llegado, esto no sería lo primero
        assert otro.receive_json()["type"] == "COMMAND_ERROR"


# ---------------------------------------------------------------------------
# Replay: unidades
# ---------------------------------------------------------------------------


def test_espera_entre_eventos() -> None:
    assert espera_entre(None, 10.0, 1) == 0
    assert espera_entre(10.0, 11.0, 2) == pytest.approx(0.5)
    assert espera_entre(10.0, 100.0, 1) == ESPERA_MAXIMA_S
    assert espera_entre(10.0, 9.0, 1) == 0


async def test_reproducir_respeta_velocidad_y_tope(tmp_path: Path) -> None:
    from app.database import Repositorio
    from app.schemas import ErrorPayload

    repo = await Repositorio.abrir(tmp_path / "u.db")
    try:
        await repo.crear_simulacion("r1", "texto", 1, {})
        for i in range(3):
            await repo.anexar_evento(
                "r1", ErrorPayload(code=f"c{i}", message="m", recoverable=True)
            )
        enviados: list[str] = []
        esperas: list[float] = []

        async def enviar(texto: str) -> None:
            enviados.append(texto)

        async def dormir(s: float) -> None:
            esperas.append(s)

        await reproducir(repo, "r1", 2.0, enviar, dormir=dormir)
        tipos = [json.loads(t)["type"] for t in enviados]
        assert tipos == ["REPLAY_STATUS", "ERROR", "ERROR", "ERROR", "REPLAY_STATUS"]
        assert esperas[0] == 0 and all(0 <= e <= ESPERA_MAXIMA_S for e in esperas)
    finally:
        await repo.cerrar()


async def test_replay_cancelado_avisa(tmp_path: Path) -> None:
    import asyncio

    from app.database import Repositorio
    from app.schemas import ErrorPayload

    repo = await Repositorio.abrir(tmp_path / "c.db")
    try:
        await repo.crear_simulacion("r1", "texto", 1, {})
        for i in range(5):
            await repo.anexar_evento(
                "r1", ErrorPayload(code=f"c{i}", message="m", recoverable=True)
            )
        enviados: list[dict[str, Any]] = []

        async def enviar(texto: str) -> None:
            enviados.append(json.loads(texto))

        async def lento(_: float) -> None:
            await asyncio.sleep(0.05)

        tarea = asyncio.create_task(reproducir(repo, "r1", 1.0, enviar, dormir=lento))
        await asyncio.sleep(0.12)
        tarea.cancel()
        with pytest.raises(asyncio.CancelledError):
            await tarea
        assert enviados[-1]["payload"]["estado"] == "cancelado"
        assert 0 < enviados[-1]["payload"]["eventos"] < 5
    finally:
        await repo.cerrar()
