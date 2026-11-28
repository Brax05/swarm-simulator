"""Memoria acotada de cada agente para la construcción de prompts (M9)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.schemas import Accion

_LIMITE_EXTRACTO = 80
_MENSAJE_VACIO = "Aún no has participado en la conversación."


@dataclass(frozen=True)
class EntradaMemoria:
    """Registro inmutable de una acción propia o implantada en la memoria del agente."""

    ronda: int
    accion: Accion
    contenido: str
    objetivo_nombre: str | None = None
    origen: Literal["propia", "implante"] = "propia"


def _verbo(entrada: EntradaMemoria) -> str:
    if entrada.accion is Accion.RESPONDER:
        return f"respondiste a {entrada.objetivo_nombre}"
    return "publicaste"


def _formatear_fragmento(entrada: EntradaMemoria) -> str:
    if entrada.accion is Accion.OBSERVAR:
        return f"R{entrada.ronda} observaste sin publicar"
    contenido = entrada.contenido
    extracto = (
        f"{contenido[:_LIMITE_EXTRACTO]}…" if len(contenido) > _LIMITE_EXTRACTO else contenido
    )
    return f"R{entrada.ronda} {_verbo(entrada)}: «{extracto}»"


def _formatear_literal(entrada: EntradaMemoria) -> str:
    if entrada.accion is Accion.OBSERVAR:
        return f"- Ronda {entrada.ronda}: observaste sin publicar"
    return f"- Ronda {entrada.ronda}: {_verbo(entrada)}: «{entrada.contenido}»"


def _construir_resumen(antiguas: list[EntradaMemoria], max_resumen: int) -> str:
    fragmentos = [_formatear_fragmento(e) for e in antiguas]
    linea = "Antes: " + "; ".join(fragmentos)
    if len(linea) <= max_resumen:
        return linea

    prefijo = "Antes: …; "
    while len(fragmentos) > 1 and len(prefijo + "; ".join(fragmentos)) > max_resumen:
        fragmentos.pop(0)

    candidata = prefijo + "; ".join(fragmentos)
    if len(candidata) <= max_resumen:
        return candidata
    return candidata[:max_resumen]


class Memoria:
    """Historial de acciones de un agente con compresión determinista de las más antiguas."""

    def __init__(self, n_literal: int = 6, max_resumen: int = 600) -> None:
        self._n_literal = n_literal
        self._max_resumen = max_resumen
        self._entradas: list[EntradaMemoria] = []

    def agregar(self, entrada: EntradaMemoria) -> None:
        """Agrega una entrada al historial."""
        self._entradas.append(entrada)

    @property
    def entradas(self) -> tuple[EntradaMemoria, ...]:
        """Tupla inmutable con las entradas registradas en orden de inserción."""
        return tuple(self._entradas)

    def texto(self) -> str:
        """Renderiza la memoria en segunda persona sin distinguir implantes de entradas propias."""
        if not self._entradas:
            return _MENSAJE_VACIO

        ordenadas = sorted(self._entradas, key=lambda e: e.ronda)
        if self._n_literal <= 0:
            antiguas = ordenadas
            recientes: list[EntradaMemoria] = []
        elif len(ordenadas) > self._n_literal:
            antiguas = ordenadas[: -self._n_literal]
            recientes = ordenadas[-self._n_literal :]
        else:
            antiguas = []
            recientes = ordenadas

        lineas: list[str] = []
        if antiguas:
            lineas.append(_construir_resumen(antiguas, self._max_resumen))
        lineas.extend(_formatear_literal(e) for e in recientes)
        return "\n".join(lineas)

    def copia(self) -> Memoria:
        """Devuelve una copia independiente para corridas gemelas."""
        clon = Memoria(n_literal=self._n_literal, max_resumen=self._max_resumen)
        clon._entradas = list(self._entradas)
        return clon
