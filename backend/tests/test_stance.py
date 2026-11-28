"""Pruebas de la regla de opinión (M4): casos exactos, propiedades y simulación sin LLM."""

import statistics
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.config import ParametrosRegla
from app.schemas import Origen, PerfilAgente, Postura
from app.stance import (
    CENTRO_DE_ZONA,
    EventoActivo,
    MensajeRecibido,
    RumorCreido,
    actualizar_confianza,
    actualizar_puntaje,
    aplicar_regla,
    aplicar_regla_minima,
    aplicar_solo_prompt,
    calcular_efecto_rumores,
    calcular_externo,
    calcular_presion,
    discretizar,
    intensidad,
    zona,
)
from scripts.simular_regla import simular

PARAMS = ParametrosRegla()


def perfil(**cambios: Any) -> PerfilAgente:
    base: dict[str, Any] = {
        "id": "a01",
        "nombre": "Agente",
        "rol": "comunidad",
        "objetivo": "",
        "descripcion": "",
        "sesgo_inicial": 0.0,
        "susceptibilidad": 0.5,
        "terquedad": 0.0,
        "apertura": 2.0,
        "influencia": 0.5,
        "temperatura": 0.7,
        "origen": Origen.EXTRAIDO,
    }
    return PerfilAgente(**(base | cambios))


def msj(
    x: float, influencia: float = 1.0, persuasion: float = 1.0, autor: str = "a02"
) -> MensajeRecibido:
    return MensajeRecibido(
        autor_id=autor, x_autor=x, influencia_autor=influencia, persuasion=persuasion
    )


EVENTO = EventoActivo(id="e1", direccion=-1.0, intensidad_inicial=0.8, ronda_inicio=3)

# ---------------------------------------------------------------------------
# Casos exactos
# ---------------------------------------------------------------------------


def test_sin_mensajes_ni_eventos_solo_actua_el_ancla() -> None:
    r = aplicar_regla(perfil(sesgo_inicial=0.6, terquedad=0.3), 0.2, [], [], 1, PARAMS)
    assert r.presion == 0 and r.externo == 0
    assert r.delta == pytest.approx(0.3 * (0.6 - 0.2))
    assert r.x_nuevo == pytest.approx(0.2 + 0.12)


def test_en_el_sesgo_inicial_y_sin_estimulos_no_cambia() -> None:
    r = aplicar_regla(perfil(sesgo_inicial=0.4, terquedad=0.5), 0.4, [], [], 1, PARAMS)
    assert r.delta == 0 and r.x_nuevo == 0.4 and not r.acotado


def test_presion_es_promedio_ponderado() -> None:
    mensajes = [msj(1.0, influencia=0.5, persuasion=1.0), msj(-0.5, influencia=1.0, persuasion=0.5)]
    # (0,5·1·(1−0) + 1·0,5·(−0,5−0)) / 2 = (0,5 − 0,25) / 2
    assert calcular_presion(0.0, 2.0, mensajes) == pytest.approx(0.125)


def test_mensaje_fuera_de_la_apertura_no_presiona_pero_cuenta() -> None:
    cerca, lejos = msj(0.5), msj(-0.9)
    assert calcular_presion(0.2, 0.6, [cerca, lejos]) == pytest.approx((0.5 - 0.2) / 2)
    assert calcular_presion(0.2, 0.6, [lejos]) == 0


def test_mensaje_en_el_borde_de_la_apertura_si_presiona() -> None:
    assert calcular_presion(0.0, 0.5, [msj(0.5)]) == pytest.approx(0.5)


def test_persuasion_cero_no_presiona() -> None:
    assert calcular_presion(0.0, 2.0, [msj(1.0, persuasion=0.0)]) == 0


def test_delta_grande_se_acota() -> None:
    r = aplicar_regla(perfil(susceptibilidad=1.0), -1.0, [msj(1.0)], [], 1, PARAMS)
    assert r.acotado and r.delta == PARAMS.delta_max
    assert r.x_nuevo == pytest.approx(-1.0 + PARAMS.delta_max)


def test_puntaje_satura_en_los_extremos() -> None:
    r = aplicar_regla(perfil(sesgo_inicial=1.0, terquedad=1.0), 0.95, [msj(1.0)], [], 1, PARAMS)
    assert r.x_nuevo == 1.0
    r = aplicar_regla(perfil(sesgo_inicial=-1.0, terquedad=1.0), -0.95, [msj(-1.0)], [], 1, PARAMS)
    assert r.x_nuevo == -1.0


def test_intensidad_decae_por_ronda() -> None:
    lam = 0.7
    assert intensidad(EVENTO, 2, lam) == 0
    assert intensidad(EVENTO, 3, lam) == pytest.approx(0.8)
    assert intensidad(EVENTO, 4, lam) == pytest.approx(0.8 * 0.7)
    assert intensidad(EVENTO, 5, lam) == pytest.approx(0.8 * 0.49)


def test_eventos_se_suman() -> None:
    otro = EventoActivo(id="e2", direccion=1.0, intensidad_inicial=0.4, ronda_inicio=1)
    externo = calcular_externo(0.0, 0.5, [EVENTO, otro], 3, 0.7)
    assert externo == pytest.approx(0.5 * 0.8 * (-1.0) + 0.5 * 0.4 * 0.49 * 1.0)


def test_evento_futuro_no_influye() -> None:
    r = aplicar_regla(perfil(), 0.0, [], [EVENTO], 2, PARAMS)
    assert r.externo == 0 and r.delta == 0


def test_efecto_de_rumores_se_suma_antes_de_acotar() -> None:
    r = aplicar_regla(perfil(), 0.0, [], [], 1, PARAMS, efecto_rumores=0.1)
    assert r.delta == pytest.approx(0.1)
    r = aplicar_regla(perfil(), 0.0, [], [], 1, PARAMS, efecto_rumores=0.9)
    assert r.acotado and r.delta == PARAMS.delta_max


# ---------------------------------------------------------------------------
# Variantes de control
# ---------------------------------------------------------------------------


def test_regla_minima_ignora_persuasion_apertura_y_ancla() -> None:
    p = perfil(sesgo_inicial=0.9, terquedad=1.0, apertura=0.1)
    r = aplicar_regla_minima(p, 0.0, [msj(-0.4, influencia=1.0, persuasion=0.0)], [], 1, PARAMS)
    assert r.ancla == 0
    assert r.presion == pytest.approx(-0.4)
    assert r.delta == pytest.approx(0.5 * -0.4)


def test_regla_minima_sin_mensajes() -> None:
    assert aplicar_regla_minima(perfil(), 0.3, [], [], 1, PARAMS).delta == 0


@pytest.mark.parametrize("postura", list(Postura))
def test_solo_prompt_va_hacia_el_centro_de_la_zona(postura: Postura) -> None:
    r = aplicar_solo_prompt(postura, 0.0, PARAMS)
    objetivo = CENTRO_DE_ZONA[postura]
    assert r.delta == pytest.approx(max(-PARAMS.delta_max, min(PARAMS.delta_max, objetivo)))


@pytest.mark.parametrize("variante", ["completa", "minima", "solo_prompt"])
def test_actualizar_puntaje_despacha_por_variante(variante: str) -> None:
    params = ParametrosRegla(variante=variante)  # type: ignore[arg-type]
    p = perfil(sesgo_inicial=0.5, terquedad=0.5)
    mensajes = [msj(-0.6, persuasion=0.5)]
    r = actualizar_puntaje(p, 0.0, mensajes, [], 1, params, Postura.A_FAVOR)
    esperados = {
        "completa": aplicar_regla(p, 0.0, mensajes, [], 1, params),
        "minima": aplicar_regla_minima(p, 0.0, mensajes, [], 1, params),
        "solo_prompt": aplicar_solo_prompt(Postura.A_FAVOR, 0.0, params),
    }
    assert r == esperados[variante]


# ---------------------------------------------------------------------------
# Confianza y discretización
# ---------------------------------------------------------------------------


def test_zona() -> None:
    tau = 0.33
    assert [zona(x, tau) for x in (0.5, 0.33, 0.0, -0.33, -0.34)] == [1, 0, 0, 0, -1]


def test_confianza_sube_con_acuerdo_y_baja_con_desacuerdo() -> None:
    a_favor = [msj(0.8), msj(0.6)]
    en_contra = [msj(-0.8), msj(-0.6)]
    assert actualizar_confianza(0.5, 0.7, a_favor, 0.2, 0.33) == pytest.approx(0.6)
    assert actualizar_confianza(0.5, 0.7, en_contra, 0.2, 0.33) == pytest.approx(0.4)
    assert actualizar_confianza(0.5, 0.7, a_favor + en_contra, 0.2, 0.33) == pytest.approx(0.5)


def test_confianza_con_x_cero_usa_la_zona_central() -> None:
    assert actualizar_confianza(0.5, 0.0, [msj(0.1), msj(-0.2)], 0.2, 0.33) == pytest.approx(0.6)


def test_confianza_sin_mensajes_no_cambia_y_se_acota() -> None:
    assert actualizar_confianza(0.37, 0.5, [], 0.2, 0.33) == 0.37
    assert actualizar_confianza(0.95, 0.5, [msj(0.9)], 0.2, 0.33) == 1.0
    assert actualizar_confianza(0.05, 0.5, [msj(-0.9)], 0.2, 0.33) == 0.0


@pytest.mark.parametrize(
    "x,c,esperada",
    [
        (0.34, 0.1, Postura.A_FAVOR),
        (0.33, 0.9, Postura.NEUTRAL),
        (-0.33, 0.5, Postura.NEUTRAL),
        (0.0, 0.49, Postura.ESCEPTICO),
        (-0.34, 0.9, Postura.EN_CONTRA),
    ],
)
def test_discretizar_en_los_bordes(x: float, c: float, esperada: Postura) -> None:
    assert discretizar(x, c, 0.33, 0.5) is esperada


# ---------------------------------------------------------------------------
# Propiedades
# ---------------------------------------------------------------------------

unidad = st.floats(min_value=0, max_value=1, allow_nan=False)
opinion = st.floats(min_value=-1, max_value=1, allow_nan=False)
mensajes_st = st.lists(
    st.builds(
        MensajeRecibido,
        autor_id=st.just("a02"),
        x_autor=opinion,
        influencia_autor=unidad,
        persuasion=unidad,
    ),
    max_size=5,
)
perfiles_st = st.builds(
    perfil,
    sesgo_inicial=opinion,
    susceptibilidad=unidad,
    terquedad=unidad,
    apertura=st.floats(min_value=0.01, max_value=2, allow_nan=False),
)
eventos_st = st.lists(
    st.builds(
        EventoActivo,
        id=st.just("e"),
        direccion=opinion,
        intensidad_inicial=unidad,
        ronda_inicio=st.integers(1, 10),
    ),
    max_size=3,
)
variantes_st = st.sampled_from(["completa", "minima", "solo_prompt"])


@settings(max_examples=600)
@given(perfiles_st, opinion, mensajes_st, eventos_st, st.integers(1, 20), variantes_st,
       st.sampled_from(list(Postura)))  # fmt: skip
def test_propiedad_puntaje_y_delta_acotados(
    p: PerfilAgente,
    x: float,
    mensajes: list[MensajeRecibido],
    eventos: list[EventoActivo],
    ronda: int,
    variante: str,
    postura: Postura,
) -> None:
    params = ParametrosRegla(variante=variante)  # type: ignore[arg-type]
    r = actualizar_puntaje(p, x, mensajes, eventos, ronda, params, postura)
    assert -1.0 <= r.x_nuevo <= 1.0
    assert abs(r.delta) <= params.delta_max + 1e-12


@settings(max_examples=600)
@given(unidad, opinion, mensajes_st, unidad)
def test_propiedad_confianza_acotada(
    c: float, x: float, mensajes: list[MensajeRecibido], gamma: float
) -> None:
    assert 0.0 <= actualizar_confianza(c, x, mensajes, gamma, 0.33) <= 1.0


@settings(max_examples=600)
@given(perfiles_st, opinion, mensajes_st)
def test_propiedad_sin_susceptibilidad_solo_actua_el_ancla(
    p: PerfilAgente, x: float, mensajes: list[MensajeRecibido]
) -> None:
    p = p.model_copy(update={"susceptibilidad": 0.0})
    r = aplicar_regla(p, x, mensajes, [], 1, PARAMS)
    esperado = max(-PARAMS.delta_max, min(PARAMS.delta_max, p.terquedad * (p.sesgo_inicial - x)))
    assert r.delta == pytest.approx(esperado)


@settings(max_examples=600)
@given(perfiles_st, opinion)
def test_propiedad_terquedad_total_acerca_al_sesgo(p: PerfilAgente, x: float) -> None:
    p = p.model_copy(update={"terquedad": 1.0})
    r = aplicar_regla(p, x, [], [], 1, PARAMS)
    assert abs(r.x_nuevo - p.sesgo_inicial) <= abs(x - p.sesgo_inicial) + 1e-12


# ---------------------------------------------------------------------------
# Simulación numérica sin LLM (primera evidencia de CA-09)
# ---------------------------------------------------------------------------


def varianzas_finales(variante: str, apertura: float, semillas: int = 5) -> list[float]:
    return [simular(variante, apertura, semilla=s)[-1] for s in range(semillas)]


def test_regla_minima_converge_al_consenso() -> None:
    assert max(varianzas_finales("minima", 2.0)) < 0.01


def test_regla_completa_conserva_diversidad() -> None:
    assert min(varianzas_finales("completa", 2.0)) > 0.15


def test_regla_completa_con_apertura_baja_mantiene_los_bandos() -> None:
    finales = varianzas_finales("completa", 0.6)
    inicial = simular("completa", 0.6, semilla=0)[0]
    assert statistics.mean(finales) > 0.8 * inicial


def test_simulacion_es_determinista() -> None:
    assert simular("completa", 1.0, semilla=3) == simular("completa", 1.0, semilla=3)


# --- Término de rumores (M9B) ---------------------------------------------------------------


def test_rumor_empuja_hacia_su_direccion_proporcional_a_fuerza_y_susceptibilidad() -> None:
    debil = calcular_efecto_rumores(0.0, 0.5, [RumorCreido(-0.8, 0.25)])
    fuerte = calcular_efecto_rumores(0.0, 0.5, [RumorCreido(-0.8, 0.5)])
    assert debil == pytest.approx(0.5 * 0.25 * -0.8)
    assert fuerte == pytest.approx(2 * debil)
    assert calcular_efecto_rumores(0.0, 0.0, [RumorCreido(-0.8, 1.0)]) == 0.0


def test_rumor_alineado_no_mueve_y_varios_se_suman() -> None:
    assert calcular_efecto_rumores(0.6, 0.7, [RumorCreido(0.6, 1.0)]) == pytest.approx(0.0)
    dos = calcular_efecto_rumores(0.0, 1.0, [RumorCreido(1.0, 0.5), RumorCreido(-1.0, 0.25)])
    assert dos == pytest.approx(0.5 - 0.25)
    assert calcular_efecto_rumores(0.3, 0.9, []) == 0.0


@given(
    x=st.floats(-1, 1),
    s=st.floats(0, 1),
    rumores=st.lists(st.tuples(st.floats(-1, 1), st.floats(0, 1)), max_size=5),
)
def test_rumor_nunca_empuja_mas_alla_de_su_direccion(
    x: float, s: float, rumores: list[tuple[float, float]]
) -> None:
    """Con un solo rumor, el efecto apunta hacia su dirección y no la sobrepasa."""
    for d, f in rumores:
        efecto = calcular_efecto_rumores(x, s, [RumorCreido(d, f)])
        assert abs(efecto) <= abs(d - x) + 1e-12
        assert efecto == 0 or (efecto > 0) == (d > x)
