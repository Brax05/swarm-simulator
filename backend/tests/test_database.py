"""Pruebas de persistencia SQLite (WAL) y Repositorio (M7)."""

from __future__ import annotations

import asyncio
import re
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiosqlite
import pytest

from app.database import VERSION_ESQUEMA, Repositorio, nuevo_run_id
from app.schemas import (
    Accion,
    AgentAction,
    ErrorPayload,
    Origen,
    PerfilAgente,
    Postura,
)

PATRON_RUN_ID = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}_[0-9a-f]{4}$")


def _perfil(agent_id: str = "a01", nombre: str = "Junta Vecinal") -> PerfilAgente:
    return PerfilAgente(
        id=agent_id,
        nombre=nombre,
        rol="comunidad",
        objetivo="Proteger el agua del valle",
        descripcion="Organización vecinal de Villa Alborada",
        sesgo_inicial=-0.4,
        susceptibilidad=0.5,
        terquedad=0.3,
        apertura=1.0,
        influencia=0.6,
        temperatura=0.7,
        origen=Origen.EXTRAIDO,
    )


def _accion(ronda: int = 1, agent_id: str = "a01", texto: str = "Mensaje de prueba") -> AgentAction:
    return AgentAction(
        round=ronda,
        agent_id=agent_id,
        action=Accion.PUBLICAR,
        target_id=None,
        thought="Razonamiento breve",
        content=texto,
        old_stance=Postura.NEUTRAL,
        new_stance=Postura.ESCEPTICO,
        score=-0.2,
        declared_stance=Postura.ESCEPTICO,
    )


def _error(i: int) -> ErrorPayload:
    return ErrorPayload(
        code=f"E{i:03d}",
        message=f"Evento de prueba {i}",
        agent_id=None,
        recoverable=True,
    )


async def test_nuevo_run_id_cumple_formato() -> None:
    id_actual = nuevo_run_id()
    assert PATRON_RUN_ID.fullmatch(id_actual)

    fijo = datetime(2026, 11, 28, 10, 15, 3, tzinfo=UTC)
    id_fijo = nuevo_run_id(fijo)
    assert id_fijo.startswith("2026-11-28T10-15-03_")
    assert PATRON_RUN_ID.fullmatch(id_fijo)
    assert id_fijo != nuevo_run_id(fijo)


async def test_migrar_idempotente_y_wal_activo(tmp_path: Path) -> None:
    ruta = tmp_path / "subdir" / "sim.db"
    repo = await Repositorio.abrir(ruta)
    try:
        await repo.migrar()
        await repo.migrar()

        cursor_ver = await repo._conn.execute("SELECT version FROM schema_version")
        versiones = await cursor_ver.fetchall()
        await cursor_ver.close()
        assert versiones == [(VERSION_ESQUEMA,)]

        cursor_wal = await repo._conn.execute("PRAGMA journal_mode")
        modo = await cursor_wal.fetchone()
        await cursor_wal.close()
        assert modo is not None and str(modo[0]).lower() == "wal"
    finally:
        await repo.cerrar()


async def test_seq_consecutivo_500_concurrentes(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "concurrencia.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Escenario de prueba", 42, {"modelo": "qwen2.5:7b"})

        envolturas = await asyncio.gather(
            *(repo.anexar_evento(run_id, _error(i)) for i in range(500))
        )
        seqs = sorted(e.seq for e in envolturas)
        assert seqs == list(range(1, 501))
        assert await repo.ultimo_seq(run_id) == 500
    finally:
        await repo.cerrar()


async def test_dos_corridas_tienen_contadores_independientes(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "dos_corridas.db")
    try:
        r1 = nuevo_run_id()
        r2 = nuevo_run_id()
        await repo.crear_simulacion(r1, "Texto 1", 1, {})
        await repo.crear_simulacion(r2, "Texto 2", 2, {})

        e1 = await repo.anexar_evento(r1, _error(1))
        e2 = await repo.anexar_evento(r2, _error(2))
        e3 = await repo.anexar_evento(r1, _error(3))

        assert (e1.seq, e2.seq, e3.seq) == (1, 1, 2)
        assert await repo.ultimo_seq(r1) == 2
        assert await repo.ultimo_seq(r2) == 1
    finally:
        await repo.cerrar()


async def test_eventos_desde_y_corrida_inexistente(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "eventos.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Texto con tildes: Quillahue", 7, {})

        publicados = [
            await repo.anexar_evento(run_id, _accion(1, "a01", "Primera publicación ñ")),
            await repo.anexar_evento(run_id, _error(2)),
            await repo.anexar_evento(run_id, _accion(2, "a02", "Tercera publicación")),
            await repo.anexar_evento(run_id, _error(4)),
        ]

        desde_2 = [e async for e in repo.eventos_desde(run_id, seq_min=2)]
        assert [e.seq for e in desde_2] == [3, 4]
        assert desde_2 == publicados[2:]

        todos = [e async for e in repo.eventos_desde(run_id)]
        assert todos == publicados

        vacios = [e async for e in repo.eventos_desde("no-existe", seq_min=0)]
        assert vacios == []
        assert await repo.ultimo_seq("no-existe") == 0
    finally:
        await repo.cerrar()


async def test_reabrir_base_conserva_datos_y_continua_seq(tmp_path: Path) -> None:
    ruta = tmp_path / "reabrir.db"
    run_id = nuevo_run_id()

    repo1 = await Repositorio.abrir(ruta)
    try:
        await repo1.crear_simulacion(run_id, "Texto semilla", 99, {"rondas": 5})
        await repo1.guardar_agentes(run_id, [_perfil("a01"), _perfil("a02", "Minera Andalí")])
        await repo1.anexar_evento(run_id, _error(1))
        await repo1.anexar_evento(run_id, _error(2))
    finally:
        await repo1.cerrar()

    repo2 = await Repositorio.abrir(ruta)
    try:
        assert await repo2.ultimo_seq(run_id) == 2
        tercero = await repo2.anexar_evento(run_id, _error(3))
        assert tercero.seq == 3

        eventos = [e async for e in repo2.eventos_desde(run_id)]
        assert [e.seq for e in eventos] == [1, 2, 3]

        sim = await repo2.obtener_simulacion(run_id)
        assert sim is not None
        assert len(sim["agentes"]) == 2
    finally:
        await repo2.cerrar()


async def test_hash_eventos_estable_y_sensible_a_cambios(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "hash.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Texto", 10, {})
        await repo.anexar_evento(run_id, _accion(1, "a01", "Mensaje A"))
        await repo.anexar_evento(run_id, _error(2))

        h1 = await repo.hash_eventos(run_id)
        h2 = await repo.hash_eventos(run_id)
        assert h1 == h2
        assert len(h1) == 64

        await repo.anexar_evento(run_id, _error(3))
        h3 = await repo.hash_eventos(run_id)
        assert h3 != h1
    finally:
        await repo.cerrar()


async def test_simulaciones_crud_agentes_y_check_estado(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "sims.db")
    try:
        r1 = nuevo_run_id(datetime(2026, 11, 28, 10, 0, 0, tzinfo=UTC))
        r2 = nuevo_run_id(datetime(2026, 11, 28, 10, 0, 1, tzinfo=UTC))
        config_1 = {"perfil": "laptop-6gb", "regla": {"variante": "completa"}}

        await repo.crear_simulacion(r1, "Texto 1", 42, config_1)
        await repo.guardar_agentes(r1, [_perfil("a02", "Minera Andalí"), _perfil("a01")])
        await repo.anexar_evento(r1, _error(1))
        await repo.anexar_evento(r1, _error(2))
        await repo.actualizar_estado(r1, "completada")

        await repo.crear_simulacion(r2, "Texto 2", 7, {"perfil": "cpu"})
        await repo.anexar_evento(r2, _error(1))

        with pytest.raises(sqlite3.IntegrityError):
            await repo.actualizar_estado(r1, "estado_invalido")  # type: ignore[arg-type]

        listado = await repo.listar_simulaciones()
        assert [s["run_id"] for s in listado] == [r2, r1]
        assert listado[0]["eventos"] == 1
        assert listado[1]["eventos"] == 2
        assert listado[1]["estado"] == "completada"

        detalle = await repo.obtener_simulacion(r1)
        assert detalle is not None
        assert detalle["config"] == config_1
        assert detalle["estado"] == "completada"
        assert [a.id for a in detalle["agentes"]] == ["a01", "a02"]

        assert await repo.obtener_simulacion("inexistente") is None
    finally:
        await repo.cerrar()


async def test_metricas_globales_y_por_agente(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "metricas.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Texto", 1, {})

        await repo.guardar_metricas(
            run_id,
            ronda=1,
            filas=[
                (None, "entropia", 0.85),
                (None, "varianza", 0.22),
                ("a01", "puntaje", -0.35),
            ],
        )
        await repo.guardar_metricas(run_id, ronda=2, filas=[(None, "entropia", 0.72)])

        filas = await repo.metricas(run_id)
        assert len(filas) == 4
        assert filas[0] == {"ronda": 1, "agent_id": None, "nombre": "entropia", "valor": 0.85}
        assert {"ronda": 1, "agent_id": "a01", "nombre": "puntaje", "valor": -0.35} in filas
        assert filas[-1] == {"ronda": 2, "agent_id": None, "nombre": "entropia", "valor": 0.72}
    finally:
        await repo.cerrar()


async def test_si_insert_falla_el_seq_no_avanza(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = await Repositorio.abrir(tmp_path / "fallo_insert.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Texto", 1, {})
        e1 = await repo.anexar_evento(run_id, _error(1))
        assert e1.seq == 1

        # Fallo de integridad por clave foránea en corrida inexistente no crea contador avanzado.
        with pytest.raises(aiosqlite.IntegrityError):
            await repo.anexar_evento("corrida-inexistente", _error(99))

        # Fallo transitorio en INSERT sobre una corrida válida: el siguiente debe reutilizar seq=2.
        execute_real = repo._conn.execute
        fallo_pendiente = True

        async def execute_con_fallo(sql: str, parameters: Any = None) -> Any:
            nonlocal fallo_pendiente
            if fallo_pendiente and "INSERT INTO events" in sql:
                fallo_pendiente = False
                raise sqlite3.OperationalError("disco lleno simulado")
            return await execute_real(sql, parameters)

        monkeypatch.setattr(repo._conn, "execute", execute_con_fallo)

        with pytest.raises(sqlite3.OperationalError, match="disco lleno simulado"):
            await repo.anexar_evento(run_id, _error(2))

        e2 = await repo.anexar_evento(run_id, _error(2))
        assert e2.seq == 2
        assert await repo.ultimo_seq(run_id) == 2
    finally:
        await repo.cerrar()


async def test_rendimiento_10000_eventos_en_menos_de_5s(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "perf.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Texto rendimiento", 42, {})
        payload = _error(1)

        inicio = time.perf_counter()
        for _ in range(10_000):
            await repo.anexar_evento(run_id, payload)
        duracion = time.perf_counter() - inicio

        assert await repo.ultimo_seq(run_id) == 10_000
        assert duracion < 5.0, f"10 000 eventos tardaron {duracion:.3f} s (límite 5.0 s)"
    finally:
        await repo.cerrar()


async def test_si_el_commit_falla_no_queda_un_evento_huerfano(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El INSERT se ejecuta pero el commit falla: el evento no debe guardarse más tarde."""
    repo = await Repositorio.abrir(tmp_path / "fallo_commit.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Texto", 1, {})
        await repo.anexar_evento(run_id, _error(1))

        commit_real = repo._conn.commit
        fallo_pendiente = True

        async def commit_con_fallo() -> None:
            nonlocal fallo_pendiente
            if fallo_pendiente:
                fallo_pendiente = False
                raise sqlite3.OperationalError("commit interrumpido")
            await commit_real()

        monkeypatch.setattr(repo._conn, "commit", commit_con_fallo)
        with pytest.raises(sqlite3.OperationalError, match="commit interrumpido"):
            await repo.anexar_evento(run_id, _error(2))

        reintento = await repo.anexar_evento(run_id, _error(3))
        assert reintento.seq == 2
        eventos = [e async for e in repo.eventos_desde(run_id)]
        assert [e.seq for e in eventos] == [1, 2]
        assert eventos[1].payload == _error(3)  # el evento fallido no reapareció
    finally:
        await repo.cerrar()
