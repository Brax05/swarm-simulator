"""Etiquetado de rumores, estados por agente y cascadas (ARQUITECTURA §5.6, PLAN M9B).

Ciclo de un rumor en cada ronda:

1. **Turno:** si un agente recibe un mensaje etiquetado con un rumor, su prompt lo nombra y su
   esquema de decisión exige `creencia_rumores` (cree / duda / rechaza). Si lo cree, el término
   de rumores de la regla mueve su opinión (`stance.calcular_efecto_rumores`).
2. **Cierre:** las publicaciones candidatas (prefiltro) pasan por el juez, que dice si mencionan
   el rumor y si lo afirman, lo dudan o lo desmienten. Las guionadas con `rumor_id` se etiquetan
   sin juez.
3. **Estados:** recibir → EXPUESTO; declarar → CREYENTE / DUDOSO / RECHAZA; publicar afirmándolo
   → DIFUSOR; desmintiéndolo → RECHAZA. Quien pasa a creerlo registra una arista de cascada
   desde quienes se lo contaron.

Las etiquetas son internas: los agentes nunca ven la clasificación del juez.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.evaluation import similitud_maxima
from app.llm_client import ClienteLLM
from app.schemas import (
    Accion,
    ActitudCreencia,
    ActitudPublicacion,
    AristaRumor,
    ClasificacionRumor,
    CreenciaRumor,
    EstadoRumor,
    PublicacionRumor,
    Rumor,
    RumorUpdate,
)
from app.seleccion import Publicacion

logger = logging.getLogger("app.rumores")

UMBRAL_SIMILITUD = 0.25
"""Similitud TF-IDF mínima con el texto del rumor para que una publicación sea candidata."""

CREEN = (EstadoRumor.CREYENTE, EstadoRumor.DIFUSOR)

Motivo = Literal["similitud", "respuesta", "expuesto", "directiva"]

SISTEMA_JUEZ = """Eres un verificador que clasifica publicaciones de una red social ficticia. \
Respondes solo con el JSON pedido.

Se te da un RUMOR y una PUBLICACIÓN. Decide:
- "menciona": true si la publicación se refiere a lo que afirma el rumor, aunque use otras \
palabras, lo cuente a medias o aluda a él de forma indirecta (por ejemplo, "el informe \
mencionado"); false si habla de otra cosa, aunque el tema general sea parecido.
- "actitud" (solo si menciona):
  - "afirma": lo presenta como un hecho cierto ("la empresa ocultó…", "el informe oculto…").
  - "duda": lo presenta como acusación, rumor o posibilidad; pide pruebas, dice que lo va a \
verificar o revisar, o usa condicional ("habría", "posible", "se dice").
  - "desmiente": lo niega o lo contradice.
  Si no menciona, null."""


def mensajes_juez(rumor: Rumor, publicacion: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SISTEMA_JUEZ},
        {
            "role": "user",
            "content": f"RUMOR: «{rumor.texto}»\n\nPUBLICACIÓN: «{publicacion}»\n\nClasifica.",
        },
    ]


def con_rumores(
    mensajes: Sequence[dict[str, str]], rumores: Sequence[Rumor]
) -> list[dict[str, str]]:
    """Agrega al último mensaje del usuario los rumores que circulan en lo que recibió."""
    if not rumores:
        return list(mensajes)
    lista = "\n".join(f"- [{r.id}] «{r.texto}»" for r in rumores)
    bloque = (
        f"\n\nRUMORES EN LOS MENSAJES QUE RECIBISTE:\n{lista}\n"
        'Indica en "creencia_rumores", para cada uno, si lo crees ("cree"), si dudas ("duda") '
        'o si lo rechazas ("rechaza"), según lo que sabes y quién te lo contó.'
    )
    copia = [dict(m) for m in mensajes]
    ultimo = max(i for i, m in enumerate(copia) if m["role"] == "user")
    copia[ultimo]["content"] += bloque
    return copia


@dataclass(frozen=True)
class Candidata:
    autor_id: str
    rumor_id: str
    contenido: str
    motivo: Motivo


@dataclass
class SeguimientoRumores:
    """Estados de cada agente por rumor, etiquetas de publicaciones y aristas de la cascada."""

    rumores: dict[str, Rumor] = field(default_factory=dict)
    estados: dict[str, dict[str, EstadoRumor]] = field(default_factory=dict)
    etiquetas: dict[tuple[int, str], dict[str, ActitudPublicacion]] = field(default_factory=dict)
    """(ronda, autor) → rumor → actitud de su publicación de esa ronda."""
    aristas: list[AristaRumor] = field(default_factory=list)
    motivos: dict[Motivo, int] = field(default_factory=dict)
    """Cuántas candidatas aportó cada condición del prefiltro (para calibrarlo)."""

    @property
    def activos(self) -> bool:
        return bool(self.rumores)

    def registrar(self, rumor: Rumor, agentes: Sequence[str]) -> None:
        if rumor.id not in self.rumores:
            self.rumores[rumor.id] = rumor
            self.estados[rumor.id] = dict.fromkeys(agentes, EstadoRumor.IGNORANTE)

    def etiquetas_de(self, ronda: int, autor: str) -> dict[str, ActitudPublicacion]:
        return self.etiquetas.get((ronda, autor), {})

    def creidos(self, agente: str, creencias: Sequence[CreenciaRumor] = ()) -> list[Rumor]:
        """Rumores que `agente` cree tras su turno: lo que declaró ahora o, si no se pronunció
        sobre un rumor, lo que ya creía."""
        declaradas = {c.rumor_id: c.actitud for c in creencias}
        resultado = []
        for rid, rumor in self.rumores.items():
            actitud = declaradas.get(rid)
            cree = (
                actitud is ActitudCreencia.CREE
                if actitud is not None
                else self.estados[rid].get(agente) in CREEN
            )
            if cree:
                resultado.append(rumor)
        return resultado

    # --- cierre de ronda --------------------------------------------------------------------

    def candidatas(
        self,
        ronda: int,
        publicaciones: Sequence[Publicacion],
        recibidos: Mapping[str, Mapping[str, Sequence[str]]],
        directivas: Mapping[str, str],
    ) -> list[Candidata]:
        """Prefiltro: qué publicaciones de `ronda` vale la pena pasar por el juez, por rumor.

        Condiciones (basta una): similitud TF-IDF ≥ umbral; responde a una publicación de la
        ronda anterior etiquetada con el rumor; su autor ya estaba expuesto o lo recibió en esta
        ronda; su autor tiene una directiva que nombra el rumor.
        """
        resultado = []
        for pub in publicaciones:
            for rid, rumor in self.rumores.items():
                motivo = self._motivo(ronda, pub, rid, rumor, recibidos, directivas)
                if motivo is not None:
                    self.motivos[motivo] = self.motivos.get(motivo, 0) + 1
                    resultado.append(Candidata(pub.autor_id, rid, pub.contenido, motivo))
        return resultado

    def _motivo(
        self,
        ronda: int,
        pub: Publicacion,
        rid: str,
        rumor: Rumor,
        recibidos: Mapping[str, Mapping[str, Sequence[str]]],
        directivas: Mapping[str, str],
    ) -> Motivo | None:
        if similitud_maxima(pub.contenido, [rumor.texto]) >= UMBRAL_SIMILITUD:
            return "similitud"
        if (
            pub.accion is Accion.RESPONDER
            and pub.objetivo_id
            and rid in self.etiquetas_de(ronda - 1, pub.objetivo_id)
        ):
            return "respuesta"
        estado = self.estados[rid].get(pub.autor_id, EstadoRumor.IGNORANTE)
        if estado is not EstadoRumor.IGNORANTE or rid in recibidos.get(pub.autor_id, {}):
            return "expuesto"
        if rid in directivas.get(pub.autor_id, ""):
            return "directiva"
        return None

    def cerrar_ronda(
        self,
        ronda: int,
        recibidos: Mapping[str, Mapping[str, Sequence[str]]],
        creencias: Mapping[str, Sequence[CreenciaRumor]],
        clasificadas: Mapping[tuple[str, str], ActitudPublicacion],
        guionadas: Mapping[str, tuple[str, ActitudPublicacion]],
    ) -> list[RumorUpdate]:
        """Actualiza estados, etiquetas y cascada. `recibidos`: agente → rumor → autores que se
        lo contaron; `clasificadas`: (autor, rumor) → actitud según el juez; `guionadas`:
        autor → rumor de su publicación guionada."""
        actualizaciones = []
        for rid in self.rumores:
            estados = self.estados[rid]
            previos = dict(estados)
            publicaciones: list[PublicacionRumor] = []
            for agente, autores in recibidos.items():
                if rid in autores and estados.get(agente) is EstadoRumor.IGNORANTE:
                    estados[agente] = EstadoRumor.EXPUESTO
            for agente, lista in creencias.items():
                for c in lista:
                    if c.rumor_id == rid and estados.get(agente) is not EstadoRumor.DIFUSOR:
                        estados[agente] = _DESDE_CREENCIA[c.actitud]
            for autor in sorted({a for a, r in clasificadas if r == rid} | _de(guionadas, rid)):
                guion = guionadas.get(autor)
                guionada = guion is not None and guion[0] == rid
                actitud = guion[1] if guion and guionada else clasificadas[(autor, rid)]
                self.etiquetas.setdefault((ronda, autor), {})[rid] = actitud
                estados[autor] = _DESDE_PUBLICACION[actitud]
                publicaciones.append(
                    PublicacionRumor(agent_id=autor, actitud=actitud, guionada=guionada)
                )
            nuevas = self._cascada(ronda, rid, previos, estados, recibidos)
            conteo = dict.fromkeys(EstadoRumor, 0)
            for estado in estados.values():
                conteo[estado] += 1
            actualizaciones.append(
                RumorUpdate(
                    rumor_id=rid,
                    round=ronda,
                    estados=conteo,
                    publicaciones=publicaciones,
                    aristas_nuevas=nuevas,
                )  # fmt: skip
            )
        return actualizaciones

    def _cascada(
        self,
        ronda: int,
        rid: str,
        previos: Mapping[str, EstadoRumor],
        estados: Mapping[str, EstadoRumor],
        recibidos: Mapping[str, Mapping[str, Sequence[str]]],
    ) -> list[AristaRumor]:
        nuevas = []
        for agente, estado in sorted(estados.items()):
            if estado in CREEN and previos.get(agente) not in CREEN:
                for autor in sorted(set(recibidos.get(agente, {}).get(rid, ()))):
                    nuevas.append(AristaRumor(origen=autor, destino=agente, round=ronda))
        self.aristas += nuevas
        return nuevas


_DESDE_CREENCIA = {
    ActitudCreencia.CREE: EstadoRumor.CREYENTE,
    ActitudCreencia.DUDA: EstadoRumor.DUDOSO,
    ActitudCreencia.RECHAZA: EstadoRumor.RECHAZA,
}
_DESDE_PUBLICACION = {
    ActitudPublicacion.AFIRMA: EstadoRumor.DIFUSOR,
    ActitudPublicacion.DUDA: EstadoRumor.DUDOSO,
    ActitudPublicacion.DESMIENTE: EstadoRumor.RECHAZA,
}


def _de(guionadas: Mapping[str, tuple[str, ActitudPublicacion]], rid: str) -> set[str]:
    return {autor for autor, (r, _) in guionadas.items() if r == rid}


async def juzgar(
    cliente: ClienteLLM, candidatas: Sequence[Candidata], rumores: Mapping[str, Rumor], semilla: int
) -> tuple[dict[tuple[str, str], ActitudPublicacion], int]:
    """Clasifica las candidatas con el juez (temperatura 0). Devuelve las que mencionan el rumor
    y la cantidad de llamadas. Una salida inválida tras los reintentos cuenta como "no menciona"."""
    clasificadas: dict[tuple[str, str], ActitudPublicacion] = {}
    for c in candidatas:
        resultado = await cliente.generar(
            mensajes_juez(rumores[c.rumor_id], c.contenido), ClasificacionRumor, rol="juez",
            temperatura=0.0, semilla=semilla,
        )  # fmt: skip
        valor = resultado.valor
        if valor is None:
            logger.warning("Juez sin respuesta válida para %s / %s", c.autor_id, c.rumor_id)
        elif valor.menciona and valor.actitud is not None:
            clasificadas[(c.autor_id, c.rumor_id)] = valor.actitud
    return clasificadas, len(candidatas)
