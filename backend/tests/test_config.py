"""Pruebas de configuración y perfiles de hardware (M1)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import (
    DIR_PERFILES,
    Endpoint,
    ErrorPerfil,
    ParametrosRegla,
    PerfilHardware,
    Rol,
    Settings,
    cargar_perfil,
    configuracion_corrida,
    perfiles_disponibles,
)

PERFIL_MINIMO = """
nombre: {nombre}
descripcion: prueba
endpoints:
{endpoints}
"""


def escribir_perfil(directorio: Path, nombre: str, endpoints: str, extra: str = "") -> None:
    texto = PERFIL_MINIMO.format(nombre=nombre, endpoints=endpoints) + extra
    (directorio / f"{nombre}.yaml").write_text(texto, encoding="utf-8")


@pytest.mark.parametrize("nombre", ["laptop-6gb", "escritorio-12gb"])
def test_perfiles_incluidos_cargan(nombre: str) -> None:
    perfil = cargar_perfil(nombre)
    assert perfil.nombre == nombre
    assert perfil.endpoints
    assert perfil.paralelo_total >= 1


def test_perfiles_disponibles_lista_los_incluidos() -> None:
    assert {"laptop-6gb", "escritorio-12gb"} <= set(perfiles_disponibles(DIR_PERFILES))


def test_perfil_laptop_coincide_con_adr_002() -> None:
    perfil = cargar_perfil("laptop-6gb")
    roles: tuple[Rol, ...] = ("agentes", "extraccion", "juez", "analista")
    assert {perfil.modelos.para(r) for r in roles} == {"qwen2.5:7b"}  # revisión de ADR-002
    assert perfil.entorno_servidor["OLLAMA_KV_CACHE_TYPE"] == "q8_0"
    assert perfil.medido_en is not None
    assert perfil.endpoints[0].paralelo == int(perfil.entorno_servidor["OLLAMA_NUM_PARALLEL"])
    assert perfil.max_agentes == 30


def test_perfil_inexistente_lista_disponibles(tmp_path: Path) -> None:
    escribir_perfil(tmp_path, "uno", "  - {url: 'http://x:1'}")
    with pytest.raises(ErrorPerfil, match="Disponibles: uno"):
        cargar_perfil("otro", tmp_path)


@pytest.mark.parametrize("nombre", ["../secreto", "Mayus", "", "a/b", "con espacio"])
def test_nombre_de_perfil_invalido(nombre: str) -> None:
    with pytest.raises(ErrorPerfil, match="inválido"):
        cargar_perfil(nombre)


def test_perfil_sin_endpoints_falla(tmp_path: Path) -> None:
    escribir_perfil(tmp_path, "vacio", "  []")
    with pytest.raises(ErrorPerfil, match="inválido"):
        cargar_perfil("vacio", tmp_path)


def test_yaml_mal_formado_falla(tmp_path: Path) -> None:
    (tmp_path / "roto.yaml").write_text("nombre: [sin cerrar", encoding="utf-8")
    with pytest.raises(ErrorPerfil, match="inválido"):
        cargar_perfil("roto", tmp_path)


def test_campo_desconocido_falla(tmp_path: Path) -> None:
    escribir_perfil(tmp_path, "extra", "  - {url: 'http://x:1'}", "gpu_magica: true\n")
    with pytest.raises(ErrorPerfil):
        cargar_perfil("extra", tmp_path)


def test_nombre_del_archivo_debe_coincidir(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text(
        PERFIL_MINIMO.format(nombre="b", endpoints="  - {url: 'http://x:1'}"), encoding="utf-8"
    )
    with pytest.raises(ErrorPerfil, match="declara nombre"):
        cargar_perfil("a", tmp_path)


def test_paralelo_incoherente_con_entorno_falla() -> None:
    with pytest.raises(ValidationError, match="OLLAMA_NUM_PARALLEL"):
        PerfilHardware(
            nombre="x",
            descripcion="x",
            endpoints=[Endpoint(paralelo=2)],
            entorno_servidor={"OLLAMA_NUM_PARALLEL": "3"},
        )


def test_varios_endpoints_suman_paralelo(tmp_path: Path) -> None:
    endpoints = (
        "  - {url: 'http://equipo-a:11434', paralelo: 2}\n"
        "  - {url: 'http://equipo-b:11434', paralelo: 3}"
    )
    escribir_perfil(tmp_path, "lan", endpoints)
    perfil = cargar_perfil("lan", tmp_path)
    assert perfil.paralelo_total == 5
    assert [e.url for e in perfil.endpoints] == ["http://equipo-a:11434", "http://equipo-b:11434"]


def test_modelo_por_rol(tmp_path: Path) -> None:
    escribir_perfil(
        tmp_path,
        "roles",
        "  - {url: 'http://x:1'}",
        "modelos: {agentes: m-chico, analista: m-grande}\n",
    )
    perfil = cargar_perfil("roles", tmp_path)
    assert perfil.modelos.para("agentes") == "m-chico"
    assert perfil.modelos.para("analista") == "m-grande"
    assert perfil.modelos.para("juez") == "qwen2.5:7b"


def test_settings_toma_perfil_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SIM_PERFIL", "escritorio-12gb")
    monkeypatch.setenv("SIM_MOCK", "1")
    settings = Settings()
    assert settings.perfil == "escritorio-12gb"
    assert settings.mock is True
    assert settings.cargar_perfil().max_agentes == 60


def test_settings_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SIM_PERFIL", raising=False)
    assert Settings().perfil == "laptop-6gb"


@pytest.mark.parametrize(
    "campo,valor",
    [("delta_max", 0), ("tau", 1), ("gamma", 1.5), ("lambda_decaimiento", -0.1)],
)
def test_parametros_regla_fuera_de_rango(campo: str, valor: float) -> None:
    with pytest.raises(ValidationError):
        ParametrosRegla.model_validate({campo: valor})


def test_parametros_regla_variante_invalida() -> None:
    with pytest.raises(ValidationError):
        ParametrosRegla.model_validate({"variante": "magica"})


def test_configuracion_corrida_es_json() -> None:
    import json

    config = configuracion_corrida(
        Settings(), cargar_perfil("laptop-6gb"), ParametrosRegla(variante="minima")
    )
    reconstruido = json.loads(json.dumps(config))
    assert reconstruido["regla"]["variante"] == "minima"
    assert reconstruido["perfil"]["nombre"] == "laptop-6gb"
    assert set(reconstruido) == {"settings", "perfil", "regla"}
