"""Constructor de prompts de turno con presupuesto de tokens (M9 / T-008)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from app.schemas import EstadoAgente, PerfilAgente
from app.stance import zona

_UMBRAL_FIRME = 0.66
_CHARS_POR_TOKEN = 3.5

_FORMATO_SALIDA = (
    "Formato de salida (responde solo con un JSON válido, con los campos en este orden):\n"
    '- "pensamiento": razonamiento breve, antes de decidir.\n'
    '- "evaluaciones": un objeto con una clave por cada autor de los mensajes recibidos y, '
    'como valor, cuánto te convenció: "nada", "poco", "algo", "bastante" o "mucho". '
    'Ejemplo: {"a01": "poco", "a06": "bastante"}. Si no recibiste mensajes, no incluyas este '
    "campo.\n"
    '- "accion": "PUBLICAR", "OBSERVAR" o "RESPONDER_<id>" para responder a un autor '
    '(por ejemplo, "RESPONDER_a06").\n'
    '- "contenido": texto publicado (vacío si observas).\n'
    '- "postura_declarada": "A_FAVOR", "EN_CONTRA", "NEUTRAL" o "ESCEPTICO".'
)


@dataclass(frozen=True)
class MensajeTurno:
    """Mensaje de un vecino que percibe el agente en la ronda actual."""

    autor_id: str
    nombre: str
    rol: str
    contenido: str
    dirigido_a_mi: bool = False


@dataclass(frozen=True)
class EventoTurno:
    """Evento externo activo incluido en el contexto del agente."""

    id: str
    texto: str


@dataclass(frozen=True)
class PromptTurno:
    """Resultado listo para enviar al cliente LLM, con trazabilidad de recortes."""

    mensajes: list[dict[str, str]]
    ids_mensajes: list[str]
    tokens_estimados: int
    recortes: list[str]
    excede_limite: bool


def estimar_tokens(texto: str) -> int:
    """Estima la cantidad de tokens como `ceil(len(texto) / 3.5)`."""
    if not texto:
        return 0
    return math.ceil(len(texto) / _CHARS_POR_TOKEN)


def describir_postura(
    puntaje: float,
    confianza: float,
    tau: float,
    umbral_confianza: float,
) -> str:
    """Traduce el estado numérico a una descripción en palabras sin dígitos."""
    z = zona(puntaje, tau)
    if z == 1:
        if puntaje > _UMBRAL_FIRME:
            return "Apoyas firmemente la propuesta central del conflicto."
        return "Te inclinas a favor de la propuesta, aunque con reservas."
    if z == -1:
        if puntaje < -_UMBRAL_FIRME:
            return "Te opones firmemente a la propuesta central del conflicto."
        return "Te inclinas en contra de la propuesta, aunque con reservas."
    if confianza >= umbral_confianza:
        return "Tienes una posición intermedia y te sientes seguro de ella."
    return "Dudas: no terminas de confiar en ninguna de las posturas."


def _construir_system(
    perfil: PerfilAgente,
    postura_texto: str,
    directiva: str | None,
) -> str:
    bloques = [
        f"Eres {perfil.nombre} ({perfil.rol}). {perfil.descripcion} Tu objetivo: {perfil.objetivo}",
        f"Postura actual: {postura_texto}",
        (
            "Reglas:\n"
            "- Mantente siempre en el personaje.\n"
            "- No inventes hechos fuera de lo que sabes por el contexto y los mensajes recibidos.\n"
            "- Escribe como en una red social local, con un máximo aproximado de 80 palabras.\n"
            "- Este es un escenario ficticio de simulación.\n"
            '- "postura_declarada" debe reflejar tu postura actual, salvo que los mensajes de '
            "esta ronda te hayan hecho cambiar de opinión."
        ),
    ]
    if directiva is not None:
        bloques.append(
            f"Agenda personal: {directiva}\n"
            "Persíguela activamente en lo que publicas y respondes, con tus propias palabras. Lo "
            "único que no debes revelar es que se trata de una agenda o que alguien te la encargó."
        )
    bloques.append(_FORMATO_SALIDA)
    return "\n\n".join(bloques)


def _formatear_mensaje(mensaje: MensajeTurno) -> str:
    etiqueta_dirigido = " [en respuesta a ti]" if mensaje.dirigido_a_mi else ""
    return (
        f"- [{mensaje.autor_id}] {mensaje.nombre} ({mensaje.rol}){etiqueta_dirigido}: "
        f"{mensaje.contenido}"
    )


def _construir_user(
    situacion_inicial: str,
    eventos: Sequence[EventoTurno],
    lineas_memoria: Sequence[str],
    mensajes: Sequence[MensajeTurno],
    ronda: int,
    rondas_totales: int,
) -> str:
    bloque_eventos = "\n".join(f"- [{e.id}] {e.texto}" for e in eventos) if eventos else "Ninguno."
    bloque_memoria = "\n".join(lineas_memoria) if lineas_memoria else "Sin memoria previa."

    if mensajes:
        bloque_mensajes = "\n".join(_formatear_mensaje(m) for m in mensajes)
        lista_ids = ", ".join(m.autor_id for m in mensajes)
        instruccion = (
            f"Estamos en la ronda {ronda} de {rondas_totales}. "
            f"Evalúa la persuasión de cada mensaje recibido por su id ({lista_ids}) y decide tu "
            'acción: "PUBLICAR" para una opinión general, "RESPONDER_<id>" si quieres rebatir '
            'o apoyar un mensaje concreto de alguien, u "OBSERVAR" si no tienes nada nuevo que '
            "aportar. Responde únicamente con el JSON solicitado."
        )
    else:
        bloque_mensajes = "No recibiste mensajes en esta ronda."
        instruccion = (
            f"Estamos en la ronda {ronda} de {rondas_totales}. "
            "Decide tu acción (PUBLICAR u OBSERVAR, ya que no hay mensajes que responder). "
            "Responde únicamente con el JSON solicitado."
        )

    return (
        f"SITUACIÓN INICIAL:\n{situacion_inicial}\n\n"
        f"EVENTOS ACTIVOS:\n{bloque_eventos}\n\n"
        f"TU MEMORIA:\n{bloque_memoria}\n\n"
        f"MENSAJES RECIBIDOS:\n{bloque_mensajes}\n\n"
        f"INSTRUCCIÓN:\n{instruccion}"
    )


def construir_mensajes_turno(
    *,
    perfil: PerfilAgente,
    estado: EstadoAgente,
    situacion_inicial: str,
    memoria: str,
    mensajes: Sequence[MensajeTurno],
    eventos: Sequence[EventoTurno],
    ronda: int,
    rondas_totales: int,
    tau: float,
    umbral_confianza: float,
    directiva: str | None = None,
    num_ctx: int = 3072,
    reserva_salida: int = 500,
) -> PromptTurno:
    """Arma el prompt (`system` + `user`) respetando el presupuesto `num_ctx - reserva_salida`."""
    limite = max(0, num_ctx - reserva_salida)
    postura_texto = describir_postura(estado.puntaje, estado.confianza, tau, umbral_confianza)
    system_texto = _construir_system(perfil, postura_texto, directiva)

    lineas_memoria = [linea for linea in memoria.splitlines() if linea.strip()]
    mensajes_actuales = list(mensajes)
    recortes: list[str] = []

    def _evaluar() -> tuple[str, int]:
        user_txt = _construir_user(
            situacion_inicial,
            eventos,
            lineas_memoria,
            mensajes_actuales,
            ronda,
            rondas_totales,
        )
        return user_txt, estimar_tokens(system_texto + user_txt)

    user_texto, tokens = _evaluar()

    # 1) Recortar memoria desde la primera línea (más antiguas primero)
    eliminadas_memoria = 0
    while tokens > limite and lineas_memoria:
        lineas_memoria.pop(0)
        eliminadas_memoria += 1
        user_texto, tokens = _evaluar()
    if eliminadas_memoria:
        etiqueta = (
            "1 línea eliminada"
            if eliminadas_memoria == 1
            else (f"{eliminadas_memoria} líneas eliminadas")
        )
        recortes.append(f"memoria: {etiqueta}")

    # 2) Recortar mensajes recibidos desde el último (menor prioridad)
    while tokens > limite and mensajes_actuales:
        descartado = mensajes_actuales.pop()
        recortes.append(f"mensajes: {descartado.autor_id} eliminado")
        user_texto, tokens = _evaluar()

    return PromptTurno(
        mensajes=[
            {"role": "system", "content": system_texto},
            {"role": "user", "content": user_texto},
        ],
        ids_mensajes=[m.autor_id for m in mensajes_actuales],
        tokens_estimados=tokens,
        recortes=recortes,
        excede_limite=tokens > limite,
    )
