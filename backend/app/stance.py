"""Regla de opinión y discretización, como funciones puras (ARQUITECTURA §5.3–5.4).

Combina tres modelos clásicos de dinámica de opinión con la persuasión evaluada por el LLM:

- **Influencia ponderada (DeGroot):** el agente se mueve hacia la opinión de quienes le escriben.
- **Ancla al sesgo inicial (Friedkin-Johnsen):** vuelve parcialmente a su posición original, lo
  que evita que toda la población converja siempre al consenso.
- **Umbral de confianza (Hegselmann-Krause):** solo influyen opiniones a distancia ≤ `apertura`,
  lo que permite que se formen bandos.
- **Persuasión:** el LLM califica cada mensaje; un mensaje que no convence no presiona.

Sin I/O ni LLM: todo se puede probar de forma exhaustiva. Las variantes `minima` (DeGroot de la
v1.1) y `solo_prompt` existen para los experimentos de control (ARQUITECTURA §10).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.config import ParametrosRegla
from app.schemas import PerfilAgente, Postura

Zona = Literal[-1, 0, 1]

CENTRO_DE_ZONA: dict[Postura, float] = {
    Postura.A_FAVOR: 0.66,
    Postura.EN_CONTRA: -0.66,
    Postura.NEUTRAL: 0.0,
    Postura.ESCEPTICO: 0.0,
}
"""Hacia dónde mueve `solo_prompt` el puntaje según la postura que declara el LLM."""


@dataclass(frozen=True)
class MensajeRecibido:
    """Un mensaje que el agente recibió en la instantánea de la ronda."""

    autor_id: str
    x_autor: float
    """Puntaje del autor en la instantánea."""
    influencia_autor: float
    persuasion: float
    """En [0, 1], evaluada por el LLM (0 si faltó la evaluación)."""


@dataclass(frozen=True)
class EventoActivo:
    """Evento externo con intensidad que decae por ronda."""

    id: str
    direccion: float
    intensidad_inicial: float
    ronda_inicio: int


@dataclass(frozen=True)
class ResultadoRegla:
    """Desglose del cambio de opinión, para auditar cada turno."""

    x_nuevo: float
    delta: float
    """Ya acotado por `delta_max`."""
    presion: float
    ancla: float
    externo: float
    acotado: bool
    """True si `delta_max` recortó el cambio."""


def acotar(valor: float, minimo: float, maximo: float) -> float:
    return max(minimo, min(maximo, valor))


def intensidad(evento: EventoActivo, ronda: int, lam: float) -> float:
    """`I₀ · λ^(ronda − ronda_inicio)`; 0 antes de que empiece el evento."""
    if ronda < evento.ronda_inicio:
        return 0.0
    return evento.intensidad_inicial * lam ** (ronda - evento.ronda_inicio)


def calcular_presion(x_i: float, apertura_i: float, mensajes: Sequence[MensajeRecibido]) -> float:
    """Presión de los vecinos: promedio de `influencia · persuasión · (x_j − x_i)`.

    Los mensajes de autores a distancia mayor que `apertura_i` no presionan, pero cuentan en el
    denominador: ignorar a alguien no hace más influyentes a los demás. Sin mensajes, 0.
    """
    if not mensajes:
        return 0.0
    total = sum(
        m.influencia_autor * m.persuasion * (m.x_autor - x_i)
        for m in mensajes
        if abs(m.x_autor - x_i) <= apertura_i
    )
    return total / len(mensajes)


def calcular_externo(
    x_i: float,
    susceptibilidad_i: float,
    eventos: Sequence[EventoActivo],
    ronda: int,
    lam: float,
) -> float:
    """Empuje de los eventos activos hacia su dirección: `s · I_t · (d − x)`, sumado."""
    return sum(susceptibilidad_i * intensidad(e, ronda, lam) * (e.direccion - x_i) for e in eventos)


@dataclass(frozen=True)
class RumorCreido:
    """Un rumor que el agente cree (M9B): hacia dónde empuja y con cuánta fuerza."""

    direccion: float
    fuerza: float


def calcular_efecto_rumores(
    x_i: float, susceptibilidad_i: float, rumores: Sequence[RumorCreido]
) -> float:
    """Término de rumores de la regla (ARQUITECTURA §5.6): `s · Σ fuerza · (dirección − x)`.

    Se suma al delta antes de acotarlo por `delta_max`, igual que los eventos externos. Un
    rumor ya alineado con la opinión del agente (`dirección == x`) no lo mueve.
    """
    return susceptibilidad_i * sum(r.fuerza * (r.direccion - x_i) for r in rumores)


def _cerrar(
    x_i: float, bruto: float, presion: float, ancla: float, externo: float, delta_max: float
) -> ResultadoRegla:
    delta = acotar(bruto, -delta_max, delta_max)
    return ResultadoRegla(
        x_nuevo=acotar(x_i + delta, -1.0, 1.0),
        delta=delta,
        presion=presion,
        ancla=ancla,
        externo=externo,
        acotado=delta != bruto,
    )


def aplicar_regla(
    perfil: PerfilAgente,
    x_i: float,
    mensajes: Sequence[MensajeRecibido],
    eventos: Sequence[EventoActivo],
    ronda: int,
    params: ParametrosRegla,
    efecto_rumores: float = 0.0,
) -> ResultadoRegla:
    """Regla completa (ARQUITECTURA §5.3).

    `delta = s · presión + terquedad · (x⁰ − x) + externo + rumores`, acotado a ±`delta_max`.
    `efecto_rumores` lo calcula M9B; por defecto no hay.
    """
    presion = calcular_presion(x_i, perfil.apertura, mensajes)
    ancla = perfil.sesgo_inicial - x_i
    externo = calcular_externo(
        x_i, perfil.susceptibilidad, eventos, ronda, params.lambda_decaimiento
    )
    bruto = perfil.susceptibilidad * presion + perfil.terquedad * ancla + externo + efecto_rumores
    return _cerrar(x_i, bruto, presion, ancla, externo, params.delta_max)


def aplicar_regla_minima(
    perfil: PerfilAgente,
    x_i: float,
    mensajes: Sequence[MensajeRecibido],
    eventos: Sequence[EventoActivo],
    ronda: int,
    params: ParametrosRegla,
) -> ResultadoRegla:
    """Regla de la v1.1 (DeGroot), para el experimento de control.

    Sin persuasión, sin umbral de confianza y sin ancla: `delta = s · promedio(influencia ·
    (x_j − x_i)) + externo`. Los eventos se mantienen para comparar solo la regla.
    """
    presion = (
        sum(m.influencia_autor * (m.x_autor - x_i) for m in mensajes) / len(mensajes)
        if mensajes
        else 0.0
    )
    externo = calcular_externo(
        x_i, perfil.susceptibilidad, eventos, ronda, params.lambda_decaimiento
    )
    bruto = perfil.susceptibilidad * presion + externo
    return _cerrar(x_i, bruto, presion, 0.0, externo, params.delta_max)


def aplicar_solo_prompt(
    postura_declarada: Postura, x_i: float, params: ParametrosRegla
) -> ResultadoRegla:
    """Control "sin regla": el puntaje se mueve hacia la postura que declara el LLM.

    Los eventos solo influyen a través del prompt, como en un sistema sin regla en código.
    """
    bruto = CENTRO_DE_ZONA[postura_declarada] - x_i
    return _cerrar(x_i, bruto, 0.0, 0.0, 0.0, params.delta_max)


def actualizar_puntaje(
    perfil: PerfilAgente,
    x_i: float,
    mensajes: Sequence[MensajeRecibido],
    eventos: Sequence[EventoActivo],
    ronda: int,
    params: ParametrosRegla,
    postura_declarada: Postura,
    efecto_rumores: float = 0.0,
) -> ResultadoRegla:
    """Aplica la variante configurada en `params.variante`."""
    if params.variante == "minima":
        return aplicar_regla_minima(perfil, x_i, mensajes, eventos, ronda, params)
    if params.variante == "solo_prompt":
        return aplicar_solo_prompt(postura_declarada, x_i, params)
    return aplicar_regla(perfil, x_i, mensajes, eventos, ronda, params, efecto_rumores)


def zona(x: float, tau: float) -> Zona:
    """−1 (en contra), 0 (centro) o +1 (a favor) según el umbral τ."""
    if x > tau:
        return 1
    if x < -tau:
        return -1
    return 0


def actualizar_confianza(
    c: float, x_i: float, mensajes: Sequence[MensajeRecibido], gamma: float, tau: float
) -> float:
    """`c ← c + γ · (acuerdo − 0,5)`, acotado a [0, 1].

    `acuerdo` es la fracción de mensajes cuyo autor está en la misma zona que el agente
    (ARQUITECTURA §5.4; "misma zona" generaliza "mismo signo" y resuelve el caso x = 0).
    Sin mensajes, no cambia.
    """
    if not mensajes:
        return c
    propia = zona(x_i, tau)
    acuerdo = sum(zona(m.x_autor, tau) == propia for m in mensajes) / len(mensajes)
    return acotar(c + gamma * (acuerdo - 0.5), 0.0, 1.0)


def discretizar(x: float, c: float, tau: float, umbral_confianza: float = 0.5) -> Postura:
    """Postura discreta (ARQUITECTURA §5.4): fuera del centro según el signo; en el centro, NEUTRAL
    si la confianza alcanza el umbral y ESCEPTICO si no."""
    z = zona(x, tau)
    if z == 1:
        return Postura.A_FAVOR
    if z == -1:
        return Postura.EN_CONTRA
    return Postura.NEUTRAL if c >= umbral_confianza else Postura.ESCEPTICO
