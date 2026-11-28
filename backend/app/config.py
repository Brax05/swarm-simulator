"""Configuración y perfiles de hardware (ARQUITECTURA §11.6).

Regla de oro: ningún valor que dependa del hardware (modelo, paralelismo, contexto, máximo
de agentes, URL del servidor) se escribe fuera del perfil. Así, pasar a otra GPU, a un servidor
en la red local o a vLLM se hace cambiando `SIM_PERFIL`, sin tocar el código.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DIR_PERFILES = Path(__file__).resolve().parent.parent / "perfiles"
"""Carpeta con los perfiles de hardware (`<nombre>.yaml`)."""

PATRON_NOMBRE_PERFIL = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")

Rol = Literal["agentes", "extraccion", "juez", "analista"]
"""Tareas del sistema que llaman al LLM; cada una puede usar un modelo distinto."""


class ErrorPerfil(Exception):
    """El perfil pedido no existe o no es válido."""


class Endpoint(BaseModel):
    """Un servidor de inferencia."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    url: str = "http://localhost:11434"
    backend: Literal["ollama", "openai_compat"] = "ollama"
    """`openai_compat` (vLLM, llama.cpp server, LM Studio) se implementa en M16."""
    paralelo: int = Field(default=2, ge=1, le=256)
    """Peticiones simultáneas que acepta; en Ollama debe coincidir con OLLAMA_NUM_PARALLEL."""


class ModelosPorRol(BaseModel):
    """Modelo que usa cada rol."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    agentes: str = "qwen2.5:7b"
    extraccion: str = "qwen2.5:7b"
    juez: str = "qwen2.5:7b"
    analista: str = "qwen2.5:7b"

    def para(self, rol: Rol) -> str:
        """Devuelve el modelo asignado a `rol`."""
        modelo: str = getattr(self, rol)
        return modelo


class PerfilHardware(BaseModel):
    """Todo lo que cambia con el hardware. Se carga desde `perfiles/<nombre>.yaml`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    nombre: str = Field(pattern=PATRON_NOMBRE_PERFIL.pattern)
    descripcion: str
    endpoints: list[Endpoint] = Field(min_length=1)
    modelos: ModelosPorRol = Field(default_factory=ModelosPorRol)
    num_ctx: int = Field(default=3072, ge=512, le=262_144)
    """Contexto por petición. Ollama lo reserva por cada petición en paralelo."""
    max_agentes: int = Field(default=30, ge=2, le=10_000)
    entorno_servidor: dict[str, str] = Field(default_factory=dict)
    """Variables de entorno recomendadas para lanzar el servidor (p. ej. `ollama serve`)."""
    medido_en: date | None = None
    """Fecha del benchmark que respalda el perfil; `None` = valores de diseño sin medir."""

    @property
    def paralelo_total(self) -> int:
        """Peticiones simultáneas sumando todos los endpoints."""
        return sum(e.paralelo for e in self.endpoints)

    @model_validator(mode="after")
    def _coherencia_paralelo(self) -> PerfilHardware:
        declarado = self.entorno_servidor.get("OLLAMA_NUM_PARALLEL")
        locales = [e for e in self.endpoints if e.backend == "ollama"]
        if declarado is not None and len(locales) == 1 and int(declarado) != locales[0].paralelo:
            raise ValueError(
                f"OLLAMA_NUM_PARALLEL={declarado} no coincide con el paralelo del endpoint "
                f"({locales[0].paralelo})"
            )
        return self


def perfiles_disponibles(directorio: Path = DIR_PERFILES) -> list[str]:
    """Nombres de los perfiles que hay en `directorio`, ordenados."""
    return sorted(p.stem for p in directorio.glob("*.yaml"))


def cargar_perfil(nombre: str, directorio: Path = DIR_PERFILES) -> PerfilHardware:
    """Lee y valida `directorio/<nombre>.yaml`.

    Lanza `ErrorPerfil` con un mensaje claro si el nombre es inválido, el archivo no existe,
    el YAML está mal formado o no cumple el esquema.
    """
    if not PATRON_NOMBRE_PERFIL.fullmatch(nombre):
        raise ErrorPerfil(f"Nombre de perfil inválido: {nombre!r}")
    ruta = directorio / f"{nombre}.yaml"
    if not ruta.is_file():
        disponibles = ", ".join(perfiles_disponibles(directorio)) or "ninguno"
        raise ErrorPerfil(f"No existe el perfil {nombre!r}. Disponibles: {disponibles}")
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
        perfil = PerfilHardware.model_validate(datos)
    except (yaml.YAMLError, ValidationError) as error:
        raise ErrorPerfil(f"Perfil {nombre!r} inválido ({ruta}):\n{error}") from error
    if perfil.nombre != nombre:
        raise ErrorPerfil(f"El archivo {ruta.name} declara nombre={perfil.nombre!r}")
    return perfil


class ParametrosRegla(BaseModel):
    """Parámetros de la regla de opinión (ARQUITECTURA §5.3–5.4). Se guardan en cada corrida."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    variante: Literal["completa", "minima", "solo_prompt"] = "completa"
    """`minima` (DeGroot, v1.1) y `solo_prompt` existen para los experimentos de control."""
    delta_max: float = Field(default=0.25, gt=0, le=2)
    tau: float = Field(default=0.33, gt=0, lt=1)
    umbral_confianza: float = Field(default=0.5, ge=0, le=1)
    gamma: float = Field(default=0.2, ge=0, le=1)
    lambda_decaimiento: float = Field(default=0.7, ge=0, le=1)


class Settings(BaseSettings):
    """Ajustes del proceso, leídos de variables de entorno con prefijo `SIM_`."""

    model_config = SettingsConfigDict(env_prefix="SIM_", extra="ignore")

    perfil: str = "laptop-6gb"
    """Perfil de hardware activo; `SIM_PERFIL=escritorio-12gb` lo cambia."""
    dir_perfiles: Path = DIR_PERFILES
    timeout_s: float = Field(default=90.0, gt=0)
    max_reintentos: int = Field(default=2, ge=0, le=10)
    db_path: Path = Path("data/simulador.db")
    k_mensajes: int = Field(default=5, ge=1, le=20)
    n_memoria: int = Field(default=6, ge=1, le=50)
    umbral_repeticion: float = Field(default=0.85, gt=0, le=1)
    mock: bool = False
    """`SIM_MOCK=1` usa el doble de pruebas en lugar de un LLM real."""

    def cargar_perfil(self) -> PerfilHardware:
        """Carga el perfil activo."""
        return cargar_perfil(self.perfil, self.dir_perfiles)


def configuracion_corrida(
    settings: Settings, perfil: PerfilHardware, regla: ParametrosRegla
) -> dict[str, Any]:
    """Instantánea JSON de la configuración, para guardarla con cada corrida (ARQUITECTURA §3)."""
    return {
        "settings": settings.model_dump(mode="json"),
        "perfil": perfil.model_dump(mode="json"),
        "regla": regla.model_dump(mode="json"),
    }
