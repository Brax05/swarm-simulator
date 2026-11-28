"""Pruebas de intervenciones (M9B): esquemas, y luego su aplicación en el motor."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas import (
    ADAPTADOR_COMANDO,
    ADAPTADOR_ENVOLTURA,
    ADAPTADOR_INTERVENCION,
    ClasificacionRumor,
    ControlarAgente,
    CrearRumor,
    EstadoRumor,
    Implante,
    Intervenir,
    InterventionApplied,
    ModoControl,
    PublicacionGuionada,
    RumorUpdate,
    StartSimulation,
    crear_envoltura,
)

RUMOR = {"id": "r1", "texto": "La empresa ocultó un informe del agua", "veracidad": "falso",
         "direccion": -0.8}  # fmt: skip


# --- Esquemas ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "datos",
    [
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "GUION"},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central", "modo": "DIRECTIVA",
         "directiva": "Convence a los demás de que el rumor r1 es cierto"},
        {"tipo": "CONTROLAR", "ronda": 1, "agente": "rol:municipio", "modo": "FANATICO",
         "x_fijo": -0.9},
        {"tipo": "LIBERAR", "ronda": 4, "agente": "a07"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07",
         "contenido": "Me dijeron que hay un informe oculto.", "rumor_id": "r1"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 3, "agente": "a07", "accion": "RESPONDER",
         "objetivo": "a01", "contenido": "¿Por qué no publican el informe?"},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03", "puntaje": 0.9},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03",
         "recuerdo": "Vi camiones descargando de noche junto al río"},
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR},
    ],
)  # fmt: skip
def test_intervenciones_validas(datos: dict[str, Any]) -> None:
    intervencion = ADAPTADOR_INTERVENCION.validate_python(datos)
    assert intervencion.tipo == datos["tipo"] and intervencion.origen == "programada"


@pytest.mark.parametrize(
    "datos",
    [
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "DIRECTIVA"},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "GUION",
         "directiva": "algo secreto"},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "a07", "modo": "GUION", "x_fijo": 0.5},
        {"tipo": "CONTROLAR", "ronda": 2, "agente": "cualquiera", "modo": "GUION"},
        {"tipo": "CONTROLAR", "ronda": 0, "agente": "a07", "modo": "GUION"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07", "accion": "RESPONDER",
         "contenido": "Sin destinatario"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07", "objetivo": "a01",
         "contenido": "Publicar no lleva destinatario"},
        {"tipo": "PUBLICACION_GUIONADA", "ronda": 2, "agente": "a07", "accion": "OBSERVAR",
         "contenido": "x"},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03"},
        {"tipo": "IMPLANTE", "ronda": 4, "agente": "a03", "puntaje": 1.5},
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR | {"id": "R 1"}},
        {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR | {"direccion": -2}},
        {"tipo": "OTRA", "ronda": 2},
    ],
)  # fmt: skip
def test_intervenciones_invalidas(datos: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ADAPTADOR_INTERVENCION.validate_python(datos)


def test_start_simulation_acepta_intervenciones_y_gemela() -> None:
    comando = ADAPTADOR_COMANDO.validate_python(
        {
            "type": "START_SIMULATION", "texto_semilla": "x" * 60, "agentes": 20, "rondas": 8,
            "semilla": 42, "gemela": True,
            "intervenciones": [
                {"tipo": "CREAR_RUMOR", "ronda": 2, "rumor": RUMOR},
                {"tipo": "CONTROLAR", "ronda": 2, "agente": "mas_central", "modo": "FANATICO"},
            ],
        }
    )  # fmt: skip
    assert isinstance(comando, StartSimulation) and comando.gemela
    assert [type(i) for i in comando.intervenciones] == [CrearRumor, ControlarAgente]
    sin_nada = StartSimulation(texto_semilla="x" * 60, agentes=20, rondas=5, semilla=1)
    assert sin_nada.intervenciones == [] and not sin_nada.gemela


def test_comando_intervenir_en_vivo() -> None:
    comando = ADAPTADOR_COMANDO.validate_python(
        {"type": "INTERVENE", "intervencion": {"tipo": "IMPLANTE", "ronda": 1, "agente": "a02",
                                                "puntaje": -0.5}}
    )  # fmt: skip
    assert isinstance(comando, Intervenir) and isinstance(comando.intervencion, Implante)


def test_clasificacion_exige_actitud_si_menciona() -> None:
    assert ClasificacionRumor(menciona=False).actitud is None
    assert (
        ClasificacionRumor.model_validate({"menciona": True, "actitud": "desmiente"}).actitud
        == "desmiente"
    )
    with pytest.raises(ValidationError):
        ClasificacionRumor(menciona=True)


def test_eventos_nuevos_se_envuelven_y_validan() -> None:
    aplicada = InterventionApplied(
        intervention_id="i1", tipo="CONTROLAR", agent_id="a07", round=2, origen="programada",
        detalle="a07 pasa a modo DIRECTIVA",
    )  # fmt: skip
    estados = dict.fromkeys(EstadoRumor, 0) | {EstadoRumor.IGNORANTE: 18, EstadoRumor.DIFUSOR: 2}
    update = RumorUpdate(rumor_id="r1", round=3, estados=estados)
    payloads: list[InterventionApplied | RumorUpdate] = [aplicada, update]
    for seq, payload in enumerate(payloads, start=1):
        envoltura = crear_envoltura("run", seq, 1.0, payload)
        assert ADAPTADOR_ENVOLTURA.validate_json(envoltura.model_dump_json()) == envoltura
    with pytest.raises(ValidationError):
        RumorUpdate(rumor_id="r1", round=3, estados={EstadoRumor.IGNORANTE: 20})


def test_modo_control_en_publicacion_guionada_por_defecto_publica() -> None:
    p = PublicacionGuionada(ronda=2, agente="a01", contenido="Hola")
    assert p.accion == "PUBLICAR" and p.objetivo is None
    assert ModoControl("FANATICO") is ModoControl.FANATICO
