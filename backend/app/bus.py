"""Bus de eventos en memoria acoplado a la persistencia (M7)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from app.database import Repositorio
from app.schemas import Envoltura, Payload

TAMANO_COLA = 1000
MOTIVO_CLIENTE_LENTO = "cola llena: cliente lento"


@dataclass(eq=False)
class Suscripcion:
    """Canal individual de un consumidor conectado al bus de eventos."""

    cola: asyncio.Queue[Envoltura]
    cerrada: asyncio.Event = field(default_factory=asyncio.Event)
    motivo: str | None = None


class BusEventos:
    """Persiste cada evento antes de distribuirlo a las suscripciones activas."""

    def __init__(self, repositorio: Repositorio, tamano_cola: int = TAMANO_COLA) -> None:
        self._repositorio = repositorio
        self._tamano_cola = tamano_cola
        self._suscripciones: set[Suscripcion] = set()

    async def publicar(self, run_id: str, payload: Payload) -> Envoltura:
        """Persiste el evento y lo reparte sin bloquear a las suscripciones abiertas."""
        envoltura = await self._repositorio.anexar_evento(run_id, payload)
        for suscripcion in list(self._suscripciones):
            if suscripcion.cerrada.is_set():
                self._suscripciones.discard(suscripcion)
                continue
            try:
                suscripcion.cola.put_nowait(envoltura)
            except asyncio.QueueFull:
                suscripcion.motivo = MOTIVO_CLIENTE_LENTO
                suscripcion.cerrada.set()
                self._suscripciones.discard(suscripcion)
        return envoltura

    def suscribir(self) -> Suscripcion:
        """Crea y registra una nueva suscripción con cola acotada."""
        suscripcion = Suscripcion(cola=asyncio.Queue(maxsize=self._tamano_cola))
        self._suscripciones.add(suscripcion)
        return suscripcion

    def desuscribir(self, suscripcion: Suscripcion) -> None:
        """Elimina una suscripción del bus para que deje de recibir eventos."""
        self._suscripciones.discard(suscripcion)

    @property
    def suscriptores(self) -> int:
        """Número de suscripciones activas registradas en el bus."""
        return len(self._suscripciones)
