"""Resumen calculado y narrativa del informe final (ARQUITECTURA §6.1 FINAL_REPORT, PLAN M11).

1. `resumir(eventos)` calcula **en código** todo lo que dice el informe, a partir del log de
   eventos de una corrida: trayectorias, líderes emergentes, puntos de inflexión, efecto de los
   eventos, consensos, rumores e intervenciones. Sirve igual al final de una corrida que después,
   sobre cualquier corrida guardada.
2. `narrar(cliente, resumen)` pide al LLM (rol `analista`) una narrativa **solo** a partir de ese
   resumen. El esquema se arma con los ids de los líderes y las rondas de inflexión calculados,
   así que el modelo no puede inventar ni agentes ni rondas.
3. `informe_final(resumen, narrativa)` arma el `FinalReport`. El aviso de simulación (§16) y la
   lista de intervenciones los pone el código; si el LLM falla, hay un informe sin narrativa.
"""

from __future__ import annotations

import logging
import statistics
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, create_model

from app.evaluation import (
    distancia_jensen_shannon,
    distribucion_posturas,
    entropia,
    resumen_rumor,
    sensibilidad_evento,
    varianza_puntajes,
)
from app.llm_client import ClienteLLM
from app.schemas import (
    AgentAction,
    Envoltura,
    FinalReport,
    InterventionApplied,
    LiderEmergente,
    Postura,
    PuntoInflexion,
    RoundSummary,
    RumorUpdate,
    SimulationInit,
)

logger = logging.getLogger("app.analyst")

AVISO = (
    "Simulación exploratoria con agentes de lenguaje sintéticos. Sus opiniones no representan "
    "a poblaciones reales y los resultados no constituyen una predicción."
)
UMBRAL_CONSENSO = 0.6
UMBRAL_PERSUASION_FUERTE = 0.6
"""Una evaluación de "bastante" (0,75) o "mucho" (1,0) cuenta para la influencia efectiva."""
LIMITACION_NARRATIVA = (
    "Los textos del informe los redacta un modelo de lenguaje a partir del resumen calculado y "
    "pueden contener imprecisiones: las cifras de los gráficos y tablas son las de referencia."
)
MAX_LIDERES = 3
MAX_INFLEXIONES = 2
LIMITACIONES_FIJAS = (
    "Los agentes son modelos de lenguaje con perfiles sintéticos: sus respuestas reflejan los "
    "sesgos del modelo, no los de personas reales.",
    "El cambio de opinión lo calcula una regla numérica (ARQUITECTURA §5.3); el texto del "
    "modelo solo informa cuánto lo convenció cada mensaje.",
)


class AgenteResumen(BaseModel):
    id: str
    nombre: str
    rol: str
    origen: str
    puntaje_inicial: float
    postura_inicial: Postura | None = None
    trayectoria: list[float]
    """Puntaje `x` al cerrar cada ronda (índice 0 = ronda 1)."""
    postura_final: Postura
    respuestas_recibidas: int
    influencia_efectiva: float
    """Suma de |Δx| de los agentes que evaluaron sus mensajes con persuasión ≥ 0,6."""
    controlado: list[str] = Field(default_factory=list)
    """Modos de control que tuvo en algún momento (M9B)."""


class InflexionCalculada(BaseModel):
    round: int
    distancia: float
    """Jensen-Shannon entre la distribución de posturas de esta ronda y la anterior."""
    cambio_entropia: float
    cambio_varianza: float


class EfectoEvento(BaseModel):
    id: str
    detalle: str
    round: int
    jensen_shannon: float
    cambio_medio: float
    """Media de |Δx| por agente entre el cierre de la ronda anterior y el de esta."""


class ResumenCorrida(BaseModel):
    """Todo lo que dice el informe, calculado sin LLM. Es también lo que exporta `informe.py`."""

    run_id: str
    semilla: int
    rondas_totales: int
    rondas_completadas: int
    config: dict[str, Any]
    agentes: list[AgenteResumen]
    distribucion_inicial: dict[Postura, float]
    rondas: list[RoundSummary]
    medias: list[float]
    """Media de `x` al cerrar cada ronda."""
    lideres: list[str]
    """Ids de los líderes emergentes, de mayor a menor influencia efectiva."""
    puntos_inflexion: list[InflexionCalculada]
    efectos_eventos: list[EfectoEvento]
    consensos: list[str]
    intervenciones: list[InterventionApplied]
    rumores: dict[str, dict[str, Any]]
    """Rumor → métricas de `evaluation.resumen_rumor`."""
    calidad: dict[str, float]
    """Robustez de la corrida: turnos, reintentos, respaldos, repetidas y coherencia media."""

    def agente(self, agent_id: str) -> AgenteResumen:
        return next(a for a in self.agentes if a.id == agent_id)


def resumir(eventos: Sequence[Envoltura]) -> ResumenCorrida:
    """Resumen de una corrida a partir de su log (sin el FINAL_REPORT, si lo tuviera)."""
    init = next(e for e in eventos if isinstance(e.payload, SimulationInit))
    datos_init: SimulationInit = init.payload
    acciones = [e.payload for e in eventos if isinstance(e.payload, AgentAction)]
    rondas = sorted(
        (e.payload for e in eventos if isinstance(e.payload, RoundSummary)), key=lambda r: r.round
    )
    intervenciones = [e.payload for e in eventos if isinstance(e.payload, InterventionApplied)]
    actualizaciones = [e.payload for e in eventos if isinstance(e.payload, RumorUpdate)]

    puntaje = {n.id: n.puntaje for n in datos_init.nodes}
    trayectorias: dict[str, list[float]] = {n.id: [] for n in datos_init.nodes}
    respuestas = dict.fromkeys(puntaje, 0)
    influencia = dict.fromkeys(puntaje, 0.0)
    controlado: dict[str, list[str]] = {n.id: [] for n in datos_init.nodes}
    por_ronda: dict[int, dict[str, float]] = {}
    for a in acciones:
        delta = abs(a.score - puntaje[a.agent_id])
        puntaje[a.agent_id] = a.score
        trayectorias[a.agent_id].append(a.score)
        por_ronda.setdefault(a.round, {})[a.agent_id] = a.score
        if a.target_id and a.target_id in respuestas:
            respuestas[a.target_id] += 1
        for ev in a.evaluaciones:
            if ev.valor >= UMBRAL_PERSUASION_FUERTE and ev.autor_id in influencia:
                influencia[ev.autor_id] += delta
        if a.controlado and a.controlado.value not in controlado[a.agent_id]:
            controlado[a.agent_id].append(a.controlado.value)

    finales = {a.agent_id: a.new_stance for a in acciones}
    agentes = [
        AgenteResumen(
            id=n.id,
            nombre=n.nombre,
            rol=n.rol,
            origen=n.origen.value,
            puntaje_inicial=n.puntaje,
            postura_inicial=n.postura,
            trayectoria=trayectorias[n.id],
            postura_final=finales.get(n.id, n.postura),
            respuestas_recibidas=respuestas[n.id],
            influencia_efectiva=round(influencia[n.id], 4),
            controlado=controlado[n.id],
        )  # fmt: skip
        for n in datos_init.nodes
    ]
    lideres = sorted(
        (a for a in agentes if a.influencia_efectiva > 0 or a.respuestas_recibidas > 0),
        key=lambda a: (-a.influencia_efectiva, -a.respuestas_recibidas, a.id),
    )[:MAX_LIDERES]

    inicial = distribucion_posturas(n.postura for n in datos_init.nodes)
    iniciales = [n.puntaje for n in datos_init.nodes]
    ids = [n.id for n in datos_init.nodes]
    xs_por_ronda = {0: dict(zip(ids, iniciales, strict=True))}
    for n_ronda in sorted(por_ronda):
        previa = max(k for k in xs_por_ronda if k < n_ronda)
        xs_por_ronda[n_ronda] = xs_por_ronda[previa] | por_ronda[n_ronda]

    inflexiones = []
    previa_dist, previa_ent, previa_var = inicial, entropia(inicial), varianza_puntajes(iniciales)
    for r in rondas:
        inflexiones.append(
            InflexionCalculada(
                round=r.round,
                distancia=round(distancia_jensen_shannon(previa_dist, r.distribucion), 4),
                cambio_entropia=round(r.entropia - previa_ent, 4),
                cambio_varianza=round(r.varianza - previa_var, 4),
            )  # fmt: skip
        )
        previa_dist, previa_ent, previa_var = r.distribucion, r.entropia, r.varianza
    puntos = sorted(
        (i for i in inflexiones if i.distancia > 0), key=lambda i: (-i.distancia, i.round)
    )[:MAX_INFLEXIONES]

    resumen_por_ronda = {r.round: r for r in rondas}
    efectos = []
    for i in intervenciones:
        if i.tipo != "EVENTO_EXTERNO" or i.round not in resumen_por_ronda:
            continue
        antes = resumen_por_ronda.get(i.round - 1)
        dist_antes = antes.distribucion if antes else inicial
        xs_antes = xs_por_ronda.get(i.round - 1, xs_por_ronda[0])
        xs_despues = xs_por_ronda[i.round]
        cambio = sensibilidad_evento(
            dist_antes, resumen_por_ronda[i.round].distribucion,
            [xs_antes[k] for k in ids], [xs_despues[k] for k in ids],
        )  # fmt: skip
        efectos.append(
            EfectoEvento(
                id=i.intervention_id,
                detalle=i.detalle,
                round=i.round,
                jensen_shannon=round(cambio["jensen_shannon"], 4),
                cambio_medio=round(cambio["cambio_medio"], 4),
            )  # fmt: skip
        )

    final = rondas[-1].distribucion if rondas else inicial
    consensos = [
        f"{p.value}: {v:.0%} de los agentes al final" for p, v in final.items()
        if v >= UMBRAL_CONSENSO
    ]  # fmt: skip
    rumores = {
        rid: asdict(resumen_rumor([u for u in actualizaciones if u.rumor_id == rid]))
        for rid in sorted({u.rumor_id for u in actualizaciones})
    }
    coherencias = [r.coherencia for r in rondas if r.coherencia is not None]
    calidad = {
        "turnos": float(len(acciones)),
        "reintentos": float(sum(a.reintentos for a in acciones)),
        "respaldos": float(sum(a.fallback for a in acciones)),
        "repetidas": float(sum(a.repetida for a in acciones)),
        "coherencia_media": round(statistics.fmean(coherencias), 4) if coherencias else -1.0,
    }
    return ResumenCorrida(
        run_id=init.run_id, semilla=datos_init.semilla, rondas_totales=datos_init.rondas,
        rondas_completadas=len(rondas), config=datos_init.config, agentes=agentes,
        distribucion_inicial=inicial, rondas=rondas,
        medias=[round(statistics.fmean(xs_por_ronda[r.round].values()), 4) for r in rondas],
        lideres=[a.id for a in lideres], puntos_inflexion=puntos, efectos_eventos=efectos,
        consensos=consensos, intervenciones=intervenciones, rumores=rumores, calidad=calidad,
    )  # fmt: skip


# ---------------------------------------------------------------------------
# Narrativa (LLM)
# ---------------------------------------------------------------------------

SISTEMA_ANALISTA = """Eres un analista que redacta el informe de una simulación social \
FICTICIA con agentes sintéticos. Respondes solo con el JSON pedido, en español.

Reglas:
- Usa SOLO los datos del resumen que se te entrega. No inventes cifras, agentes ni rondas.
- Las direcciones de los cambios ya vienen escritas ("subió", "bajó", "se movió hacia…"): \
cópialas tal cual, no las deduzcas comparando cifras.
- No inventes causas. Si el resumen no registra un evento o una intervención, no supongas \
uno; puedes decir que el resumen no explica la causa del cambio.
- No presentes los resultados como predicciones sobre personas reales.
- "resumen": 2 o 3 oraciones sobre el cambio total entre el inicio y el final (está calculado \
en el resumen). NO describas ronda por ronda: de eso se ocupan los puntos de inflexión.
- "consensos": acuerdos o mayorías que muestra el resumen (puede ser una lista vacía).
- "lideres": para cada id indicado, una oración sobre por qué influyó.
- "puntos_inflexion": para cada ronda indicada, una oración sobre qué cambió.
- "limitaciones": 1 a 3 limitaciones de ESTA corrida (por ejemplo, pocas rondas o un evento \
que dominó la dinámica)."""


def _cambios(antes: dict[Postura, float], despues: dict[Postura, float]) -> str:
    """Cambios por postura en puntos porcentuales, ya calculados y con su dirección."""
    partes = []
    for p in Postura:
        delta = round((despues.get(p, 0.0) - antes.get(p, 0.0)) * 100)
        if delta:
            partes.append(f"{p.value} {'subió' if delta > 0 else 'bajó'} {abs(delta)} pp")
    return "; ".join(partes) if partes else "sin cambios"


def _direccion(desde: float, hasta: float) -> str:
    delta = hasta - desde
    if abs(delta) < 0.05:
        return "se mantuvo estable"
    return f"se movió {'hacia a favor' if delta > 0 else 'hacia en contra'} ({delta:+.2f})"


def texto_resumen(r: ResumenCorrida) -> str:
    """El resumen en texto compacto: es lo único que ve el analista.

    Los cambios van ya calculados y con su dirección en palabras ("bajó 20 pp"), para que el
    modelo no tenga que restar distribuciones: en la revisión de CA-08, al hacerlo él mismo,
    invertía direcciones ("aumentó la neutralidad" cuando bajó).
    """

    def dist(d: dict[Postura, float]) -> str:
        return ", ".join(f"{p.value} {v:.0%}" for p, v in d.items())

    lineas = [
        f"Corrida de {len(r.agentes)} agentes y {r.rondas_completadas} rondas.",
        f"Distribución inicial: {dist(r.distribucion_inicial)}.",
    ]
    previa = r.distribucion_inicial
    for ronda, media in zip(r.rondas, r.medias, strict=True):
        lineas.append(
            f"Ronda {ronda.round}: {dist(ronda.distribucion)}. Cambios respecto de la anterior: "
            f"{_cambios(previa, ronda.distribucion)}. Entropía {ronda.entropia:.2f}; media de x "
            f"{media:+.2f}."
        )
        previa = ronda.distribucion
    if r.rondas:
        lineas.append(
            "Cambio total entre el inicio y el final: "
            f"{_cambios(r.distribucion_inicial, r.rondas[-1].distribucion)}."
        )
    if not r.intervenciones:
        lineas.append("No hubo eventos externos ni intervenciones registrados en esta corrida.")
    for i in r.intervenciones:
        lineas.append(f"Ronda {i.round}, {i.tipo.lower()}: {i.detalle}")
    for e in r.efectos_eventos:
        lineas.append(f"Efecto del evento {e.id}: distancia {e.jensen_shannon:.2f}, "
                      f"cambio medio de x {e.cambio_medio:.2f}.")  # fmt: skip
    for lider in r.lideres:
        a = r.agente(lider)
        final_x = a.trayectoria[-1] if a.trayectoria else a.puntaje_inicial
        inicial = a.postura_inicial.value if a.postura_inicial else "?"
        lineas.append(
            f"Líder {a.id} ({a.nombre}, {a.rol}): empezó {inicial} (x {a.puntaje_inicial:+.2f}) "
            f"y terminó {a.postura_final.value} (x {final_x:+.2f}): "
            f"{_direccion(a.puntaje_inicial, final_x)}. {a.respuestas_recibidas} respuestas "
            f"recibidas; influencia efectiva {a.influencia_efectiva:.2f} (cuánto se movieron "
            "quienes dijeron que sus mensajes los convencieron)."
        )
    por_ronda = {x.round: x for x in r.rondas}
    for p in r.puntos_inflexion:
        anterior = por_ronda.get(p.round - 1)
        antes = anterior.distribucion if anterior else r.distribucion_inicial
        lineas.append(
            f"Inflexión en la ronda {p.round} (distancia {p.distancia:.2f} respecto de la "
            f"anterior): {_cambios(antes, por_ronda[p.round].distribucion)}."
        )
    for rid, m in r.rumores.items():
        adopcion = list(m["adopcion"].values())
        final = adopcion[-1] if adopcion else 0
        lineas.append(f"Rumor {rid}: alcance {m['alcance']:.0%}, adopción final {final:.0%}, "
                      f"profundidad {m['profundidad']}.")  # fmt: skip
    return "\n".join(lineas)


def modelo_narrativa(lideres: Sequence[str], rondas: Sequence[int]) -> type[BaseModel]:
    """Esquema de la narrativa con claves obligatorias para cada líder y ronda calculados."""
    estricto = ConfigDict(extra="forbid")
    campos: dict[str, Any] = {
        "resumen": (str, Field(max_length=1200)),
        "consensos": (list[str], Field(max_length=5)),
    }
    if lideres:
        campos["lideres"] = (
            create_model(  # type: ignore[call-overload]
                "LideresNarrados", __config__=estricto, **{i: (str, ...) for i in lideres}
            ),
            ...,
        )
    if rondas:
        campos["puntos_inflexion"] = (
            create_model(  # type: ignore[call-overload]
                "InflexionesNarradas", __config__=estricto,
                **{f"ronda_{r}": (str, ...) for r in rondas},
            ),
            ...,
        )  # fmt: skip
    campos["limitaciones"] = (list[str], Field(min_length=1, max_length=3))
    modelo: type[BaseModel] = create_model("InformeNarrativo", __config__=estricto, **campos)
    return modelo


async def narrar(cliente: ClienteLLM, resumen: ResumenCorrida, semilla: int) -> BaseModel | None:
    """Narrativa del analista, o `None` si el modelo no produce una salida válida."""
    esquema = modelo_narrativa(resumen.lideres, [p.round for p in resumen.puntos_inflexion])
    mensajes = [
        {"role": "system", "content": SISTEMA_ANALISTA},
        {"role": "user", "content": f"RESUMEN CALCULADO:\n{texto_resumen(resumen)}\n\n"
                                    "Redacta el informe."},
    ]  # fmt: skip
    try:
        resultado = await cliente.generar(
            mensajes, esquema, rol="analista", temperatura=0.3, semilla=semilla
        )
    except Exception as error:  # noqa: BLE001 - el informe sale igual, sin narrativa
        logger.warning("El analista falló: %s", error)
        return None
    return resultado.valor


def informe_final(
    resumen: ResumenCorrida, narrativa: BaseModel | None, *, narrativa_pedida: bool = True
) -> FinalReport:
    """El `FINAL_REPORT`. El aviso y las intervenciones los pone el código, nunca el LLM.

    `narrativa_pedida=False` indica que no se pidió narrativa (no es una falla del analista).
    """
    datos = narrativa.model_dump() if narrativa is not None else {}
    distribucion = (
        resumen.rondas[-1].distribucion if resumen.rondas else resumen.distribucion_inicial
    )
    partes = ", ".join(f"{p.value} {v:.0%}" for p, v in distribucion.items())
    base = f"Distribución final tras {resumen.rondas_completadas} rondas: {partes}."
    lideres_narrados: dict[str, str] = datos.get("lideres") or {}
    inflexiones_narradas: dict[str, str] = datos.get("puntos_inflexion") or {}
    lideres = []
    for i in resumen.lideres:
        a = resumen.agente(i)
        calculado = (f"{a.respuestas_recibidas} respuestas recibidas; influencia efectiva "
                     f"{a.influencia_efectiva:.2f}")  # fmt: skip
        motivo = lideres_narrados.get(i)
        lideres.append(
            LiderEmergente(agent_id=i, motivo=f"{motivo} ({calculado})" if motivo else calculado)
        )
    puntos = [
        PuntoInflexion(
            round=p.round,
            descripcion=inflexiones_narradas.get(f"ronda_{p.round}")
            or f"Mayor cambio en la distribución de posturas (distancia {p.distancia:.2f}).",
        )
        for p in resumen.puntos_inflexion
    ]
    limitaciones = list(LIMITACIONES_FIJAS) + list(datos.get("limitaciones") or [])
    if narrativa is not None:
        limitaciones.append(LIMITACION_NARRATIVA)
    if narrativa is None and narrativa_pedida:
        limitaciones.append(
            "Informe sin narrativa: el analista no respondió; solo cifras calculadas."
        )
    return FinalReport(
        resumen=f"{datos['resumen']} {base}" if datos.get("resumen") else base,
        consensos=list(datos.get("consensos") or []) or resumen.consensos,
        lideres=lideres,
        puntos_inflexion=puntos,
        limitaciones=limitaciones,
        aviso=AVISO,
        intervenciones=resumen.intervenciones,
    )
