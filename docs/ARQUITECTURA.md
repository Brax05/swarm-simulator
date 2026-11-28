# Simulador Multi-Agente Local — Arquitectura y especificación

**Simulación de dinámicas de opinión con agentes LLM autónomos, ejecutada 100 % en hardware de consumo.**

| | |
|---|---|
| **Fase** | 1 — Producto mínimo viable (MVP) |
| **Versión del diseño** | 1.4 (noviembre 2026) |
| **Autor** | Brandon Muñoz |
| **Estado** | Implementado (M0–M14); experimentos de M14 en curso. Portada del proyecto: [README](../README.md) |
| **Hardware objetivo** | Perfil base: NVIDIA RTX 3060 Laptop (**6 GB VRAM**) + 32 GB RAM · escalable mediante perfiles de hardware (§11.6) |
| **Licencia** | MIT |

> **Aviso:** este sistema **simula** dinámicas plausibles de opinión. **No predice** fenómenos reales y sus resultados no deben usarse como evidencia sobre poblaciones reales. Ver [Limitaciones y ética](#16-limitaciones-y-consideraciones-éticas).

---

## Índice

1. [Resumen](#1-resumen)
2. [Objetivos y alcance](#2-objetivos-y-alcance)
3. [Arquitectura](#3-arquitectura)
4. [Stack tecnológico](#4-stack-tecnológico)
5. [Modelo de simulación](#5-modelo-de-simulación)
6. [Protocolo WebSocket](#6-protocolo-websocket)
7. [Persistencia y Replay](#7-persistencia-y-replay)
8. [Estructura del proyecto](#8-estructura-del-proyecto)
9. [Visualización](#9-visualización)
10. [Evaluación y métricas](#10-evaluación-y-métricas)
11. [Calibración de hardware](#11-calibración-de-hardware-rtx-3060-laptop-6-gb)
12. [Riesgos](#12-riesgos-y-mitigaciones)
13. [Estrategia de pruebas](#13-estrategia-de-pruebas)
14. [Criterios de aceptación](#14-criterios-de-aceptación-definition-of-done)
15. [Plan de entrega](#15-plan-de-entrega)
16. [Limitaciones y ética](#16-limitaciones-y-consideraciones-éticas)
17. [Trabajo relacionado](#17-trabajo-relacionado)
18. [Historial de cambios](#18-historial-de-cambios)

---

## 1. Resumen

A partir de un texto semilla de 2 a 3 párrafos, el sistema:

1. Extrae los actores y sus relaciones y los guarda como un grafo.
2. Crea una población de agentes autónomos, cada uno con perfil, memoria y sesgo propios.
3. Simula varias rondas en las que los agentes publican, responden u observan.
4. Envía cada acción en tiempo real a una interfaz web con el grafo, el feed y las métricas.

El diseño se apoya en tres principios:

- **Todo local.** Sin costos de API y sin que los datos salgan del equipo.
- **Motor y visualización desacoplados.** Se comunican por un protocolo WebSocket con versión.
- **Rigor experimental.** Cada corrida es auditable, se puede reproducir sin el LLM (modo Replay) y se mide con métricas definidas de antemano.

| Aspecto | Decisión de diseño |
|---|---|
| Inferencia | Ollama con modelos cuantizados Q4_K_M. Salida estructurada con **JSON Schema nativo** (`format`) generado desde Pydantic v2 |
| Concurrencia | AsyncIO + semáforo. **2 agentes en paralelo** (6 GB de VRAM). El valor final lo fija el benchmark |
| Dinámica de opinión | Regla en código: **influencia ponderada por la persuasión que evalúa el LLM** + **ancla al sesgo inicial** + **umbral de confianza** |
| Orden y reproducibilidad | Actualización **sincrónica por ronda**. Los eventos se emiten en el orden de turno sorteado con la semilla |
| Observabilidad | Log de eventos con secuencia única, Replay sin LLM y métricas por ronda |
| Evaluación | Polarización, entropía, homogeneización, fidelidad al perfil, coherencia LLM–motor y benchmark de hardware |
| Intervenciones | Agentes controlados por el operador (guion, agenda oculta, fanático), rumores con seguimiento de cascada e implantes de creencias o recuerdos. Se miden contra una **corrida gemela** sin intervención (§5.6–5.7) |
| Escalabilidad | **Perfiles de hardware**: modelos por rol, uno o varios servidores de inferencia y límites de agentes se configuran sin tocar el código (§11.6) |

---

## 2. Objetivos y alcance

### Objetivos de la Fase 1

- **O1.** Extraer de un texto de 2 a 3 párrafos un grafo de al menos 10 actores heterogéneos con sus relaciones.
- **O2.** Simular 5 o más rondas con 15 a 30 agentes sin fallos de esquema no recuperados.
- **O3.** Visualizar la dinámica en tiempo real y permitir inyectar eventos externos durante la ejecución.
- **O4.** Guardar cada sesión y poder reproducirla sin volver a llamar al modelo.
- **O5.** Medir la calidad de la simulación con métricas objetivas y un benchmark reproducible **medido en el hardware real**.
- **O6.** Permitir **intervenciones controladas** (agentes manejados por el operador, rumores e implantes de creencias) y medir su efecto frente a una corrida gemela sin intervención.
- **O7.** Dejar el sistema **portable a hardware más potente**: cambiar de GPU, de servidor o de motor de inferencia se hace con un perfil de configuración, sin modificar código.

### Fuera de alcance (Fase 1)

- Predecir fenómenos reales de forma validada.
- Multiusuario, autenticación y despliegue en la nube. El protocolo WebSocket deja preparada la migración.
- Ajuste fino (fine-tuning) de modelos y bases de datos vectoriales.
- **Validar modelos de 14B o más en esta fase.** No caben en 6 GB de VRAM. El sistema queda preparado para usarlos por perfil (§11.6), pero la Fase 1 solo los valida si hay hardware disponible.
- **Validar poblaciones de más de 30 agentes.** El diseño las permite por perfil, pero la Fase 1 solo valida entre 15 y 30.

---

## 3. Arquitectura

Tres capas desacopladas. El backend emite eventos a medida que ocurren, sin esperar al cierre de cada ronda, para que la interfaz se anime de forma continua.

```mermaid
flowchart TB
    subgraph FE["Frontend · React + Vite + Tailwind + react-force-graph-2d"]
        G[Grafo dinámico] --- F[Feed en vivo] --- C[Consola de control] --- R[Modo Replay]
    end
    subgraph BE["Backend · Python 3.12 + FastAPI + AsyncIO + Pydantic v2"]
        GB[Graph Builder<br/>entidades → NetworkX]
        AF[Agent Factory<br/>perfiles heterogéneos]
        SE[Sim Engine<br/>rondas sincrónicas + reglas]
        DB[(SQLite WAL<br/>log de eventos + métricas)]
    end
    subgraph LLM["Inferencia · uno o más endpoints según el perfil de hardware"]
        M[laptop-6gb: Ollama + qwen2.5:7b Q4_K_M<br/>otros perfiles: más VRAM, servidor LAN o vLLM]
    end
    FE <-- "WebSocket · eventos JSON v1 · ws://localhost:8000/ws" --> BE
    BE -- "HTTP async · JSON Schema · http://localhost:11434" --> LLM
```

### Principios de diseño

- **Separación de responsabilidades.** El frontend no tiene lógica de simulación: solo consume eventos y envía comandos.
- **Eventos inmutables con secuencia.** Cada evento lleva `run_id` y `seq`. Eso permite el Replay determinista y reconectar sin perder eventos.
- **Fallo controlado.** Toda respuesta del LLM se valida. Si falla, se reintenta pasándole el error de validación. Si vuelve a fallar, el agente ejecuta `OBSERVAR`.
- **Configuración como dato.** El modelo, la temperatura, la semilla, `num_ctx`, el paralelismo y los parámetros de la regla se guardan en cada corrida para poder auditarla y repetirla.

---

## 4. Stack tecnológico

| Capa | Tecnología | Licencia | Justificación |
|---|---|---|---|
| Inferencia LLM | Ollama | MIT | Ejecución local sin costo de API. `format` acepta un JSON Schema completo, con semilla y temperatura por petición |
| Modelos | Qwen2.5 7B (todos los roles) | Apache 2.0 | Buen rendimiento en español y licencia permisiva. El 3B duplica la velocidad de turno, pero el 7B sostiene mejor la persona y la coherencia (ADR-002, revisada en M9) |
| Backend y API | Python 3.12 (uv) / FastAPI | MIT | Concurrencia nativa con asyncio y WebSockets de baja latencia |
| Grafos | NetworkX | BSD-3 | Nodos, aristas y centralidad en memoria, sin infraestructura extra |
| Persistencia | SQLite (aiosqlite, modo WAL) | Dominio público | Un solo archivo, lecturas concurrentes y sesiones fáciles de reproducir |
| Validación | Pydantic v2 | MIT | Esquemas estrictos para acciones, estado y mensajes. Genera el JSON Schema que recibe Ollama |
| Frontend | React 19 + TypeScript estricto + Vite + Tailwind CSS 4 | MIT | Paneles modulares y estado reactivo. Los tipos del protocolo se generan desde los esquemas Pydantic |
| Visualización | react-force-graph-2d | MIT | Grafo en canvas con partículas direccionales |
| Calidad | pytest, Ruff, mypy, Vitest, ESLint, GitHub Actions | MIT / Apache 2.0 | Pruebas, tipos, linting e integración continua |

Todas las dependencias usan licencias permisivas, sin componentes copyleft.

---

## 5. Modelo de simulación

### 5.1 Agente

Cada agente tiene un **perfil inmutable** y un **estado mutable**. La Agent Factory genera el perfil y Pydantic lo valida.

| Componente | Campos | Función |
|---|---|---|
| Perfil | `id`, `nombre`, `rol`, `objetivo`, `sesgo_inicial` x⁰ ∈ [-1, 1], `susceptibilidad` s ∈ [0, 1], `terquedad` a ∈ [0, 1], `apertura` ε ∈ (0, 2], `influencia` ∈ [0, 1], `temperatura` | Diferencia a los agentes y evita la homogeneización |
| Estado | `puntaje` x ∈ [-1, 1], `confianza` c ∈ [0, 1], `postura` (derivada, §5.4) | Base de la regla de actualización y de las métricas |
| Memoria | Últimas N acciones propias + resumen comprimido + eventos externos activos | Mantiene el contexto dentro de `num_ctx` |
| Origen | `extraido` o `inferido` | Separa los actores que aparecen en el texto de los que el modelo crea como plausibles |

### 5.2 Ciclo de una ronda (actualización sincrónica)

1. **Instantánea.** Al iniciar la ronda *t* se congela el estado de todos los agentes y las publicaciones de la ronda *t−1*. **Todos los agentes de la ronda ven la misma instantánea**, así que el orden en que terminan las peticiones paralelas no cambia lo que percibe cada agente.
2. **Orden de turno.** Se sortea con la semilla de la corrida. Los agentes se procesan en lotes de `P` en paralelo (`P` lo fija el perfil de hardware: 2 en `laptop-6gb`, ADR-002).
3. **Percepción.** Cada agente recibe su perfil, su memoria, hasta `K = 5` publicaciones recientes de sus vecinos en el grafo y los eventos externos activos.
4. **Decisión.** El LLM devuelve un JSON con un **esquema generado para ese turno** (ADR-005), en este orden:
   - `pensamiento`: razona primero.
   - `evaluaciones`: un objeto con una clave obligatoria por cada autor recibido y un nivel de persuasión (`nada`, `poco`, `algo`, `bastante`, `mucho`), que el código convierte a [0, 1] (ADR-004).
   - `accion`: `PUBLICAR`, `OBSERVAR` o `RESPONDER_<id>`, donde `<id>` solo puede ser un autor recibido.
   - `contenido`: el texto publicado (vacío si observa).
   - `postura_declarada`: la postura que el agente dice tener.

   La gramática de salida estructurada hace cumplir listas cerradas y campos obligatorios, pero no rangos numéricos ni condiciones entre campos. Por eso estas restricciones se expresan en la forma del esquema y no como validaciones posteriores. El resultado se convierte a una `Decision` canónica.
5. **Cálculo.** El motor calcula el nuevo puntaje con la regla de §5.3 **a partir de la instantánea** y emite `AGENT_ACTION`. Si un lote termina desordenado, un buffer reordena las emisiones para que salgan en el orden de turno.
6. **Cierre.** Se aplican todos los puntajes nuevos a la vez, se calculan las métricas agregadas y se emite `ROUND_SUMMARY`.

### 5.3 Regla de actualización de opinión (en código)

La regla combina tres modelos clásicos de dinámica de opinión. A eso le suma una evaluación del LLM, para que **el contenido de los mensajes influya en la dinámica**:

- **Influencia ponderada (DeGroot).** El agente se mueve hacia la opinión de sus vecinos.
- **Ancla al sesgo inicial (Friedkin-Johnsen).** Cada agente vuelve parcialmente a su posición original, lo que evita que todos converjan al consenso.
- **Umbral de confianza (Hegselmann-Krause).** Solo influyen las opiniones que no están demasiado lejos de la propia, lo que permite que se formen bandos.
- **Persuasión evaluada por el LLM.** El agente califica qué tan convincente le pareció cada mensaje recibido.

```python
# M_i: mensajes recibidos por i en la instantánea (autor j, persuasión p_ij evaluada por el LLM)
w = {j: influencia[j] * p_ij * (abs(x[j] - x[i]) <= apertura[i]) for j, p_ij in M_i}

presion = sum(w[j] * (x[j] - x[i]) for j in w) / len(M_i) if M_i else 0.0   # sin mensajes → 0
ancla   = x0[i] - x[i]                                                        # Friedkin-Johnsen
externo = susceptibilidad[i] * I_t * (d_evento - x[i]) if evento_activo else 0.0

delta   = susceptibilidad[i] * presion + terquedad[i] * ancla + externo
delta   = clamp(delta, -DELTA_MAX, +DELTA_MAX)        # cambio acotado por ronda (DELTA_MAX = 0.25)
x[i]    = clamp(x[i] + delta, -1.0, 1.0)
```

- **Evento externo.** Tiene una dirección `d_evento ∈ [-1, 1]` y una intensidad `I₀ ∈ [0, 1]` que decae por ronda: `I_t = I₀ · λ^(t − t₀)`, con λ = 0,7 por defecto.
- **La postura declarada no sobrescribe el puntaje.** Se guarda y se compara con la postura calculada en la métrica de coherencia LLM–motor (§10).
- **Experimento de control.** Ejecutar con la regla mínima de v1.1 (solo DeGroot) para mostrar que converge al consenso y compararla con la regla completa.
- **Detalles de implementación** (`app/stance.py`):
  - Los mensajes fuera del umbral de apertura no presionan, pero sí cuentan en el promedio: ignorar a alguien no vuelve más influyentes a los demás.
  - Si hay varios eventos activos, sus empujes se suman antes de acotar el `delta`.

**Evidencia inicial, sin LLM** (`scripts/simular_regla.py`). Se simularon 30 agentes en dos bandos (±0,8) durante 50 rondas, con la persuasión sorteada al azar:

![Varianza de la opinión por ronda con cada variante de la regla](img/regla_sin_llm.png)

| Variante | Varianza final media (10 semillas) |
|---|---|
| Mínima (v1.1) | 0,00: consenso total |
| Completa, apertura alta (ε = 2,0) | 0,28: se acercan, pero conservan diversidad |
| Completa, apertura baja (ε = 0,6) | 0,64: los bandos se mantienen |

Estas cifras son la primera evidencia para CA-09. La comparación definitiva, con el LLM, es el experimento E1 de M14.

### 5.4 Confianza y postura discreta

- **Confianza.** `c ← clamp(c + γ · (acuerdo − 0.5), 0, 1)`, con γ = 0,2. `acuerdo` es la fracción de mensajes recibidos cuyo autor está en la **misma zona** que el agente (−1, 0 o +1 según el umbral τ). Esto generaliza "mismo signo" y resuelve el caso `x = 0`. Sin mensajes, la confianza no cambia. Se calcula con el puntaje nuevo del agente.
- **Discretización.** Umbral `τ = 0.33`:

| Condición | Postura |
|---|---|
| `x > τ` | `A_FAVOR` |
| `x < −τ` | `EN_CONTRA` |
| `|x| ≤ τ` y `c ≥ 0.5` | `NEUTRAL` |
| `|x| ≤ τ` y `c < 0.5` | `ESCEPTICO` |

### 5.5 Homogeneización y reproducibilidad

- **Perfiles diversos.** Sesgos marcados, temperatura distinta por agente y el rol reforzado en cada turno.
- **Penalización de repetición.** Si una publicación se parece demasiado a las últimas N (similitud TF-IDF por encima de un umbral), se rechaza y se regenera **una sola vez**, para acotar la latencia.
- **Semilla registrada.** Se guarda una semilla global por corrida y una semilla derivada por agente y turno: `hash(semilla, ronda, agente)`.
- **La reproducibilidad es estadística.** Con peticiones en paralelo, Ollama agrupa los cálculos en lotes, y el resultado bit a bit depende de la GPU y de la versión. Por eso la reproducibilidad se mide como dispersión entre corridas (CA-06). El Replay, en cambio, sí es exacto porque lee del log.

### 5.6 Intervenciones: agentes controlados, rumores e implantes

Las intervenciones permiten preguntas del tipo *"¿qué pasa si uno de los agentes difunde un rumor?"* o *"¿qué pasa si cambiamos lo que piensa un agente a mitad de la simulación?"*. Toda intervención queda **auditada**: genera un evento `INTERVENTION_APPLIED`, se guarda en el log, se ve en el Replay y aparece en el informe final.

#### Tipos de intervención

| Tipo | Qué hace | Cómo se implementa |
|---|---|---|
| **Guion (títere)** | El operador escribe exactamente lo que el agente publica o responde | La decisión del turno se reemplaza por el texto del operador, sin llamar al LLM. Si no hay guion para esa ronda, el agente observa |
| **Agenda oculta (directiva)** | El agente sigue siendo un LLM con su personalidad, pero con una instrucción secreta: difundir un rumor, defender una postura o desacreditar a alguien | La directiva se agrega **solo al prompt de ese agente**; los demás nunca la ven. Se mide cuánto la cumple (adherencia) |
| **Fanático (postura fija)** | El agente no cambia de opinión, pase lo que pase | `susceptibilidad = 0`, puntaje fijo en `x_fijo`; la regla no se aplica a ese agente |
| **Implante** | Se modifica lo que piensa un agente normal: su puntaje, un recuerdo falso en su memoria, o ambos | Se aplica al **inicio de la ronda**, antes de la instantánea. El recuerdo se inserta como propio, así que el agente no sabe que fue modificado |
| **Liberar** | Devuelve un agente controlado a su comportamiento normal | Recupera su perfil original y continúa desde su estado actual |

Las intervenciones pueden **programarse** antes de empezar (en `START_SIMULATION`, por ronda), lo que permite repetir experimentos. También pueden aplicarse **en vivo** desde la consola, y en ese caso rigen desde la ronda siguiente.

#### Rumores

Un **rumor** es una afirmación concreta que se sigue durante toda la simulación:

```python
Rumor(id, texto, veracidad: "falso" | "verdadero" | "no_verificable",
      direccion: float,   # hacia dónde empuja la opinión de quien lo cree, en [-1, 1]
      fuerza: float,      # [0, 1], por defecto 0.5
      ronda_origen: int)
```

**Seguimiento de propagación:**

1. **Etiquetado de publicaciones.** Al cierre de cada ronda, las publicaciones candidatas se clasifican por cada rumor activo: ¿lo menciona? y, si lo hace, ¿lo **afirma**, lo **duda** o lo **desmiente**? Las candidatas son las que superan un umbral de similitud TF-IDF con el texto del rumor o responden a una publicación etiquetada. La clasificación la hace un juez LLM con temperatura 0. Las etiquetas son internas: los agentes nunca las ven.
2. **Creencia de cada agente.** Cuando el contexto de un agente contiene un mensaje etiquetado con un rumor, el esquema de su decisión en ese turno agrega un campo `creencia_rumores: [{rumor_id, actitud: "cree" | "duda" | "rechaza"}]`.
3. **Estados por rumor**, al estilo de los modelos epidemiológicos de rumores:

| Estado | Significado |
|---|---|
| `IGNORANTE` | Nunca recibió el rumor |
| `EXPUESTO` | Lo recibió, pero aún no tomó postura |
| `CREYENTE` | Lo cree |
| `DIFUSOR` | Lo cree y publicó afirmándolo |
| `DUDOSO` | Lo recibió y duda |
| `RECHAZA` | Lo rechaza o lo desmintió |

4. **Cascada.** Cuando un agente pasa a `CREYENTE` después de recibir el rumor de otro, se registra la arista `difusor → creyente` con su ronda. Así se reconstruye el árbol de propagación.

**Efecto en la opinión.** Creer un rumor agrega un término a la regla de §5.3, que se suma antes de acotar por `DELTA_MAX`:

```python
rumor_i = susceptibilidad[i] * sum(r.fuerza * (r.direccion - x[i]) for r in rumores_creidos[i])
delta   = susceptibilidad[i] * presion + terquedad[i] * ancla + externo + rumor_i
```

### 5.7 Corrida gemela (contrafactual)

Para saber si una intervención **causó** un cambio, cada corrida intervenida puede ejecutarse junto a una **gemela**: misma semilla, misma población y misma configuración, pero sin la intervención. El efecto se mide como la diferencia entre ambas, ronda a ronda.

- Como el LLM solo es reproducible de forma estadística (§5.5), la gemela no es idéntica bit a bit. Por eso el efecto se estima sobre **N pares** (N ≥ 3) y se compara con la dispersión base medida en el experimento de reproducibilidad.
- **Control de calidad:** hasta la ronda de la intervención, la corrida y su gemela no deberían diferir más que esa dispersión base. Si difieren más, el par no es válido para medir el efecto.

---

## 6. Protocolo WebSocket

El backend expone `ws://localhost:8000/ws`. Todos los mensajes comparten esta envoltura con versión:

```json
{ "v": 1, "run_id": "2026-11-28T10-15-03_a1f3", "seq": 142,
  "type": "AGENT_ACTION", "ts": 1764324903.41, "payload": { } }
```

### 6.1 Eventos del backend al frontend

| Evento | Cuándo se emite | Contenido y efecto visual |
|---|---|---|
| `SIMULATION_INIT` | Tras procesar el texto semilla | `nodes` (id, nombre, rol, postura, influencia, origen) y `links` (origen, destino, relación). Dibuja la topología inicial |
| `AGENT_ACTION` | Al terminar cada turno, en orden de turno | `round`, `agent_id`, `action`, `target_id`, `thought`, `content`, `old_stance`, `new_stance`, `score`, `declared_stance` |
| `ROUND_SUMMARY` | Al cerrar cada ronda | % por postura, polarización, entropía, homogeneización |
| `FINAL_REPORT` | Al terminar todas las rondas | Síntesis: consensos, líderes emergentes, puntos de inflexión, limitaciones |
| `ERROR` | Ante un fallo recuperable o fatal | `code`, `message`, `agent_id` opcional, `recoverable` |
| `INTERVENTION_APPLIED` | Al aplicar cualquier intervención (§5.6) | `intervention_id`, `tipo`, `agent_id`, `ronda`, `detalle`, `origen` (`programada` o `en_vivo`). El nodo afectado muestra su marca de intervención |
| `RUMOR_UPDATE` | Al cierre de cada ronda con rumores activos | `rumor_id`, conteo de agentes por estado, publicaciones de la ronda que lo mencionan (con su actitud) y aristas nuevas de la cascada. Colorea las aristas por donde se propagó |

`AGENT_ACTION` suma dos campos opcionales (compatibles con v1): `controlado` (el modo de control, o `null`) y `creencias` (lista de `{rumor_id, actitud}` con lo que el agente declaró creer, dudar o rechazar de los rumores que recibió). Lo que una publicación hace con un rumor (afirmarlo, dudarlo o desmentirlo) lo decide el juez al **cierre** de la ronda, después de emitidas las acciones, así que viaja en `RUMOR_UPDATE.publicaciones`.

### 6.2 Comandos del frontend al backend

| Comando | Descripción |
|---|---|
| `START_SIMULATION` | Texto semilla, cantidad de agentes (15 a 30), rondas, semilla y modelo |
| `INJECT_EVENT` | Evento externo con `texto`, `direccion` e `intensidad`. Se aplica **desde la siguiente ronda**, porque la actual ya tomó su instantánea |
| `PAUSE_RESUME` | Pausa o reanuda entre turnos sin perder el estado |
| `REPLAY` | Reproduce una sesión guardada a velocidad configurable, leyendo solo el log |
| `RESUME_FROM_SEQ` | Reconexión: el cliente pide los eventos posteriores a su último `seq` |
| `INTERVENE` | Una intervención en vivo (§5.6), que rige desde la ronda siguiente. Lleva la misma estructura que las programadas en `START_SIMULATION`, distinguida por `tipo`: `CONTROLAR` (`modo` `GUION`, `DIRECTIVA` o `FANATICO`, con `directiva` o `x_fijo` según el modo), `LIBERAR`, `PUBLICACION_GUIONADA` (`accion`, `objetivo`, `contenido` y `rumor_id` opcional), `IMPLANTE` (`puntaje` y/o `recuerdo`) y `CREAR_RUMOR` (texto, veracidad, dirección y fuerza). El agente se indica con un id o un selector: `mas_central`, `menos_central`, `mas_influyente` o `rol:<texto>`. Si no se puede aplicar, el servidor responde `COMMAND_ERROR` con `INTERVENCION_INVALIDA` |

### 6.3 Mensajes de control y recepción en vivo

Además de las envolturas con `seq`, el servidor envía **mensajes de control** a un solo cliente. No llevan `seq` ni se guardan en el log:

| Mensaje | Cuándo |
|---|---|
| `REPLAY_STATUS` | Enmarca un Replay: `iniciado`, `terminado` (con la cantidad de eventos) o `cancelado` |
| `COMMAND_ERROR` | Un comando de ese cliente fue inválido o no se pudo aplicar (por ejemplo, `SIMULACION_EN_CURSO`, `FUERA_DEL_PERFIL` o `SIN_SIMULACION`). Siempre recuperable |

**Regla de recepción en vivo:** un cliente recibe los eventos en vivo solo después de **unirse** a la corrida, ya sea iniciándola (`START_SIMULATION`) o con `RESUME_FROM_SEQ`. Para ver desde el principio una corrida que ya está en curso, se usa `seq: 0`; el `run_id` de la corrida activa está en `GET /api/salud`. Así un cliente nunca recibe un evento antes que los anteriores que le faltan.

`START_SIMULATION` acepta además una lista opcional `intervenciones`, con cada intervención y la ronda en que se aplica, y la opción `gemela: true` para ejecutar la corrida contrafactual (§5.7).

---

## 7. Persistencia y Replay

Cada evento **se guarda antes de enviarse**. El modo Replay lee el log ordenado por `seq` y lo retransmite, así que **no necesita el motor de inferencia**.

| Tabla | Contenido |
|---|---|
| `simulations` | `run_id`, fecha, texto semilla, semilla, configuración completa (modelo, temperatura, `num_ctx`, `P`, parámetros de la regla), versión del esquema |
| `agents` | Perfil completo de cada agente y su origen (`extraido` o `inferido`) |
| `events` | `run_id`, `seq`, tipo, timestamp, payload JSON. Es la fuente de verdad para el Replay y la auditoría |
| `metrics` | Métricas por ronda y por agente, latencias, tokens, reintentos y errores de esquema |
| `interventions` | `run_id`, `intervention_id`, ronda, tipo, agente, detalle JSON y origen (programada o en vivo) |
| `rumors` | Definición de cada rumor, estado de cada agente por ronda y aristas de la cascada |
| `pairs` | Vínculo entre una corrida intervenida y su gemela |

---

## 8. Estructura del proyecto

```
.
├── README.md                  # Portada: demo, resultados, inicio rápido
├── iniciar.sh · Makefile      # ./iniciar.sh [demo] · make verificar · make demo · make analizar
├── .github/workflows/ci.yml   # Backend (ruff, mypy, pytest) y frontend (tsc, eslint, vitest, build)
├── docs/
│   ├── ARQUITECTURA.md        # Este documento
│   ├── DECISIONES.md          # Registro de decisiones (ADR)
│   ├── BENCHMARKS.md          # Resultados medidos en RTX 3060 Laptop 6 GB
│   ├── experimentos/          # RESULTADOS.md generado por el análisis de M14
│   └── ejemplos/              # Un informe final real exportado
├── experimentos/              # Definiciones YAML de E1–E10 y sus resultados (CSV)
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI: WebSocket y REST
│   │   ├── cli.py             # simular, listar, eventos, informe, importar
│   │   ├── config.py          # Settings y perfiles de hardware (§11.6)
│   │   ├── schemas.py         # Pydantic v2: dominio, extracción y protocolo (fuente de los tipos TS)
│   │   ├── llm_client.py      # Clientes Ollama / OpenAI-compatible, semáforo, JSON Schema y reintentos
│   │   ├── llm_mock.py        # Cliente determinista para pruebas y modo demo (SIM_MOCK=1)
│   │   ├── graph_builder.py   # Extracción de actores y relaciones → NetworkX
│   │   ├── agent_factory.py   # Población sintética heterogénea
│   │   ├── memoria.py · seleccion.py · prompts*.py  # Memoria del agente, lectura del feed y prompts
│   │   ├── stance.py          # Regla de opinión (§5.3) y discretización (§5.4): funciones puras
│   │   ├── simulator.py       # Rondas sincrónicas, instantánea, buffer de orden y gemela (§5.7)
│   │   ├── intervenciones.py  # Agentes controlados, guiones e implantes (§5.6)
│   │   ├── rumores.py         # Juez de rumores, estados por agente y cascadas (§5.6)
│   │   ├── evaluation.py      # Métricas de §10
│   │   ├── analyst.py · informe.py  # Resumen calculado, narrativa del analista e informe final
│   │   ├── bus.py · replay.py # Bus de eventos con secuencia y Replay sin LLM
│   │   └── database.py        # SQLite (aiosqlite, WAL): log de eventos y métricas
│   ├── perfiles/              # laptop-6gb.yaml, escritorio-12gb.yaml…
│   ├── scripts/               # benchmark, compuertas (ca02, m9b_real), experimentos y análisis
│   └── tests/                 # ~470 pruebas; las marcadas `gpu` usan el modelo real
└── frontend/src/
    ├── protocolo/             # schema.json y tipos.ts generados desde schemas.py
    ├── estado/ · hooks/       # Reducer con deduplicación por seq y hook del WebSocket con reconexión
    ├── fuentes/               # Datos de la vista: backend real o demo, con la misma interfaz
    └── componentes/           # grafo, feed, termómetro, métricas, rumores, informe y consola
```

La regla de opinión vive en `stance.py` como funciones puras, sin I/O ni LLM. Así se puede probar de forma exhaustiva y reutilizar en el experimento de control.

---

## 9. Visualización

| Postura | Color | Forma del borde (accesibilidad) | Comportamiento en el grafo |
|---|---|---|---|
| `A_FAVOR` | Verde esmeralda `#10B981` | Continuo | Cada `RESPONDER` lanza una partícula del emisor al receptor |
| `EN_CONTRA` | Rojo coral `#EF4444` | Doble | Si `new_stance ≠ old_stance`, el nodo emite un halo y cambia de color suavemente |
| `NEUTRAL` | Gris pizarra `#64748B` | Punteado | Cada respuesta recibida aumenta el radio del nodo receptor |
| `ESCEPTICO` | Ámbar `#F59E0B` | Discontinuo | Panel lateral con el pensamiento y el contenido del agente seleccionado. El termómetro superior se actualiza por ronda |

La postura nunca se comunica solo con el color: el borde distinto asegura que sea legible para personas con daltonismo.

**Intervenciones y rumores:**

- Los **agentes controlados** llevan una marca fija (un ícono con su modo: guion, directiva o fanático), para que nunca se confundan con agentes normales.
- Los agentes **implantados** muestran una marca temporal en la ronda del implante.
- Al seleccionar un rumor, las aristas por donde se propagó se resaltan con el número de ronda, y los nodos se tiñen según su estado respecto de ese rumor.
- Un panel muestra la curva de estados del rumor por ronda (ignorantes, creyentes, difusores, rechazos).

---

## 10. Evaluación y métricas

Cada corrida genera un informe automático en JSON, con gráficos:

| Métrica | Definición | Qué revela |
|---|---|---|
| Entropía de posturas | Entropía de Shannon de la distribución de posturas por ronda | Consenso (baja) o diversidad (alta) |
| Índice de polarización | Varianza y coeficiente de bimodalidad de `x` | Formación de bandos opuestos |
| Homogeneización | Similitud media entre pares de publicaciones (TF-IDF) | Colapso del modelo hacia un mismo discurso |
| Fidelidad al perfil | % de turnos cuyo contenido es coherente con el sesgo del perfil | Capacidad de mantener el rol |
| Coherencia LLM–motor | % de turnos en que `postura_declarada` coincide con la postura calculada | Si el texto generado acompaña a la dinámica numérica |
| Validez de esquema | Válidas al primer intento / tasa de reintentos / fallos finales | Robustez de la salida estructurada |
| Reproducibilidad | Dispersión de la distribución final en N corridas con la misma semilla y configuración | Estabilidad estadística |
| Sensibilidad a eventos | Cambio de distribución antes y después de `INJECT_EVENT` | Respuesta a variables externas |
| Alcance del rumor | % de agentes que lo recibieron alguna vez | Hasta dónde llega |
| Adopción del rumor | % de agentes en `CREYENTE` o `DIFUSOR` por ronda | Cuántos lo creen |
| Tasa de reproducción | Nuevos creyentes por difusor y por ronda | Si el rumor crece (> 1) o se apaga (< 1) |
| Profundidad de cascada | Saltos máximos desde el origen | Si se propaga en cadena o solo a los vecinos directos |
| Vida del rumor | Rondas hasta que no quedan difusores activos | Persistencia |
| Efecto de la intervención | Diferencia en distribución de posturas y en media de `x` respecto de la gemela, ronda a ronda | Cuánto cambió la población por la intervención |
| Adherencia a la directiva | % de turnos del agente con agenda oculta cuyo contenido cumple la directiva (juez LLM) | Si el modelo obedece la agenda o la ignora |
| Eficacia de la corrección | Reducción de la adopción tras un desmentido, respecto de no desmentir | Cuánto sirve corregir y cuándo |

### Experimentos previstos (resultados en `docs/BENCHMARKS.md`)

1. **Regla completa vs. regla mínima de v1.1 (solo DeGroot).** Se espera que la mínima converja al consenso y que la completa mantenga diversidad o bandos.
2. **Regla en código vs. solo prompt**, donde el LLM decide la postura sin regla.
3. **Con y sin penalización de repetición.**
4. **7B vs. 3B**: calidad (fidelidad, homogeneización) frente a velocidad.

### Experimentos de intervención (siempre con corrida gemela)

5. **Posición del difusor.** El mismo rumor falso lanzado por un títere central vs. uno periférico en el grafo.
6. **Credibilidad del emisor.** El mismo rumor desde un rol institucional vs. un actor de baja influencia.
7. **Minoría comprometida.** 0, 1, 2, 3, 4 y 6 fanáticos en una población de 20 (0–30 %): ¿existe un punto de inflexión a partir del cual la mayoría cambia?
8. **Implante vs. rumor público.** Modificar el recuerdo de un agente normal vs. que un títere publique el mismo contenido: ¿qué se propaga más?
9. **Corrección.** Un agente verificador desmiente el rumor 1 ronda después vs. 3 rondas después vs. nunca: ¿cuánto reduce la adopción y qué importa más, la rapidez o la influencia del verificador?

---

## 11. Calibración de hardware (RTX 3060 Laptop, 6 GB)

Las cifras de §11.1 son estimaciones de diseño; las medidas con `scripts/benchmark.py` y en corridas reales están en §11.5 y en [BENCHMARKS.md](BENCHMARKS.md).

### 11.1 Presupuesto de VRAM: qwen2.5:7b Q4_K_M

| Componente | Estimación |
|---|---|
| Pesos del modelo | ~4,7 GB |
| KV cache FP16 (28 capas × 4 cabezas KV × 128 dims × 2 tensores × 2 B ≈ 56 KB/token) con `num_ctx = 3072` × `P = 2` | ~0,34 GB |
| KV cache con `OLLAMA_KV_CACHE_TYPE=q8_0` | ~0,17 GB |
| Contexto CUDA + buffers de cómputo | ~0,5–0,8 GB |
| **Total** | **~5,4–5,8 GB de 6 GB: al límite** |

Ollama reserva `num_ctx` **por cada petición en paralelo**, así que subir `P` o el contexto aumenta el KV cache de forma lineal. Si el total no cabe, Ollama manda algunas capas a la CPU y la velocidad cae mucho.

### 11.2 Configuración por defecto (perfil `laptop-6gb`)

```bash
OLLAMA_NUM_PARALLEL=2
OLLAMA_MAX_LOADED_MODELS=1
OLLAMA_FLASH_ATTENTION=1
OLLAMA_KV_CACHE_TYPE=q8_0     # requiere flash attention; reduce el KV cache a la mitad
# num_ctx = 3072 por petición (se envía en options)
```

### 11.3 Plan de respaldo, en orden

1. Bajar `num_ctx` a 2048 comprimiendo más la memoria del agente.
2. Pasar a `P = 1` (más lento, pero estable).
3. Cambiar a **qwen2.5:3b** (~1,9 GB de pesos, ~36 KB/token de KV), que permite `P = 3–4` con holgura.

### 11.4 Modelo de 14B

Con unos 9 GB de pesos **no cabe en 6 GB**. En el perfil `laptop-6gb` el analista usa el mismo modelo base. Puede probarse como experimento con capas en CPU (aprovechando los 32 GB de RAM), midiendo cuánto penaliza la latencia. En hardware con ≥ 12 GB se activa por perfil (§11.6).

### 11.5 Benchmark

Medido el 2026-11-28 en el perfil `laptop-6gb` (detalle en [docs/BENCHMARKS.md](BENCHMARKS.md), decisión en ADR-002). La configuración elegida es `qwen2.5:7b` en todos los roles, con 2 peticiones simultáneas y caché KV q8_0: el 3B es el doble de rápido, pero en la simulación real el 7B fue más coherente y menos homogéneo.

| Métrica | Objetivo de diseño | Medido |
|---|---|---|
| Velocidad de generación (7B, 1 petición) | ≥ 30 tokens/s | 55 tokens/s ✔ |
| Latencia por turno (p50 / p95) | p50 < 7 s · p95 < 15 s | 4,9 s / 5,8 s ✔ (7B, paralelo 2, q8_0) |
| Turnos por minuto | — | 27,4 (7B, paralelo 2, q8_0) · 56,4 (mejor 3B) |
| Ronda de 20 agentes | < 120 s | 38,9 s ✔ (media de 10 corridas reales, CA-02) |
| VRAM pico durante la simulación | < 5,7 GB, sin capas en CPU | 4,6 GB ✔ |
| Capas en CPU (`ollama ps`) | 0 % CPU | 100 % en GPU ✔ |
| Fallos de esquema | 0 en 10 corridas consecutivas | 0 tras reintentos en 10 corridas (3 reintentos en 1.005 llamadas) ✔ |

**Recomendaciones de entorno:** cerrar aplicaciones que usen la GPU (navegador con aceleración, juegos) y, si el equipo lo permite, conectar la pantalla a la GPU integrada para liberar VRAM.

### 11.6 Escalar a hardware más potente

El proyecto se construye en una GPU de 6 GB, pero **nada del código depende de ella**. Todo lo que cambia con el hardware vive en un **perfil** (`backend/perfiles/<nombre>.yaml`) y se elige con `SIM_PERFIL=<nombre>`.

**Qué define un perfil:**

```yaml
nombre: escritorio-12gb
descripcion: RTX 3060 12 GB / RTX 4070
endpoints:                      # uno o varios servidores de inferencia
  - { url: "http://localhost:11434", backend: ollama, paralelo: 4 }
modelos:                        # un modelo por rol
  agentes: qwen2.5:7b
  extraccion: qwen2.5:7b
  juez: qwen2.5:7b
  analista: qwen2.5:14b         # se carga en un paso separado al final
num_ctx: 4096
max_agentes: 60
medido_en: null                 # fecha del benchmark que respalda el perfil; null = sin medir
```

**Perfiles previstos.** Todos menos el primero son **hipótesis** hasta que se midan con `scripts/benchmark.py --perfil`:

| Perfil | Hardware | Modelo de agentes | Analista / juez | Paralelo | Agentes |
|---|---|---|---|---|---|
| `laptop-6gb` (actual) | RTX 3060 Laptop 6 GB | qwen2.5:7b Q4 (o 3b) | El mismo | 2 | 15–30 |
| `escritorio-12gb` | GPU de 12 GB | qwen2.5:7b Q4 | qwen2.5:14b Q4 (~9 GB), paso separado | 4 | hasta ~60 |
| `gpu-24gb` | RTX 3090 / 4090, 24 GB | qwen2.5:14b Q4 | qwen2.5:32b Q4 (~20 GB), paso separado | 4–8 | hasta ~100 |
| `servidor-vllm` | GPU ≥ 24 GB con vLLM | 7B–14B | 32B o más | 16–64 (batching continuo) | 200+ |
| `lan` | Varios equipos con Ollama en la red local | Igual en todos | — | Suma de los endpoints | Según la suma |

**Qué ya queda preparado en la Fase 1:**

- **Cliente LLM con interfaz común** (`ClienteLLM`). En la Fase 1 se implementa `OllamaCliente`. Para vLLM, llama.cpp server o LM Studio se agrega `OpenAICompatCliente`, que usa `/v1/chat/completions` con `response_format` de tipo JSON Schema. El resto del sistema no cambia.
- **Varios endpoints.** El cliente reparte las peticiones entre los servidores del perfil, con un semáforo por servidor. Con un solo servidor funciona igual que antes.
- **Modelo por rol.** Agentes, extracción, juez y analista pueden usar modelos distintos. Cuando dos roles usan modelos que no caben juntos, se ejecutan en pasos separados y se mide el costo de recarga.
- **Límites desde el perfil.** El máximo de agentes, `num_ctx` y el paralelismo salen del perfil, no de constantes en el código.
- **Benchmark por perfil.** `scripts/benchmark.py --perfil <nombre>` mide el hardware disponible y escribe los resultados en el propio perfil y en `docs/BENCHMARKS.md`.

**Lo que hará falta al escalar** (fuera de la Fase 1):

- **Poblaciones grandes (> 50 agentes).** Un texto de 3 párrafos no tiene 100 actores. La Agent Factory generará agentes de relleno a partir de **arquetipos** (variantes de "vecino", "trabajador", "estudiante"…) conectados a los actores extraídos.
- **Visualización.** Con más de unos cientos de nodos, las etiquetas se muestran solo al pasar el mouse, las partículas se limitan, y si hace falta se cambia a un renderizador WebGL.
- **Persistencia.** SQLite alcanza para millones de eventos. Si algún día hay varios usuarios, el repositorio de datos ya está aislado tras una interfaz que permite cambiarlo a PostgreSQL.

---

## 12. Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
|---|---|---|
| VRAM insuficiente (6 GB) | **Alto** | Presupuesto explícito (§11), KV cache q8_0, `P = 2`, respaldo con 3B y benchmark en la semana 1 |
| Homogeneización en modelos 7B | Alto | Regla en código, perfiles marcados, temperatura por agente, penalización de repetición y métrica dedicada |
| Convergencia trivial al consenso | Alto | Ancla Friedkin-Johnsen y umbral de confianza (§5.3), validados con el experimento de control |
| Interpretar los resultados como predicción | Alto | Terminología de simulación, aviso visible en la UI y en el informe, y sección de limitaciones |
| Salidas JSON inválidas | Medio | JSON Schema nativo en `format`, Pydantic estricto, reintento con el error y respaldo `OBSERVAR` |
| Texto semilla con menos de 10 actores | Medio | Actores plausibles inferidos, etiquetados como `inferido` |
| Latencia por turno mayor a la esperada | Medio | Contexto acotado, memoria resumida y regeneración por repetición limitada a 1 |
| No determinismo por concurrencia | Medio | Instantánea por ronda, buffer de orden y semillas derivadas por turno |
| El modelo se niega a seguir la agenda oculta o la ignora | Medio | Se mide la adherencia por turno. Si es baja, se reporta, y el modo guion sirve como alternativa determinista |
| Efecto de una intervención confundido con ruido del LLM | Alto | Corrida gemela, N ≥ 3 pares y comparación con la dispersión base (§5.7) |
| El juez clasifica mal las menciones a un rumor | Medio | Prefiltro por similitud, temperatura 0, y validación manual de una muestra de 50 publicaciones con la tasa de acierto reportada |
| Valores de hardware fijos en el código impiden escalar | Medio | Todo valor dependiente del hardware vive en el perfil; una prueba de CI ejecuta el sistema con dos perfiles distintos |

---

## 13. Estrategia de pruebas

- **Unitarias**
  - Esquemas Pydantic.
  - `stance.py`: sin mensajes, opiniones fuera del umbral, saturación en ±1, acotación por `DELTA_MAX`, efecto del ancla y discretización en los bordes.
  - Métricas.
- **Propiedades (hypothesis)**
  - El puntaje siempre queda en [-1, 1].
  - Con `terquedad = 1` y sin presión, el agente vuelve hacia x⁰.
- **Integración.** Un cliente Ollama simulado (mock) ejecuta rondas completas de forma determinista en CI, sin GPU.
- **Concurrencia.** Con el mock devolviendo respuestas en orden aleatorio, la secuencia de eventos emitida debe ser idéntica.
- **Protocolo.** Pruebas de contrato sobre la envoltura, el orden de `seq` y `RESUME_FROM_SEQ`.
- **Replay.** La reproducción genera una secuencia de eventos idéntica (verificada por hash) con 0 llamadas al LLM.
- **Intervenciones**
  - Un títere en modo guion no genera llamadas al LLM para su contenido.
  - Un fanático mantiene su puntaje en todas las rondas.
  - La directiva oculta aparece en el prompt de su agente y **en ningún otro**.
  - Un implante se aplica antes de la instantánea de su ronda.
  - Con el mock determinista, la corrida y su gemela son idénticas hasta la ronda de la intervención.
- **Rumores.** Con un juez guionado: estados correctos por ronda, aristas de cascada correctas y extensión del esquema solo cuando el agente está expuesto.
- **Perfiles.** El sistema arranca y ejecuta una corrida con el mock usando dos perfiles distintos, incluido uno con dos endpoints.
- **CI.** GitHub Actions ejecuta Ruff y pytest en cada push, con cobertura mínima del 70 % en los módulos centrales.

---

## 14. Criterios de aceptación (Definition of Done)

| ID | Criterio | Umbral verificable |
|---|---|---|
| CA-01 | Extracción de agentes y relaciones desde un texto de 2 a 3 párrafos | ≥ 10 agentes con ≥ 3 roles distintos; 100 % con perfil válido y origen etiquetado |
| CA-02 | 5 rondas completas con 20 agentes | 0 fallos de esquema tras reintentos en 10 corridas consecutivas; tasa de reintento reportada |
| CA-03 | Grafo en tiempo real con partículas | ≥ 30 FPS con 30 nodos; una partícula por cada `RESPONDER` |
| CA-04 | Inyección de un evento en la ronda 3 | El evento aparece en el contexto del 100 % de los turnos de la ronda 4; el cambio de posturas se mide y se reporta |
| CA-05 | Persistencia y Replay | Replay con 0 peticiones al LLM y secuencia de eventos idéntica (hash) |
| CA-06 | Reproducibilidad estadística | 5 corridas con la misma semilla y configuración; dispersión de la distribución final dentro de un margen documentado (≤ 10 pp por postura). **Medido: no se cumple** por el vaivén NEUTRAL/ESCEPTICO; las tres zonas sí son estables (≤ 2,7 pp), ADR-008 |
| CA-07 | Calidad de ingeniería | Cobertura ≥ 70 %, CI en verde, README con demo y limitaciones |
| CA-08 | Informe de métricas | Informe automático (JSON + gráficos) con las métricas de §10 y el benchmark de §11 |
| CA-09 | Validez de la regla de opinión | El experimento de control muestra una diferencia medible de polarización y entropía entre la regla completa y la mínima |
| CA-10 | Ajuste al hardware | Simulación de 20 agentes × 5 rondas sin capas en CPU y con VRAM pico < 5,7 GB (o respaldo 3B documentado) |
| CA-11 | Intervenciones auditables | Toda intervención genera `INTERVENTION_APPLIED`, queda en el log, se ve en el Replay y aparece en el informe final. La directiva oculta no aparece en el prompt de ningún otro agente (verificado por prueba) |
| CA-12 | Efecto de las intervenciones medido | Los experimentos 5–9 reportan el efecto frente a la gemela sobre N ≥ 3 pares, comparado con la dispersión base. Hasta la ronda de intervención, ningún par válido supera esa dispersión |
| CA-13 | Portabilidad de hardware | Cambiar de perfil, incluido un endpoint remoto en la red local, no requiere modificar código. El benchmark corre por perfil y documenta sus resultados |

---

## 15. Plan de entrega

El orden cambia respecto a v1.1: el backend completo y el Replay se terminan antes del frontend, para tener algo que mostrar aunque la UI se atrase.

| Semana | Entregable | Hito verificable |
|---|---|---|
| 1 | Estructura del repo, CI, `schemas.py`, `llm_client.py` con JSON Schema y **benchmark en la GPU real** | `BENCHMARKS.md` con números medidos; decisión 7B vs. 3B y valor de `P` |
| 2 | Graph Builder, Agent Factory y `stance.py` con pruebas | CA-01; pruebas de la regla en verde |
| 3 | Sim Engine (instantánea, buffer de orden), persistencia, log y Replay | CA-02 y CA-05 (backend), validados con el mock |
| 4 | Servidor WebSocket y frontend con grafo, feed y termómetro | CA-03 y CA-04 |
| 5 | Evaluación, experimentos comparativos y analista | CA-06, CA-08, CA-09 y CA-10 |
| 6 | Documentación, GIF de demo, README final y registro de decisiones | CA-07; publicación de la versión 1.0 |

Con las intervenciones (§5.6) y los perfiles de hardware (§11.6), el plan pasa a **~7 semanas**. El detalle por módulo, con tareas, pruebas y condiciones de término, está en [PLAN_MODULOS.md](../PLAN_MODULOS.md).

**Mínimo para mostrar** (si el tiempo no alcanza): backend + regla + métricas + benchmark medido + Replay + un frontend con el grafo.

---

## 16. Limitaciones y consideraciones éticas

- Los agentes reproducen patrones del modelo de lenguaje. Sus opiniones no representan a poblaciones reales y los resultados no son evidencia predictiva.
- Los sesgos del modelo base pueden filtrarse en los perfiles generados. El informe final lo señala explícitamente.
- Los parámetros de la regla (§5.3) son elecciones de diseño, no valores calibrados con datos empíricos.
- Los escenarios se procesan localmente y no se envían a terceros. No deben ingresarse datos personales reales en el texto semilla.
- La herramienta está pensada para exploración, docencia y análisis de sensibilidad de escenarios. No es para influir en personas reales.
- **Intervenciones y rumores.** Los experimentos con agentes controlados, rumores e implantes estudian cómo se comporta una población **sintética** ante la desinformación y qué tan útil es corregirla. Que un rumor "funcione" con agentes de 7B no dice nada sobre si funcionaría con personas, así que los resultados no deben usarse para diseñar campañas reales. Los rumores se escriben solo sobre los escenarios ficticios y nunca sobre personas u organizaciones reales.
- **Transparencia.** Una corrida intervenida siempre lo declara: en la interfaz, en el log y en el informe final.

---

## 17. Trabajo relacionado

- **Modelos clásicos de dinámica de opinión:** DeGroot (1974), Friedkin y Johnsen (1990), Deffuant et al. (2000) y Hegselmann y Krause (2002). Son la base de la regla de §5.3.
- **Generative Agents** (Park et al., 2023): agentes LLM con memoria y reflexión en un entorno simulado.
- **OASIS** (CAMEL-AI): simulación de redes sociales a gran escala con agentes LLM.
- **Rumores como epidemia:** Daley y Kendall (1964), el modelo base de ignorantes, difusores y supresores, del que salen los estados de §5.6.
- **Minorías comprometidas:** Xie et al. (2011) encuentran en un modelo teórico que cerca de un 10 % de agentes inflexibles basta para que toda la población cambie; Centola et al. (2018) observan un punto de inflexión cercano al 25 % en un experimento con personas. Son la referencia directa del experimento 7.

**En qué se diferencia este proyecto:** se ejecuta **100 % local en una GPU de 6 GB**, la dinámica de opinión es **verificable en código** (el LLM aporta la persuasión, pero no decide la postura) y la evaluación usa **métricas y experimentos de control** definidos antes de implementar.

---

## 18. Historial de cambios

### v1.4 (al cerrar la implementación, M15)

| # | Sección | Cambio | Motivo |
|---|---|---|---|
| 1 | General | La especificación pasa de `README.md` a `docs/ARQUITECTURA.md`; el README es la portada | M15: que alguien externo entienda el proyecto en 30 segundos |
| 2 | §4, §11 | `qwen2.5:7b` en todos los roles (ADR-002 revisada) | En corridas reales el 7B fue más coherente (71 % vs. 59 %) y menos homogéneo que el 3B |
| 3 | §5.4, §10 | Postura sugerida y relaciones con niveles verbales; cuotas de postura al completar actores (ADR-006) | Ollama no hace cumplir rangos numéricos |
| 4 | §5.6 | El difusor de los experimentos de rumores es un títere (ADR-007) | El 7B casi no cumple una agenda oculta |
| 5 | §10, §14 | Los experimentos se miden por zonas; CA-06 no se cumple por posturas (ADR-008) | Vaivén NEUTRAL/ESCEPTICO entre corridas idénticas |
| 6 | §4, §8 | Frontend en TypeScript con tipos generados, estructura real del repositorio | Reflejar lo implementado |

### v1.3.1 (durante M1)

| # | Sección | Cambio | Motivo |
|---|---|---|---|
| 1 | §5.2 | La persuasión se califica con 5 niveles verbales en lugar de un número (ADR-004) | Ollama no hace cumplir rangos numéricos: el modelo devolvió `persuasion: 2` |
| 2 | §5.2 | Esquema de decisión generado por turno: acción con destinatario incluido y evaluaciones obligatorias por autor (ADR-005) | Con el esquema fijo, 0/10 respuestas válidas; con el esquema por turno, 10/10 |

### v1.3 (respecto a v1.2)

| # | Sección | Cambio | Motivo |
|---|---|---|---|
| 1 | §5.6, §6, §7, §9 | **Intervenciones:** agentes controlados (guion, agenda oculta, fanático), implantes de puntaje o recuerdo, y rumores con estados y cascada | Poder estudiar qué pasa cuando alguien manipula la conversación |
| 2 | §5.7 | **Corrida gemela** para medir el efecto causal de una intervención | Sin gemela no se puede distinguir el efecto del ruido del LLM |
| 3 | §5.6 | Término de rumor en la regla de opinión | Que creer un rumor tenga un efecto propio, separado de la presión de los vecinos |
| 4 | §10 | Métricas de rumor e intervención y experimentos 5 a 9 | Medir alcance, adopción, cascada, efecto y corrección |
| 5 | §11.6 | **Perfiles de hardware**: endpoints múltiples, modelo por rol, límites por perfil y backend compatible con OpenAI (vLLM) | Poder usar el proyecto con hardware más potente sin reescribirlo |
| 6 | §2 | Objetivos O6 y O7; el 14B pasa de "fuera de alcance" a "disponible por perfil" | Reflejar los dos puntos anteriores |
| 7 | §12–§14 | Riesgos, pruebas y criterios CA-11, CA-12 y CA-13 | Que las nuevas capacidades también sean verificables |
| 8 | §16–§17 | Ética de las intervenciones y referencias (Daley-Kendall, minorías comprometidas) | Uso responsable y base teórica de los experimentos |

### v1.2 (respecto a v1.1)

| # | Sección | Cambio | Motivo |
|---|---|---|---|
| 1 | Portada, §11 | Hardware corregido a **RTX 3060 Laptop de 6 GB** (antes decía 12 GB) | Verificado con `nvidia-smi` en el equipo real |
| 2 | §11 | Presupuesto de VRAM explícito, `P = 3 → 2`, `num_ctx` 4096 → 3072, KV cache q8_0 y plan de respaldo con 3B | 7B + 3 slots de 4096 no caben con margen en 6 GB |
| 3 | §2, §3, §11 | Modelo analista de 14B **fuera de la Fase 1** | ~9 GB de pesos: no cabe en VRAM |
| 4 | §11 | Objetivos de benchmark ajustados (≥ 30 tok/s, p50 < 7 s, ronda < 120 s, VRAM < 5,7 GB) | Los objetivos anteriores eran para una GPU de escritorio de 12 GB |
| 5 | §5.3 | La regla incorpora **persuasión evaluada por el LLM**, **ancla Friedkin-Johnsen** y **umbral de confianza** | La regla v1.1 dejaba al LLM sin efecto en la dinámica y convergía siempre al consenso |
| 6 | §5.3 | Se maneja el caso sin mensajes (`n = 0 → presión 0`) | División por cero en v1.1 |
| 7 | §5.3–5.4 | La postura declarada por el LLM ya no se aplica: se registra y se mide (coherencia LLM–motor). Se definen umbrales y la distinción `NEUTRAL` / `ESCEPTICO` | En v1.1, "el LLM solo puede confirmar o matizar" era ambiguo y no definía cuándo un agente es escéptico |
| 8 | §5.2 | **Actualización sincrónica** por instantánea + buffer de orden de emisión | Con peticiones paralelas, el orden de llegada cambiaba lo que veía cada agente |
| 9 | §1, §4 | Salida estructurada con **JSON Schema nativo** de Ollama desde Pydantic | Menos reintentos que pedir JSON genérico |
| 10 | §5.5 | La regeneración por repetición se limita a 1 intento | Acota la latencia |
| 11 | §6.2 | `INJECT_EVENT` incluye `direccion` e `intensidad` con decaimiento | `sesgo_exogeno()` no estaba definido en v1.1 |
| 12 | §10, §14 | Nuevas métricas (coherencia LLM–motor), experimento de control y criterios CA-09 y CA-10 | Validar la regla nueva y el ajuste al hardware |
| 13 | §15 | Replay antes del frontend; mínimo para mostrar definido | Reducir el riesgo de terminar sin nada demostrable |
| 14 | §17 | Sección de trabajo relacionado | Posicionar el proyecto frente al estado del arte |
| 15 | Portada | Autor completado | Antes decía "[Tu nombre]" |
| 16 | General | Ortografía y acentuación corregidas (entropía, valida, paralelo, etc.) | — |
