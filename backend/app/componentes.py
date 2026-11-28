"""Componentes reales del motor: memoria (T-007), selección (T-007) y prompts (T-008).

`Simulacion` recibe sus colaboradores en `Componentes` para poder probarse con versiones
simples. Este módulo arma los de verdad y adapta la `Memoria` de T-007 a la interfaz
`MemoriaAgente` del motor.
"""

from __future__ import annotations

from app.memoria import EntradaMemoria, Memoria
from app.prompts_turno import construir_mensajes_turno
from app.schemas import Accion
from app.seleccion import seleccionar_mensajes
from app.simulator import Componentes

MAX_RESUMEN_MEMORIA = 600


class MemoriaMotor:
    """`Memoria` de T-007 con la interfaz `registrar` / `texto` que usa el motor.

    `implantar` y `copia` quedan disponibles para las intervenciones de M9B (implantes de
    memoria y corridas gemelas).
    """

    def __init__(self, n_literal: int, memoria: Memoria | None = None) -> None:
        self._memoria = memoria or Memoria(n_literal=n_literal, max_resumen=MAX_RESUMEN_MEMORIA)
        self._n_literal = n_literal

    def registrar(
        self, ronda: int, accion: Accion, contenido: str, objetivo_nombre: str | None
    ) -> None:
        self._memoria.agregar(EntradaMemoria(ronda, accion, contenido, objetivo_nombre))

    def implantar(
        self, ronda: int, accion: Accion, contenido: str, objetivo_nombre: str | None = None
    ) -> None:
        """Agrega un recuerdo falso, indistinguible de uno propio en `texto()` (README §5.6)."""
        self._memoria.agregar(
            EntradaMemoria(ronda, accion, contenido, objetivo_nombre, origen="implante")
        )

    def texto(self) -> str:
        return self._memoria.texto()

    @property
    def entradas(self) -> tuple[EntradaMemoria, ...]:
        return self._memoria.entradas

    def copia(self) -> MemoriaMotor:
        return MemoriaMotor(self._n_literal, self._memoria.copia())


def componentes_por_defecto() -> Componentes:
    return Componentes(
        crear_memoria=MemoriaMotor,
        seleccionar=seleccionar_mensajes,
        construir_prompt=construir_mensajes_turno,
    )
