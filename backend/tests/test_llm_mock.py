"""Pruebas del doble de pruebas MockLLM (M2)."""

import asyncio
import random
from typing import Any

import pytest

from app.config import cargar_perfil
from app.llm_mock import LlamadaMock, MockLLM, generar_instancia
from app.schemas import (
    Decision,
    Extraccion,
    FinalReport,
    PerfilAgente,
    decision_desde_turno,
    esquema_llm,
    modelo_decision_turno,
)

PERFIL = cargar_perfil("laptop-6gb")


def mensajes(texto: str = "Decide qué haces.") -> list[dict[str, str]]:
    return [{"role": "user", "content": texto}]


async def pedir(mock: MockLLM, ids: list[str], semilla: int = 1, texto: str = "hola") -> Any:
    return await mock.generar(
        mensajes(texto), modelo_decision_turno(ids), rol="agentes", temperatura=0.7, semilla=semilla
    )


async def test_es_determinista() -> None:
    a, b = MockLLM(PERFIL), MockLLM(PERFIL)
    ra, rb = await pedir(a, ["a02", "a05"]), await pedir(b, ["a02", "a05"])
    assert ra.valor is not None and rb.valor is not None
    assert ra.valor.model_dump() == rb.valor.model_dump()


async def test_semilla_o_prompt_distintos_cambian_la_respuesta() -> None:
    mock = MockLLM(PERFIL)
    base = (await pedir(mock, ["a02", "a05"], semilla=1)).valor.model_dump()
    otras_semillas = [
        (await pedir(mock, ["a02", "a05"], semilla=s)).valor.model_dump() for s in range(2, 8)
    ]
    otros_prompts = [
        (await pedir(mock, ["a02", "a05"], texto=f"p{i}")).valor.model_dump() for i in range(6)
    ]
    assert any(v != base for v in otras_semillas)
    assert any(v != base for v in otros_prompts)


@pytest.mark.parametrize("ids", [[], ["a02"], ["a02", "a05", "a07", "a11", "a13"]])
async def test_genera_decisiones_de_turno_validas(ids: list[str]) -> None:
    mock = MockLLM(PERFIL)
    acciones = set()
    for semilla in range(40):
        r = await pedir(mock, ids, semilla=semilla)
        assert r.valido and r.intentos == 1
        decision = decision_desde_turno(r.valor)
        acciones.add(decision.accion.value)
        assert {e.autor_id for e in decision.evaluaciones} == set(ids)
    assert "PUBLICAR" in acciones and "OBSERVAR" in acciones
    if ids:
        assert "RESPONDER" in acciones


@pytest.mark.parametrize("modelo", [Extraccion, FinalReport, PerfilAgente, Decision])
def test_generar_instancia_cumple_otros_esquemas(modelo: Any) -> None:
    esquema = esquema_llm(modelo)
    validas = 0
    for semilla in range(30):
        instancia = generar_instancia(esquema, random.Random(semilla))
        try:
            modelo.model_validate(instancia)
            validas += 1
        except ValueError:
            # Decision tiene una regla entre campos (RESPONDER exige objetivo_id) que un
            # generador basado solo en el esquema no puede garantizar; por eso existe ADR-005.
            assert modelo is Decision
    assert validas >= (15 if modelo is Decision else 30)


def test_generar_instancia_rechaza_esquemas_desconocidos() -> None:
    with pytest.raises(ValueError, match="no soportado"):
        generar_instancia({"type": "fecha-rara"}, random.Random(0))


async def test_tasa_invalida_total_agota_reintentos() -> None:
    mock = MockLLM(PERFIL, tasa_invalida=1.0, max_reintentos=2)
    r = await pedir(mock, ["a02"])
    assert r.valor is None and r.intentos == 3
    assert len(mock.llamadas) == 3
    assert [c.intento for c in mock.llamadas] == [1, 2, 3]
    assert "no cumple el formato" in mock.llamadas[1].texto_prompt


async def test_tasa_invalida_parcial_se_recupera_con_reintentos() -> None:
    mock = MockLLM(PERFIL, tasa_invalida=0.5, max_reintentos=5)
    resultados = [await pedir(mock, ["a02"], semilla=s) for s in range(30)]
    assert all(r.valido for r in resultados)
    assert any(r.intentos > 1 for r in resultados)


async def test_guion_fija_respuestas() -> None:
    fija = {
        "pensamiento": "guion",
        "evaluaciones": {"a02": "mucho"},
        "accion": "RESPONDER_a02",
        "contenido": "Respuesta guionada",
        "postura_declarada": "A_FAVOR",
    }

    def guion(llamada: LlamadaMock) -> dict[str, Any] | None:
        return fija if "guionado" in llamada.texto_prompt else None

    mock = MockLLM(PERFIL, guion=guion)
    r1 = await pedir(mock, ["a02"], texto="turno guionado")
    r2 = await pedir(mock, ["a02"], texto="turno libre")
    assert r1.valor is not None and r1.valor.model_dump() == fija
    assert r2.valor is not None and r2.valor.model_dump()["contenido"] != "Respuesta guionada"


async def test_registra_prompts_por_rol() -> None:
    mock = MockLLM(PERFIL)
    await pedir(mock, ["a02"], texto="directiva secreta de a01")
    await mock.generar(
        mensajes("extrae actores"), Extraccion, rol="extraccion", temperatura=0.2, semilla=1
    )
    assert mock.prompts_de("agentes") == ["directiva secreta de a01"]
    assert mock.prompts_de("extraccion") == ["extrae actores"]
    assert len(mock.prompts_de()) == 2
    assert mock.llamadas[1].modelo == PERFIL.modelos.extraccion


async def test_respeta_el_paralelo_y_termina_desordenado() -> None:
    mock = MockLLM(PERFIL, retardo=(0.001, 0.03), paralelo=2)
    orden: list[int] = []

    async def tarea(i: int) -> None:
        await pedir(mock, ["a02"], semilla=i)
        orden.append(i)

    await asyncio.gather(*(tarea(i) for i in range(12)))
    assert mock.max_en_curso == 2
    assert sorted(orden) == list(range(12))
    assert orden != list(range(12))  # los retardos alteran el orden de término


async def test_pausa_funciona_igual_que_en_el_cliente_real() -> None:
    mock = MockLLM(PERFIL)
    mock.pausar()
    tarea = asyncio.create_task(pedir(mock, ["a02"]))
    await asyncio.sleep(0.02)
    assert mock.llamadas == [] and not tarea.done()
    mock.reanudar()
    assert (await tarea).valido


async def test_salud_del_mock() -> None:
    salud = await MockLLM(PERFIL).salud()
    assert salud == {"tipo": "MockLLM", "perfil": "laptop-6gb"}
