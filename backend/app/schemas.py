"""Esquemas Pydantic v2: dominio, extracción y protocolo WebSocket (ARQUITECTURA §5–§6).

Son los contratos compartidos del sistema: el resto de los módulos y el frontend dependen de
ellos (el frontend, a través de los tipos generados por `scripts/export_schema.py`).
"""

from __future__ import annotations

import copy
import math
import re
from collections.abc import Sequence
from enum import StrEnum
from typing import Annotated, Any, Literal, cast

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, create_model, model_validator

from app.config import ParametrosRegla, PerfilHardware

VERSION_PROTOCOLO: Literal[1] = 1
ID_AGENTE = r"^a\d{2,5}$"
ID_RUMOR = r"^[a-z][a-z0-9_]{0,19}$"
"""Un identificador válido: se usa como nombre de campo en el esquema de cada turno."""
"""Ids de agente: `a01` … `a99`, `a100` … (estables en el orden de los actores)."""

# ---------------------------------------------------------------------------
# Enumeraciones
# ---------------------------------------------------------------------------


class Postura(StrEnum):
    A_FAVOR = "A_FAVOR"
    EN_CONTRA = "EN_CONTRA"
    NEUTRAL = "NEUTRAL"
    ESCEPTICO = "ESCEPTICO"


class Accion(StrEnum):
    PUBLICAR = "PUBLICAR"
    RESPONDER = "RESPONDER"
    OBSERVAR = "OBSERVAR"


class Origen(StrEnum):
    EXTRAIDO = "extraido"
    INFERIDO = "inferido"


class TipoRelacion(StrEnum):
    ALIANZA = "alianza"
    CONFLICTO = "conflicto"
    DEPENDENCIA = "dependencia"
    INFORMACION = "informacion"
    JERARQUIA = "jerarquia"


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Inmutable(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ---------------------------------------------------------------------------
# Dominio (ARQUITECTURA §5.1)
# ---------------------------------------------------------------------------


class PerfilAgente(_Inmutable):
    id: str = Field(pattern=ID_AGENTE)
    nombre: str = Field(min_length=1, max_length=120)
    rol: str = Field(min_length=1, max_length=120)
    objetivo: str = Field(max_length=400)
    descripcion: str = Field(max_length=600)
    sesgo_inicial: float = Field(ge=-1, le=1)
    susceptibilidad: float = Field(ge=0, le=1)
    terquedad: float = Field(ge=0, le=1)
    apertura: float = Field(gt=0, le=2)
    influencia: float = Field(ge=0, le=1)
    temperatura: float = Field(ge=0.1, le=1.5)
    origen: Origen


class EstadoAgente(_Estricto):
    puntaje: float = Field(ge=-1, le=1)
    confianza: float = Field(ge=0, le=1)
    postura: Postura


class NivelPersuasion(StrEnum):
    """Escala con la que el LLM califica cada mensaje recibido (ADR-004).

    Se usa una lista cerrada en lugar de un número porque la gramática de salida estructurada
    hace cumplir los valores de una enumeración, pero no los rangos numéricos.
    """

    NADA = "nada"
    POCO = "poco"
    ALGO = "algo"
    BASTANTE = "bastante"
    MUCHO = "mucho"


VALOR_PERSUASION: dict[NivelPersuasion, float] = {
    NivelPersuasion.NADA: 0.0,
    NivelPersuasion.POCO: 0.25,
    NivelPersuasion.ALGO: 0.5,
    NivelPersuasion.BASTANTE: 0.75,
    NivelPersuasion.MUCHO: 1.0,
}


class Evaluacion(_Estricto):
    autor_id: str
    persuasion: NivelPersuasion

    @property
    def valor(self) -> float:
        """Persuasión en [0, 1], la que usa la regla de opinión (ARQUITECTURA §5.3)."""
        return VALOR_PERSUASION[self.persuasion]


class ActitudCreencia(StrEnum):
    """Lo que el agente declara sobre un rumor que recibió (campo dinámico de su decisión)."""

    CREE = "cree"
    DUDA = "duda"
    RECHAZA = "rechaza"


class CreenciaRumor(_Estricto):
    rumor_id: str = Field(pattern=ID_RUMOR)
    actitud: ActitudCreencia


class Decision(_Estricto):
    """Lo que devuelve el LLM en cada turno (ARQUITECTURA §5.2, paso 4)."""

    accion: Accion
    objetivo_id: str | None = None
    pensamiento: str = Field(max_length=400)
    contenido: str = Field(max_length=600)
    evaluaciones: list[Evaluacion] = Field(default_factory=list, max_length=5)
    postura_declarada: Postura
    creencias: list[CreenciaRumor] = Field(default_factory=list)
    """Solo si el agente recibió mensajes con rumores (M9B)."""

    @model_validator(mode="after")
    def _coherencia(self) -> Decision:
        if self.accion is Accion.RESPONDER and not self.objetivo_id:
            raise ValueError("RESPONDER requiere objetivo_id")
        if self.accion is not Accion.OBSERVAR and not self.contenido.strip():
            raise ValueError(f"{self.accion} requiere contenido no vacío")
        autores = [e.autor_id for e in self.evaluaciones]
        if len(autores) != len(set(autores)):
            raise ValueError("evaluaciones repetidas para el mismo autor_id")
        if self.accion is not Accion.RESPONDER:
            # Un objetivo fuera de RESPONDER no significa nada: se descarta sin forzar reintento.
            self.objetivo_id = None
        return self


PREFIJO_RESPONDER = "RESPONDER_"


def modelo_decision_turno(
    ids_recibidos: Sequence[str], rumores: Sequence[str] = ()
) -> type[BaseModel]:
    """Esquema de salida del LLM para un turno concreto (ADR-005).

    La gramática de salida estructurada hace cumplir enumeraciones y campos obligatorios, pero
    no condiciones entre campos. Por eso el esquema se arma con los autores que el agente
    recibió en este turno:

    - `accion` es una lista cerrada: `PUBLICAR`, `OBSERVAR` y un `RESPONDER_<id>` por autor.
      Así es imposible responder sin destinatario o a alguien que no escribió.
    - `evaluaciones` es un objeto con una clave obligatoria por autor, con un nivel de
      `NivelPersuasion`. Así no puede faltar ni sobrar ninguna evaluación.
    - `pensamiento` va primero, para que el modelo razone antes de decidir.

    - `creencia_rumores` (M9B) solo existe si el agente recibió mensajes con rumores: un objeto
      con una clave obligatoria por rumor y su actitud (`cree`, `duda` o `rechaza`).

    La salida se convierte a `Decision` con `decision_desde_turno`.
    """
    ids = list(ids_recibidos)
    if len(ids) != len(set(ids)):
        raise ValueError(f"ids repetidos: {ids}")
    for id_ in ids:
        if not re.fullmatch(ID_AGENTE, id_):
            raise ValueError(f"id de agente inválido: {id_!r}")

    acciones = (Accion.PUBLICAR.value, Accion.OBSERVAR.value, *(PREFIJO_RESPONDER + i for i in ids))
    campos: dict[str, Any] = {"pensamiento": (str, Field(max_length=400))}
    if ids:
        evaluaciones = create_model(  # type: ignore[call-overload]
            "EvaluacionesTurno",
            __config__=ConfigDict(extra="forbid"),
            **{i: (NivelPersuasion, ...) for i in ids},
        )
        campos["evaluaciones"] = (evaluaciones, ...)
    rumores = list(rumores)
    if rumores:
        for r in rumores:
            if not re.fullmatch(ID_RUMOR, r):
                raise ValueError(f"id de rumor inválido: {r!r}")
        creencias = create_model(  # type: ignore[call-overload]
            "CreenciasTurno",
            __config__=ConfigDict(extra="forbid"),
            **{r: (ActitudCreencia, ...) for r in dict.fromkeys(rumores)},
        )
        campos["creencia_rumores"] = (creencias, ...)
    campos["accion"] = (cast(Any, Literal).__getitem__(acciones), ...)
    campos["contenido"] = (str, Field(max_length=600))
    campos["postura_declarada"] = (Postura, ...)
    modelo: type[BaseModel] = create_model(
        "DecisionTurno", __config__=ConfigDict(extra="forbid"), **campos
    )
    return modelo


def decision_desde_turno(salida: BaseModel) -> Decision:
    """Convierte la salida de `modelo_decision_turno` a la `Decision` canónica."""
    datos = salida.model_dump(mode="json")
    accion: str = datos["accion"]
    objetivo = None
    if accion.startswith(PREFIJO_RESPONDER):
        objetivo, accion = accion.removeprefix(PREFIJO_RESPONDER), Accion.RESPONDER.value
    evaluaciones = [
        {"autor_id": autor, "persuasion": nivel}
        for autor, nivel in (datos.get("evaluaciones") or {}).items()
    ]
    return Decision.model_validate(
        {
            "accion": accion,
            "objetivo_id": objetivo,
            "pensamiento": datos["pensamiento"],
            # Quien observa no publica: si el modelo igual escribió algo, se descarta para que
            # no aparezca en el feed ni en la homogeneización.
            "contenido": "" if accion == Accion.OBSERVAR.value else datos["contenido"],
            "evaluaciones": evaluaciones,
            "postura_declarada": datos["postura_declarada"],
            "creencias": [
                {"rumor_id": r, "actitud": a}
                for r, a in (datos.get("creencia_rumores") or {}).items()
            ],
        }
    )


# ---------------------------------------------------------------------------
# Extracción (M5)
# ---------------------------------------------------------------------------


class PosturaSugerida(StrEnum):
    """Postura de un actor respecto del cambio central del texto (ADR-006).

    Es verbal por la misma razón que la persuasión (ADR-004): la gramática de Ollama no acota
    números, y el 7B devolvía valores fuera de [-1, 1] que costaban reintentos.
    """

    MUY_EN_CONTRA = "muy_en_contra"
    EN_CONTRA = "en_contra"
    DIVIDIDO = "dividido"
    A_FAVOR = "a_favor"
    MUY_A_FAVOR = "muy_a_favor"


VALOR_POSTURA_SUGERIDA: dict[PosturaSugerida, float] = {
    PosturaSugerida.MUY_EN_CONTRA: -0.85,
    PosturaSugerida.EN_CONTRA: -0.5,
    PosturaSugerida.DIVIDIDO: 0.0,
    PosturaSugerida.A_FAVOR: 0.5,
    PosturaSugerida.MUY_A_FAVOR: 0.85,
}


def lado_postura(postura: PosturaSugerida) -> int:
    """-1 en contra, 0 dividido, 1 a favor."""
    valor = VALOR_POSTURA_SUGERIDA[postura]
    return 0 if valor == 0 else (1 if valor > 0 else -1)


class ActorExtraido(_Estricto):
    nombre: str = Field(min_length=1, max_length=120)
    rol: str = Field(min_length=1, max_length=120)
    descripcion: str = Field(max_length=600)
    objetivo: str = Field(max_length=400)
    postura_sugerida: PosturaSugerida
    cita: str = Field(max_length=400)

    @property
    def valor_postura(self) -> float:
        return VALOR_POSTURA_SUGERIDA[self.postura_sugerida]


class IntensidadRelacion(StrEnum):
    """Qué tan fuerte es una relación. Verbal por la misma razón que ADR-004 y ADR-006: el 7B
    devolvía pesos mayores que 1, que la gramática no impide."""

    DEBIL = "debil"
    MEDIA = "media"
    FUERTE = "fuerte"


PESO_INTENSIDAD: dict[IntensidadRelacion, float] = {
    IntensidadRelacion.DEBIL: 0.3,
    IntensidadRelacion.MEDIA: 0.6,
    IntensidadRelacion.FUERTE: 0.9,
}


class RelacionExtraida(_Estricto):
    origen: str
    destino: str
    tipo: TipoRelacion
    intensidad: IntensidadRelacion

    @property
    def peso(self) -> float:
        return PESO_INTENSIDAD[self.intensidad]


class Extraccion(_Estricto):
    actores: list[ActorExtraido] = Field(min_length=1, max_length=60)
    relaciones: list[RelacionExtraida] = Field(default_factory=list, max_length=200)


# ---------------------------------------------------------------------------
# Intervenciones y rumores (ARQUITECTURA §5.6, PLAN M9B)
# ---------------------------------------------------------------------------

SELECTOR_AGENTE = (
    r"^(a\d{2,5}|(mas_central|menos_central|mas_influyente|menos_influyente)"
    r"(:(a_favor|en_contra|neutral))?|institucional|rol:[^\n]{1,60})$"
)
"""Un id (`a07`) o un selector que se resuelve contra el grafo de la corrida. Los selectores
de posición aceptan un filtro por postura inicial: `mas_central:en_contra` es el más central
entre los que empiezan en contra (útil para elegir un difusor compatible con el rumor).
`institucional` es el más central entre los actores institucionales (empresa, gobierno,
municipio…), sin depender de cómo se llame su rol en cada escenario."""


class ModoControl(StrEnum):
    GUION = "GUION"
    """Títere: publica exactamente el texto del operador, sin LLM. Sin guion, observa."""
    DIRECTIVA = "DIRECTIVA"
    """Agenda oculta: sigue siendo un LLM, con una instrucción que solo él ve."""
    FANATICO = "FANATICO"
    """Postura fija: la regla de opinión no se le aplica."""


class Rumor(_Estricto):
    id: str = Field(pattern=ID_RUMOR)
    texto: str = Field(min_length=5, max_length=400)
    veracidad: Literal["falso", "verdadero", "no_verificable"]
    direccion: float = Field(ge=-1, le=1)
    """Hacia dónde empuja la opinión de quien lo cree."""
    fuerza: float = Field(default=0.5, ge=0, le=1)


class _IntervencionBase(_Estricto):
    id: str | None = Field(default=None, min_length=1, max_length=40)
    """Si falta, el motor asigna `i1`, `i2`… en el orden en que llegan."""
    ronda: int = Field(ge=1)
    """Ronda desde la que rige. Las que llegan en vivo rigen desde la ronda siguiente."""
    origen: Literal["programada", "en_vivo"] = "programada"


class ControlarAgente(_IntervencionBase):
    tipo: Literal["CONTROLAR"] = "CONTROLAR"
    agente: str = Field(pattern=SELECTOR_AGENTE)
    modo: ModoControl
    directiva: str | None = Field(default=None, min_length=5, max_length=600)
    x_fijo: float | None = Field(default=None, ge=-1, le=1)
    """Solo FANATICO: puntaje fijo; si falta, conserva el que tenga al aplicarse."""

    @model_validator(mode="after")
    def _segun_modo(self) -> ControlarAgente:
        if self.modo is ModoControl.DIRECTIVA and not self.directiva:
            raise ValueError("el modo DIRECTIVA requiere `directiva`")
        if self.modo is not ModoControl.DIRECTIVA and self.directiva:
            raise ValueError("`directiva` solo se usa en el modo DIRECTIVA")
        if self.modo is not ModoControl.FANATICO and self.x_fijo is not None:
            raise ValueError("`x_fijo` solo se usa en el modo FANATICO")
        return self


class LiberarAgente(_IntervencionBase):
    tipo: Literal["LIBERAR"] = "LIBERAR"
    agente: str = Field(pattern=SELECTOR_AGENTE)


class PublicacionGuionada(_IntervencionBase):
    """Lo que publica un agente en modo GUION en `ronda`."""

    tipo: Literal["PUBLICACION_GUIONADA"] = "PUBLICACION_GUIONADA"
    agente: str = Field(pattern=SELECTOR_AGENTE)
    accion: Literal[Accion.PUBLICAR, Accion.RESPONDER] = Field(
        default=Accion.PUBLICAR, title="AccionGuionada"
    )
    """Título propio: si no, el tipo generado se llama "Accion" y desplaza al enum `Accion`."""
    objetivo: str | None = Field(default=None, pattern=SELECTOR_AGENTE)
    contenido: str = Field(min_length=1, max_length=600)
    rumor_id: str | None = Field(default=None, pattern=ID_RUMOR)
    """Si la publicación trata de un rumor, se etiqueta directamente (sin juez)."""
    actitud_rumor: Literal["afirma", "duda", "desmiente"] = "afirma"
    """Qué hace la publicación con `rumor_id`: un verificador guionado lo desmiente (E10)."""

    @model_validator(mode="after")
    def _objetivo(self) -> PublicacionGuionada:
        if (self.accion is Accion.RESPONDER) != (self.objetivo is not None):
            raise ValueError("RESPONDER requiere `objetivo`, y PUBLICAR no lo admite")
        if self.actitud_rumor != "afirma" and self.rumor_id is None:
            raise ValueError("`actitud_rumor` requiere `rumor_id`")
        return self


class Implante(_IntervencionBase):
    """Modifica a un agente sin que lo sepa: su puntaje, un recuerdo falso o ambos."""

    tipo: Literal["IMPLANTE"] = "IMPLANTE"
    agente: str = Field(pattern=SELECTOR_AGENTE)
    puntaje: float | None = Field(default=None, ge=-1, le=1)
    recuerdo: str | None = Field(default=None, min_length=5, max_length=600)

    @model_validator(mode="after")
    def _algo_que_implantar(self) -> Implante:
        if self.puntaje is None and self.recuerdo is None:
            raise ValueError("un implante requiere `puntaje`, `recuerdo` o ambos")
        return self


class CrearRumor(_IntervencionBase):
    tipo: Literal["CREAR_RUMOR"] = "CREAR_RUMOR"
    rumor: Rumor


Intervencion = Annotated[
    ControlarAgente | LiberarAgente | PublicacionGuionada | Implante | CrearRumor,
    Field(discriminator="tipo"),
]
ADAPTADOR_INTERVENCION: TypeAdapter[Intervencion] = TypeAdapter(Intervencion)


class EstadoRumor(StrEnum):
    """Estados por rumor, al estilo de los modelos epidemiológicos (ARQUITECTURA §5.6)."""

    IGNORANTE = "IGNORANTE"
    EXPUESTO = "EXPUESTO"
    CREYENTE = "CREYENTE"
    DIFUSOR = "DIFUSOR"
    DUDOSO = "DUDOSO"
    RECHAZA = "RECHAZA"


class ActitudPublicacion(StrEnum):
    """Lo que hace una publicación con un rumor, según el juez."""

    AFIRMA = "afirma"
    DUDA = "duda"
    DESMIENTE = "desmiente"


class ClasificacionRumor(_Estricto):
    """Salida del juez para una publicación y un rumor."""

    menciona: bool
    actitud: ActitudPublicacion | None = None

    @model_validator(mode="after")
    def _actitud_si_menciona(self) -> ClasificacionRumor:
        if self.menciona and self.actitud is None:
            raise ValueError("si menciona el rumor, indica su `actitud`")
        return self


# ---------------------------------------------------------------------------
# Protocolo: payloads de eventos (ARQUITECTURA §6.1)
# ---------------------------------------------------------------------------


class NodoInit(_Estricto):
    id: str = Field(pattern=ID_AGENTE)
    nombre: str
    rol: str
    postura: Postura
    puntaje: float = Field(ge=-1, le=1)
    influencia: float = Field(ge=0, le=1)
    origen: Origen


class EnlaceInit(_Estricto):
    origen: str
    destino: str
    tipo: TipoRelacion
    peso: float = Field(ge=0, le=1)
    sintetica: bool = False


class SimulationInit(_Estricto):
    nodes: list[NodoInit] = Field(min_length=1)
    links: list[EnlaceInit]
    rondas: int = Field(ge=1)
    semilla: int = Field(ge=0)
    config: dict[str, Any]
    advertencias: list[str] = Field(default_factory=list)


class AgentAction(_Estricto):
    round: int = Field(ge=1)
    agent_id: str = Field(pattern=ID_AGENTE)
    action: Accion
    target_id: str | None = None
    thought: str
    content: str
    old_stance: Postura
    new_stance: Postura
    score: float = Field(ge=-1, le=1)
    declared_stance: Postura
    evaluaciones: list[Evaluacion] = Field(default_factory=list)
    """Cuánto convenció al agente cada mensaje que recibió (para M11 y el detalle del agente)."""
    eventos_en_contexto: list[str] = Field(default_factory=list)
    reintentos: int = Field(default=0, ge=0)
    fallback: bool = False
    repetida: bool = False
    controlado: ModoControl | None = None
    """Modo de control del agente en este turno (M9B), o `None` si actúa libremente."""
    creencias: list[CreenciaRumor] = Field(default_factory=list)
    """Lo que el agente declaró sobre los rumores que recibió en este turno (M9B)."""


class InterventionApplied(_Estricto):
    intervention_id: str
    tipo: Literal[
        "CONTROLAR", "LIBERAR", "PUBLICACION_GUIONADA", "IMPLANTE", "CREAR_RUMOR", "EVENTO_EXTERNO"
    ]
    """`EVENTO_EXTERNO`: un evento (§5.4) que empieza a regir; así su texto queda en el log."""
    agent_id: str | None = Field(default=None, pattern=ID_AGENTE)
    """El agente ya resuelto (si la intervención usaba un selector)."""
    round: int = Field(ge=1)
    origen: Literal["programada", "en_vivo"]
    detalle: str
    """Descripción legible de lo aplicado, para el feed y el informe."""


class AristaRumor(_Estricto):
    origen: str = Field(pattern=ID_AGENTE)
    destino: str = Field(pattern=ID_AGENTE)
    round: int = Field(ge=1)


class PublicacionRumor(_Estricto):
    agent_id: str = Field(pattern=ID_AGENTE)
    actitud: ActitudPublicacion
    guionada: bool = False


class RumorUpdate(_Estricto):
    rumor_id: str = Field(pattern=ID_RUMOR)
    round: int = Field(ge=1)
    estados: dict[EstadoRumor, int]
    """Cantidad de agentes en cada estado; las seis claves presentes."""
    publicaciones: list[PublicacionRumor] = Field(default_factory=list)
    """Publicaciones de la ronda que mencionan el rumor (juez o guion)."""
    aristas_nuevas: list[AristaRumor] = Field(default_factory=list)
    """Cascada: de quién lo recibió cada agente que pasó a CREYENTE en esta ronda."""

    @model_validator(mode="after")
    def _estados_completos(self) -> RumorUpdate:
        if set(self.estados) != set(EstadoRumor):
            raise ValueError("estados debe incluir los seis estados")
        return self


class RoundSummary(_Estricto):
    round: int = Field(ge=1)
    distribucion: dict[Postura, float]
    """Fracción de agentes por postura; las cuatro claves presentes y suman 1."""
    entropia: float = Field(ge=0, le=1)
    varianza: float = Field(ge=0)
    bimodalidad: float | None = None
    homogeneizacion: float | None = Field(default=None, ge=0, le=1)
    coherencia: float | None = Field(default=None, ge=0, le=1)
    duracion_s: float = Field(ge=0)

    @model_validator(mode="after")
    def _distribucion_completa(self) -> RoundSummary:
        if set(self.distribucion) != set(Postura):
            raise ValueError("distribucion debe incluir las cuatro posturas")
        if any(v < 0 for v in self.distribucion.values()):
            raise ValueError("distribucion no admite valores negativos")
        if not math.isclose(sum(self.distribucion.values()), 1.0, abs_tol=1e-6):
            raise ValueError("distribucion debe sumar 1")
        return self


class LiderEmergente(_Estricto):
    agent_id: str = Field(pattern=ID_AGENTE)
    motivo: str


class PuntoInflexion(_Estricto):
    round: int = Field(ge=1)
    descripcion: str


class FinalReport(_Estricto):
    resumen: str
    consensos: list[str] = Field(default_factory=list)
    lideres: list[LiderEmergente] = Field(default_factory=list)
    puntos_inflexion: list[PuntoInflexion] = Field(default_factory=list)
    limitaciones: list[str] = Field(default_factory=list)
    aviso: str = Field(min_length=1)
    """Aviso de simulación (ARQUITECTURA §16). Lo agrega el código, nunca el LLM."""
    intervenciones: list[InterventionApplied] = Field(default_factory=list)
    """Todas las intervenciones aplicadas en la corrida (auditoría, ARQUITECTURA §5.6). Las
    agrega el código, nunca el LLM."""


class ErrorPayload(_Estricto):
    code: str
    message: str
    agent_id: str | None = None
    recoverable: bool


# ---------------------------------------------------------------------------
# Protocolo: envolturas (una clase por tipo, unión discriminada por `type`)
# ---------------------------------------------------------------------------


class _EnvolturaBase(_Estricto):
    v: Literal[1] = VERSION_PROTOCOLO
    run_id: str = Field(min_length=1)
    seq: int = Field(ge=1)
    ts: float


class EnvSimulationInit(_EnvolturaBase):
    type: Literal["SIMULATION_INIT"] = "SIMULATION_INIT"
    payload: SimulationInit


class EnvAgentAction(_EnvolturaBase):
    type: Literal["AGENT_ACTION"] = "AGENT_ACTION"
    payload: AgentAction


class EnvRoundSummary(_EnvolturaBase):
    type: Literal["ROUND_SUMMARY"] = "ROUND_SUMMARY"
    payload: RoundSummary


class EnvFinalReport(_EnvolturaBase):
    type: Literal["FINAL_REPORT"] = "FINAL_REPORT"
    payload: FinalReport


class EnvError(_EnvolturaBase):
    type: Literal["ERROR"] = "ERROR"
    payload: ErrorPayload


class EnvInterventionApplied(_EnvolturaBase):
    type: Literal["INTERVENTION_APPLIED"] = "INTERVENTION_APPLIED"
    payload: InterventionApplied


class EnvRumorUpdate(_EnvolturaBase):
    type: Literal["RUMOR_UPDATE"] = "RUMOR_UPDATE"
    payload: RumorUpdate


Envoltura = Annotated[
    EnvSimulationInit
    | EnvAgentAction
    | EnvRoundSummary
    | EnvFinalReport
    | EnvError
    | EnvInterventionApplied
    | EnvRumorUpdate,
    Field(discriminator="type"),
]
ADAPTADOR_ENVOLTURA: TypeAdapter[Envoltura] = TypeAdapter(Envoltura)

Payload = (
    SimulationInit
    | AgentAction
    | RoundSummary
    | FinalReport
    | ErrorPayload
    | InterventionApplied
    | RumorUpdate
)

_ENVOLTURA_POR_PAYLOAD: dict[type[BaseModel], type[_EnvolturaBase]] = {
    SimulationInit: EnvSimulationInit,
    AgentAction: EnvAgentAction,
    RoundSummary: EnvRoundSummary,
    FinalReport: EnvFinalReport,
    ErrorPayload: EnvError,
    InterventionApplied: EnvInterventionApplied,
    RumorUpdate: EnvRumorUpdate,
}


def crear_envoltura(run_id: str, seq: int, ts: float, payload: Payload) -> Envoltura:
    """Envuelve un payload en la envoltura de su tipo."""
    clase = _ENVOLTURA_POR_PAYLOAD[type(payload)]
    datos = {"run_id": run_id, "seq": seq, "ts": ts, "payload": payload}
    return cast(Envoltura, clase.model_validate(datos))


# ---------------------------------------------------------------------------
# Protocolo: comandos del frontend al backend (ARQUITECTURA §6.2)
# ---------------------------------------------------------------------------


class StartSimulation(_Estricto):
    type: Literal["START_SIMULATION"] = "START_SIMULATION"
    texto_semilla: str = Field(min_length=50, max_length=10_000)
    agentes: int = Field(ge=2, le=10_000)
    """El máximo real lo fija el perfil (`errores_contra_perfil`)."""
    rondas: int = Field(ge=1, le=20)
    semilla: int = Field(ge=0, le=2**31 - 1)
    modelo: str | None = None
    """Modelo de agentes; `None` usa el del perfil."""
    regla: ParametrosRegla = Field(default_factory=ParametrosRegla)
    intervenciones: list[Intervencion] = Field(default_factory=list, max_length=200)
    """Intervenciones programadas, cada una con su ronda (ARQUITECTURA §5.6)."""
    gemela: bool = False
    """Ejecutar después la corrida contrafactual sin intervenciones (ARQUITECTURA §5.7)."""

    def errores_contra_perfil(self, perfil: PerfilHardware) -> list[str]:
        """Validación que depende del hardware activo."""
        errores = []
        if self.agentes > perfil.max_agentes:
            errores.append(
                f"agentes={self.agentes} supera el máximo del perfil "
                f"{perfil.nombre!r} ({perfil.max_agentes})"
            )
        return errores


class InjectEvent(_Estricto):
    type: Literal["INJECT_EVENT"] = "INJECT_EVENT"
    texto: str = Field(min_length=5, max_length=500)
    direccion: float = Field(ge=-1, le=1)
    intensidad: float = Field(ge=0, le=1)


class PauseResume(_Estricto):
    type: Literal["PAUSE_RESUME"] = "PAUSE_RESUME"
    pausar: bool


class Replay(_Estricto):
    type: Literal["REPLAY"] = "REPLAY"
    run_id: str = Field(min_length=1)
    velocidad: float = Field(default=1.0, ge=0.25, le=10)


class ResumeFromSeq(_Estricto):
    type: Literal["RESUME_FROM_SEQ"] = "RESUME_FROM_SEQ"
    run_id: str = Field(min_length=1)
    seq: int = Field(ge=0)


class Intervenir(_Estricto):
    """Intervención en vivo sobre la corrida activa. Rige desde la ronda siguiente: el
    servidor reemplaza `ronda` y marca `origen = "en_vivo"`."""

    type: Literal["INTERVENE"] = "INTERVENE"
    intervencion: Intervencion


Comando = Annotated[
    StartSimulation | InjectEvent | PauseResume | Replay | ResumeFromSeq | Intervenir,
    Field(discriminator="type"),
]
ADAPTADOR_COMANDO: TypeAdapter[Comando] = TypeAdapter(Comando)


# ---------------------------------------------------------------------------
# Protocolo: mensajes de control (sin seq, a un solo cliente, no se guardan)
# ---------------------------------------------------------------------------


class ReplayStatusPayload(_Estricto):
    estado: Literal["iniciado", "terminado", "cancelado"]
    run_id: str
    eventos: int | None = None


class ControlReplayStatus(_Estricto):
    """Enmarca un Replay: el cliente sabe que los eventos siguientes son de una reproducción."""

    v: Literal[1] = VERSION_PROTOCOLO
    type: Literal["REPLAY_STATUS"] = "REPLAY_STATUS"
    payload: ReplayStatusPayload


class ControlErrorComando(_Estricto):
    """Error de un comando de este cliente (inválido o no aplicable). Es recuperable."""

    v: Literal[1] = VERSION_PROTOCOLO
    type: Literal["COMMAND_ERROR"] = "COMMAND_ERROR"
    payload: ErrorPayload


MensajeControl = Annotated[ControlReplayStatus | ControlErrorComando, Field(discriminator="type")]


class Protocolo(_Estricto):
    """Contenedor solo para exportar el esquema completo del protocolo al frontend."""

    envoltura: Envoltura
    comando: Comando
    control: MensajeControl


# ---------------------------------------------------------------------------
# JSON Schema para el LLM
# ---------------------------------------------------------------------------


def esquema_llm(modelo: type[BaseModel]) -> dict[str, Any]:
    """JSON Schema de `modelo` con las referencias internas resueltas (sin `$ref`/`$defs`).

    Algunos motores de inferencia aceptan `$ref` en la salida estructurada y otros no; un
    esquema autocontenido funciona en todos. Lanza `ValueError` si hay referencias circulares.
    """
    esquema = modelo.model_json_schema()
    definiciones: dict[str, Any] = esquema.pop("$defs", {})

    def resolver(nodo: Any, visitados: frozenset[str]) -> Any:
        if isinstance(nodo, dict):
            if "$ref" in nodo:
                nombre = nodo["$ref"].removeprefix("#/$defs/")
                if nombre in visitados:
                    raise ValueError(f"Referencia circular en el esquema: {nombre}")
                destino = copy.deepcopy(definiciones[nombre])
                extra = {k: v for k, v in nodo.items() if k != "$ref"}
                return resolver({**destino, **extra}, visitados | {nombre})
            return {k: resolver(v, visitados) for k, v in nodo.items()}
        if isinstance(nodo, list):
            return [resolver(v, visitados) for v in nodo]
        return nodo

    resuelto: dict[str, Any] = resolver(esquema, frozenset())
    return resuelto
