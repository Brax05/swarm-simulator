"""Reproducción de corridas guardadas sin invocar al LLM (ARQUITECTURA §7, PLAN M10).

Lee el log de eventos de la corrida y lo reenvía **tal como está guardado** (mismas envolturas,
mismos `seq` y `ts`), respetando los intervalos originales divididos por la velocidad, con un
máximo de espera por evento. Se enmarca con `REPLAY_STATUS` (iniciado / terminado / cancelado).
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

from app.database import Repositorio
from app.schemas import ControlReplayStatus, ReplayStatusPayload

ESPERA_MAXIMA_S = 2.0

Enviar = Callable[[str], Awaitable[None]]


def espera_entre(ts_anterior: float | None, ts_actual: float, velocidad: float) -> float:
    """Segundos a esperar antes de reenviar un evento."""
    if ts_anterior is None:
        return 0.0
    return min(ESPERA_MAXIMA_S, max(0.0, (ts_actual - ts_anterior) / velocidad))


async def reproducir(
    repo: Repositorio,
    run_id: str,
    velocidad: float,
    enviar: Enviar,
    *,
    dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Reenvía la corrida `run_id` por `enviar`. Si se cancela, avisa con `cancelado`."""

    async def estado(nombre: str, eventos: int | None = None) -> None:
        payload = ReplayStatusPayload(estado=nombre, run_id=run_id, eventos=eventos)  # type: ignore[arg-type]
        await enviar(ControlReplayStatus(payload=payload).model_dump_json())

    await estado("iniciado")
    enviados = 0
    ts_anterior: float | None = None
    try:
        async for envoltura in repo.eventos_desde(run_id):
            await dormir(espera_entre(ts_anterior, envoltura.ts, velocidad))
            await enviar(envoltura.model_dump_json())
            ts_anterior = envoltura.ts
            enviados += 1
    except asyncio.CancelledError:
        with contextlib.suppress(Exception):  # la conexión pudo cerrarse
            await estado("cancelado", enviados)
        raise
    await estado("terminado", enviados)
