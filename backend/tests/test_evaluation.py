"""Pruebas de las métricas por ronda (M8)."""

import json
import math
from collections.abc import Sequence
from pathlib import Path

import pytest

from app.evaluation import (
    UMBRAL_BIMODALIDAD,
    a_filas,
    coeficiente_bimodalidad,
    coherencia,
    distancia_jensen_shannon,
    distribucion_posturas,
    entropia,
    homogeneizacion,
    resumen_ronda,
    sensibilidad_evento,
    similitud_maxima,
    stopwords_es,
    validez_esquema,
    varianza_puntajes,
)
from app.schemas import Postura

A, C, N, E = Postura.A_FAVOR, Postura.EN_CONTRA, Postura.NEUTRAL, Postura.ESCEPTICO
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_distribucion_incluye_las_cuatro_posturas() -> None:
    d = distribucion_posturas([A, A, C, N])
    assert d == {A: 0.5, C: 0.25, N: 0.25, E: 0.0}
    with pytest.raises(ValueError):
        distribucion_posturas([])


def test_entropia() -> None:
    assert entropia(distribucion_posturas([A] * 10)) == 0
    assert entropia(distribucion_posturas([A, C, N, E])) == pytest.approx(1.0)
    assert entropia(distribucion_posturas([A, C])) == pytest.approx(0.5)


def test_varianza() -> None:
    assert varianza_puntajes([0.5]) == 0
    assert varianza_puntajes([-1, 1]) == pytest.approx(1.0)


def test_bimodalidad_detecta_dos_bandos() -> None:
    bandos = [-0.9, -0.85, -0.8, -0.9, -0.88, 0.9, 0.85, 0.8, 0.9, 0.88]
    uniforme = [i / 10 - 0.95 for i in range(20)]
    unimodal = [0.0, 0.05, -0.05, 0.02, -0.02, 0.4, -0.4, 0.01, -0.01, 0.0]
    bc_bandos = coeficiente_bimodalidad(bandos)
    bc_uniforme = coeficiente_bimodalidad(uniforme)
    bc_unimodal = coeficiente_bimodalidad(unimodal)
    assert bc_bandos is not None and bc_bandos > UMBRAL_BIMODALIDAD
    assert bc_uniforme is not None and bc_uniforme < UMBRAL_BIMODALIDAD
    assert bc_unimodal is not None and bc_unimodal < UMBRAL_BIMODALIDAD


def test_bimodalidad_casos_limite() -> None:
    assert coeficiente_bimodalidad([0.1, 0.2, 0.3]) is None
    assert coeficiente_bimodalidad([0.5] * 6) is None


def test_homogeneizacion_casos_extremos() -> None:
    assert homogeneizacion(["el agua del valle"] * 3) == pytest.approx(1.0)
    disjuntos = ["agua contaminada río", "fútbol campeonato estadio", "receta pastel horno"]
    assert homogeneizacion(disjuntos) == pytest.approx(0.0)


def test_homogeneizacion_excluye_vacios_y_casos_sin_datos() -> None:
    assert homogeneizacion(["agua del valle", "", "   "]) is None
    assert homogeneizacion([]) is None
    assert homogeneizacion(["el la de", "y en con"]) is None  # solo stopwords
    assert homogeneizacion(["agua limpia", "", "agua limpia"]) == pytest.approx(1.0)


def test_homogeneizacion_ordena_los_grupos_de_t003() -> None:
    datos = json.loads((FIXTURES / "textos_homogeneizacion.json").read_text(encoding="utf-8"))
    grupos = ["identicos", "parafrasis", "mismo_tema", "distintos"]
    valores = [homogeneizacion(datos[g]) for g in grupos]
    assert all(v is not None for v in valores)
    assert valores == sorted(valores, reverse=True)  # type: ignore[type-var]


def test_stopwords_conservan_negaciones() -> None:
    sw = set(stopwords_es())
    assert {"el", "de", "que"} <= sw
    assert not {"no", "nunca", "sin", "nadie"} & sw


def test_similitud_maxima() -> None:
    previos = ["el agua del río está contaminada", "necesitamos empleo en el valle"]
    assert similitud_maxima("el agua del río está contaminada", previos) == pytest.approx(1.0)
    assert similitud_maxima("receta de pastel", previos) == pytest.approx(0.0)
    assert similitud_maxima("agua", []) == 0.0
    assert similitud_maxima("", previos) == 0.0
    assert similitud_maxima("el de la", ["y en con"]) == 0.0


def test_coherencia() -> None:
    assert coherencia([A, C, N], [A, C, E]) == pytest.approx(2 / 3)
    assert coherencia([], []) is None
    with pytest.raises(ValueError):
        coherencia([A], [])


def test_validez_esquema() -> None:
    v = validez_esquema([1, 1, 2, 3], [True, True, True, False])
    assert v == {"primer_intento": 0.5, "tasa_reintentos": 0.75, "fallos_finales": 1.0}
    assert validez_esquema([], [])["primer_intento"] == 0.0
    with pytest.raises(ValueError):
        validez_esquema([1], [])


def test_jensen_shannon() -> None:
    d = distribucion_posturas([A, C, N, E])
    assert distancia_jensen_shannon(d, d) == pytest.approx(0.0)
    opuestas = distancia_jensen_shannon(distribucion_posturas([A]), distribucion_posturas([C]))
    assert opuestas == pytest.approx(1.0)


def test_sensibilidad_evento() -> None:
    antes, despues = distribucion_posturas([A, A]), distribucion_posturas([A, C])
    s = sensibilidad_evento(antes, despues, [0.5, 0.5], [0.5, -0.5])
    assert s["cambio_medio"] == pytest.approx(0.5)
    assert 0 < s["jensen_shannon"] < 1
    assert sensibilidad_evento(antes, antes, [], [])["cambio_medio"] == 0.0
    with pytest.raises(ValueError):
        sensibilidad_evento(antes, despues, [0.1], [])


def test_resumen_de_ronda_y_filas() -> None:
    r = resumen_ronda(
        ronda=2,
        posturas=[A, A, C, E],
        puntajes=[0.8, 0.6, -0.7, 0.1],
        contenidos=["el agua no se vende", "", "queremos empleo", "el agua es de todos"],
        declaradas=[A, A, C, N],
        calculadas=[A, A, C, E],
        duracion_s=12.3456,
    )
    assert r.round == 2 and r.distribucion[A] == 0.5
    assert r.coherencia == pytest.approx(0.75)
    assert r.homogeneizacion is not None and 0 <= r.homogeneizacion <= 1
    assert r.bimodalidad is not None and r.duracion_s == 12.346
    assert math.isclose(sum(r.distribucion.values()), 1.0)
    filas = dict(((nombre, valor) for _, nombre, valor in a_filas(r)))
    assert filas["distribucion_A_FAVOR"] == 0.5 and filas["coherencia"] == pytest.approx(0.75)
    assert all(agente is None for agente, _, _ in a_filas(r))


def test_filas_omiten_metricas_nulas() -> None:
    r = resumen_ronda(1, [A], [0.5], [""], [], [], 1.0)
    nombres = {nombre for _, nombre, _ in a_filas(r)}
    assert "bimodalidad" not in nombres and "homogeneizacion" not in nombres
    assert "coherencia" not in nombres and "entropia" in nombres


# --- Rumores e intervenciones (M9B) ---------------------------------------------------------

from app.evaluation import (  # noqa: E402
    EfectoRonda,
    divergencia_previa,
    efecto_vs_gemela,
    medias_por_ronda,
    resumen_rumor,
)
from app.schemas import (  # noqa: E402
    Accion,
    ActitudPublicacion,
    AgentAction,
    AristaRumor,
    EstadoRumor,
    PublicacionRumor,
    RoundSummary,
    RumorUpdate,
)


def _update(
    ronda: int,
    estados: dict[str, int],
    aristas: Sequence[tuple[str, str]] = (),
    afirma: Sequence[str] = (),
) -> RumorUpdate:
    completos = {e: 0 for e in EstadoRumor} | {EstadoRumor(k): v for k, v in estados.items()}
    afirma_ = ActitudPublicacion.AFIRMA
    publicaciones = [PublicacionRumor(agent_id=a, actitud=afirma_) for a in afirma]
    return RumorUpdate(
        rumor_id="r1", round=ronda, estados=completos, publicaciones=publicaciones,
        aristas_nuevas=[AristaRumor(origen=o, destino=d, round=ronda) for o, d in aristas],
    )  # fmt: skip


def test_resumen_rumor_con_cascada_de_dos_saltos() -> None:
    # 10 agentes. R2: a01 lo siembra. R3: a02 y a03 lo creen (de a01). R4: a04 lo cree (de a02).
    updates = [
        _update(4, {"IGNORANTE": 5, "EXPUESTO": 1, "CREYENTE": 2, "DIFUSOR": 2}, [("a02", "a04")],
                afirma=["a02"]),
        _update(2, {"IGNORANTE": 9, "DIFUSOR": 1}, afirma=["a01"]),
        _update(3, {"IGNORANTE": 6, "EXPUESTO": 1, "CREYENTE": 2, "DIFUSOR": 1},
                [("a01", "a02"), ("a01", "a03")], afirma=["a01"]),
    ]  # fmt: skip
    r = resumen_rumor(updates)
    assert r.alcance == pytest.approx(0.5)
    assert r.adopcion == {2: 0.1, 3: 0.3, 4: 0.4}
    assert r.reproduccion == {2: None, 3: 2.0, 4: 1.0}
    assert r.profundidad == 2
    assert (r.vida, r.activo_al_final) == (3, True)


def test_resumen_rumor_que_nadie_afirma() -> None:
    r = resumen_rumor([_update(2, {"IGNORANTE": 8, "RECHAZA": 2})])
    assert (r.profundidad, r.vida, r.activo_al_final) == (0, 0, False)
    assert r.alcance == pytest.approx(0.2)
    with pytest.raises(ValueError):
        resumen_rumor([])


def _resumen(ronda: int, a_favor: float) -> RoundSummary:
    return RoundSummary(round=ronda, distribucion={Postura.A_FAVOR: a_favor,
                        Postura.EN_CONTRA: 1 - a_favor, Postura.NEUTRAL: 0, Postura.ESCEPTICO: 0},
                        entropia=0.5, varianza=0.1, duracion_s=1)  # fmt: skip


def test_efecto_vs_gemela_y_divergencia_previa() -> None:
    corrida = [_resumen(1, 0.5), _resumen(2, 0.5), _resumen(3, 0.2)]
    gemela = [_resumen(1, 0.5), _resumen(2, 0.5), _resumen(3, 0.5), _resumen(4, 0.5)]
    efectos = efecto_vs_gemela(corrida, gemela, {1: 0.1, 2: 0.1, 3: -0.3}, {1: 0.1, 2: 0.1, 3: 0.1})
    assert [e.round for e in efectos] == [1, 2, 3]
    assert efectos[0] == EfectoRonda(1, 0.0, 0.0)
    assert efectos[2].distancia > 0 and efectos[2].delta_media == pytest.approx(-0.4)
    assert divergencia_previa(efectos, 3) == 0.0
    assert divergencia_previa(efectos, 4) == efectos[2].distancia
    assert divergencia_previa([], 2) == 0.0


def test_medias_por_ronda() -> None:
    def accion(ronda: int, score: float) -> AgentAction:
        n = Postura.NEUTRAL
        return AgentAction(round=ronda, agent_id="a01", action=Accion.OBSERVAR, thought="",
                           content="", old_stance=n, new_stance=n, score=score,
                           declared_stance=n)  # fmt: skip

    assert medias_por_ronda([accion(2, 0.5), accion(1, 0.2), accion(2, -0.1)]) == {
        1: 0.2, 2: pytest.approx(0.2)
    }  # fmt: skip
