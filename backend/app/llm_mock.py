"""Doble de pruebas determinista del cliente LLM (M2).

`MockLLM` hereda de `ClienteBase`, así que tiene exactamente el mismo ciclo de validación,
reintentos y pausa que el cliente real. Solo cambia `_llamar`: en lugar de una petición HTTP,
genera una respuesta a partir del JSON Schema pedido.

Capacidades:

- **Determinista:** misma semilla y mismo prompt → misma respuesta (se usa SHA-256, no `hash()`,
  que cambia entre procesos).
- **Retardo aleatorio** (`retardo=(min, max)`): para probar que el orden de emisión no depende
  del orden en que terminan las peticiones.
- **Respuestas inválidas** (`tasa_invalida`): para probar reintentos y el respaldo.
- **Guion** (`guion`): una función que fija la respuesta de llamadas concretas.
- **Registro** (`llamadas`): cada llamada queda guardada con su prompt, para verificar, por
  ejemplo, que una directiva oculta no aparece en el prompt de otro agente.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.config import PerfilHardware, Rol
from app.llm_client import ClienteBase, RespuestaCruda

PALABRAS = tuple(
    (
        "el valle necesita agua limpia y trabajo digno para todas las familias del sector "
        "nadie explicó bien el proyecto pero la comunidad exige respuestas claras ahora "
        "mismo confío en el diálogo aunque desconfío de las promesas que llegan sin datos "
        "verificables"
    ).split()
)


@dataclass(frozen=True)
class LlamadaMock:
    """Registro de una llamada al mock."""

    mensajes: list[dict[str, str]]
    esquema_json: dict[str, Any]
    modelo: str
    rol: Rol
    temperatura: float
    semilla: int
    intento: int

    @property
    def texto_prompt(self) -> str:
        """Todo el texto enviado, para buscar contenido en las pruebas."""
        return "\n".join(m["content"] for m in self.mensajes)


Guion = Callable[[LlamadaMock], str | dict[str, Any] | None]
"""Devuelve la respuesta (texto o dict) para una llamada, o `None` para usar la generada."""


class MockLLM(ClienteBase):
    """Cliente LLM simulado, sin red ni GPU."""

    def __init__(
        self,
        perfil: PerfilHardware,
        *,
        max_reintentos: int = 2,
        retardo: tuple[float, float] = (0.0, 0.0),
        tasa_invalida: float = 0.0,
        guion: Guion | None = None,
        paralelo: int | None = None,
    ) -> None:
        super().__init__(perfil, max_reintentos=max_reintentos)
        self.retardo = retardo
        self.tasa_invalida = tasa_invalida
        self.guion = guion
        self.llamadas: list[LlamadaMock] = []
        self.en_curso = 0
        self.max_en_curso = 0
        self._semaforo = asyncio.Semaphore(paralelo or perfil.paralelo_total)

    async def _llamar(
        self,
        mensajes: list[dict[str, str]],
        esquema_json: dict[str, Any],
        *,
        modelo: str,
        rol: Rol,
        temperatura: float,
        semilla: int,
        intento: int,
    ) -> RespuestaCruda:
        llamada = LlamadaMock(
            list(mensajes), esquema_json, modelo, rol, temperatura, semilla, intento
        )
        self.llamadas.append(llamada)
        rng = _rng(semilla, mensajes, intento)
        async with self._semaforo:
            self.en_curso += 1
            self.max_en_curso = max(self.max_en_curso, self.en_curso)
            inicio = time.perf_counter()
            try:
                if self.retardo[1] > 0:
                    await asyncio.sleep(rng.uniform(*self.retardo))
                contenido = self._responder(llamada, rng)
            finally:
                self.en_curso -= 1
                duracion = time.perf_counter() - inicio
        return RespuestaCruda(
            contenido=contenido,
            tokens_prompt=sum(len(m["content"]) for m in mensajes) // 4,
            tokens_salida=len(contenido) // 4,
            duracion_generacion_s=0.01,
            duracion_s=duracion,
            endpoint="mock://",
        )

    def _responder(self, llamada: LlamadaMock, rng: random.Random) -> str:
        if self.guion is not None:
            fija = self.guion(llamada)
            if fija is not None:
                return fija if isinstance(fija, str) else json.dumps(fija, ensure_ascii=False)
        if rng.random() < self.tasa_invalida:
            return rng.choice(["{", "{}", '{"respuesta": "no sigo el formato"}'])
        return json.dumps(generar_instancia(llamada.esquema_json, rng), ensure_ascii=False)

    def prompts_de(self, rol: Rol | None = None) -> list[str]:
        """Textos de prompt registrados (opcionalmente solo de un rol)."""
        return [c.texto_prompt for c in self.llamadas if rol is None or c.rol == rol]


def _rng(semilla: int, mensajes: list[dict[str, str]], intento: int) -> random.Random:
    clave = json.dumps([semilla, intento, mensajes], ensure_ascii=False, sort_keys=True)
    return random.Random(int.from_bytes(hashlib.sha256(clave.encode()).digest()[:8], "big"))


def generar_instancia(esquema: dict[str, Any], rng: random.Random) -> Any:
    """Genera un valor que cumple `esquema` (JSON Schema autocontenido, sin `$ref`).

    Cubre lo que producen los modelos Pydantic del sistema: objetos, listas, enumeraciones,
    constantes, `anyOf`, textos con límite de largo, números con rango y booleanos.
    """
    if "const" in esquema:
        return esquema["const"]
    if "enum" in esquema:
        return rng.choice(esquema["enum"])
    if "anyOf" in esquema:
        opciones = [o for o in esquema["anyOf"] if o.get("type") != "null"] or esquema["anyOf"]
        return generar_instancia(rng.choice(opciones), rng)
    tipo = esquema.get("type")
    if tipo == "object":
        propiedades: dict[str, Any] = esquema.get("properties", {})
        return {k: generar_instancia(v, rng) for k, v in propiedades.items()}
    if tipo == "array":
        minimo = esquema.get("minItems", 0)
        maximo = min(esquema.get("maxItems", minimo + 3), minimo + 3)
        return [
            generar_instancia(esquema["items"], rng) for _ in range(rng.randint(minimo, maximo))
        ]
    if tipo == "string":
        return _texto(esquema, rng)
    if tipo in ("number", "integer"):
        return _numero(esquema, rng, entero=tipo == "integer")
    if tipo == "boolean":
        return rng.random() < 0.5
    if tipo == "null":
        return None
    raise ValueError(f"Esquema no soportado por MockLLM: {esquema}")


def _texto(esquema: dict[str, Any], rng: random.Random) -> str:
    if "pattern" in esquema:
        # Los únicos patrones del sistema son ids de agente (`^a\d{2,5}$`).
        return f"a{rng.randint(1, 99):02d}"
    minimo = max(esquema.get("minLength", 1), 1)
    maximo = esquema.get("maxLength", 200)
    texto = " ".join(rng.choice(PALABRAS) for _ in range(rng.randint(4, 16)))
    texto = texto[:maximo].strip() or "texto"
    return texto.ljust(minimo, ".")


def _numero(esquema: dict[str, Any], rng: random.Random, *, entero: bool) -> float | int:
    bajo = esquema.get("minimum", esquema.get("exclusiveMinimum", 0))
    alto = esquema.get("maximum", esquema.get("exclusiveMaximum", bajo + 1))
    if entero:
        return rng.randint(int(bajo) + ("exclusiveMinimum" in esquema), int(alto))
    valor = rng.uniform(bajo, alto)
    if "exclusiveMinimum" in esquema and valor <= bajo:
        valor = (bajo + alto) / 2
    return round(valor, 3)
