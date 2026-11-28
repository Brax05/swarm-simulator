"""Pruebas de la lógica del benchmark que no necesita GPU (M3)."""

from datetime import date
from typing import Any

import pytest

from app.config import PerfilHardware, cargar_perfil
from scripts.benchmark import (
    MARCA_FIN,
    MARCA_INICIO,
    Config,
    Medicion,
    elegir,
    motivos_rechazo,
    parsear_vram,
    percentil,
    perfil_con_ganadora,
    reemplazar_seccion,
    tabla_markdown,
)


def medicion(modelo: str = "qwen2.5:7b", paralelo: int = 2, **cambios: Any) -> Medicion:
    base: dict[str, Any] = {
        "config": Config(modelo, paralelo, 3072, "q8_0"),
        "fecha": "2026-11-28",
        "peticiones": 30,
        "validas_primer_intento": 30,
        "latencia_p50_s": 3.0,
        "latencia_p95_s": 5.0,
        "tokens_por_s": 50.0,
        "turnos_por_min": 30.0,
        "vram_pico_mib": 5200,
        "pct_gpu": 100,
    }
    return Medicion(**(base | cambios))


def test_percentil() -> None:
    assert percentil([], 50) == 0.0
    assert percentil([4.0], 95) == 4.0
    assert percentil([1, 2, 3, 4, 5], 50) == 3
    assert percentil([1, 2, 3, 4, 5], 95) == pytest.approx(4.8)
    assert percentil([10, 1, 5], 0) == 1 and percentil([10, 1, 5], 100) == 10


def test_parsear_vram_suma_gpus() -> None:
    assert parsear_vram("5123\n") == 5123
    assert parsear_vram("100\n200\n\n") == 300


@pytest.mark.parametrize(
    "cambio,fragmento",
    [
        ({"abortada": True, "error": "Timeout"}, "abortada"),
        ({"pct_gpu": 82}, "82 % en GPU"),
        ({"vram_pico_mib": 5800}, "VRAM"),
        ({"latencia_p95_s": 16.0}, "p95"),
        ({"fallos_finales": 1}, "fallos de esquema"),
    ],
)
def test_motivos_de_rechazo(cambio: dict[str, Any], fragmento: str) -> None:
    assert motivos_rechazo(medicion()) == []
    motivos = motivos_rechazo(medicion(**cambio))
    assert len(motivos) == 1 and fragmento in motivos[0]


def test_elige_la_de_mas_turnos_entre_las_validas() -> None:
    lenta = medicion(paralelo=1, turnos_por_min=20)
    rapida = medicion(paralelo=2, turnos_por_min=30)
    rapidisima_pero_en_cpu = medicion(paralelo=3, turnos_por_min=40, pct_gpu=70)
    ganadora, _ = elegir([lenta, rapida, rapidisima_pero_en_cpu])
    assert ganadora is rapida


def test_prefiere_7b_si_rinde_al_menos_60_por_ciento() -> None:
    siete = medicion("qwen2.5:7b", turnos_por_min=30)
    tres = medicion("qwen2.5:3b", turnos_por_min=45)  # 30 ≥ 0,6 · 45 = 27
    ganadora, razon = elegir([siete, tres])
    assert ganadora is siete and "60 %" in razon


def test_elige_3b_si_el_7b_es_demasiado_lento() -> None:
    siete = medicion("qwen2.5:7b", turnos_por_min=20)
    tres = medicion("qwen2.5:3b", turnos_por_min=45)  # 20 < 27
    ganadora, _ = elegir([siete, tres])
    assert ganadora is tres


def test_sin_configuraciones_validas() -> None:
    ganadora, razon = elegir([medicion(pct_gpu=50), medicion(fallos_finales=2)])
    assert ganadora is None and "Ninguna" in razon


def test_una_sola_familia() -> None:
    solo_tres = medicion("qwen2.5:3b")
    assert elegir([solo_tres])[0] is solo_tres


def test_tabla_y_reemplazo_de_seccion() -> None:
    ganadora = medicion(turnos_por_min=30)
    rechazada = medicion(paralelo=3, pct_gpu=60)
    tabla = tabla_markdown([rechazada, ganadora], ganadora, "motivo")
    assert tabla.startswith(MARCA_INICIO) and tabla.endswith(MARCA_FIN)
    assert "**✔ elegida**" in tabla and "60 % en GPU" in tabla

    original = "# B\n\n### Inferencia (M3)\n\nPor medir.\n\n### Otra\n"
    primera = reemplazar_seccion(original, tabla)
    assert "Por medir." not in primera and "### Otra" in primera
    segunda = reemplazar_seccion(primera, tabla.replace("motivo", "nuevo"))
    assert segunda.count(MARCA_INICIO) == 1 and "nuevo" in segunda and "### Otra" in segunda


def test_perfil_con_ganadora_es_valido_y_coherente() -> None:
    m = medicion("qwen2.5:3b", paralelo=3)
    perfil = perfil_con_ganadora(cargar_perfil("laptop-6gb"), m)
    PerfilHardware.model_validate(perfil.model_dump())
    assert perfil.endpoints[0].paralelo == 3
    assert perfil.entorno_servidor["OLLAMA_NUM_PARALLEL"] == "3"
    assert perfil.entorno_servidor["OLLAMA_KV_CACHE_TYPE"] == "q8_0"
    assert perfil.modelos.para("agentes") == perfil.modelos.para("juez") == "qwen2.5:3b"
    # extracción y analista se eligen por calidad y no los toca el benchmark
    original = cargar_perfil("laptop-6gb").modelos
    assert perfil.modelos.para("extraccion") == original.para("extraccion")
    assert perfil.modelos.para("analista") == original.para("analista")
    assert perfil.num_ctx == 3072 and perfil.medido_en == date(2026, 11, 28)


def test_medicion_ida_y_vuelta() -> None:
    from dataclasses import asdict

    m = medicion()
    assert Medicion.desde_dict(asdict(m)) == m
