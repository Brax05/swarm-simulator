"""Pruebas del bus de eventos acoplado a persistencia (M7)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest

from app.bus import MOTIVO_CLIENTE_LENTO, BusEventos
from app.database import Repositorio, nuevo_run_id
from app.schemas import ErrorPayload


def _evento(i: int) -> ErrorPayload:
    return ErrorPayload(code=f"EV{i}", message=f"Mensaje {i}", recoverable=True)


async def test_dos_suscriptores_reciben_mismos_eventos_en_orden(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "bus_orden.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Escenario", 42, {})
        bus = BusEventos(repo)

        s1 = bus.suscribir()
        s2 = bus.suscribir()
        assert bus.suscriptores == 2

        publicados = [await bus.publicar(run_id, _evento(i)) for i in range(5)]

        recibidos_1 = [s1.cola.get_nowait() for _ in range(5)]
        recibidos_2 = [s2.cola.get_nowait() for _ in range(5)]

        assert recibidos_1 == publicados
        assert recibidos_2 == publicados
        assert [e.seq for e in recibidos_1] == [1, 2, 3, 4, 5]
    finally:
        await repo.cerrar()


async def test_evento_se_persiste_antes_de_llegar_a_la_cola(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "bus_persistencia.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Escenario", 1, {})
        bus = BusEventos(repo)
        sub = bus.suscribir()

        envoltura = await bus.publicar(run_id, _evento(1))
        recibido = await sub.cola.get()

        persistidos = [e async for e in repo.eventos_desde(run_id)]
        assert recibido == envoltura
        assert persistidos == [envoltura]
    finally:
        await repo.cerrar()


async def test_si_base_falla_no_se_reparte_nada(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = await Repositorio.abrir(tmp_path / "bus_fallo.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Escenario", 1, {})
        bus = BusEventos(repo)
        s1 = bus.suscribir()
        s2 = bus.suscribir()

        async def fallar(*_args: Any, **_kwargs: Any) -> Any:
            raise sqlite3.OperationalError("error de escritura")

        monkeypatch.setattr(repo, "anexar_evento", fallar)

        with pytest.raises(sqlite3.OperationalError, match="error de escritura"):
            await bus.publicar(run_id, _evento(1))

        assert s1.cola.empty()
        assert s2.cola.empty()
        assert await repo.ultimo_seq(run_id) == 0
    finally:
        await repo.cerrar()


async def test_cliente_lento_se_desconecta_y_otros_siguen_recibiendo(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "bus_lento.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Escenario", 1, {})
        bus = BusEventos(repo, tamano_cola=5)

        lento = bus.suscribir()
        rapido = bus.suscribir()
        recibidos_rapido = []

        for i in range(6):
            await bus.publicar(run_id, _evento(i))
            recibidos_rapido.append(rapido.cola.get_nowait())

        assert lento.cerrada.is_set()
        assert lento.motivo == MOTIVO_CLIENTE_LENTO
        assert lento.cola.qsize() == 5
        assert bus.suscriptores == 1

        assert not rapido.cerrada.is_set()
        assert [e.seq for e in recibidos_rapido] == [1, 2, 3, 4, 5, 6]
    finally:
        await repo.cerrar()


async def test_desuscribir_y_suscripcion_ya_cerrada(tmp_path: Path) -> None:
    repo = await Repositorio.abrir(tmp_path / "bus_desuscribir.db")
    try:
        run_id = nuevo_run_id()
        await repo.crear_simulacion(run_id, "Escenario", 1, {})
        bus = BusEventos(repo)

        s1 = bus.suscribir()
        s2 = bus.suscribir()
        assert bus.suscriptores == 2

        bus.desuscribir(s1)
        assert bus.suscriptores == 1

        s2.cerrada.set()
        await bus.publicar(run_id, _evento(1))

        assert s1.cola.empty()
        assert s2.cola.empty()
        assert bus.suscriptores == 0
    finally:
        await repo.cerrar()
