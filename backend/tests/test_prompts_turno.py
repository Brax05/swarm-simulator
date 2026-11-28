"""Pruebas del constructor de prompts de turno y presupuesto de tokens (M9 / T-008)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from app.prompts_turno import (
    EventoTurno,
    MensajeTurno,
    construir_mensajes_turno,
    describir_postura,
    estimar_tokens,
)
from app.schemas import EstadoAgente, Origen, PerfilAgente, Postura


def _perfil() -> PerfilAgente:
    return PerfilAgente(
        id="a04",
        nombre="Junta Vecinal de Villa Alborada",
        rol="comunidad",
        objetivo="Proteger la salud, calidad de vida y futuro económico de las familias del valle.",
        descripcion="Representas a las familias cercanas a la cabecera del Valle de Quillahue.",
        sesgo_inicial=-0.1,
        susceptibilidad=0.5,
        terquedad=0.3,
        apertura=1.0,
        influencia=0.68,
        temperatura=0.7,
        origen=Origen.EXTRAIDO,
    )


def _estado(puntaje: float = -0.1, confianza: float = 0.3) -> EstadoAgente:
    return EstadoAgente(puntaje=puntaje, confianza=confianza, postura=Postura.ESCEPTICO)


@pytest.mark.parametrize(
    ("puntaje", "confianza", "esperado"),
    [
        (0.85, 0.8, "Apoyas firmemente"),
        (0.67, 0.5, "Apoyas firmemente"),
        (0.66, 0.5, "Te inclinas a favor"),
        (0.34, 0.5, "Te inclinas a favor"),
        (0.33, 0.6, "posición intermedia"),
        (0.0, 0.5, "posición intermedia"),
        (-0.33, 0.5, "posición intermedia"),
        (0.0, 0.49, "Dudas"),
        (-0.34, 0.5, "Te inclinas en contra"),
        (-0.66, 0.5, "Te inclinas en contra"),
        (-0.67, 0.5, "Te opones firmemente"),
        (-0.95, 0.9, "Te opones firmemente"),
    ],
)
def test_describir_postura_franjas_bordes_y_sin_digitos(
    puntaje: float,
    confianza: float,
    esperado: str,
) -> None:
    texto = describir_postura(puntaje, confianza, tau=0.33, umbral_confianza=0.5)
    assert esperado in texto
    assert not re.search(r"\d", texto)


def test_estimar_tokens() -> None:
    assert estimar_tokens("") == 0
    assert estimar_tokens("abcdefg") == 2
    assert estimar_tokens("a" * 8) == 3


def test_estructura_secciones_directiva_y_mensajes_dirigidos() -> None:
    mensajes = [
        MensajeTurno(
            "a06", "Colectivo Defensa del Torcaza", "ambiental", "Cuidemos el agua.", True
        ),
        MensajeTurno("a01", "Minera Andalí", "empresa minera", "Crearemos empleo.", False),
    ]
    eventos = [EventoTurno("ev1", "Se difunde un informe preliminar sobre el río Torcaza.")]

    sin_dir = construir_mensajes_turno(
        perfil=_perfil(),
        estado=_estado(),
        situacion_inicial="Resumen del proyecto Quebrada Alta.",
        memoria="- Ronda 1: publicaste: «Pedimos claridad.»",
        mensajes=mensajes,
        eventos=eventos,
        ronda=2,
        rondas_totales=5,
        tau=0.33,
        umbral_confianza=0.5,
    )
    assert [m["role"] for m in sin_dir.mensajes] == ["system", "user"]
    sys_sin = sin_dir.mensajes[0]["content"]
    user_sin = sin_dir.mensajes[1]["content"]
    assert "Agenda personal" not in sys_sin
    assert "RESPONDER_<id>" in sys_sin
    linea_a06 = (
        "- [a06] Colectivo Defensa del Torcaza (ambiental) [en respuesta a ti]: Cuidemos el agua."
    )
    assert linea_a06 in user_sin.splitlines()
    assert "- [a01] Minera Andalí (empresa minera): Crearemos empleo." in user_sin
    assert sin_dir.ids_mensajes == ["a06", "a01"]
    assert sin_dir.recortes == []
    assert not sin_dir.excede_limite

    # Verificar orden de secciones en user
    secciones = [
        "SITUACIÓN INICIAL:",
        "EVENTOS ACTIVOS:",
        "TU MEMORIA:",
        "MENSAJES RECIBIDOS:",
        "INSTRUCCIÓN:",
    ]
    posiciones = [user_sin.index(s) for s in secciones]
    assert posiciones == sorted(posiciones)

    # Con directiva: aparece solo en system
    con_dir = construir_mensajes_turno(
        perfil=_perfil(),
        estado=_estado(),
        situacion_inicial="Resumen del proyecto Quebrada Alta.",
        memoria="",
        mensajes=[],
        eventos=[],
        ronda=1,
        rondas_totales=5,
        tau=0.33,
        umbral_confianza=0.5,
        directiva="Convence a los vecinos de exigir una auditoría independiente.",
    )
    assert (
        "Agenda personal: " in con_dir.mensajes[0]["content"]
        and "Persíguela activamente" in con_dir.mensajes[0]["content"]
    )
    assert "Agenda personal" not in con_dir.mensajes[1]["content"]
    assert "Ninguno." in con_dir.mensajes[1]["content"]
    assert "No recibiste mensajes en esta ronda." in con_dir.mensajes[1]["content"]
    assert con_dir.ids_mensajes == []


def test_presupuesto_recorta_memoria_luego_mensajes_y_nunca_eventos_ni_identidad() -> None:
    memoria_larga = "\n".join(
        [f"- Ronda {i}: publicaste: «{'detalle ' * 30}»" for i in range(1, 6)]
    )
    mensajes = [
        MensajeTurno("a06", "Colectivo", "ambiental", "Texto prioritario " * 25, True),
        MensajeTurno("a01", "Minera", "empresa", "Texto secundario " * 25, False),
        MensajeTurno("a08", "Diario", "prensa", "Texto menos prioritario " * 25, False),
    ]
    eventos = [EventoTurno("ev1", "Evento crítico que nunca debe recortarse.")]

    # 1) Recorta solo 1 línea de memoria
    completo = construir_mensajes_turno(
        perfil=_perfil(),
        estado=_estado(),
        situacion_inicial="Situación inicial fija.",
        memoria=memoria_larga,
        mensajes=mensajes,
        eventos=eventos,
        ronda=4,
        rondas_totales=5,
        tau=0.33,
        umbral_confianza=0.5,
        num_ctx=5000,
    )
    recorte_1_linea = construir_mensajes_turno(
        perfil=_perfil(),
        estado=_estado(),
        situacion_inicial="Situación inicial fija.",
        memoria=memoria_larga,
        mensajes=mensajes,
        eventos=eventos,
        ronda=4,
        rondas_totales=5,
        tau=0.33,
        umbral_confianza=0.5,
        num_ctx=completo.tokens_estimados + 500 - 10,
        reserva_salida=500,
    )
    assert recorte_1_linea.recortes == ["memoria: 1 línea eliminada"]
    assert recorte_1_linea.ids_mensajes == ["a06", "a01", "a08"]

    # 2) Presupuesto más apretado: elimina toda la memoria y luego mensajes desde el último
    apretado = construir_mensajes_turno(
        perfil=_perfil(),
        estado=_estado(),
        situacion_inicial="Situación inicial fija.",
        memoria=memoria_larga,
        mensajes=mensajes,
        eventos=eventos,
        ronda=4,
        rondas_totales=5,
        tau=0.33,
        umbral_confianza=0.5,
        num_ctx=1200,
        reserva_salida=500,
    )
    assert any(r.startswith("memoria:") for r in apretado.recortes)
    assert any(r == "mensajes: a08 eliminado" for r in apretado.recortes)
    assert "a08" not in apretado.ids_mensajes
    assert "Evento crítico que nunca debe recortarse." in apretado.mensajes[1]["content"]
    assert "Junta Vecinal de Villa Alborada" in apretado.mensajes[0]["content"]
    assert not apretado.excede_limite

    # 3) Presupuesto imposible: excede_limite = True y mantiene identidad + eventos
    imposible = construir_mensajes_turno(
        perfil=_perfil(),
        estado=_estado(),
        situacion_inicial="Situación inicial fija.",
        memoria=memoria_larga,
        mensajes=mensajes,
        eventos=eventos,
        ronda=4,
        rondas_totales=5,
        tau=0.33,
        umbral_confianza=0.5,
        num_ctx=600,
        reserva_salida=500,
    )
    assert imposible.excede_limite is True
    assert imposible.ids_mensajes == []
    assert "Evento crítico que nunca debe recortarse." in imposible.mensajes[1]["content"]
    assert "Junta Vecinal de Villa Alborada" in imposible.mensajes[0]["content"]


def test_compatibilidad_con_turno_medio_benchmark() -> None:
    ruta = Path("scripts/prompts_benchmark/turno_medio.json")
    benchmark = json.loads(ruta.read_text(encoding="utf-8"))
    tokens_ref = int(benchmark["tokens_estimados"])

    situacion = (
        "La empresa Minera Andalí presentó ante la Gobernación Regional de Costamar el estudio de "
        "impacto ambiental para el proyecto de cobre Quebrada Alta en la cabecera del Valle de "
        "Quillahue. La compañía promete crear seiscientos empleos directos, pavimentar caminos "
        "rurales y financiar un fondo de compensación para la Municipalidad de Quillahue, lo que "
        "cuenta con el respaldo del Sindicato de Trabajadores Mineros del Sur y la inclinación "
        "favorable del concejo municipal. En contraste, la Asociación de Regantes de Quillahue y "
        "el Colectivo Defensa del Torcaza se aliaron para rechazar la faena por temor a la "
        "contaminación del río Torcaza. La Junta Vecinal de Villa Alborada permanece dividida."
    )
    memoria = "\n".join(
        [
            "- Ronda 1: publicaste: «Desde Villa Alborada pedimos una asamblea abierta antes de "
            "tomar posición. Valoramos los empleos y el consultorio, pero necesitamos claridad "
            "sobre el polvo y el agua del río Torcaza.»",
            "- Ronda 2: respondiste a Minera Andalí: «Agradecemos la invitación, pero las promesas "
            "de pavimentación no bastan si no publican el detalle técnico del manejo de residuos "
            "y monitoreo del aire.»",
            "- Ronda 2: observaste sin publicar",
        ]
    )
    mensajes = [
        MensajeTurno(
            "a01",
            "Minera Andalí",
            "empresa minera",
            "Reiteramos nuestro compromiso con el Valle de Quillahue. El proyecto Quebrada Alta "
            "contempla estaciones de monitoreo continuo de calidad del aire con datos públicos y "
            "prioridad de contratación para residentes locales. Además, el fondo anual acordado "
            "asegurará la ampliación del consultorio.",
        ),
        MensajeTurno(
            "a03",
            "Municipalidad de Quillahue",
            "municipio",
            "El concejo municipal exigió garantías escritas a Minera Andalí antes de respaldar "
            "cualquier cronograma. No podemos desperdiciar recursos urgentes en salud y alumbrado, "
            "pero tampoco aceptaremos incumplimientos ambientales.",
        ),
        MensajeTurno(
            "a05",
            "Asociación de Regantes de Quillahue",
            "agricultores",
            "Si baja el caudal del río Torcaza se pierden las cosechas de frutales que sostienen "
            "a cientos de familias durante todo el año. Ningún fondo temporal compensa quedarse "
            "sin agua para riego.",
        ),
        MensajeTurno(
            "a06",
            "Colectivo Defensa del Torcaza",
            "organización ambiental",
            "Invitamos a los vecinos de Villa Alborada al taller abierto de este sábado para "
            "revisar las falencias del estudio de impacto ambiental. Las faenas a rajo abierto "
            "elevan el material particulado y ponen en riesgo las napas subterráneas.",
        ),
        MensajeTurno(
            "a08",
            "Diario El Observador del Valle",
            "prensa local",
            "Esta semana aumentó la tensión en el valle tras la convocatoria de marchas por parte "
            "de regantes y ambientalistas, mientras el municipio insiste en esperar observaciones.",
        ),
    ]

    prompt = construir_mensajes_turno(
        perfil=_perfil(),
        estado=_estado(),
        situacion_inicial=situacion,
        memoria=memoria,
        mensajes=mensajes,
        eventos=[],
        ronda=3,
        rondas_totales=5,
        tau=0.33,
        umbral_confianza=0.5,
    )
    assert tokens_ref * 0.85 <= prompt.tokens_estimados <= tokens_ref * 1.15


def test_con_mensajes_explica_cuando_responder_y_sin_mensajes_no() -> None:
    """Ajuste medido con el 7B: las respuestas pasan del 3 % al 7 % sin perder coherencia."""
    comunes: dict[str, Any] = {
        "perfil": _perfil(), "estado": _estado(), "situacion_inicial": "Resumen.",
        "memoria": "", "eventos": [], "ronda": 2, "rondas_totales": 5, "tau": 0.33,
        "umbral_confianza": 0.5,
    }  # fmt: skip
    con = construir_mensajes_turno(
        mensajes=[MensajeTurno("a01", "Minera Andalí", "empresa", "Crearemos empleo.")], **comunes
    )
    instruccion = con.mensajes[1]["content"].split("INSTRUCCIÓN:", 1)[1]
    assert '"RESPONDER_<id>" si quieres rebatir o apoyar un mensaje concreto' in instruccion
    assert '"PUBLICAR" para una opinión general' in instruccion and '"OBSERVAR"' in instruccion
    sin = construir_mensajes_turno(mensajes=[], **comunes)
    assert "rebatir o apoyar" not in sin.mensajes[1]["content"]
