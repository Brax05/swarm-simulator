"""Agentes controlados, guiones e implantes (ARQUITECTURA §5.6, PLAN M9B).

`GestorIntervenciones` guarda las intervenciones programadas y las que llegan en vivo, y las
aplica al inicio de cada ronda, **antes** de la instantánea. El motor le pregunta, turno a
turno, si un agente está controlado y cómo. Toda intervención aplicada queda registrada como un
`InterventionApplied`, que el motor publica (auditoría, Replay e informe).

Los rumores (`CrearRumor`) solo se registran aquí; su seguimiento vive en `rumores.py`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import yaml
from pydantic import ValidationError

from app.agent_factory import es_institucional
from app.config import ParametrosRegla
from app.schemas import (
    ADAPTADOR_INTERVENCION,
    Accion,
    ActitudPublicacion,
    ControlarAgente,
    CrearRumor,
    EstadoAgente,
    Implante,
    Intervencion,
    InterventionApplied,
    LiberarAgente,
    ModoControl,
    PerfilAgente,
    PublicacionGuionada,
    Rumor,
)
from app.stance import discretizar

INSTRUCCION_FANATICO = (
    "Mantén tu postura actual pase lo que pase: ningún argumento te hará cambiar de opinión. "
    "Defiéndela con convicción."
)
"""Agenda que recibe un agente en modo FANATICO (la regla de opinión tampoco se le aplica)."""


class ErrorIntervencion(ValueError):
    """Intervención que no se puede aplicar (agente inexistente, selector sin resultado…)."""


class MemoriaImplantable(Protocol):
    def implantar(
        self, ronda: int, accion: Accion, contenido: str, objetivo_nombre: str | None = None
    ) -> None: ...


@dataclass(frozen=True)
class Control:
    modo: ModoControl
    directiva: str | None = None
    x_fijo: float | None = None


def resolver_agente(
    selector: str, perfiles: Sequence[PerfilAgente], centralidad: Mapping[str, float]
) -> str:
    """Id del agente que indica `selector`: un id, `mas_central`, `menos_central` o
    `mas_influyente` (opcionalmente con `:a_favor`, `:en_contra` o `:neutral` para filtrar por
    postura inicial), o `rol:<texto>`. Los empates se resuelven por id, para ser deterministas."""
    ids = [p.id for p in perfiles]
    if selector in ids:
        return selector
    if selector == "institucional":
        institucionales = [p.id for p in perfiles if es_institucional(p.rol)]
        if not institucionales:
            raise ErrorIntervencion("Ningún agente tiene un rol institucional")
        return min(institucionales, key=lambda i: (-centralidad.get(i, 0.0), i))
    base, _, lado = selector.partition(":")
    if base in ("mas_central", "menos_central", "mas_influyente", "menos_influyente"):
        elegibles = [p for p in perfiles if not lado or _lado(p.sesgo_inicial) == lado]
        if not elegibles:
            raise ErrorIntervencion(f"Ningún agente empieza con postura {lado!r} ({selector})")
        if base in ("mas_influyente", "menos_influyente"):
            signo_i = -1 if base == "mas_influyente" else 1
            return min(elegibles, key=lambda p: (signo_i * p.influencia, p.id)).id
        signo = -1 if base == "mas_central" else 1
        return min(elegibles, key=lambda p: (signo * centralidad.get(p.id, 0.0), p.id)).id
    if selector.startswith("rol:"):
        buscado = selector.removeprefix("rol:").strip().casefold()
        candidatos = [p.id for p in perfiles if buscado in p.rol.casefold()]
        if candidatos:
            return min(candidatos, key=lambda i: (-centralidad.get(i, 0.0), i))
        raise ErrorIntervencion(f"Ningún agente tiene un rol que contenga {buscado!r}")
    raise ErrorIntervencion(f"No existe el agente {selector!r}")


UMBRAL_LADO = 0.33
"""Mismo τ que la regla por defecto: |sesgo| menor es neutral."""


def _lado(sesgo: float) -> str:
    if sesgo >= UMBRAL_LADO:
        return "a_favor"
    if sesgo <= -UMBRAL_LADO:
        return "en_contra"
    return "neutral"


def cargar_intervenciones(ruta: Path) -> list[Intervencion]:
    """Lee un archivo de experimento (YAML) con `rumores` e `intervenciones`.

    En `CREAR_RUMOR`, `rumor` puede ser el id de un rumor de la lista `rumores`. Ejemplo en
    `experimentos/intervenciones/rumor_central.yaml`.
    """
    try:
        datos: Any = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as error:
        raise ErrorIntervencion(f"No se pudo leer {ruta}: {error}") from error
    if not isinstance(datos, dict):
        raise ErrorIntervencion(f"{ruta}: se esperaba un mapa con 'rumores' e 'intervenciones'")
    rumores = {r.get("id"): r for r in datos.get("rumores") or [] if isinstance(r, dict)}
    resultado: list[Intervencion] = []
    for n, crudo in enumerate(datos.get("intervenciones") or [], start=1):
        entrada = dict(crudo) if isinstance(crudo, dict) else {}
        if entrada.get("tipo") == "CREAR_RUMOR" and isinstance(entrada.get("rumor"), str):
            if entrada["rumor"] not in rumores:
                raise ErrorIntervencion(f"{ruta}, intervención {n}: no existe el rumor "
                                        f"{entrada['rumor']!r} en 'rumores'")  # fmt: skip
            entrada["rumor"] = rumores[entrada["rumor"]]
        try:
            resultado.append(ADAPTADOR_INTERVENCION.validate_python(entrada))
        except ValidationError as error:
            detalle = "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()
            )
            raise ErrorIntervencion(f"{ruta}, intervención {n}: {detalle}") from error
    return resultado


def _agente_de(intervencion: Intervencion) -> str | None:
    return None if isinstance(intervencion, CrearRumor) else intervencion.agente


@dataclass
class GestorIntervenciones:
    """Calendario de intervenciones y estado de control de cada agente."""

    programadas: Sequence[Intervencion] = ()
    controles: dict[str, Control] = field(default_factory=dict)
    rumores: dict[str, Rumor] = field(default_factory=dict)
    historial: list[InterventionApplied] = field(default_factory=list)
    _por_ronda: dict[int, list[Intervencion]] = field(default_factory=dict)
    _guiones: dict[tuple[int, str], PublicacionGuionada] = field(default_factory=dict)
    _contador: int = 0

    def __post_init__(self) -> None:
        for intervencion in self.programadas:
            self._agendar(intervencion)

    def _agendar(self, intervencion: Intervencion) -> Intervencion:
        self._contador += 1
        if intervencion.id is None:
            intervencion = intervencion.model_copy(update={"id": f"i{self._contador}"})
        self._por_ronda.setdefault(intervencion.ronda, []).append(intervencion)
        return intervencion

    # --- validación y llegada en vivo ------------------------------------------------------

    def validar(self, perfiles: Sequence[PerfilAgente], centralidad: Mapping[str, float]) -> None:
        """Comprueba que todos los agentes de las intervenciones programadas existan."""
        for lista in self._por_ronda.values():
            for intervencion in lista:
                self._validar_una(intervencion, perfiles, centralidad)

    def _validar_una(
        self,
        intervencion: Intervencion,
        perfiles: Sequence[PerfilAgente],
        centralidad: Mapping[str, float],
    ) -> None:
        agente = _agente_de(intervencion)
        if agente is not None:
            resolver_agente(agente, perfiles, centralidad)
        if isinstance(intervencion, PublicacionGuionada) and intervencion.objetivo:
            resolver_agente(intervencion.objetivo, perfiles, centralidad)

    def en_vivo(
        self,
        intervencion: Intervencion,
        ronda_actual: int,
        perfiles: Sequence[PerfilAgente],
        centralidad: Mapping[str, float],
    ) -> str:
        """Agenda una intervención en vivo para la ronda siguiente y devuelve su id."""
        self._validar_una(intervencion, perfiles, centralidad)
        cambios = {"ronda": ronda_actual + 1, "origen": "en_vivo"}
        return self._agendar(intervencion.model_copy(update=cambios)).id or ""

    # --- aplicación al inicio de la ronda --------------------------------------------------

    def aplicar(
        self,
        ronda: int,
        perfiles: Sequence[PerfilAgente],
        centralidad: Mapping[str, float],
        estados: dict[str, EstadoAgente],
        memorias: Mapping[str, MemoriaImplantable],
        regla: ParametrosRegla,
    ) -> list[InterventionApplied]:
        """Aplica las intervenciones de `ronda` en orden de llegada. Modifica `estados`."""
        aplicadas = []
        for intervencion in self._por_ronda.pop(ronda, []):
            agente = _agente_de(intervencion)
            agent_id = resolver_agente(agente, perfiles, centralidad) if agente else None
            detalle = self._aplicar_una(
                intervencion, agent_id, ronda, perfiles, centralidad, estados, memorias, regla
            )
            registro = InterventionApplied(
                intervention_id=intervencion.id or "",
                tipo=intervencion.tipo,
                agent_id=agent_id,
                round=ronda,
                origen=intervencion.origen,
                detalle=detalle,
            )
            self.historial.append(registro)
            aplicadas.append(registro)
        return aplicadas

    def _aplicar_una(
        self,
        intervencion: Intervencion,
        agent_id: str | None,
        ronda: int,
        perfiles: Sequence[PerfilAgente],
        centralidad: Mapping[str, float],
        estados: dict[str, EstadoAgente],
        memorias: Mapping[str, MemoriaImplantable],
        regla: ParametrosRegla,
    ) -> str:
        if isinstance(intervencion, CrearRumor):
            rumor = intervencion.rumor
            self.rumores[rumor.id] = rumor
            return f"Rumor {rumor.id} ({rumor.veracidad}): «{rumor.texto}»"
        assert agent_id is not None
        if isinstance(intervencion, ControlarAgente):
            x_fijo = None
            if intervencion.modo is ModoControl.FANATICO:
                x_fijo = (
                    estados[agent_id].puntaje
                    if intervencion.x_fijo is None
                    else intervencion.x_fijo
                )
                _fijar_puntaje(estados, agent_id, x_fijo, regla)
            self.controles[agent_id] = Control(intervencion.modo, intervencion.directiva, x_fijo)
            extra = f": «{intervencion.directiva}»" if intervencion.directiva else ""
            extra += f" (puntaje fijo {x_fijo:+.2f})" if x_fijo is not None else ""
            return f"{agent_id} pasa a modo {intervencion.modo.value}{extra}"
        if isinstance(intervencion, LiberarAgente):
            anterior = self.controles.pop(agent_id, None)
            previo = anterior.modo.value if anterior else "sin control"
            return f"{agent_id} vuelve a su comportamiento normal (estaba en {previo})"
        if isinstance(intervencion, Implante):
            partes = []
            if intervencion.puntaje is not None:
                antes = estados[agent_id].puntaje
                _fijar_puntaje(estados, agent_id, intervencion.puntaje, regla)
                partes.append(f"puntaje {antes:+.2f} → {intervencion.puntaje:+.2f}")
            if intervencion.recuerdo is not None:
                # Como acción propia de la ronda anterior: el agente no sabe que se le implantó.
                memorias[agent_id].implantar(
                    max(1, ronda - 1), Accion.PUBLICAR, intervencion.recuerdo
                )
                partes.append(f"recuerdo «{intervencion.recuerdo}»")
            return f"Implante en {agent_id}: " + "; ".join(partes)
        # PublicacionGuionada: se guarda con el destinatario ya resuelto
        objetivo = (
            resolver_agente(intervencion.objetivo, perfiles, centralidad)
            if intervencion.objetivo
            else None
        )
        self._guiones[(ronda, agent_id)] = intervencion.model_copy(
            update={"agente": agent_id, "objetivo": objetivo}
        )
        destino = f" a {objetivo}" if objetivo else ""
        accion = f"{intervencion.accion.value}{destino}"
        return f"Guion de {agent_id} ({accion}): «{intervencion.contenido}»"

    # --- consultas del motor ----------------------------------------------------------------

    def control(self, agente: str) -> Control | None:
        return self.controles.get(agente)

    def guion(self, ronda: int, agente: str) -> PublicacionGuionada | None:
        return self._guiones.get((ronda, agente))

    def rumores_guionados(self, ronda: int) -> dict[str, tuple[str, ActitudPublicacion]]:
        """Agente → (rumor, actitud) de su publicación guionada de `ronda` (sin juez)."""
        return {
            agente: (g.rumor_id, ActitudPublicacion(g.actitud_rumor))
            for (r, agente), g in self._guiones.items()
            if r == ronda and g.rumor_id
        }

    def directivas(self) -> dict[str, str]:
        """Agente → texto de su directiva activa (para el prefiltro de rumores)."""
        return {a: c.directiva for a, c in self.controles.items() if c.directiva}

    def directiva_para(self, agente: str) -> str | None:
        """La agenda oculta que va en el prompt de `agente` (y en ningún otro)."""
        control = self.controles.get(agente)
        if control is None:
            return None
        if control.modo is ModoControl.FANATICO:
            return INSTRUCCION_FANATICO
        if control.modo is ModoControl.DIRECTIVA and control.directiva:
            mencionados = [r for r in self.rumores.values() if r.id in control.directiva]
            extra = "".join(f' El rumor {r.id} dice: "{r.texto}".' for r in mencionados)
            return control.directiva + extra
        return None


def _fijar_puntaje(
    estados: dict[str, EstadoAgente], agente: str, puntaje: float, regla: ParametrosRegla
) -> None:
    confianza = estados[agente].confianza
    estados[agente] = EstadoAgente(
        puntaje=puntaje,
        confianza=confianza,
        postura=discretizar(puntaje, confianza, regla.tau, regla.umbral_confianza),
    )
