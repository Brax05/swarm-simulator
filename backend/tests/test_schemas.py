"""Pruebas de los esquemas de dominio, extracción y protocolo (M1)."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.config import cargar_perfil
from app.schemas import (
    ADAPTADOR_COMANDO,
    ADAPTADOR_ENVOLTURA,
    Accion,
    AgentAction,
    Decision,
    EnlaceInit,
    ErrorPayload,
    EstadoAgente,
    Evaluacion,
    Extraccion,
    FinalReport,
    InjectEvent,
    LiderEmergente,
    NivelPersuasion,
    NodoInit,
    PauseResume,
    PerfilAgente,
    Postura,
    PuntoInflexion,
    Replay,
    ResumeFromSeq,
    RoundSummary,
    SimulationInit,
    StartSimulation,
    crear_envoltura,
    decision_desde_turno,
    esquema_llm,
    modelo_decision_turno,
)
from scripts.export_schema import exportar, generar

# ---------------------------------------------------------------------------
# Fábricas
# ---------------------------------------------------------------------------


def perfil_agente(**cambios: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "a01",
        "nombre": "Junta de Vecinos",
        "rol": "comunidad",
        "objetivo": "Proteger el agua del valle",
        "descripcion": "Organización vecinal",
        "sesgo_inicial": -0.6,
        "susceptibilidad": 0.4,
        "terquedad": 0.3,
        "apertura": 1.0,
        "influencia": 0.5,
        "temperatura": 0.7,
        "origen": "extraido",
    }
    return base | cambios


def decision(**cambios: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "accion": "PUBLICAR",
        "pensamiento": "Debo advertir a los vecinos",
        "contenido": "El agua del valle no se negocia.",
        "evaluaciones": [{"autor_id": "a02", "persuasion": "poco"}],
        "postura_declarada": "EN_CONTRA",
    }
    return base | cambios


DISTRIBUCION = {"A_FAVOR": 0.25, "EN_CONTRA": 0.5, "NEUTRAL": 0.15, "ESCEPTICO": 0.1}


def payloads_de_ejemplo() -> list[BaseModel]:
    return [
        SimulationInit(
            nodes=[
                NodoInit(
                    id="a01",
                    nombre="Junta",
                    rol="comunidad",
                    postura=Postura.EN_CONTRA,
                    puntaje=-0.6,
                    influencia=0.5,
                    origen="extraido",  # type: ignore[arg-type]
                )
            ],
            links=[EnlaceInit(origen="a01", destino="a02", tipo="conflicto", peso=0.8)],  # type: ignore[arg-type]
            rondas=5,
            semilla=42,
            config={"regla": {"variante": "completa"}},
        ),
        AgentAction(
            round=1,
            agent_id="a01",
            action=Accion.RESPONDER,
            target_id="a02",
            thought="...",
            content="No estoy de acuerdo",
            old_stance=Postura.NEUTRAL,
            new_stance=Postura.EN_CONTRA,
            score=-0.4,
            declared_stance=Postura.EN_CONTRA,
        ),
        RoundSummary(
            round=1,
            distribucion=DISTRIBUCION,  # type: ignore[arg-type]
            entropia=0.8,
            varianza=0.2,
            duracion_s=12.5,
        ),
        FinalReport(
            resumen="La comunidad se polarizó.",
            lideres=[LiderEmergente(agent_id="a03", motivo="más respuestas recibidas")],
            puntos_inflexion=[PuntoInflexion(round=3, descripcion="filtración del informe")],
            aviso="Simulación exploratoria; no constituye predicción.",
        ),
        ErrorPayload(code="LLM_NO_DISPONIBLE", message="Ollama no responde", recoverable=False),
    ]


# ---------------------------------------------------------------------------
# Dominio
# ---------------------------------------------------------------------------


def test_perfil_agente_valido() -> None:
    perfil = PerfilAgente.model_validate(perfil_agente())
    assert perfil.origen == "extraido"


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("sesgo_inicial", 1.1),
        ("susceptibilidad", -0.1),
        ("terquedad", 1.01),
        ("apertura", 0),
        ("apertura", 2.1),
        ("influencia", 2),
        ("temperatura", 0.05),
        ("id", "agente1"),
        ("origen", "inventado"),
    ],
)
def test_perfil_agente_fuera_de_rango(campo: str, valor: Any) -> None:
    with pytest.raises(ValidationError):
        PerfilAgente.model_validate(perfil_agente(**{campo: valor}))


def test_perfil_agente_es_inmutable() -> None:
    perfil = PerfilAgente.model_validate(perfil_agente())
    with pytest.raises(ValidationError):
        perfil.sesgo_inicial = 0.0


def test_perfil_agente_rechaza_campos_extra() -> None:
    with pytest.raises(ValidationError):
        PerfilAgente.model_validate(perfil_agente(poder_secreto=1))


def test_estado_agente_rangos() -> None:
    EstadoAgente(puntaje=-1, confianza=1, postura=Postura.EN_CONTRA)
    with pytest.raises(ValidationError):
        EstadoAgente(puntaje=1.5, confianza=0.5, postura=Postura.A_FAVOR)


# ---------------------------------------------------------------------------
# Decision
# ---------------------------------------------------------------------------


def test_decision_publicar_valida() -> None:
    d = Decision.model_validate(decision())
    assert d.accion is Accion.PUBLICAR
    assert d.evaluaciones == [Evaluacion(autor_id="a02", persuasion=NivelPersuasion.POCO)]
    assert d.evaluaciones[0].valor == 0.25


def test_responder_sin_objetivo_falla() -> None:
    with pytest.raises(ValidationError, match="RESPONDER requiere objetivo_id"):
        Decision.model_validate(decision(accion="RESPONDER"))


def test_responder_con_objetivo_valida() -> None:
    d = Decision.model_validate(decision(accion="RESPONDER", objetivo_id="a02"))
    assert d.objetivo_id == "a02"


@pytest.mark.parametrize("accion", ["PUBLICAR", "RESPONDER"])
def test_publicar_o_responder_sin_contenido_falla(accion: str) -> None:
    with pytest.raises(ValidationError, match="contenido no vacío"):
        Decision.model_validate(decision(accion=accion, objetivo_id="a02", contenido="   "))


def test_observar_admite_contenido_vacio() -> None:
    d = Decision.model_validate(decision(accion="OBSERVAR", contenido=""))
    assert d.contenido == ""


def test_objetivo_fuera_de_responder_se_descarta() -> None:
    d = Decision.model_validate(decision(accion="PUBLICAR", objetivo_id="a09"))
    assert d.objetivo_id is None


def test_evaluaciones_repetidas_fallan() -> None:
    repetidas = [
        {"autor_id": "a02", "persuasion": "nada"},
        {"autor_id": "a02", "persuasion": "mucho"},
    ]
    with pytest.raises(ValidationError, match="repetidas"):
        Decision.model_validate(decision(evaluaciones=repetidas))


def test_maximo_cinco_evaluaciones() -> None:
    seis = [{"autor_id": f"a{i:02d}", "persuasion": "algo"} for i in range(2, 8)]
    with pytest.raises(ValidationError):
        Decision.model_validate(decision(evaluaciones=seis))


def test_persuasion_fuera_de_la_escala() -> None:
    with pytest.raises(ValidationError):
        Decision.model_validate(decision(evaluaciones=[{"autor_id": "a02", "persuasion": 0.7}]))


def test_decision_rechaza_campos_extra() -> None:
    with pytest.raises(ValidationError):
        Decision.model_validate(decision(emocion="ira"))


# ---------------------------------------------------------------------------
# Extracción
# ---------------------------------------------------------------------------


def test_extraccion_valida_y_tipos_de_relacion() -> None:
    extraccion = Extraccion.model_validate(
        {
            "actores": [
                {
                    "nombre": "Minera Andalí",
                    "rol": "empresa",
                    "descripcion": "Empresa del proyecto",
                    "objetivo": "Aprobar el proyecto",
                    "postura_sugerida": "muy_a_favor",
                    "cita": "Minera Andalí presentó el proyecto",
                }
            ],
            "relaciones": [
                {
                    "origen": "Minera Andalí",
                    "destino": "Sindicato",
                    "tipo": "dependencia",
                    "intensidad": "fuerte",
                }
            ],
        }
    )
    assert extraccion.relaciones[0].tipo == "dependencia"
    with pytest.raises(ValidationError):
        Extraccion.model_validate({"actores": [], "relaciones": []})


# ---------------------------------------------------------------------------
# Protocolo: envolturas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("payload", payloads_de_ejemplo(), ids=lambda p: type(p).__name__)
def test_envoltura_ida_y_vuelta(payload: Any) -> None:
    envoltura = crear_envoltura("2026-11-28T10-15-03_a1f3", 7, 1764324903.41, payload)
    texto = envoltura.model_dump_json()
    recuperada = ADAPTADOR_ENVOLTURA.validate_json(texto)
    assert recuperada == envoltura
    assert type(recuperada.payload) is type(payload)
    datos = json.loads(texto)
    assert datos["v"] == 1 and datos["seq"] == 7


def test_envoltura_tipo_y_payload_deben_coincidir() -> None:
    accion = payloads_de_ejemplo()[1].model_dump(mode="json")
    with pytest.raises(ValidationError):
        ADAPTADOR_ENVOLTURA.validate_python(
            {"v": 1, "run_id": "r", "seq": 1, "ts": 0.0, "type": "ROUND_SUMMARY", "payload": accion}
        )


@pytest.mark.parametrize("cambio", [{"v": 2}, {"seq": 0}, {"run_id": ""}, {"type": "OTRO"}])
def test_envoltura_invalida(cambio: dict[str, Any]) -> None:
    error = payloads_de_ejemplo()[4].model_dump(mode="json")
    datos = {"v": 1, "run_id": "r", "seq": 1, "ts": 0.0, "type": "ERROR", "payload": error}
    with pytest.raises(ValidationError):
        ADAPTADOR_ENVOLTURA.validate_python(datos | cambio)


def test_resumen_de_ronda_exige_las_cuatro_posturas() -> None:
    incompleta = {"A_FAVOR": 0.5, "EN_CONTRA": 0.5}
    with pytest.raises(ValidationError, match="cuatro posturas"):
        RoundSummary(round=1, distribucion=incompleta, entropia=0.5, varianza=0, duracion_s=1)  # type: ignore[arg-type]


def test_resumen_de_ronda_debe_sumar_uno() -> None:
    mala = DISTRIBUCION | {"A_FAVOR": 0.5}
    with pytest.raises(ValidationError, match="sumar 1"):
        RoundSummary(round=1, distribucion=mala, entropia=0.5, varianza=0, duracion_s=1)  # type: ignore[arg-type]


def test_resumen_de_ronda_sin_negativos() -> None:
    negativa = {"A_FAVOR": 1.2, "EN_CONTRA": -0.2, "NEUTRAL": 0.0, "ESCEPTICO": 0.0}
    with pytest.raises(ValidationError, match="negativos"):
        RoundSummary(round=1, distribucion=negativa, entropia=0.5, varianza=0, duracion_s=1)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Protocolo: comandos
# ---------------------------------------------------------------------------

TEXTO = "En el Valle de Quillahue, la Minera Andalí propone un proyecto que divide a la comunidad."


@pytest.mark.parametrize(
    "comando,clase",
    [
        ({"type": "START_SIMULATION", "texto_semilla": TEXTO, "agentes": 20, "rondas": 5,
          "semilla": 42}, StartSimulation),
        ({"type": "INJECT_EVENT", "texto": "Se filtra un informe", "direccion": -0.6,
          "intensidad": 0.8}, InjectEvent),
        ({"type": "PAUSE_RESUME", "pausar": True}, PauseResume),
        ({"type": "REPLAY", "run_id": "r1", "velocidad": 2}, Replay),
        ({"type": "RESUME_FROM_SEQ", "run_id": "r1", "seq": 0}, ResumeFromSeq),
    ],
)  # fmt: skip
def test_comandos_se_discriminan_por_tipo(comando: dict[str, Any], clase: type) -> None:
    resultado = ADAPTADOR_COMANDO.validate_python(comando)
    assert type(resultado) is clase
    assert ADAPTADOR_COMANDO.validate_json(ADAPTADOR_COMANDO.dump_json(resultado)) == resultado


@pytest.mark.parametrize(
    "comando",
    [
        {"type": "START_SIMULATION", "texto_semilla": "corto", "agentes": 20, "rondas": 5,
         "semilla": 1},
        {"type": "START_SIMULATION", "texto_semilla": TEXTO, "agentes": 20, "rondas": 21,
         "semilla": 1},
        {"type": "START_SIMULATION", "texto_semilla": TEXTO, "agentes": 1, "rondas": 5,
         "semilla": 1},
        {"type": "INJECT_EVENT", "texto": "Algo pasa", "direccion": -1.5, "intensidad": 0.5},
        {"type": "INJECT_EVENT", "texto": "Algo pasa", "direccion": 0, "intensidad": 2},
        {"type": "REPLAY", "run_id": "r1", "velocidad": 50},
        {"type": "RESUME_FROM_SEQ", "run_id": "r1", "seq": -1},
        {"type": "BORRAR_TODO"},
    ],
)  # fmt: skip
def test_comandos_invalidos(comando: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ADAPTADOR_COMANDO.validate_python(comando)


def test_start_simulation_contra_perfil() -> None:
    perfil = cargar_perfil("laptop-6gb")

    def comando(agentes: int) -> StartSimulation:
        return StartSimulation(texto_semilla=TEXTO, agentes=agentes, rondas=5, semilla=1)

    assert comando(20).errores_contra_perfil(perfil) == []
    errores = comando(200).errores_contra_perfil(perfil)
    assert errores and "laptop-6gb" in errores[0]


def test_start_simulation_regla_por_defecto() -> None:
    cmd = StartSimulation(texto_semilla=TEXTO, agentes=20, rondas=5, semilla=1)
    assert cmd.regla.variante == "completa"
    assert cmd.modelo is None


# ---------------------------------------------------------------------------
# Esquemas exportados
# ---------------------------------------------------------------------------


def sin_referencias(nodo: Any) -> bool:
    if isinstance(nodo, dict):
        return (
            "$ref" not in nodo and "$defs" not in nodo and all(map(sin_referencias, nodo.values()))
        )
    if isinstance(nodo, list):
        return all(map(sin_referencias, nodo))
    return True


@pytest.mark.parametrize("modelo", [Decision, Extraccion])
def test_esquema_llm_es_autocontenido(modelo: type[BaseModel]) -> None:
    esquema = esquema_llm(modelo)
    assert sin_referencias(esquema)
    assert esquema["type"] == "object"
    json.dumps(esquema)


def test_esquema_llm_conserva_enumeraciones() -> None:
    esquema = esquema_llm(Decision)
    assert set(esquema["properties"]["accion"]["enum"]) == {a.value for a in Accion}
    assert set(esquema["properties"]["postura_declarada"]["enum"]) == {p.value for p in Postura}


def test_esquema_llm_detecta_referencias_circulares() -> None:
    class Nodo(BaseModel):
        hijos: list["Nodo"] = []

    Nodo.model_rebuild()
    with pytest.raises(ValueError, match="circular"):
        esquema_llm(Nodo)


def test_exportar_esquema_del_protocolo(tmp_path: Path) -> None:
    ruta = exportar(tmp_path / "sub" / "schema.json")
    esquema = json.loads(ruta.read_text(encoding="utf-8"))
    assert esquema == json.loads(json.dumps(generar()))
    assert esquema["title"] == "ProtocoloSimulador"
    nombres = set(esquema["$defs"])
    assert {"EnvAgentAction", "StartSimulation", "RoundSummary", "Postura"} <= nombres


def test_escala_de_persuasion_cubre_cero_a_uno() -> None:
    valores = [Evaluacion(autor_id="a02", persuasion=n).valor for n in NivelPersuasion]
    assert valores == sorted(valores)
    assert valores[0] == 0.0 and valores[-1] == 1.0
    assert len(set(valores)) == len(NivelPersuasion)


def test_esquema_llm_restringe_persuasion_a_la_escala() -> None:
    items = esquema_llm(Decision)["properties"]["evaluaciones"]["items"]
    assert set(items["properties"]["persuasion"]["enum"]) == {n.value for n in NivelPersuasion}


# ---------------------------------------------------------------------------
# Esquema de decisión por turno (ADR-005)
# ---------------------------------------------------------------------------


def test_turno_sin_mensajes_solo_publica_u_observa() -> None:
    esquema = esquema_llm(modelo_decision_turno([]))
    assert set(esquema["properties"]["accion"]["enum"]) == {"PUBLICAR", "OBSERVAR"}
    assert "evaluaciones" not in esquema["properties"]


def test_turno_con_mensajes_cierra_acciones_y_evaluaciones() -> None:
    esquema = esquema_llm(modelo_decision_turno(["a02", "a05"]))
    assert set(esquema["properties"]["accion"]["enum"]) == {
        "PUBLICAR",
        "OBSERVAR",
        "RESPONDER_a02",
        "RESPONDER_a05",
    }
    evaluaciones = esquema["properties"]["evaluaciones"]
    assert set(evaluaciones["required"]) == {"a02", "a05"}
    assert evaluaciones["additionalProperties"] is False
    assert set(esquema["required"]) == set(esquema["properties"])
    assert next(iter(esquema["properties"])) == "pensamiento"


def salida_turno(**cambios: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "pensamiento": "La minera minimiza el riesgo",
        "evaluaciones": {"a02": "poco", "a05": "algo"},
        "accion": "RESPONDER_a05",
        "contenido": "Los empleos no valen más que el agua.",
        "postura_declarada": "EN_CONTRA",
    }
    return base | cambios


def test_responder_se_convierte_a_decision() -> None:
    modelo = modelo_decision_turno(["a02", "a05"])
    d = decision_desde_turno(modelo.model_validate(salida_turno()))
    assert d.accion is Accion.RESPONDER and d.objetivo_id == "a05"
    assert {(e.autor_id, e.valor) for e in d.evaluaciones} == {("a02", 0.25), ("a05", 0.5)}


def test_publicar_se_convierte_sin_objetivo() -> None:
    modelo = modelo_decision_turno(["a02", "a05"])
    d = decision_desde_turno(modelo.model_validate(salida_turno(accion="PUBLICAR")))
    assert d.accion is Accion.PUBLICAR and d.objetivo_id is None


def test_observar_sin_mensajes() -> None:
    modelo = modelo_decision_turno([])
    salida = salida_turno(accion="OBSERVAR", contenido="")
    del salida["evaluaciones"]
    d = decision_desde_turno(modelo.model_validate(salida))
    assert d.accion is Accion.OBSERVAR and d.evaluaciones == []


def test_observar_descarta_el_contenido_escrito() -> None:
    modelo = modelo_decision_turno(["a02", "a05"])
    salida = salida_turno(accion="OBSERVAR", contenido="Igual escribí esto.")
    d = decision_desde_turno(modelo.model_validate(salida))
    assert d.accion is Accion.OBSERVAR and d.contenido == ""
    assert len(d.evaluaciones) == 2  # las evaluaciones sí cuentan


@pytest.mark.parametrize(
    "cambio",
    [
        {"accion": "RESPONDER_a09"},
        {"accion": "RESPONDER"},
        {"evaluaciones": {"a02": "poco"}},
        {"evaluaciones": {"a02": "poco", "a05": "algo", "a09": "mucho"}},
        {"evaluaciones": {"a02": "poco", "a05": 0.5}},
    ],
)
def test_salida_de_turno_invalida(cambio: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        modelo_decision_turno(["a02", "a05"]).model_validate(salida_turno(**cambio))


@pytest.mark.parametrize("ids", [["a02", "a02"], ["x1"], ["a02; DROP"]])
def test_ids_de_turno_invalidos(ids: list[str]) -> None:
    with pytest.raises(ValueError):
        modelo_decision_turno(ids)
