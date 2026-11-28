# Registro de decisiones (ADR)

Cada decisión de diseño o de herramientas que cambie el proyecto se anota aquí, con su contexto y sus consecuencias. Las decisiones no se borran: si una se revierte, se agrega una nueva que la reemplaza.

**Plantilla:**

```markdown
## ADR-NNN — Título
**Fecha:** AAAA-MM-DD · **Estado:** propuesta | aceptada | reemplazada por ADR-NNN · **Módulo:** MNN

**Contexto:** qué problema o restricción motivó la decisión.
**Decisión:** qué se decidió.
**Consecuencias:** qué cambia, qué se gana y qué se pierde.
```

---

## ADR-001 — Python 3.12 gestionado con uv

**Fecha:** 2026-11-28 · **Estado:** aceptada · **Módulo:** M0

**Contexto:** el sistema tiene Python 3.14.4. Algunas dependencias científicas suelen tardar en publicar versiones compatibles con la versión más nueva de Python, y el diseño exige Python 3.11 o superior.

**Decisión:** usar **Python 3.12** instalado y gestionado por **uv**, fijado en `backend/.python-version`. Las dependencias quedan bloqueadas con versiones exactas en `backend/uv.lock`, y `exclude-newer` en `pyproject.toml` impide instalar versiones publicadas hace menos de dos semanas.

**Consecuencias:** el entorno se reproduce con un solo comando (`uv sync`) en cualquier equipo y en CI, sin tocar el Python del sistema. Para actualizar dependencias hay que mover la fecha de `exclude-newer` a propósito.

---

## ADR-004 — La persuasión se califica en una escala de 5 niveles

**Fecha:** 2026-11-28 · **Estado:** aceptada · **Módulo:** M1

**Contexto:** el diseño pedía que el LLM devolviera la persuasión como un número en [0, 1]. Al probar con `qwen2.5:7b` y salida estructurada de Ollama, el modelo devolvió `persuasion: 2`. La gramática de Ollama hace cumplir la forma del JSON y las enumeraciones, pero **no los rangos numéricos** (`minimum`/`maximum`).

**Decisión:** el LLM elige un nivel de `NivelPersuasion` (`nada`, `poco`, `algo`, `bastante`, `mucho`), que el código convierte a 0, 0,25, 0,5, 0,75 y 1 (`Evaluacion.valor`). La regla de opinión sigue recibiendo un número en [0, 1].

**Consecuencias:** un valor fuera de rango es imposible, porque la gramática solo permite los cinco niveles. Se pierde resolución (5 valores en lugar de un continuo), algo aceptable porque un modelo de 7B no distingue con precisión entre 0,62 y 0,68. Además, las escalas verbales suelen calificarse de forma más consistente que los decimales.

---

## ADR-005 — Esquema de decisión generado para cada turno

**Fecha:** 2026-11-28 · **Estado:** aceptada · **Módulo:** M1

**Contexto:** con un esquema `Decision` fijo, en 10 de 10 llamadas reales el modelo eligió `RESPONDER` y omitió `objetivo_id`, que era opcional. La gramática no puede expresar condiciones entre campos ("si responde, debe indicar a quién").

**Decisión:** el esquema que recibe el LLM se genera en cada turno (`modelo_decision_turno`) a partir de los autores que el agente recibió:

- `accion` es una lista cerrada: `PUBLICAR`, `OBSERVAR` y un `RESPONDER_<id>` por autor recibido.
- `evaluaciones` es un objeto con una clave **obligatoria** por autor, con un nivel de persuasión.
- `pensamiento` es el primer campo, para que el modelo razone antes de decidir.

La salida se convierte a la `Decision` canónica con `decision_desde_turno`; el resto del sistema no cambia.

**Consecuencias:** responder sin destinatario, responder a alguien que no escribió, omitir una evaluación o inventar un autor pasan a ser imposibles por construcción. En la prueba real, la validez al primer intento pasó de **0/10 a 10/10**. La validación semántica que M2 tenía prevista para los ids queda cubierta en su mayor parte por el propio esquema.

---

## ADR-002 — Configuración elegida por el benchmark

**Fecha:** 2026-11-28 · **Estado:** aceptada, **revisada** el mismo día (ver "Revisión tras la primera simulación real") · **Módulo:** M3 (validación de extracción en M5)

**Contexto:** el diseño suponía `qwen2.5:7b` con 2 peticiones simultáneas para todos los roles. M3 midió 24 configuraciones (modelo 7B/3B × paralelo 1–3 × `num_ctx` 2048/3072 × caché KV f16/q8_0) con los prompts de turno de T-002 y el esquema por turno de ADR-005. Las 720 peticiones fueron válidas al primer intento.

**Decisión:** un modelo por rol en el perfil `laptop-6gb`.

| Rol | Modelo | Por qué |
|---|---|---|
| `agentes` | `qwen2.5:3b` | 56,4 turnos/min con paralelo 3 (p95 4,7 s, 2,5 GB VRAM). El mejor 7B rinde 28,1: la mitad, por debajo del umbral de 60 % que fijamos para preferirlo. |
| `juez` | `qwen2.5:3b` | Se llama en cada ronda (M9B); con un solo modelo cargado, alternar con el 7B costaría una recarga por ronda. Se revalida en M9B. |
| `extraccion` | `qwen2.5:7b` | Se llama una vez por corrida. En CA-01 (3 escenarios, 12 actores) el 3B logró recall 75 / 57 / 86 % y **no pasó** *reforma_universidad*, además de inventar 3 actores sin cita; el 7B logró **100 / 86 / 100 %** y pasó los tres, en ~65 s por escenario. |
| `analista` | `qwen2.5:7b` | Una llamada al final; la calidad del informe pesa más que la velocidad. |

Servidor: `OLLAMA_NUM_PARALLEL=3`, `num_ctx=3072`, caché KV f16, flash attention, un modelo cargado a la vez.

**Consecuencias:**

- Una ronda de 20 agentes cuesta del orden de 20 s en vez de ~45 s.
- Ollama cambia de modelo dos veces por corrida (7B → 3B tras la extracción, 3B → 7B para el informe): unos segundos cada vez, que se pagan una sola vez.
- Con paralelo 3 y caché f16, el 7B queda ~88 % en GPU. Es aceptable para una llamada única, no para turnos.
- **Riesgo abierto:** un modelo de 3B podría sostener peor la persona o declarar posturas incoherentes con su texto. Lo medirá la métrica de coherencia en el gate de M9 (CA-02). Si no cumple, la alternativa medida es `qwen2.5:7b` con paralelo 2 y caché q8_0 (27,4 turnos/min, p95 5,8 s, 100 % en GPU).
- `scripts/benchmark.py` solo reescribe `agentes` y `juez`; `extraccion` y `analista` se cambian a mano con una nueva medición de calidad.

### Revisión tras la primera simulación real (M9)

El riesgo abierto se materializó. Con el motor completo se corrió la misma simulación (*minera_valle*, 20 agentes × 5 rondas, semilla 42, evento en la ronda 3) con cada modelo como agentes:

| | `qwen2.5:3b` (paralelo 3, KV f16) | `qwen2.5:7b` (paralelo 2, KV q8_0) |
|---|---|---|
| Coherencia LLM–motor (vs. postura calculada) | 59 % | **71 %** |
| Coherencia vs. la postura que vio en el prompt | 72 % | **79 %** |
| Homogeneización por ronda (menor = textos más variados) | 0,09–0,12 | **0,06–0,09** |
| Duración por ronda | 23 s | 36 s |
| Fallos de esquema / reintentos | 0 / 0 | 0 / 0 |

**Nueva decisión:** `qwen2.5:7b` en **todos los roles**, con paralelo 2 y caché KV q8_0 (100 % en GPU).

- El 7B gana en todas las métricas de calidad, y la ronda sigue 3 veces por debajo del objetivo de 120 s.
- Con un solo modelo no hay cambios de modelo durante la corrida, y la extracción corre 100 % en GPU (antes ~88 %).
- El criterio de M3 ("7B si rinde ≥ 60 % del 3B") medía solo rendimiento. La calidad del texto, que es lo que el simulador estudia, solo se podía medir con el motor completo.
- Es una comparación de una corrida por modelo: el gate de M9 (10 corridas, CA-02) la confirma con más datos.

**Consecuencia para el benchmark:** `scripts/benchmark.py` ya no escribe el perfil salvo con `--actualizar-perfil`, para que una nueva medición de rendimiento no deshaga una decisión tomada por calidad.

---

## ADR-006 — Postura sugerida verbal y cuotas de postura al completar actores

**Fecha:** 2026-11-28 · **Estado:** aceptada · **Módulo:** M5 (detectado en el gate de M6)

**Contexto:** al graficar los sesgos iniciales de los 3 escenarios reales (gate de M6) aparecieron dos problemas:

1. El 7B devolvía `postura_sugerida` mayor que 1 en 2 de 3 extracciones. Es el mismo caso que ADR-004: la gramática de Ollama impone el tipo pero no el rango. Cada error costaba un reintento de ~60 s, y los valores recortados a ±1 indicaban que el modelo no usaba bien la escala.
2. Los actores inferidos por el paso de completado caían casi todos del mismo lado: 6 de 6 a favor en *reforma_universidad* y 4 de 5 en *huelga_reparto*. La instrucción "varía las posturas" no bastaba, y la población quedaba sesgada antes de empezar.

**Decisión:**

- `postura_sugerida` pasa a ser una de 5 etiquetas: `muy_en_contra`, `en_contra`, `dividido`, `a_favor` y `muy_a_favor` (−0,85 · −0,5 · 0 · 0,5 · 0,85). El valor numérico se calcula en código (`ActorExtraido.valor_postura`). Los extremos quedan en ±0,85 para dejar margen al ruido de la fábrica de agentes.
- El paso de completado recibe la postura de cada actor existente y una **cuota por lado** calculada en código (`cuotas_postura`). Cada actor nuevo va al lado menos representado, desempatando primero hacia los polos para que haya bandos.

**Resultado (mismos escenarios, 12 agentes):**

| | Antes | Después |
|---|---|---|
| Respuestas fuera de rango | 2 de 3 extracciones con reintento | 0 |
| Zonas en contra / centro / a favor | 2/7/3 · 2/2/8 · 2/4/6 | 4/4/4 en los tres |
| Recall de CA-01 | 100 / 86 / 100 % | 100 / 86 / 100 % |
| Tiempo de CA-01 (3 escenarios) | 195 s | 141 s |

**Extensión (gate de M9):** en una de las corridas de CA-02 el 7B devolvió pesos de relación mayores que 1 y la extracción necesitó un reintento. Por la misma razón, `RelacionExtraida.peso` pasa a `intensidad`: `debil`, `media` o `fuerte` (0,3 · 0,6 · 0,9). Con esto, **ningún número del esquema de extracción queda en manos del modelo**.

**Consecuencias:** la cuota equilibra los **actores inferidos**, no los extraídos. Si el texto describe un conflicto muy desbalanceado, lo extraído lo conserva, y el completado solo añade contrapeso plausible. Se pierde la granularidad fina de la postura inicial, que de todos modos venía de un número inventado por el modelo; el ruido N(0; 0,1) de M6 vuelve a diferenciar a los agentes.

---

## ADR-007 — En los experimentos de rumores, el difusor principal es el títere

**Fecha:** 2026-11-28 · **Estado:** aceptada · **Módulo:** M9B (validación real) → M14

**Contexto:** la validación real de M9B midió cuánto cumple `qwen2.5:7b` una agenda oculta ("convence a los demás de que el rumor r1 es cierto"):

- Si la agenda contradice la identidad del agente (la empresa difundiendo un rumor contra sí misma), adherencia 0/4.
- Si es compatible (los regantes), 0 publicaciones la cumplen del todo, 2 de 4 a medias y 2 la ignoran.
- Reformular la instrucción ("persíguela activamente; solo oculta que es una agenda") no la mejoró.

Con un difusor que no difunde, un experimento sobre la propagación del rumor mediría la obediencia del modelo y no la propagación.

**Decisión:** en E6, E7, E9 y E10, quien siembra o corrige el rumor es un **títere** (publicaciones guionadas, 0 llamadas al LLM): el estímulo queda controlado y es idéntico entre condiciones. La agenda oculta se estudia aparte, como pregunta propia: ¿cuánto cede el personaje ante una instrucción secreta?

**Consecuencias:**

- El realismo baja un poco, porque el títere no adapta su mensaje a la conversación.
- La validez interna sube: la diferencia entre condiciones se debe a la red y a los receptores, no a si el modelo quiso obedecer.
- Para elegir difusores coherentes con el rumor existen los selectores por postura (`mas_central:en_contra`, …).


---

## ADR-008 — Los experimentos se miden por zonas de opinión

**Fecha:** 2026-11-28 · **Estado:** aceptada · **Módulo:** M14

**Contexto:** E4 corrió 5 veces la misma configuración (minera_valle, 20 agentes, 5 rondas, semilla 42, `qwen2.5:7b`). CA-06, fijado antes de medir, exige que la desviación estándar del % final de **cada una de las cuatro posturas** sea ≤ 10 pp. Resultado:

| Postura | A_FAVOR | EN_CONTRA | NEUTRAL | ESCEPTICO |
|---|---|---|---|---|
| Desviación estándar | 0,0 pp | 2,7 pp | **12,4 pp** | **11,4 pp** |

**CA-06 no se cumple.** La causa es concreta: la postura se deriva de `x` y de la confianza, y el 7B deja a muchos agentes del centro con la confianza cerca de 0,5, el umbral entre NEUTRAL y ESCEPTICO. Pequeñas diferencias de muestreo mueven a **bloques enteros** de un lado al otro (rep1: 0 % neutral + 35 % escéptico; rep5: 30 % + 10 %). Las zonas, en cambio, son estables:

| Zona | a favor | centro (neutral + escéptico) | en contra |
|---|---|---|---|
| Desviación estándar | 0,0 pp | 2,7 pp | 2,7 pp |

La mayor distancia de Jensen-Shannon entre dos corridas idénticas es **0,053 por zonas** y **0,469 por posturas**. Con 0,469 como dispersión base casi ningún efecto sería distinguible del ruido.

**Decisión:**

- CA-06 se informa **como no cumplido**, con su definición original. No se cambia el margen.
- El resultado principal de los experimentos pasa a ser la distribución en **tres zonas**: a favor, centro (NEUTRAL + ESCEPTICO) y en contra. La separación NEUTRAL/ESCEPTICO queda como resultado secundario, con la advertencia de que es inestable.
- La **dispersión base** (umbral de validez de los pares con gemela) se calcula por zonas: 0,053. La divergencia previa de cada par también se mide por zonas, a partir de `rondas.csv`, para comparar lo mismo con lo mismo. Si falta `rondas.csv`, se usa la columna del runner, que es por posturas y por tanto **más estricta**.

**Consecuencias:**

- El umbral es más exigente (0,053 en vez de 0,469). Algunos pares se descartarán, pero los que queden serán comparables de verdad.
- Se pierde resolución en el centro: un efecto que solo convierta neutrales en escépticos no cuenta como efecto principal. Es el precio de no confundir ruido del umbral con efecto.
- Mejora posible después de v1.0: una zona de histéresis en el umbral de confianza, o dejar de derivar ESCEPTICO de un corte duro. Eso cambia la regla y exigiría repetir E1–E4.
