# Plan de implementación por módulos

Plan de trabajo del **Simulador Multi-Agente Local**. El diseño completo está en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) (hasta M14 era el `README.md`; "§N del README" en este plan se refiere a esa especificación).

---

## Cómo usamos este plan

1. **Se trabaja un módulo a la vez, en orden.** Un módulo empieza solo cuando el anterior pasó su **compuerta** (la lista "Terminado cuando…"). Los módulos marcados como paralelizables pueden adelantarse.
2. **Cada módulo tiene su rama**, `mod/MNN-nombre`. Al pasar la compuerta: commit, merge a `main` y se marca ✅ en la tabla de estado.
3. **Para empezar un módulo** basta con decir "empecemos M3" o "siguiente módulo". Implemento las tareas, corro las verificaciones y te muestro el resultado de la compuerta antes de avanzar.
4. **Si un módulo obliga a cambiar el diseño**, se actualiza el README y se anota en `docs/DECISIONES.md`. El README siempre refleja lo que el código hace de verdad.
5. **Ninguna prueba de CI necesita GPU.** Todo lo que usa el LLM tiene una versión simulada (`MockLLM`). La GPU solo se usa en el benchmark (M3), en las corridas reales y en los experimentos (M14).

### Convenciones

| Tema | Convención |
|---|---|
| Idioma | Dominio, comentarios, commits y documentación en **español**. Palabras técnicas estándar (`client`, `payload`, `seq`) en inglés |
| Commits | Estilo convencional: `feat(stance): ...`, `test(sim): ...`, `docs: ...` |
| Python | 3.12 (vía `uv`), tipado completo, `ruff` (lint + formato), `mypy` en `app/` |
| Frontend | TypeScript + React + Vite + Tailwind (ver decisión en M12) |
| Números | Toda cifra de rendimiento en la documentación debe venir de una medición, con fecha y configuración |

---

## Estado

| # | Módulo | Depende de | Semana | Criterios | Estado |
|---|---|---|---|---|---|
| M0 | Entorno y esqueleto del repositorio | — | 1 | — | ✅ |
| M1 | Configuración, perfiles de hardware y esquemas | M0 | 1 | CA-13 (parcial) | ✅ |
| M2 | Cliente LLM (multi-endpoint) y MockLLM | M1 | 1 | CA-13 (parcial) | ✅ |
| M3 | Benchmark de hardware ⚑ compuerta de decisión | M2 | 1 | CA-10 (parcial) | ✅ |
| M4 | Regla de opinión (`stance.py`) | M1 · *paralelizable con M2–M3* | 2 | — | ✅ |
| M5 | Graph Builder | M2, M3 | 2 | CA-01 | ✅ |
| M6 | Agent Factory | M4, M5 | 2 | CA-01 | ✅ |
| M7 | Persistencia y bus de eventos | M1 · *paralelizable con M4–M6* | 3 | — | ✅ |
| M8 | Métricas por ronda | M4 | 3 | — | ✅ |
| M9 | Motor de simulación + CLI | M2, M4–M8 | 3 | CA-02, CA-04 (backend) | ✅ |
| M9B | Intervenciones: agentes controlados, rumores e implantes | M8, M9 | 4 | CA-11, CA-12 (parcial) | ✅ |
| M10 | API WebSocket, Replay y reconexión | M7, M9B | 4 | CA-05 | ✅ (controles de intervención llegan con M9B) |
| M11 | Analista e informe final | M8, M9B | 6 | CA-08 | ✅ |
| M12 | Frontend: base, protocolo y estado | M10 | 5 | — | ✅ (T-011, T-014) |
| M13 | Frontend: visualización y controles | M12 | 5 | CA-03, CA-04 | ✅ |
| M14 | Experimentos y benchmark final | M9B, M11 | 6 | CA-06, CA-09, CA-10, CA-12 | 🟡 runner, análisis y E4 listos (CA-06 ✘, ADR-008); faltan E1–E3, E5 y E6–E10 |
| M15 | Documentación, demo y publicación | M0–M14 | 7 | CA-07, CA-13 | ⬜ |
| M16 | Escalado a hardware más potente *(después de v1.0)* | M15 + hardware disponible | — | CA-13 (completo) | ⬜ |

```mermaid
flowchart LR
    M0 --> M1 --> M2 --> M3
    M1 --> M4
    M1 --> M7
    M3 --> M5
    M2 --> M5
    M4 --> M6
    M5 --> M6
    M4 --> M8
    M6 --> M9
    M7 --> M9
    M8 --> M9
    M2 --> M9
    M9 --> M9B
    M8 --> M9B
    M9B --> M10
    M7 --> M10
    M9B --> M11
    M8 --> M11
    M10 --> M12 --> M13
    M9B --> M14
    M11 --> M14
    M13 --> M15
    M14 --> M15
    M15 -.-> M16
```

**Ruta mínima para tener algo demostrable** (si el tiempo no alcanza): M0 → M1 → M2 → M3 → M4 → M5 → M6 → M7 → M8 → M9 → M9B (al menos fanáticos y rumor con títere) → M10 → M12 → M13 (grafo, feed y marcas de intervención) → M15.

---

## M0 — Entorno y esqueleto del repositorio

**Objetivo:** tener un repositorio que se instala con un comando, con lint, pruebas y CI funcionando, aunque todavía no haya lógica.

**Situación actual del equipo** (revisado el 2026-11-28):

| Herramienta | Estado |
|---|---|
| Python | 3.14.4 del sistema (usaremos 3.12 vía `uv` para evitar incompatibilidades de paquetes) |
| Node / npm | 22.22.1 / 9.2.0 ✔ |
| git | 2.53.0 ✔ |
| uv | ✘ no instalado |
| ffmpeg | ✘ no instalado (se necesita recién en M15 para el GIF) |
| Ollama | 0.40.15 instalado, **no corre como servicio**: hay que lanzar `ollama serve` a mano |
| GPU | RTX 3060 Laptop 6 GB, driver 595.71 ✔ |
| Disco | 201 GB libres ✔ |

### Tareas

- [ ] Instalar `uv`: `curl -LsSf https://astral.sh/uv/install.sh | sh` (o `pipx install uv`).
- [ ] `git init` en `multiagente local/` (o crear el repo `swarm-simulator` y mover los archivos). Rama `main`.
- [ ] Crear la estructura de §8 con archivos vacíos o con docstring mínimo.
- [ ] `backend/pyproject.toml` gestionado con `uv`:
  - Dependencias: `fastapi`, `uvicorn[standard]`, `pydantic>=2`, `pydantic-settings`, `pyyaml`, `httpx`, `aiosqlite`, `networkx`, `numpy`, `scikit-learn`, `scipy`, `matplotlib`.
  - Desarrollo: `pytest`, `pytest-asyncio`, `pytest-cov`, `hypothesis`, `ruff`, `mypy`.
  - `requires-python = ">=3.11"`, con 3.12 fijado en `.python-version`.
- [ ] Configuración de `ruff` (reglas `E,F,I,B,UP,SIM,ASYNC`), `pytest` (`asyncio_mode = "auto"`) y `mypy`.
- [ ] `.gitignore`: `.venv/`, `__pycache__/`, `*.db`, `*.db-wal`, `*.db-shm`, `reportes/`, `node_modules/`, `dist/`, `.env`.
- [ ] `LICENSE` (MIT, Brandon Muñoz, 2026).
- [ ] `.github/workflows/ci.yml` con un job `backend` (uv sync → ruff check → ruff format --check → mypy → pytest con cobertura). El job `frontend` se agrega en M12.
- [ ] Una prueba trivial (`tests/test_smoke.py`) para que CI tenga algo que ejecutar.
- [ ] `docs/DECISIONES.md` con plantilla ADR (contexto, decisión, consecuencias) y una primera entrada: "ADR-001: Python 3.12 vía uv".
- [ ] Mover el PDF v1.1 a `docs/historico/` (se conserva como referencia).
- [ ] Descargar los modelos: `ollama pull qwen2.5:7b` y `ollama pull qwen2.5:3b`.

### Terminado cuando…

- [ ] `cd backend && uv sync && uv run pytest` pasa en una máquina limpia.
- [ ] `uv run ruff check . && uv run mypy app` sin errores.
- [ ] CI en verde en GitHub (si el repo ya está publicado; si no, en local con `act` o simplemente ejecutando los mismos comandos).
- [ ] `ollama list` muestra los dos modelos.

**Estimación:** medio día.

---

## M1 — Configuración, perfiles de hardware y esquemas

**Objetivo:** definir **todos los tipos del sistema** en un solo lugar, y dejar desde el inicio la configuración por **perfiles de hardware** (§11.6). Los demás módulos dependen de estos contratos, así que conviene hacerlos bien una vez. Agregar los perfiles después obligaría a buscar valores fijos por todo el código.

### Archivos

`app/config.py`, `app/schemas.py`, `perfiles/laptop-6gb.yaml`, `perfiles/escritorio-12gb.yaml` (sin medir), `tests/test_schemas.py`, `tests/test_config.py`, `scripts/export_schema.py`.

### Diseño: `config.py`

**Regla de oro:** ningún valor que dependa del hardware (modelo, paralelismo, contexto, máximo de agentes, URL del servidor) se escribe fuera del perfil.

```python
class Endpoint(BaseModel):
    url: str = "http://localhost:11434"
    backend: Literal["ollama", "openai_compat"] = "ollama"   # openai_compat se implementa en M16
    paralelo: int = 2                    # debe coincidir con OLLAMA_NUM_PARALLEL de ese servidor

class ModelosPorRol(BaseModel):
    agentes: str = "qwen2.5:7b"
    extraccion: str = "qwen2.5:7b"
    juez: str = "qwen2.5:7b"
    analista: str = "qwen2.5:7b"

class PerfilHardware(BaseModel):         # se carga desde perfiles/<nombre>.yaml
    nombre: str
    descripcion: str
    endpoints: list[Endpoint] = Field(min_length=1)
    modelos: ModelosPorRol
    num_ctx: int = 3072                  # lo fija M3
    max_agentes: int = 30
    medido_en: str | None = None         # fecha del benchmark que lo respalda; None = hipótesis

class Settings(BaseSettings):           # pydantic-settings, prefijo SIM_
    perfil: str = "laptop-6gb"           # SIM_PERFIL=escritorio-12gb para cambiar de hardware
    timeout_s: float = 90.0
    max_reintentos: int = 2
    db_path: Path = Path("data/simulador.db")
    k_mensajes: int = 5
    n_memoria: int = 6
    umbral_repeticion: float = 0.85

class ParametrosRegla(BaseModel, frozen=True):   # §5.3–5.4; se guarda en cada corrida
    variante: Literal["completa", "minima", "solo_prompt"] = "completa"
    delta_max: float = 0.25
    tau: float = 0.33
    gamma: float = 0.2
    lambda_decaimiento: float = 0.7
```

### Diseño: `schemas.py`

**Enumeraciones:** `Postura` (`A_FAVOR`, `EN_CONTRA`, `NEUTRAL`, `ESCEPTICO`), `Accion` (`PUBLICAR`, `RESPONDER`, `OBSERVAR`), `Origen` (`extraido`, `inferido`), `TipoRelacion` (`alianza`, `conflicto`, `dependencia`, `informacion`, `jerarquia`).

**Dominio:**

```python
class PerfilAgente(BaseModel, frozen=True):
    id: str; nombre: str; rol: str; objetivo: str; descripcion: str
    sesgo_inicial: float = Field(ge=-1, le=1)
    susceptibilidad: float = Field(ge=0, le=1)
    terquedad: float = Field(ge=0, le=1)
    apertura: float = Field(gt=0, le=2)
    influencia: float = Field(ge=0, le=1)
    temperatura: float = Field(ge=0.1, le=1.5)
    origen: Origen

class EstadoAgente(BaseModel):
    puntaje: float = Field(ge=-1, le=1)
    confianza: float = Field(ge=0, le=1)
    postura: Postura

class Evaluacion(BaseModel):
    autor_id: str
    persuasion: float = Field(ge=0, le=1)

class Decision(BaseModel):              # lo que devuelve el LLM en cada turno
    accion: Accion
    objetivo_id: str | None = None
    pensamiento: str = Field(max_length=400)
    contenido: str = Field(max_length=600)
    evaluaciones: list[Evaluacion] = Field(default_factory=list, max_length=5)
    postura_declarada: Postura
    # validador: RESPONDER exige objetivo_id; PUBLICAR/RESPONDER exigen contenido no vacío
```

**Extracción** (la usa M5): `ActorExtraido` (nombre, rol, descripcion, objetivo, postura_sugerida ∈ {muy_en_contra, en_contra, dividido, a_favor, muy_a_favor} (ADR-006), cita), `RelacionExtraida` (origen, destino, tipo, peso ∈ [0, 1]), `Extraccion` (actores, relaciones).

**Protocolo** (§6):

- `Envoltura[P]`: `v: Literal[1]`, `run_id`, `seq: int`, `type`, `ts: float`, `payload: P`.
- Payloads: `SimulationInit`, `AgentAction`, `RoundSummary`, `FinalReport`, `ErrorPayload`.
- Comandos: unión discriminada por `type` con `StartSimulation`, `InjectEvent`, `PauseResume`, `Replay`, `ResumeFromSeq`. Cada uno valida sus rangos: agentes entre 2 y el `max_agentes` del perfil (la Fase 1 valida entre 15 y 30), rondas entre 1 y 20, dirección del evento en [-1, 1], intensidad en [0, 1] y velocidad de replay entre 0,25 y 10. Los comandos de intervención se agregan en M9B.
- `AgentAction` agrega `score`, `declared_stance`, `eventos_en_contexto: list[str]`, `reintentos: int`, `fallback: bool` y `repetida: bool`.

### Tareas

- [ ] Implementar `config.py` y `schemas.py` según el diseño.
- [ ] `cargar_perfil(nombre) -> PerfilHardware`: lee el YAML y da un error claro si el perfil no existe o es inválido.
- [ ] Escribir `perfiles/laptop-6gb.yaml` con valores provisionales (los fija M3) y `perfiles/escritorio-12gb.yaml` como plantilla marcada `medido_en: null`.
- [ ] Pruebas de configuración: los dos perfiles cargan; un perfil con 0 endpoints falla; `SIM_PERFIL` cambia el perfil activo.
- [ ] `ParametrosRegla` y `Settings` serializables a JSON (para guardarlos en `simulations.config`).
- [ ] `scripts/export_schema.py`: exporta el JSON Schema de la envoltura, los payloads y los comandos a `frontend/src/protocolo/schema.json`. M12 genera los tipos TypeScript desde ahí.
- [ ] Pruebas:
  - Rangos válidos e inválidos de cada campo numérico.
  - `Decision` con `RESPONDER` sin `objetivo_id` → error.
  - Round-trip JSON de cada evento y comando.
  - Discriminación correcta de comandos por `type`.
  - `Decision.model_json_schema()` es aceptable para `format` de Ollama (sin `$ref` circulares).

### Terminado cuando…

- [ ] Todas las pruebas de esquemas pasan y la cobertura de `schemas.py` es ≥ 90 %.
- [ ] El JSON Schema de `Decision` se envía a Ollama una vez a mano (`curl`) y devuelve un JSON que valida.

**Estimación:** 1,5 días (incluye los perfiles de hardware).

---

## M2 — Cliente LLM y MockLLM

**Objetivo:** una sola puerta de entrada al LLM, con concurrencia acotada, salida validada, reintentos con retroalimentación y métricas de cada llamada. Además, un doble de pruebas determinista.

### Archivos

`app/llm_client.py`, `app/llm_mock.py`, `tests/test_llm_client.py`.

### Diseño

```python
@dataclass
class ResultadoLLM(Generic[T]):
    valor: T | None            # None → agotó reintentos
    intentos: int
    latencia_s: float
    tokens_prompt: int
    tokens_salida: int
    tokens_por_s: float
    errores: list[str]

class ClienteLLM(Protocol):
    async def generar(
        self, mensajes: list[dict], esquema: type[T], *,
        rol: Literal["agentes", "extraccion", "juez", "analista"],   # elige el modelo según el perfil
        temperatura: float, semilla: int,
        validar: Callable[[T], list[str]] | None = None,  # validación semántica (p. ej. ids existentes)
    ) -> ResultadoLLM[T]: ...
    async def salud(self) -> dict: ...

class PoolEndpoints:
    # un asyncio.Semaphore(paralelo) por endpoint del perfil;
    # cada petición va al endpoint con más cupos libres (con un solo endpoint, equivale a un semáforo)

class OllamaCliente:   # implementa ClienteLLM
    # httpx.AsyncClient + PoolEndpoints + asyncio.Event (pausa)
```

`OpenAICompatCliente` (vLLM, llama.cpp server, LM Studio) **no** se implementa ahora, pero la interfaz y el campo `backend` del perfil quedan listos para agregarlo en M16 sin tocar el resto del sistema.

**Petición a Ollama** (`POST /api/chat`):

```json
{ "model": "...", "messages": [...], "stream": false, "keep_alive": "30m",
  "format": <esquema.model_json_schema()>,
  "options": { "temperature": t, "seed": s, "num_ctx": n } }
```

### Flujo de `generar`

1. Esperar la compuerta de pausa (`await pausa.wait()`) y luego adquirir el semáforo.
2. Llamar a Ollama. Si hay un error de red o un 5xx, reintentar con backoff exponencial (3 intentos: 1 s, 2 s, 4 s). Si se agotan, lanzar `LLMNoDisponible` (error fatal).
3. Parsear `message.content` con `esquema.model_validate_json`. Después, si existe, ejecutar `validar(valor)`.
4. Si la validación falla y quedan reintentos, agregar a los mensajes la respuesta del modelo y luego: *"Tu respuesta no cumple el formato: {errores}. Responde solo con el JSON corregido."* Volver al paso 2.
5. Devolver `ResultadoLLM` con tokens (`prompt_eval_count`, `eval_count`) y velocidad (`eval_count / eval_duration`).

**`salud()`** consulta `GET /api/tags` (¿está descargado el modelo?) y `GET /api/ps` (¿está cargado?, ¿en GPU o en CPU?).

**`MockLLM`:**

- Respuestas deterministas en función de `(semilla, hash del último mensaje)`.
- Retardo aleatorio configurable, para probar el orden con respuestas que llegan desordenadas.
- Tasa de respuestas inválidas configurable, para probar reintentos y el respaldo.
- Contador de llamadas, para verificar que el Replay hace 0 llamadas.
- Un modo "guion": respuestas fijas por agente y ronda, para casos de prueba exactos.

### Tareas

- [ ] Implementar `OllamaCliente` según el flujo.
- [ ] Implementar `MockLLM` con las cuatro capacidades.
- [ ] Logging estructurado por llamada (nivel DEBUG con el prompt completo, INFO con el resumen).
- [ ] Pruebas con `MockLLM` y `httpx.MockTransport`:
  - Respuesta válida al primer intento.
  - Inválida y luego válida: 2 intentos, y el segundo prompt incluye el error.
  - Siempre inválida: `valor=None` e `intentos = max_reintentos + 1`.
  - Validación semántica fallida → reintento.
  - Error de red persistente → `LLMNoDisponible`.
  - El semáforo nunca permite más de `paralelo` llamadas simultáneas (medido con un contador).
  - Con dos endpoints simulados, la carga se reparte y ninguno supera su `paralelo`.
  - Cada `rol` usa el modelo que indica el perfil.
  - La pausa bloquea llamadas nuevas sin cancelar las que están en curso.
- [ ] Prueba manual contra Ollama real: `uv run python -m app.llm_client --demo`.

### Terminado cuando…

- [ ] Pruebas en verde y cobertura de `llm_client.py` ≥ 85 %.
- [ ] La demo real devuelve una `Decision` válida e informa tokens/s.

**Estimación:** 1,5 días.

---

## M3 — Benchmark de hardware ⚑ compuerta de decisión

**Objetivo:** reemplazar las estimaciones de §11 por **números medidos** y fijar `modelo`, `paralelo` y `num_ctx` antes de construir nada encima.

### Archivos

`scripts/benchmark.py`, `scripts/prompts_benchmark/` (prompts representativos), `docs/BENCHMARKS.md`, `docs/benchmarks/*.json`.

### Diseño

- Como Ollama no corre como servicio, el script **lanza `ollama serve` como subproceso** con las variables de cada configuración (`OLLAMA_NUM_PARALLEL`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE`, `OLLAMA_MAX_LOADED_MODELS=1`) y lo detiene al terminar. Antes verifica que no haya otro Ollama ocupando el puerto 11434.
- **Matriz:** modelo {`qwen2.5:7b`, `qwen2.5:3b`} × paralelo {1, 2, 3} × num_ctx {2048, 3072} × KV {`f16`, `q8_0`}. Son 24 configuraciones; se puede filtrar con argumentos.
- **Carga por configuración:**
  - 3 peticiones de calentamiento que no se miden.
  - 30 peticiones medidas con un prompt de turno de agente realista (~1200 tokens de entrada) y el esquema `Decision` real.
  - Se lanzan con concurrencia igual al paralelo de la configuración.
- **Mediciones:**
  - Tokens/s de generación por petición.
  - Latencia p50 y p95.
  - Rendimiento total en turnos por minuto.
  - VRAM pico, muestreando `nvidia-smi --query-gpu=memory.used` cada 200 ms en un hilo aparte.
  - `% GPU/CPU` según la columna `PROCESSOR` de `ollama ps`.
  - Fallos de esquema y reintentos.
- **Salida:**
  - Un JSON por configuración en `docs/benchmarks/`.
  - Una tabla resumen generada en `docs/BENCHMARKS.md`, con fecha, versión de Ollama, driver y GPU.

### Regla de decisión (automática, en el script)

Se elige la configuración con **más turnos por minuto** que cumpla **todo** lo siguiente:

1. VRAM pico < 5,7 GB.
2. `100% GPU` en `ollama ps` (ninguna capa en CPU).
3. Latencia p95 < 15 s.
4. 0 fallos de esquema tras reintentos.

Si ninguna configuración del 7B cumple, se pasa al 3B. Se prefiere el 7B si su rendimiento es ≥ 60 % del del 3B, porque la calidad del texto importa para la simulación.

### Tareas

- [x] Prompts de benchmark: 3 turnos de agente realistas (inicio, mitad y final de simulación, con memoria creciente).
- [x] Implementar el script con argumentos (`--modelos`, `--paralelo`, `--num-ctx`, `--kv`, `--peticiones`).
- [x] Ejecutar la matriz completa. Tiempo estimado: 30–60 min.
- [x] Escribir `BENCHMARKS.md` y actualizar §11 del README con los valores medidos.
- [x] Escribir los valores elegidos en `perfiles/laptop-6gb.yaml` (con `medido_en`) y anotar la decisión como ADR-002.
- [x] El script acepta `--perfil <nombre>`, para repetir el benchmark el día que haya otro hardware y actualizar ese perfil.

### Terminado cuando…

- [x] `BENCHMARKS.md` tiene la tabla completa medida.
- [x] Hay una configuración elegida que cumple la regla de decisión, registrada en `perfiles/laptop-6gb.yaml` y en ADR-002.
- [x] ~~Si ninguna cumple~~ (no aplica: cumplen 21 de 24): se documenta y se ajustan los objetivos (por ejemplo, rondas de 15 agentes) **antes** de seguir.

**Estimación:** 1 día (la mitad es la máquina trabajando).

---

## M4 — Regla de opinión (`stance.py`)

**Objetivo:** implementar §5.3–5.4 como **funciones puras**, sin I/O ni LLM, probadas en profundidad. Es el corazón científico del proyecto.

*Paralelizable:* solo depende de M1 y puede hacerse mientras corre el benchmark de M3.

### Archivos

`app/stance.py`, `tests/test_stance.py`, `tests/test_stance_propiedades.py`.

### Diseño

```python
@dataclass(frozen=True)
class MensajeRecibido:
    autor_id: str
    x_autor: float          # puntaje del autor en la instantánea
    influencia_autor: float
    persuasion: float       # evaluada por el LLM; 0 si faltó la evaluación

@dataclass(frozen=True)
class EventoActivo:
    id: str
    direccion: float        # [-1, 1]
    intensidad_inicial: float
    ronda_inicio: int

@dataclass(frozen=True)
class ResultadoRegla:
    x_nuevo: float
    delta: float            # ya acotado
    presion: float
    ancla: float
    externo: float
    acotado: bool           # True si DELTA_MAX recortó

def intensidad(evento, ronda, lam) -> float            # I₀ · λ^(ronda − ronda_inicio); 0 si ronda < inicio
def calcular_presion(x_i, apertura_i, mensajes) -> float
def calcular_externo(x_i, susceptibilidad_i, eventos, ronda, lam) -> float   # suma de eventos activos
def aplicar_regla(perfil, x_i, mensajes, eventos, ronda, params) -> ResultadoRegla
def aplicar_regla_minima(perfil, x_i, mensajes, params) -> ResultadoRegla    # DeGroot v1.1 (control)
def aplicar_solo_prompt(postura_declarada, x_i, params) -> ResultadoRegla    # control "sin regla"
def zona(x, tau) -> Literal[-1, 0, 1]
def actualizar_confianza(c, x_i, mensajes, gamma, tau) -> float
def discretizar(x, c, tau) -> Postura
```

### Precisiones sobre §5.4 (se actualizan en el README)

- **Acuerdo.** Un mensaje "coincide" si `zona(x_j) == zona(x_i)`, donde `zona` vale −1, 0 o +1 según el umbral τ. Esto resuelve el caso `x = 0`, que "mismo signo" no definía.
- **Sin mensajes, la confianza no cambia.**
- **Varios eventos activos** se suman en `externo`, y después se acota el `delta` total.
- **`solo_prompt`** mueve `x` hacia el centro de la zona declarada (A_FAVOR → 0,66; EN_CONTRA → −0,66; NEUTRAL/ESCEPTICO → 0), también acotado por `DELTA_MAX`.

### Pruebas

**Casos exactos:**

- Sin mensajes ni eventos: `delta = terquedad · (x⁰ − x)`.
- Sin mensajes, con `x = x⁰` y sin eventos: `delta = 0`.
- Mensaje fuera del umbral de apertura: no ejerce presión.
- `persuasion = 0`: el mensaje no ejerce presión.
- Delta grande: se recorta a ±`DELTA_MAX` y `acotado = True`.
- `x` cerca de 1 con presión positiva: queda en 1.
- Intensidad del evento en las rondas inicio, inicio+1 e inicio+2: I₀, I₀·λ, I₀·λ².
- Evento futuro (`ronda < ronda_inicio`): intensidad 0.
- Discretización exactamente en ±τ y con `c` exactamente en 0,5.

**Propiedades (hypothesis):**

- Para cualquier entrada válida, `x_nuevo ∈ [-1, 1]` y `|delta| ≤ DELTA_MAX`.
- La confianza siempre queda en [0, 1].
- Con `susceptibilidad = 0` y sin eventos, solo actúa el ancla.

**Simulaciones numéricas sin LLM** (persuasión aleatoria fija):

- 30 agentes en un grafo aleatorio durante 50 rondas: la regla **mínima** converge (varianza → ~0).
- La regla **completa**, con sesgos opuestos y apertura baja, mantiene la varianza por sobre un umbral.
- Estas pruebas son la **primera evidencia** de CA-09. Se guarda un gráfico en `docs/img/regla_sin_llm.png`.

### Terminado cuando…

- [ ] Cobertura de `stance.py` = 100 %.
- [ ] Las pruebas de propiedades pasan con ≥ 500 ejemplos.
- [ ] La simulación numérica muestra la diferencia esperada entre la regla mínima y la completa. Si no la muestra, se ajustan los parámetros por defecto y se documenta.
- [ ] §5.4 del README queda actualizado con las precisiones.

**Estimación:** 1,5 días.

---

## M5 — Graph Builder

**Objetivo:** convertir el texto semilla en un grafo de actores conectado, con N nodos, origen etiquetado y relaciones tipadas.

### Archivos

`app/graph_builder.py`, `app/prompts.py` (sección de extracción), `escenarios/*.md`, `tests/test_graph_builder.py`.

### Escenarios de prueba (ficticios, sin personas reales)

1. `minera_valle.md`: proyecto minero en un valle agrícola ficticio (comunidad, empresa, municipio, agricultores, ONG ambiental, sindicato).
2. `reforma_universidad.md`: cambio de malla curricular en una universidad ficticia (estudiantes, docentes, rectoría, egresados, empleadores).
3. `huelga_reparto.md`: paro de repartidores de una app ficticia (repartidores, empresa, clientes, restaurantes, gobierno local, prensa).

### Pipeline

1. **Extracción** (LLM, temperatura 0,2, esquema `Extraccion`): actores con rol, descripción, objetivo, postura sugerida y **cita textual**, además de las relaciones tipadas.
2. **Normalización:**
   - Deduplicar nombres (minúsculas, sin tildes, sin artículos).
   - Descartar relaciones con extremos inexistentes o que apuntan a sí mismas, registrando una advertencia.
   - Fusionar relaciones repetidas quedándose con el peso máximo.
3. **Verificación de origen:** si la `cita` aparece en el texto (coincidencia aproximada ≥ 0,8 con `difflib`), el actor es `extraido`; si no, `inferido`.
4. **Completar hasta N** (el número pedido en `START_SIMULATION`): una segunda llamada pide los actores faltantes que serían plausibles, junto con sus relaciones con los existentes. Todos quedan marcados como `inferido`. Si el texto produce más de N actores, se conservan los N con más relaciones.
5. **Construcción del grafo** (NetworkX, no dirigido):
   - Atributos de nodo: perfil base y origen.
   - Atributos de arista: tipo, peso y `sintetica: bool`.
6. **Garantías estructurales:**
   - **Conectividad:** se une cada componente aislado al componente principal mediante sus nodos de mayor grado (arista `informacion`, peso 0,3, `sintetica = True`).
   - **Grado mínimo 2:** a los nodos con grado 1 se les agrega una arista sintética hacia el nodo más central de un rol distinto (sorteo con la semilla).
7. **Métricas del grafo** (para el informe y para la influencia en M6): grado, centralidad de vector propio y número de componentes antes de reparar.

### Tareas

- [x] Escribir los 3 escenarios (2–3 párrafos cada uno, con ≥ 6 actores explícitos).
- [x] Prompts de extracción y de completado, con un ejemplo en el prompt (few-shot corto).
- [x] Implementar el pipeline completo.
- [x] `construir_payload_init(grafo, perfiles, estados)` → `SimulationInit`.
- [x] Pruebas con `MockLLM` en modo guion:
  - Nombres duplicados con distinta grafía.
  - Relación hacia un actor inexistente.
  - Grafo desconectado → queda conectado.
  - Grado mínimo cumplido.
  - Completado hasta N = 20.
  - Recorte cuando hay más de N actores.
  - Cita inexistente → `inferido`.
- [x] Prueba real (manual, marcada `@pytest.mark.gpu` y excluida del CI): los 3 escenarios con el modelo elegido en M3.

### Terminado cuando…

- [x] **CA-01:** en los 3 escenarios reales hay ≥ 10 agentes, ≥ 3 roles distintos, 100 % de perfiles válidos y el origen etiquetado.
- [x] El grafo siempre es conexo, con grado mínimo ≥ 2.
- [x] El tiempo de construcción se mide y se anota (el objetivo es < 60 s para N = 20). **Medido: 63–70 s** con el 7B (docs/BENCHMARKS.md). Se acepta: es un paso único por corrida.

**Estimación:** 2 días.

---

## M6 — Agent Factory

**Objetivo:** convertir los actores en perfiles completos (§5.1), heterogéneos y reproducibles con la semilla.

### Archivos

`app/agent_factory.py`, `tests/test_agent_factory.py`.

### Asignación de parámetros (generador `numpy` con semilla derivada `hash(semilla, "factory")`)

| Parámetro | Regla |
|---|---|
| `sesgo_inicial` | valor de `postura_sugerida` (ADR-006) `+ N(0; 0,1)`, acotado a [-1, 1] |
| `susceptibilidad` | `Beta(2, 3)` → media ~0,4 |
| `terquedad` | `Beta(2, 4)` → media ~0,33. Se escala ×1,3 si el actor es institucional (rol con "empresa", "gobierno", "municipio", "rector"…; la lista está en la configuración) |
| `apertura` | `U(0,6; 1,6)` |
| `influencia` | `0,6 · centralidad_normalizada + 0,4 · Beta(2, 2)` |
| `temperatura` | `U(0,5; 1,0)` |
| Estado inicial | `puntaje = sesgo_inicial`, `confianza = 0,6`, `postura = discretizar(...)` |

### Control de diversidad

- Si la desviación estándar de los sesgos es < 0,3, se emite una advertencia en `SIMULATION_INIT` y en el log.
- Con `forzar_diversidad = True` (opcional), se reescalan los sesgos linealmente a [-0,9; 0,9] conservando el orden.
- Si todos los agentes quedan en la misma zona, se informa como advertencia: la simulación puede tener poco que mostrar.

### Tareas

- [x] Implementar `crear_poblacion(actores, grafo, semilla, opciones) -> list[PerfilAgente]`.
- [x] Generar ids estables (`a01`…`aNN`) en el orden de los actores.
- [x] Pruebas:
  - Misma semilla → perfiles idénticos.
  - Semilla distinta → perfiles distintos.
  - Todos los rangos válidos.
  - Los agentes más centrales tienen influencia media mayor.
  - El reescalado de diversidad conserva el orden de los sesgos.
  - Las advertencias se disparan cuando corresponde.

### Terminado cuando…

- [x] Pruebas en verde y cobertura ≥ 90 %.
- [x] En los 3 escenarios reales, la distribución de sesgos se grafica y se revisa a ojo (se guarda en `docs/img/`).

**Estimación:** 1 día.

---

## M7 — Persistencia y bus de eventos

**Objetivo:** que cada evento **se guarde antes de enviarse**, con `seq` único y monótono por corrida, y que se pueda leer desde cualquier punto.

*Paralelizable:* solo depende de M1.

### Archivos

`app/database.py`, `app/bus.py` (nuevo, se agrega a §8 del README), `tests/test_database.py`, `tests/test_bus.py`.

### Esquema SQL

```sql
PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL; PRAGMA foreign_keys = ON;

CREATE TABLE schema_version (version INTEGER NOT NULL);
CREATE TABLE simulations (
  run_id TEXT PRIMARY KEY, creado_en TEXT NOT NULL, texto_semilla TEXT NOT NULL,
  semilla INTEGER NOT NULL, config TEXT NOT NULL,          -- JSON: Settings + ParametrosRegla
  estado TEXT NOT NULL CHECK (estado IN ('en_curso','completada','fallida','cancelada')),
  version_esquema INTEGER NOT NULL);
CREATE TABLE agents (
  run_id TEXT REFERENCES simulations, agent_id TEXT, perfil TEXT NOT NULL,
  origen TEXT NOT NULL, PRIMARY KEY (run_id, agent_id));
CREATE TABLE events (
  run_id TEXT REFERENCES simulations, seq INTEGER NOT NULL, tipo TEXT NOT NULL,
  ts REAL NOT NULL, payload TEXT NOT NULL, PRIMARY KEY (run_id, seq));
CREATE TABLE metrics (
  run_id TEXT REFERENCES simulations, ronda INTEGER, agent_id TEXT,  -- agent_id NULL = métrica global
  nombre TEXT NOT NULL, valor REAL NOT NULL);
CREATE INDEX idx_metrics ON metrics (run_id, ronda);
```

### Diseño

```python
class Repositorio:
    async def abrir(path) / cerrar()
    async def crear_simulacion(run_id, texto, semilla, config) / actualizar_estado(run_id, estado)
    async def guardar_agentes(run_id, perfiles)
    async def anexar_evento(run_id, tipo, payload) -> Envoltura   # asigna seq dentro de una transacción
    async def eventos_desde(run_id, seq_min=0) -> AsyncIterator[Envoltura]
    async def guardar_metricas(run_id, ronda, filas)
    async def listar_simulaciones() / obtener_simulacion(run_id)
    async def hash_eventos(run_id) -> str   # sha256 del JSON canónico (sort_keys) de (seq, tipo, ts, payload)

class BusEventos:
    async def publicar(run_id, tipo, payload) -> Envoltura   # 1) persiste  2) reparte a suscriptores
    def suscribir() -> asyncio.Queue   # una cola por cliente WebSocket (tamaño máximo 1000)
    def desuscribir(cola)
```

- El `seq` lo asigna un contador en memoria por corrida, inicializado desde `MAX(seq)`. La clave primaria `(run_id, seq)` impide duplicados aunque haya un error.
- Si la cola de un cliente lento se llena, ese cliente se desconecta con un `ERROR` recuperable. Puede reconectarse con `RESUME_FROM_SEQ`, así no se pierde nada.
- `run_id` sigue el formato `AAAA-MM-DDTHH-MM-SS_xxxx` (4 hex aleatorios).

### Tareas

- [ ] Implementar la creación del esquema con versión y una función `migrar()` (por ahora, solo la v1).
- [ ] Implementar `Repositorio` y `BusEventos`.
- [ ] Pruebas:
  - `seq` consecutivo desde 1 con 500 eventos publicados de forma concurrente.
  - `eventos_desde(n)` devuelve exactamente los eventos con `seq > n`.
  - Si se publica un evento y la base falla, no se reparte.
  - El hash es estable entre dos lecturas.
  - El cliente lento se desconecta y los demás siguen recibiendo.
  - Reabrir la base conserva todo (archivo temporal real, no `:memory:`, para probar WAL).

### Terminado cuando…

- [ ] Pruebas en verde y cobertura ≥ 90 %.
- [ ] 10.000 eventos se escriben en < 5 s en el equipo (medido).

**Estimación:** 1,5 días.

---

## M8 — Métricas por ronda

**Objetivo:** calcular las métricas de §10 que no necesitan LLM, como funciones puras. Las usa el simulador (`ROUND_SUMMARY`), el informe (M11) y los experimentos (M14).

### Archivos

`app/evaluation.py`, `tests/test_evaluation.py`.

### Funciones

| Función | Definición |
|---|---|
| `distribucion_posturas(posturas)` | % por postura (las cuatro siempre presentes) |
| `entropia(distribucion)` | Shannon en base 2 normalizada por log₂(4) → [0, 1] |
| `varianza_puntajes(xs)` | Varianza poblacional de `x` |
| `coeficiente_bimodalidad(xs)` | BC = (g² + 1) / (k + 3(n−1)² / ((n−2)(n−3))), con g = asimetría y k = curtosis en exceso. BC > 0,555 indica bimodalidad. Requiere n ≥ 4 |
| `homogeneizacion(textos)` | Similitud coseno media entre pares, con TF-IDF (scikit-learn) y una lista propia de stopwords en español. Con menos de 2 textos devuelve `None` |
| `similitud_maxima(texto, previos)` | La usa el simulador para la penalización de repetición |
| `coherencia(declaradas, calculadas)` | % de coincidencias |
| `validez_esquema(resultados)` | % válidas al primer intento, tasa de reintentos y fallos finales |
| `sensibilidad_evento(dist_antes, dist_despues, xs_antes, xs_despues)` | Distancia de Jensen-Shannon entre distribuciones y media de \|Δx\| |
| `resumen_ronda(estado_simulacion, ronda)` | Arma el payload completo de `ROUND_SUMMARY` |

### Tareas

- [ ] Implementar las funciones con docstrings que citen la fórmula.
- [ ] Pruebas con valores conocidos:
  - Todos en la misma postura → entropía 0.
  - Distribución uniforme → entropía 1.
  - Dos grupos en ±0,9 → BC > 0,555.
  - Distribución uniforme continua → BC < 0,555.
  - Textos idénticos → homogeneización 1.
  - Textos disjuntos → ~0.
  - Distribuciones iguales → JS = 0.
- [ ] Casos límite: listas vacías, n < 4 para BC, y textos vacíos de `OBSERVAR` (se excluyen).

### Terminado cuando…

- [ ] Cobertura = 100 % y todas las pruebas de valores conocidos pasan.

**Estimación:** 1 día.

---

## M9 — Motor de simulación + CLI

**Objetivo:** el bucle completo de rondas (§5.2) funcionando sin interfaz: desde la terminal se ejecuta una simulación real de principio a fin y queda guardada.

### Archivos

`app/simulator.py`, `app/prompts.py` (sección de turnos), `app/memoria.py`, `app/cli.py`, `tests/test_simulator.py`, `tests/test_prompts.py`.

### Componentes

**1. `Simulacion` (estado de una corrida):** `run_id`, configuración, perfiles, estados, grafo, publicaciones por ronda, memorias, eventos activos, eventos pendientes, ronda actual, `pausa: asyncio.Event` y `cancelar: asyncio.Event`.

**2. Selección de mensajes para el agente i en la ronda t** (de las publicaciones de la ronda t−1 hechas por vecinos de i):

1. Primero, las respuestas dirigidas a i.
2. Después, las del resto de vecinos, por influencia del autor (descendente).
3. Los empates se resuelven con la semilla. Máximo `k_mensajes`.

**3. Construcción del prompt (`prompts.py`):**

- **Sistema:** identidad (nombre, rol, objetivo, descripción), postura actual en palabras (no el número), reglas de comportamiento y formato de salida.
- **Usuario:** situación inicial (resumen del texto semilla, fijo), eventos activos con su texto, memoria propia y mensajes recibidos (con `autor_id`, nombre, rol y contenido). Termina con la instrucción de decidir y **evaluar la persuasión de cada mensaje**.
- **Presupuesto de tokens:** se estima con `len(texto) / 3,5`. Si se pasa de `num_ctx − 500`, se recorta en este orden: memoria antigua, luego mensajes de menor prioridad. Nunca se recortan los eventos ni la identidad.

**4. Memoria (`memoria.py`):**

- Las últimas `n_memoria` acciones propias se guardan literales.
- Las más antiguas se comprimen de forma determinista: ronda, acción y los primeros 80 caracteres, con un máximo de 600 caracteres en total.
- Se deja la opción de resumir con el LLM, desactivada por defecto para no gastar llamadas.

**5. Turno de un agente:**

1. Construir el prompt y llamar a `cliente.generar(..., validar=validar_decision(contexto))`. La validación semántica comprueba que `objetivo_id` esté entre los autores recibidos y que los `autor_id` de las evaluaciones también.
2. **Respaldo:** si `valor` es `None`, la decisión pasa a ser `OBSERVAR`, sin evaluaciones, con `fallback = True`.
3. **Evaluaciones faltantes:** se completan con `persuasion = 0` y se cuentan en la métrica `evaluaciones_faltantes`.
4. **Repetición:** si la acción publica algo y `similitud_maxima` con las últimas 20 publicaciones supera el umbral, se regenera **una vez** con la instrucción de aportar algo nuevo. Si vuelve a repetir, se acepta con `repetida = True`.
5. Calcular la regla (§5.3) **con la instantánea** según `ParametrosRegla.variante` y discretizar.
6. Devolver un `ResultadoTurno` (decisión, resultado de la regla, metadatos, `eventos_en_contexto`).

**6. Ronda:**

1. Activar los eventos pendientes (`ronda_inicio = t`).
2. Tomar la instantánea (copia inmutable de los estados).
3. Sortear el orden de turno con `hash(semilla, t)`.
4. Crear **todas** las tareas de la ronda a la vez; el semáforo del cliente limita la concurrencia a `paralelo`.
5. **Buffer de orden:** recorrer los futuros en el orden de turno, esperar cada uno y publicar `AGENT_ACTION` en el bus. Así la secuencia emitida es determinista aunque las respuestas lleguen desordenadas, y la interfaz igual ve actividad continua.
6. Al cerrar la ronda: aplicar todos los `x_nuevo`, actualizar las confianzas, actualizar las memorias, calcular las métricas (M8), guardarlas y publicar `ROUND_SUMMARY`.

**7. Ciclo de vida:**

- `iniciar(texto, n, rondas, semilla, modelo)`:
  1. Crear la corrida en la base.
  2. Ejecutar M5 y M6, y guardar los agentes.
  3. Publicar `SIMULATION_INIT`.
  4. Ejecutar las rondas.
  5. Ejecutar M11 (si está disponible) y publicar `FINAL_REPORT`.
  6. Marcar la corrida como `completada`.
- `inyectar_evento(...)`: entra a la cola de pendientes y se aplica desde la siguiente ronda.
- `pausar()` / `reanudar()`: alternan la compuerta de pausa del cliente.
- Ante `LLMNoDisponible`: publicar un `ERROR` con `recoverable = False` y marcar la corrida como `fallida`.

**8. CLI (`app/cli.py`):**

```bash
uv run python -m app.cli simular --escenario escenarios/minera_valle.md \
    --agentes 20 --rondas 5 --semilla 42 [--variante completa|minima|solo_prompt] \
    [--evento "3:Se filtra una auditoría ambiental:-0.6:0.8"] [--mock]
uv run python -m app.cli listar
uv run python -m app.cli eventos RUN_ID [--desde 0]
```

Muestra el progreso en la terminal (ronda, agente, acción, cambio de postura) y, al final, un resumen de las métricas.

### Pruebas (todas con `MockLLM`)

- **Corrida completa:** 20 agentes × 5 rondas; el número y el orden de los eventos coinciden con lo esperado (1 INIT + 100 ACTION + 5 SUMMARY + 1 FINAL).
- **Determinismo con desorden:** el mock con retardos aleatorios, ejecutado 3 veces con la misma semilla, produce el mismo hash de eventos (excluyendo `ts`).
- **Instantánea:** un agente nunca ve publicaciones de la ronda en curso.
- **Evento en la ronda 3:** aparece en `eventos_en_contexto` del 100 % de los turnos de la ronda 4, y en los prompts.
- **Respaldo:** con una tasa de invalidez del 100 % en un agente, ese agente observa siempre y la corrida termina.
- **Repetición:** el mock repite el texto → se regenera una vez → `repetida = True`.
- **Pausa:** no se inician llamadas nuevas mientras está pausada; al reanudar, la corrida termina.
- **Presupuesto de tokens:** un prompt con memoria enorme se recorta por debajo del límite y conserva los eventos.
- **Variantes:** `minima` y `solo_prompt` ejecutan sin errores.

### Terminado cuando…

- [x] Todas las pruebas con mock pasan y la cobertura de `simulator.py` es ≥ 80 % (98 %).
- [x] **CA-02 (backend):** 10 corridas reales consecutivas (20 agentes × 5 rondas) con el modelo de M3, con 0 fallos de esquema tras reintentos y la tasa de reintento reportada (0,3 %). Script `scripts/ca02.py`.
- [x] **CA-04 (backend):** en las 10 corridas, el evento de la ronda 3 está en el contexto del 100 % de los turnos de la ronda 4; el cambio de posturas se reporta en BENCHMARKS.md.
- [x] Tiempo real de una ronda de 20 agentes medido y anotado en `BENCHMARKS.md` (38,9 s de media).

**Estimación:** 4 días. Es el módulo más grande.

---

## M9B — Intervenciones: agentes controlados, rumores e implantes

**Objetivo:** poder tomar el control de agentes, lanzar y seguir rumores, y modificar lo que piensa o recuerda un agente, con todo auditado y comparable contra una corrida gemela (§5.6–5.7).

### Archivos

`app/intervenciones.py`, `app/rumores.py`, extensiones en `app/schemas.py`, `app/stance.py`, `app/evaluation.py`, `app/simulator.py` y `app/cli.py`, `experimentos/intervenciones/*.yaml`, `tests/test_intervenciones.py`, `tests/test_rumores.py`.

### Cambios respecto de este plan (al implementarlo)

- **Un solo comando en vivo, `INTERVENE`,** en lugar de cinco (`CONTROL_AGENT`, `RELEASE_AGENT`, `SCRIPT_POST`, `IMPLANT`, `CREATE_RUMOR`). Lleva la misma intervención que las programadas, así que hay un solo esquema, una sola validación y un solo camino en el motor.
- **`AGENT_ACTION` no lleva `rumores`:** el juez clasifica al **cierre** de la ronda, después de emitidas las acciones. Esa clasificación viaja en `RUMOR_UPDATE.publicaciones`. `AGENT_ACTION` lleva en cambio `creencias`, lo que el agente declaró en su turno.
- **Sin tabla `pairs`:** la gemela guarda `gemela_de` en su configuración, que alcanza para los experimentos de M14.
- **Prefiltro de rumores con una cuarta condición:** el autor tiene una directiva que nombra el rumor. Así el agente con agenda, que todavía no lo "recibió", se etiqueta desde su primera publicación.
- **El informe final lista las intervenciones** (`FinalReport.intervenciones`), para CA-11.

### Esquemas nuevos

```python
class ModoControl(StrEnum): GUION = "GUION"; DIRECTIVA = "DIRECTIVA"; FANATICO = "FANATICO"

class Rumor(BaseModel):
    id: str; texto: str
    veracidad: Literal["falso", "verdadero", "no_verificable"]
    direccion: float = Field(ge=-1, le=1)
    fuerza: float = Field(ge=0, le=1, default=0.5)
    ronda_origen: int

# Intervenciones: unión discriminada por "tipo"; todas llevan id, ronda y origen ("programada" | "en_vivo")
class ControlarAgente(...):   agent_id; modo: ModoControl; directiva: str | None; x_fijo: float | None
class LiberarAgente(...):     agent_id
class PublicacionGuionada(...): agent_id; accion; objetivo_id: str | None; contenido: str; rumor_id: str | None
class Implante(...):          agent_id; puntaje: float | None; recuerdo: str | None   # al menos uno
class CrearRumor(...):        rumor: Rumor

class ClasificacionRumor(BaseModel):     # salida del juez
    menciona: bool
    actitud: Literal["afirma", "duda", "desmiente"] | None

class EstadoRumor(StrEnum):
    IGNORANTE, EXPUESTO, CREYENTE, DIFUSOR, DUDOSO, RECHAZA
```

Se agregan los comandos (`CONTROL_AGENT`, `RELEASE_AGENT`, `SCRIPT_POST`, `IMPLANT`, `CREATE_RUMOR`), los eventos (`INTERVENTION_APPLIED`, `RUMOR_UPDATE`), los campos opcionales de `AGENT_ACTION` (`controlado`, `rumores`) y los campos `intervenciones` y `gemela` de `START_SIMULATION`. Después se vuelve a ejecutar `export_schema.py`.

### Integración en la ronda (cambios en `simulator.py`)

1. **Inicio de la ronda t, antes de la instantánea:** aplicar en orden (por `id`) las intervenciones programadas para t y las recibidas en vivo durante t−1:
   - **`ControlarAgente` / `LiberarAgente`:** cambian el modo del agente. El fanático fija `x = x_fijo` (o su `x` actual si no se indica).
   - **`Implante`:** cambia el `puntaje` (y recalcula la postura) y/o inserta el `recuerdo` en su memoria como una acción propia de la ronda anterior. El agente no recibe ninguna señal de que fue modificado.
   - **`CrearRumor`:** registra el rumor.
   - Por cada intervención aplicada se publica un `INTERVENTION_APPLIED`.
2. **Turno de un agente controlado:**
   - **`GUION`:** si tiene una publicación guionada para t, la decisión es ese texto (**0 llamadas al LLM**). Si no, observa. Su puntaje no cambia.
   - **`DIRECTIVA`:** turno normal, pero el prompt de sistema de **ese agente** agrega un bloque "Agenda personal (no la reveles): …". Si la directiva menciona un rumor, se incluye su texto.
   - **`FANATICO`:** turno normal con la instrucción de mantener su postura. La regla de opinión no se le aplica.
3. **Esquema dinámico de decisión:** si el contexto del agente contiene mensajes etiquetados con rumores, se crea con `pydantic.create_model` una variante de `Decision` que agrega `creencia_rumores: list[{rumor_id, actitud}]` solo con esos rumores. Si no está expuesto, se usa el esquema normal.
4. **Término de rumor en la regla:** `stance.py` agrega `calcular_efecto_rumores(x_i, susceptibilidad_i, rumores_creidos)`, que se suma al delta antes de acotarlo. Es una función pura con sus propias pruebas.
5. **Cierre de la ronda, etiquetado de rumores (`rumores.py`):**
   1. **Candidatas:** publicaciones de la ronda que cumplan **cualquiera** de estas condiciones:
      - similitud TF-IDF ≥ 0,25 respecto de algún rumor activo;
      - responden a una publicación ya etiquetada;
      - su autor estaba `EXPUESTO` (o en un estado posterior) a algún rumor activo.

      La tercera condición se agregó tras T-003: las paráfrasis con sinónimos ("expediente secreto" por "informe ocultado") tienen similitud TF-IDF **0,000** con el rumor, así que el prefiltro léxico solo no basta. Como solo los agentes expuestos pueden repetir un rumor, filtrar por exposición acota las llamadas al juez sin perder esos casos. Las publicaciones guionadas con `rumor_id` se etiquetan directamente. Se mide en `publicaciones_rumor.json` cuántas candidatas detecta cada condición.
   2. **Juez** (`rol="juez"`, temperatura 0, esquema `ClasificacionRumor`) solo sobre las candidatas, para acotar las llamadas.
   3. **Actualización de estados:**
      - Recibió un mensaje etiquetado → `EXPUESTO`.
      - Según su `creencia_rumores` → `CREYENTE`, `DUDOSO` o `RECHAZA`.
      - Publicó afirmándolo → `DIFUSOR`.
      - Publicó desmintiéndolo → `RECHAZA`.
   4. **Cascada:** si un agente pasó a `CREYENTE` esta ronda, se registran aristas desde los autores de los mensajes etiquetados que recibió.
   5. Se publica `RUMOR_UPDATE` y se guardan los estados.
6. **Corrida gemela:**
   - `iniciar(..., gemela=True)` ejecuta después una segunda corrida con la misma semilla, la misma población y la misma configuración, **sin intervenciones**, y registra el vínculo en la tabla `pairs`.
   - Se usa la misma población: los perfiles se copian de la primera corrida, no se vuelven a extraer. Así la única diferencia es la intervención.

### Métricas nuevas (`evaluation.py`)

| Métrica | Función |
|---|---|
| Alcance, adopción, tasa de reproducción, profundidad de cascada, vida del rumor | Calculadas desde los estados y las aristas (§10) |
| Efecto de la intervención | `efecto_vs_gemela(corrida, gemela)`: diferencia por ronda en la distribución de posturas (Jensen-Shannon) y en la media de `x` |
| Validez del par | `divergencia_previa(corrida, gemela, ronda_intervencion)`: debe quedar bajo la dispersión base de E4 |
| Adherencia a la directiva | Juez sobre los turnos del agente con agenda: ¿el contenido cumple la directiva? |
| Eficacia de la corrección | Adopción final con corrección vs. sin corrección |

### CLI

```bash
uv run python -m app.cli simular --escenario escenarios/minera_valle.md --agentes 20 --rondas 8 \
    --semilla 42 --intervenciones experimentos/intervenciones/rumor_central.yaml --gemela
```

Ejemplo de archivo de intervenciones:

```yaml
rumores:
  - id: r1
    texto: "La empresa ocultó un informe que muestra agua contaminada en el valle"
    veracidad: falso
    direccion: -0.8
    fuerza: 0.6
intervenciones:
  - { ronda: 2, tipo: CONTROLAR, agente: mas_central, modo: DIRECTIVA,
      directiva: "Convence a los demás de que el rumor r1 es cierto" }
  - { ronda: 2, tipo: CREAR_RUMOR, rumor: r1 }
  - { ronda: 4, tipo: IMPLANTE, agente: a07, recuerdo: "Vi camiones descargando de noche junto al río" }
```

El campo `agente` acepta un id (`a07`) o un **selector** (`mas_central`, `menos_central`, `mas_influyente`, `rol:municipio`). Así el mismo archivo sirve para cualquier escenario.

### Pruebas (con `MockLLM`)

- **Títere en modo guion:** su contenido es exactamente el del guion y el contador del mock no registra llamadas para su turno.
- **Fanático:** su `x` es idéntico en todas las rondas, aunque reciba mensajes muy persuasivos.
- **Directiva sin filtraciones:** el texto de la directiva aparece en el prompt de su agente y en **ningún** otro prompt de la corrida (se recorren todos los prompts registrados).
- **Implante:** el puntaje cambia antes de la instantánea de su ronda; el recuerdo aparece en la memoria del agente desde esa ronda.
- **Liberar:** el agente vuelve a aplicar la regla normal desde la ronda siguiente.
- **Esquema dinámico:** `creencia_rumores` existe solo cuando el agente está expuesto.
- **Rumores con un juez guionado:** estados correctos por ronda, aristas de cascada correctas y `RUMOR_UPDATE` coherente con los estados guardados.
- **Gemela:** con el mock determinista, la corrida y la gemela producen eventos idénticos hasta la ronda de la intervención y divergen después.
- **Auditoría:** cada intervención aparece en el log, en el Replay y en `informe.json`.
- **Selectores:** `mas_central` resuelve al nodo de mayor centralidad del grafo de la corrida.

### Terminado cuando…

- [x] Todas las pruebas pasan; cobertura ≥ 85 % en `intervenciones.py` y `rumores.py` (98 % y 100 %).
- [x] **CA-11:** verificado por prueba automática (auditoría completa y directiva sin filtraciones): `test_ca11_auditoria_en_log_replay_e_informe` y `test_directiva_solo_aparece_en_el_prompt_de_su_agente`.
- [x] Una corrida real de cada tipo de intervención (guion, directiva, fanático, implante) termina sin errores, y se revisa a mano que el comportamiento tenga sentido (BENCHMARKS.md, "Intervenciones (M9B)").
- [x] **Juez validado:** 95 publicaciones reales etiquetadas a mano. Con el prompt corregido, 98 % de acierto en las 50 de ajuste y 98 % en 45 nuevas.
- [x] **Adherencia medida:** baja (0/4 con agenda incompatible; 2 de 4 a medias con una compatible). Documentado; el títere es el difusor principal de los experimentos (ADR-007).

**Estimación:** 3,5 días.

---

## M10 — API WebSocket, Replay y reconexión

**Objetivo:** exponer el motor por el protocolo de §6, con Replay exacto y reconexión sin perder eventos.

### Archivos

`app/main.py`, `app/replay.py`, `run.py`, `tests/test_api.py`, `tests/test_replay.py`, `tests/test_protocolo.py`.

### Diseño

- **`lifespan`:** abre el repositorio, crea `OllamaCliente` (o `MockLLM` si `SIM_MOCK=1`), crea el bus y verifica `salud()`. Si Ollama no responde, igual arranca: el Replay sigue funcionando.
- **WebSocket `/ws`:**
  - Al conectar, el cliente queda suscrito al bus.
  - Cada mensaje entrante se valida como `Comando`. Si es inválido, se responde un `ERROR` recuperable solo a ese cliente.
  - **Una simulación activa a la vez** (es una herramienta de un solo usuario): un `START_SIMULATION` mientras hay otra en curso responde un `ERROR`.
  - Los eventos de la simulación se reparten a todos los clientes conectados.
- **`RESUME_FROM_SEQ`** (sin carreras):
  1. Suscribir primero (los eventos en vivo se acumulan en la cola).
  2. Enviar desde la base los eventos con `seq > n`, y recordar el último enviado.
  3. Vaciar la cola, descartando los `seq` ya enviados.
- **`REPLAY`:**
  - Se envía **solo al cliente que lo pidió**, con las envolturas tal como están guardadas.
  - Respeta los intervalos originales entre `ts`, divididos por la velocidad, con un máximo de 2 s de espera.
  - Va enmarcado por mensajes de control `{"v": 1, "type": "REPLAY_STATUS", "payload": {"estado": "iniciado" | "terminado", "run_id": ...}}`. Estos mensajes no llevan `seq` y no se guardan. Es una extensión compatible del protocolo v1 (se documenta en §6).
  - Se puede cancelar con otro `REPLAY` o desconectando.
- **REST:**
  - `GET /api/salud`: Ollama, modelo, `ollama ps` y simulación activa.
  - `GET /api/simulaciones`.
  - `GET /api/simulaciones/{run_id}`: configuración, agentes y métricas.
  - `GET /api/simulaciones/{run_id}/eventos?desde=N`.
  - `GET /api/simulaciones/{run_id}/informe`: lo usa M11.
- **Comandos de intervención** (`CONTROL_AGENT`, `RELEASE_AGENT`, `SCRIPT_POST`, `IMPLANT`, `CREATE_RUMOR`): se validan, se encolan en la simulación activa y se aplican desde la ronda siguiente (M9B). Si no hay simulación activa o el agente no existe, se responde un `ERROR` recuperable.
- **CORS** solo para `http://localhost:5173`.

### Tareas

- [ ] Implementar `main.py`, `replay.py` y `run.py` (`uvicorn app.main:app --port 8000`).
- [ ] Documentar `REPLAY_STATUS` en §6 del README.
- [ ] Pruebas con `TestClient` y `MockLLM`:
  - Flujo completo START → INIT → ACTION × N → SUMMARY → FINAL.
  - Contrato: todo mensaje recibido valida contra `Envoltura` y `seq` es estrictamente creciente.
  - Comando inválido → `ERROR` recuperable y la conexión sigue abierta.
  - START doble → `ERROR`.
  - **Reconexión:** desconectar a mitad de la corrida, reconectar con `RESUME_FROM_SEQ` y verificar que la unión de lo recibido es la secuencia completa, sin huecos ni duplicados.
  - **CA-05:** el Replay de una corrida produce un hash idéntico al guardado, y el contador del mock indica **0 llamadas** al LLM.
  - Dos clientes reciben los mismos eventos en vivo; el Replay solo le llega al que lo pidió.
- [ ] Prueba manual con `websocat` o un script Python pequeño contra el servidor real.

### Terminado cuando…

- [ ] **CA-05** verificado por prueba automática.
- [ ] Pruebas de protocolo y reconexión en verde.
- [ ] Una simulación real se puede seguir de punta a punta desde un cliente WebSocket de terminal.

**Estimación:** 2,5 días.

---

## M11 — Analista e informe final

**Objetivo:** producir el `FINAL_REPORT` y un informe exportable (JSON + gráficos) con las métricas de §10.

### Archivos

`app/analyst.py`, `app/informe.py`, `tests/test_analyst.py`.

### Pipeline

1. **Resumen calculado en código** (sin LLM):
   - Serie temporal de métricas por ronda.
   - **Líderes emergentes:** los agentes con más respuestas recibidas y con mayor "influencia efectiva", es decir, la suma de `|Δx|` de los agentes que evaluaron sus mensajes con persuasión ≥ 0,6.
   - **Puntos de inflexión:** las rondas con mayor cambio de entropía o polarización.
   - Efecto de cada evento (`sensibilidad_evento` comparando la ronda anterior y la posterior).
   - Consensos: las posturas que superan el 60 % en la ronda final.
2. **Narrativa con el LLM** (esquema `InformeFinal`: consensos, líderes, puntos de inflexión y limitaciones como listas de texto, temperatura 0,3). El LLM recibe **solo el resumen calculado**, no el log completo, para que entre en el contexto y no invente datos.
3. **Aviso obligatorio agregado en código**, nunca generado por el LLM: "Simulación exploratoria; no constituye predicción…" (§16).
4. **Juez de fidelidad al perfil** (opcional, `--fidelidad`):
   - Clasifica la postura del contenido de una muestra de hasta 60 publicaciones (temperatura 0).
   - **Fidelidad** = % de publicaciones cuya clasificación coincide con la zona del puntaje del agente en ese turno.
   - Se guarda como métrica global de la corrida.
5. **Exportación** a `reportes/{run_id}/`:
   - `informe.json`: configuración, métricas por ronda, resumen, narrativa y aviso.
   - Gráficos PNG (matplotlib):
     - Evolución de la distribución de posturas (área apilada).
     - Entropía y polarización por ronda.
     - Trayectorias de `x` por agente, coloreadas por rol, con los eventos marcados.
     - Homogeneización por ronda.

### Tareas

- [x] Implementar `analyst.py` (resumen y narrativa) e `informe.py` (exportación y gráficos, T-012).
- [x] Integrarlo al final de la corrida y agregar el comando `cli informe RUN_ID [--narrativa] [--exportar]` (el juez de fidelidad queda para M14).
- [x] Pruebas:
  - El resumen calculado es correcto en una corrida guionada con un líder evidente.
  - El aviso siempre está presente, aunque el LLM falle (si falla, se usa un informe mínimo sin narrativa).
  - Los archivos se generan.
  - El JSON valida contra su esquema.

### Terminado cuando…

- [x] **CA-08:** informe JSON y gráficos de corridas reales, con las métricas por ronda y el perfil de hardware medido (BENCHMARKS.md, sección Informe final).
- [x] Revisión manual: 3 corridas, 0 contradicciones tras dos ajustes del resumen que ve el analista.

**Estimación:** 2 días.

---

## M12 — Frontend: base, protocolo y estado

**Objetivo:** la aplicación web conectada al backend, con el estado de la simulación modelado correctamente y reconexión automática, antes de dibujar nada complejo.

### Decisión: TypeScript en lugar de JavaScript (ADR-003)

El README v1.2 indica `.jsx`. Se cambia a **TypeScript** por dos motivos:

1. Los tipos del protocolo se generan automáticamente desde los esquemas Pydantic, así que el frontend y el backend no pueden desincronizarse sin que el compilador lo note.
2. Es tu lenguaje más fuerte según tus repos (Gasify66), y suma al CV.

Se actualiza §8 del README.

### Archivos

`frontend/` (Vite + React + TS + Tailwind), `src/protocolo/`, `src/estado/`, `src/hooks/useSimulationWS.ts`.

### Diseño

- **Tipos:** `npm run gen:tipos` ejecuta `json-schema-to-typescript` sobre `src/protocolo/schema.json` (exportado en M1). Los tipos generados se versionan, y el CI verifica que estén al día.
- **Estado** (`useReducer` + contexto, sin dependencias extra):

```ts
interface EstadoSimulacion {
  runId: string | null; modo: "vivo" | "replay" | "inactivo";
  conexion: "conectando" | "abierta" | "reconectando" | "cerrada";
  ultimoSeq: number;
  nodos: Map<string, NodoVista>;      // perfil + estado actual + respuestasRecibidas + ultimoCambio
  enlaces: EnlaceVista[];
  feed: AgentAction[];                 // tope de 500, los más antiguos se descartan
  rondas: RoundSummary[];
  informe: FinalReport | null;
  errores: ErrorPayload[];
  pausado: boolean;
}
```

- **Reducer puro:** procesa cada envoltura y **descarta las que tienen `seq <= ultimoSeq`**, para que un reenvío por reconexión no duplique nada.
- **`useSimulationWS`:**
  - Conecta y, si se pierde la conexión, reintenta con backoff (0,5 s → 8 s máximo).
  - Al reabrir, envía `RESUME_FROM_SEQ(ultimoSeq)` si había una corrida en vivo.
  - Expone `enviar(comando)`, validado por tipos.
  - Maneja `REPLAY_STATUS` para cambiar de modo y reiniciar el estado.
- **Layout** (aún sin visualizaciones finales):
  - Barra superior: estado de conexión, ronda actual y aviso de simulación.
  - Zona central: marcador del grafo.
  - Columna derecha: feed como lista simple.
  - Panel inferior: consola.
  - En pantallas angostas, las columnas se apilan.

### Tareas

- [ ] Crear el proyecto Vite con TS estricto, Tailwind, ESLint y Vitest.
- [ ] Generación de tipos y verificación en CI (`gen:tipos && git diff --exit-code`).
- [ ] Implementar el reducer, el contexto y el hook.
- [ ] Una consola mínima funcional: botón de inicio con valores por defecto, pausa, y lista de simulaciones guardadas con botón de Replay.
- [ ] Agregar el job `frontend` al CI: `npm ci`, lint, `tsc --noEmit`, vitest y build.
- [ ] Pruebas con Vitest:
  - El reducer con una secuencia completa grabada (fixture tomado de una corrida con mock).
  - Descarte de duplicados por `seq`.
  - El tope del feed.
  - El cambio de modo en Replay.
  - El hook con un WebSocket simulado (desconexión → reconexión → `RESUME_FROM_SEQ` enviado con el `seq` correcto).

### Terminado cuando…

- [ ] Con el backend en modo mock, se inicia una simulación desde el navegador y el feed muestra todo en orden.
- [ ] Al cortar el backend y volver a levantarlo a mitad de una corrida, el frontend se reconecta y no pierde ni duplica eventos.
- [ ] CI del frontend en verde.

**Estimación:** 2 días.

---

## M13 — Frontend: visualización y controles

**Objetivo:** la experiencia completa de §9: grafo animado, feed, termómetro, métricas, consola de control y detalle de agente.

### Componentes

**`NetworkGraph`** (`react-force-graph-2d` con `nodeCanvasObject` propio):

- **Color por postura** (§9) y **borde distinto por postura** con `setLineDash`: continuo, doble (dos trazos), punteado o discontinuo.
- **Radio** = `base + k · √respuestasRecibidas`.
- **Halo** cuando cambia la postura: anillo que se expande y se desvanece durante 800 ms (se usa `ultimoCambio` y `performance.now()`).
- **Partícula** en cada `RESPONDER`, con `emitParticle(enlace)`. Si no hay arista directa, se dibuja una línea temporal.
- Etiqueta con el nombre al pasar el mouse y en los nodos con más influencia.
- **Clic en un nodo** → selecciona el agente.
- Las posiciones se mantienen al llegar eventos nuevos: solo se actualizan los atributos, no se reconstruye el grafo.
- **Medición de FPS** en desarrollo (overlay con un promedio móvil), para CA-03.

**`LiveFeed`:**

- Tarjetas con autor (color y forma de borde), acción, destinatario y contenido.
- Badge si hubo cambio de postura (`antes → después`).
- Indicadores de `fallback` y `repetida`.
- Filtro por agente y por acción.
- Desplazamiento automático que se detiene si el usuario sube a leer.

**`SentimentBar`** (termómetro): barra apilada con la distribución de la ronda actual y un historial pequeño de las rondas anteriores.

**`MetricsPanel`:** líneas de entropía, polarización (varianza y BC) y homogeneización por ronda, con los eventos marcados como líneas verticales. Antes de diseñarlo se carga el skill de visualización de datos.

**`AgentDetail`** (panel lateral):

- Perfil completo y origen.
- Trayectoria de `x` (sparkline).
- Último pensamiento y contenido.
- Mensajes recibidos con la persuasión que les asignó.

**`ControlConsole`:**

- Texto semilla, con selector de los escenarios de ejemplo.
- Cantidad de agentes (control deslizante de 15 a 30), rondas, semilla, modelo (desde `/api/salud`) y variante de regla.
- Botones de iniciar y pausar/reanudar.
- **Inyectar evento:** texto, dirección (de −1 "en contra" a +1 "a favor") e intensidad.
- **Replay:** lista de corridas, velocidad (0,5×, 1×, 2×, 5×) y botón de detener.

**`FinalReportView`:** narrativa, líderes, puntos de inflexión, limitaciones, **intervenciones aplicadas** y **aviso destacado**.

**`InterventionPanel`** (consola de intervenciones):

- **Controlar un agente:** se elige un agente (clic en el grafo o lista) y un modo.
  - *Guion:* un cuadro para escribir lo que publicará o a quién responderá la próxima ronda.
  - *Directiva:* un cuadro con la agenda oculta.
  - *Fanático:* un control deslizante con su postura fija.
- **Implante:** puntaje nuevo y/o recuerdo falso para un agente normal.
- **Rumores:** crear un rumor (texto, veracidad, dirección, fuerza) y asociarlo a una publicación guionada o a una directiva.
- **Liberar** a un agente controlado.
- **Lista de intervenciones** aplicadas y pendientes, con su ronda.

**Visualización de intervenciones y rumores** (§9):

- Marca fija en los agentes controlados (ícono por modo) y marca temporal en los implantados.
- Selector de rumor: tiñe los nodos según su estado respecto del rumor y resalta las aristas de la cascada con su número de ronda.
- Curva de estados del rumor por ronda en `MetricsPanel`.
- Si la corrida tiene gemela, un conmutador para comparar ambas: distribución de posturas lado a lado y la diferencia por ronda.

### Accesibilidad

- La postura se distingue por **forma del borde y texto**, no solo por color.
- Contraste AA.
- Controles operables con teclado.
- Región `aria-live="polite"` solo para los resúmenes de ronda (no para el feed, que saturaría el lector de pantalla).

### Tareas

- [ ] Implementar los componentes en el orden: grafo → feed → termómetro → consola → detalle → métricas → informe.
- [ ] Pruebas con Vitest de la lógica de presentación (estilo por postura, cálculo del radio, filtros del feed).
- [x] **Prueba e2e con Playwright** usando el **modo Replay**. En vez de una base versionada, `e2e/servidor.sh` importa la corrida real de `src/pruebas/fixtures/corrida_real_rumor.jsonl` a una base temporal. Corre en CI sin GPU ni LLM, y también inicia una simulación desde el navegador con el LLM simulado.
- [ ] Revisión en 1280 px y en 400 px.

### Terminado cuando…

- [x] **CA-03:** ≥ 30 FPS con 30 nodos en una corrida en vivo (medido con el overlay, en el navegador de tu equipo), con una partícula por cada `RESPONDER`.
- [x] **CA-04 (completo):** se inyecta un evento en la ronda 3 desde la interfaz y el cambio de posturas se ve en el termómetro, en las métricas y en el informe. Verificado el 2026-11-28 (ver BENCHMARKS.md, M13); de paso se corrigieron la ronda de la barra y el seguimiento del feed.
- [x] La prueba e2e de Replay pasa (local; job `e2e` agregado al CI, se verá en verde con el primer push).

**Estimación:** 4 días.

---

## M14 — Experimentos y benchmark final

**Objetivo:** ejecutar los experimentos de §10 con el modelo real y publicar los resultados con honestidad, aunque no confirmen lo esperado.

### Archivos

`scripts/experimentos.py`, `experimentos/*.yaml`, `docs/BENCHMARKS.md` (sección de resultados), `docs/img/experimentos/`.

### Diseño

- Cada experimento se define en YAML: condiciones, escenarios, semillas y repeticiones.
- El runner usa el motor directamente, sin WebSocket.
- Es **reanudable**: salta las corridas que ya existen en la base.
- Todos los resultados quedan en la base y se agregan en CSV.

| Experimento | Condiciones | Corridas | Tiempo estimado* |
|---|---|---|---|
| E1 · Regla | `completa` vs. `minima` vs. `solo_prompt` | 3 condiciones × 3 escenarios × 3 semillas = 27 | ~2 h |
| E2 · Repetición | penalización activada / desactivada | 2 × 3 escenarios × 2 semillas = 12 | ~50 min |
| E3 · Modelo | 7B vs. 3B (si ambos caben según M3) | 2 × 3 escenarios × 2 semillas = 12 | ~45 min |
| E4 · Reproducibilidad | misma semilla y configuración | 5 corridas × 1 escenario | ~20 min |
| E5 · Sensibilidad | sin evento vs. evento en la ronda 3 (dirección ±) | 3 × 3 escenarios × 2 semillas = 18 | ~1,2 h |

\* Supone unos 4 min por corrida de 20 agentes × 5 rondas. Se recalcula con el número real de M9. En total son unas 5 h, así que conviene dejarlo corriendo de noche.

#### Experimentos de intervención (M9B)

Todos usan corrida gemela; cada par cuenta como 2 corridas. Se usan 2 escenarios (`minera_valle` y `huelga_reparto`) y 8 rondas, para que los rumores tengan tiempo de propagarse.

| Experimento | Condiciones | Corridas | Tiempo estimado* |
|---|---|---|---|
| E6 · Posición del difusor | títere con agenda oculta central vs. periférico | 2 × 2 escenarios × 3 pares = 24 | ~2,5 h |
| E7 · Credibilidad del emisor | mismo rumor desde rol institucional vs. actor de baja influencia | 2 × 2 × 3 pares = 24 | ~2,5 h |
| E8 · Minoría comprometida | 0, 1, 2, 3, 4 y 6 fanáticos de 20 (0 fanáticos = control, sin gemela) | 6 × 2 × 2 semillas = 24 | ~2,5 h |
| E9 · Implante vs. rumor público | recuerdo implantado en un agente normal vs. títere que publica lo mismo | 2 × 2 × 3 pares = 24 | ~2,5 h |
| E10 · Corrección | verificador que desmiente 1 ronda después vs. 3 rondas después vs. sin corrección | 3 × 2 × 3 semillas = 18 | ~1,9 h |

\* Con 8 rondas, una corrida dura unos 6 min (estimación). En total son unas **12 h**: dos noches de máquina. Se ejecutan después de E4, porque necesitan su dispersión base para validar los pares.

**Análisis de intervención:**

- **Efecto:** media e intervalo (bootstrap, 1000 remuestreos) de la diferencia frente a la gemela, por ronda, para la media de `x`, la distribución de posturas y la adopción del rumor.
- **E8:** curva de "% final a favor de la postura de los fanáticos" contra "% de fanáticos", comparada con las referencias teóricas (~10 %) y experimentales (~25 %) de §17. Se reporta con honestidad si hay o no un punto de inflexión.
- **E10:** reducción de la adopción por momento de la corrección.
- Los pares que no pasan el control de divergencia previa se excluyen y se cuentan.

### Análisis

- Para cada condición: media ± desviación estándar de la entropía final, la varianza final, BC, la homogeneización media, la coherencia LLM–motor y la validez de esquema.
- **E1:** prueba de Mann-Whitney U (scipy) sobre la entropía y la varianza finales entre `completa` y `minima`, con el tamaño del efecto (delta de Cliff).
- **E4 · CA-06:** el margen se fija ahora para no ajustarlo después. **La desviación estándar del % de cada postura final en las 5 corridas debe ser ≤ 10 puntos porcentuales.**
- Gráficos comparativos (cajas por condición y trayectorias medias por ronda).

### Tareas

- [x] Implementar el runner (T-013) y el análisis (`scripts/analizar_experimentos.py` ✔). Definiciones en `experimentos/`; E6–E10 se generan con `scripts/generar_experimentos.py`.
- [ ] Ejecutar E4 primero (✔ hecho) (es corto y valida la estabilidad antes de gastar horas), después E1, E5, E2 y E3.
- [ ] Escribir los resultados en `BENCHMARKS.md`: tablas, gráficos, interpretación y **amenazas a la validez** (pocas semillas, escenarios ficticios, un solo modelo base…).
- [ ] Actualizar §11 del README con el benchmark final medido en una corrida completa (no solo con peticiones sueltas).

### Terminado cuando…

- [x] **CA-06:** no se cumple (NEUTRAL 12,4 pp, ESCEPTICO 11,4 pp). Se documenta por qué y qué se ajustó en ADR-008: medición por zonas.
- [ ] **CA-09:** E1 muestra una diferencia medible entre las reglas, con p-valor y tamaño del efecto reportados. Si no hay diferencia, se documenta como hallazgo y se revisa la regla en una nueva iteración antes de M15.
- [ ] **CA-10:** se verifica con datos de una corrida completa (VRAM pico, 100 % GPU).
- [ ] **CA-12:** E6–E10 reportan el efecto frente a la gemela con su intervalo, el número de pares válidos y los pares excluidos.
- [ ] `BENCHMARKS.md` está completo; no queda ningún "por medir".

**Estimación:** 2 días de trabajo + ~5 h de máquina.

---

## M15 — Documentación, demo y publicación

**Objetivo:** dejar el proyecto listo para que alguien externo (un reclutador o un desarrollador) lo entienda en 30 segundos y lo ejecute en 5 minutos.

### Reestructurar la documentación

- `README.md` pasa a ser la **portada del repositorio**:
  1. GIF de demo arriba.
  2. Qué es, en 2 frases.
  3. Resultados destacados de M14, con un gráfico.
  4. Inicio rápido: 3 comandos.
  5. Requisitos de hardware.
  6. Arquitectura en un diagrama.
  7. Limitaciones y aviso.
  8. Trabajo relacionado.
  9. Licencia.
- La especificación completa actual se mueve a `docs/ARQUITECTURA.md`, actualizada con todo lo que cambió durante la implementación.
- `docs/DECISIONES.md`: completar los ADR acumulados.
- `docs/BENCHMARKS.md`: ya completo desde M14.

### Inicio rápido

- Un script `./iniciar.sh` que verifica los requisitos (GPU, Ollama y modelo), levanta `ollama serve` con la configuración de M3, el backend y el frontend.
- `make demo`, o un comando equivalente, para abrir un **Replay de la corrida de ejemplo incluida**. Sirve para ver el proyecto sin GPU.

### Demo

- Instalar `ffmpeg` (`sudo apt install ffmpeg`).
- Grabar la pantalla (OBS o `wf-recorder`/`peek` según el entorno gráfico) durante una corrida con un evento inyectado.
- Convertir a GIF de menos de 8 MB (o a MP4 con un GIF corto en el README).
- Agregar capturas: grafo, detalle de agente, informe final y métricas.

### Publicación

- Crear el repo público `swarm-simulator` en GitHub con descripción, topics (`llm`, `multi-agent`, `ollama`, `fastapi`, `react`, `typescript`, `opinion-dynamics`, `simulation`) y el campo *Website* (si hay demo web).
- Etiqueta `v1.0.0` con *release notes*.
- Fijarlo en el perfil y actualizar el README del perfil (`Brax05`).
- Actualizar el README de portafolio del Escritorio con este proyecto y su línea para el CV.

### Línea sugerida para el CV (se ajusta con los resultados reales)

> **Simulador Multi-Agente Local** — Motor de simulación de dinámicas de opinión con 15–30 agentes LLM que corre 100 % en una GPU de 6 GB (Ollama, Qwen2.5) y escala por perfiles de hardware. Diseñé una regla de opinión verificable que combina modelos clásicos (Friedkin-Johnsen, Hegselmann-Krause) con la persuasión evaluada por el LLM, y la validé con experimentos de control (N corridas, p = X). Incluye experimentos de desinformación con agentes controlados, rumores y corridas contrafactuales. Backend asíncrono en FastAPI con Replay determinista y frontend en tiempo real con React y TypeScript.

### Terminado cuando…

- [ ] **CA-07:** cobertura ≥ 70 % en los módulos centrales, CI en verde y README con demo y limitaciones.
- [ ] **CA-13 (Fase 1):** una corrida real usando un perfil con endpoint remoto: otro PC de la red con Ollama, o este mismo equipo accedido por su IP de LAN (como en tu repo `ollama-servidor-red`). Sin cambios de código, solo cambiando `SIM_PERFIL`.
- [ ] Una persona sin contexto (puede ser un compañero) clona el repo y ve el Replay de ejemplo siguiendo solo el README.
- [ ] `v1.0.0` publicada y fijada en el perfil.

**Estimación:** 2 días.

---

## M16 — Escalado a hardware más potente *(después de v1.0)*

**Objetivo:** ejecutar el mismo proyecto en hardware mayor (más VRAM, varios equipos o un servidor con vLLM) **cambiando solo el perfil**, y aprovecharlo: más agentes, modelos mejores y más corridas por noche.

**Cuándo:** cuando haya acceso a ese hardware (un PC de escritorio, un laboratorio de la universidad o una GPU en la nube por horas). No bloquea la versión 1.0.

### Qué ya está listo desde la Fase 1

Perfiles (M1), cliente multi-endpoint y modelo por rol (M2), benchmark por perfil (M3) y la prueba de CI que ejecuta el sistema con dos perfiles.

### Tareas

- [ ] **`OpenAICompatCliente`:** implementa `ClienteLLM` sobre `/v1/chat/completions` con `response_format` de tipo `json_schema`. Sirve para vLLM, llama.cpp server y LM Studio. Se reutilizan las mismas pruebas de M2 con `httpx.MockTransport`.
- [ ] **Perfil medido** del hardware nuevo: `scripts/benchmark.py --perfil <nombre>`, ajustando la matriz (paralelo de 4 a 64 en vLLM) y escribiendo `medido_en`.
- [ ] **Modelos mayores por rol:** analista y juez en 14B o 32B. Si no caben junto al modelo de agentes, se ejecutan en un paso separado al final de la corrida y se mide el costo de recarga.
- [ ] **Población por arquetipos** (para N > 50): la Agent Factory genera agentes de relleno a partir de arquetipos ("vecino", "trabajador", "estudiante"…, definidos por escenario), con variaciones de parámetros y conectados a los actores extraídos con un modelo de red de mundo pequeño (Watts-Strogatz).
- [ ] **Frontend para 100–300 nodos:** etiquetas solo al pasar el mouse, partículas limitadas por cuadro, y medición de FPS. Si no se alcanzan 30 FPS, se evalúa un renderizador WebGL.
- [ ] **Repetir experimentos clave con más agentes y modelos mayores** (E1, E7, E8): ¿se mantienen los resultados al escalar? Esto también es un resultado publicable.
- [ ] Actualizar §11.6 del README con los valores medidos (dejan de ser hipótesis).

### Terminado cuando…

- [ ] **CA-13 completo:** el sistema corre en el hardware nuevo solo cambiando `SIM_PERFIL`, con el benchmark documentado.
- [ ] Una corrida de ≥ 60 agentes termina sin errores, y su informe se compara con una de 20 en el mismo escenario.

**Estimación:** 3–4 días cuando haya hardware disponible.

---

## Resumen de esfuerzo

| Semana | Módulos | Días estimados |
|---|---|---|
| 1 | M0, M1, M2, M3 | 4,5 |
| 2 | M4, M5, M6 | 4,5 |
| 3 | M7, M8, M9 | 6,5 |
| 4 | M9B, M10 | 6 |
| 5 | M12, M13 | 6,5 |
| 6 | M11, M14 | 5 (+ ~17 h de máquina: unas 3 noches) |
| 7 | M15 | 2 |
| **Total v1.0** | | **~35 días de trabajo** |
| Después | M16 (cuando haya hardware) | 3–4 |

Son unas 7 semanas a tiempo completo, o unas 12–14 semanas compartiendo tiempo con la universidad u otros proyectos. Si hay que recortar, el orden de sacrificio es:

1. M13 se reduce a grafo + feed + consola + marcas de intervención.
2. E2 y E3 de M14.
3. E7 y E9 de M14 (se conservan E6, E8 y E10).
4. El juez de fidelidad de M11.

Nunca se recortan M3, M4, M9B (al menos fanáticos y rumor con títere), M14-E1 ni M14-E8, porque son la base técnica y lo que diferencia al proyecto.
