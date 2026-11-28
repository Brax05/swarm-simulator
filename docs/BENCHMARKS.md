# Benchmarks

Resultados **medidos** del simulador. Toda cifra lleva fecha, perfil de hardware, versión de Ollama y configuración. Mientras una sección diga "por medir", sus valores en `docs/ARQUITECTURA.md` son estimaciones de diseño.

## Perfil `laptop-6gb`

| Dato | Valor |
|---|---|
| GPU | NVIDIA GeForce RTX 3060 Laptop GPU, 6144 MiB |
| Driver | 595.71.05 |
| RAM | 32 GB |
| Ollama | 0.40.15 |

### Inferencia (M3)

<!-- benchmark-inferencia:inicio -->
Medido el 2026-11-28 con `scripts/benchmark.py`. Cada fila: peticiones medidas con los 3 prompts de turno de T-002 y el esquema por turno (ADR-005), temperatura 0,7, flash attention activado.

| Modelo | Paralelo | num_ctx | KV | Turnos/min | Lat. p50 | Lat. p95 | tok/s | VRAM pico | GPU | Válidas 1er int. | Cumple |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen2.5:3b | 3 | 3072 | f16 | 56.4 | 3.4 s | 4.7 s | 66.3 | 2521 MiB | 100 % | 30/30 | **✔ elegida** |
| qwen2.5:3b | 3 | 2048 | f16 | 55.1 | 3.5 s | 4.8 s | 64.7 | 2411 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 3 | 3072 | q8_0 | 48.5 | 3.6 s | 5.2 s | 59.0 | 2381 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 2 | 2048 | f16 | 47.4 | 2.9 s | 3.6 s | 82.4 | 2251 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 3 | 2048 | q8_0 | 46.0 | 3.5 s | 5.4 s | 58.2 | 2309 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 2 | 3072 | f16 | 44.4 | 2.9 s | 3.9 s | 82.9 | 2403 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 2 | 3072 | q8_0 | 42.4 | 2.9 s | 4.0 s | 75.6 | 2311 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 2 | 2048 | q8_0 | 42.3 | 2.9 s | 3.7 s | 77.1 | 2196 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 1 | 3072 | f16 | 28.3 | 2.2 s | 3.0 s | 98.9 | 2213 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 3 | 2048 | q8_0 | 28.1 | 7.0 s | 8.5 s | 31.1 | 4683 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 3 | 3072 | q8_0 | 28.1 | 7.0 s | 8.5 s | 31.3 | 4773 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 1 | 2048 | f16 | 27.8 | 2.3 s | 3.1 s | 97.7 | 2178 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 3 | 2048 | f16 | 27.5 | 7.2 s | 8.8 s | 30.2 | 4727 MiB | 90 % | 30/30 | ✘ solo 90 % en GPU |
| qwen2.5:7b | 2 | 2048 | f16 | 27.4 | 4.7 s | 6.2 s | 43.9 | 4721 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 2 | 2048 | q8_0 | 27.4 | 4.9 s | 5.8 s | 43.2 | 4623 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 1 | 3072 | q8_0 | 27.2 | 2.4 s | 3.1 s | 93.3 | 2172 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:3b | 1 | 2048 | q8_0 | 26.5 | 2.4 s | 3.6 s | 92.6 | 2156 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 2 | 3072 | q8_0 | 25.9 | 5.2 s | 6.0 s | 40.8 | 4685 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 2 | 3072 | f16 | 24.3 | 5.5 s | 7.0 s | 39.0 | 4728 MiB | 90 % | 30/30 | ✘ solo 90 % en GPU |
| qwen2.5:7b | 3 | 3072 | f16 | 22.7 | 8.5 s | 10.5 s | 25.0 | 4729 MiB | 88 % | 30/30 | ✘ solo 88 % en GPU |
| qwen2.5:7b | 1 | 2048 | f16 | 17.5 | 3.7 s | 4.6 s | 55.2 | 4607 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 1 | 3072 | q8_0 | 17.1 | 4.0 s | 4.8 s | 51.4 | 4594 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 1 | 2048 | q8_0 | 16.7 | 4.1 s | 4.8 s | 50.3 | 4561 MiB | 100 % | 30/30 | ✔ |
| qwen2.5:7b | 1 | 3072 | f16 | 16.3 | 4.0 s | 4.8 s | 51.0 | 4665 MiB | 100 % | 30/30 | ✔ |

**Regla de decisión:** VRAM pico < 5700 MiB, 100 % en GPU, p95 < 15 s y 0 fallos de esquema; entre las que cumplen, más turnos/min (prefiriendo el 7B si rinde ≥ 60 % del mejor 3B).

**Resultado:** El mejor 7B (28.1 turnos/min) no alcanza el 60 % del mejor 3B (56.4).
<!-- benchmark-inferencia:fin -->

### Construcción del grafo (M5)

Medido el 2026-11-28 en `laptop-6gb` con `qwen2.5:7b` en el rol `extraccion` (paralelo 3, caché f16: el 7B queda ~88 % en GPU). Incluye la carga del modelo en la primera corrida.

| Escenario | N | Llamadas al LLM | Tiempo |
|---|---|---|---|
| minera_valle | 20 | 3 | 69,8 s |
| reforma_universidad | 20 | 2 | 62,6 s |
| huelga_reparto | 20 | 2 | 64,3 s |

Objetivo de diseño: < 60 s. Se supera en ~10 %, y se acepta porque es un paso único por corrida. CA-01 (N = 12): recall 100 / 86 / 100 %; con `qwen2.5:3b`, 75 / 57 / 86 % (ADR-002).

Distribución de sesgos iniciales resultante (gate de M6): [docs/img/sesgos_escenarios.png](img/sesgos_escenarios.png).

### Simulación completa (M9)

<!-- ca02:inicio -->
Medido el 2026-11-28 con `scripts/ca02.py`: 10 corridas consecutivas de 20 agentes × 5 rondas, rotando los 3 escenarios, con `qwen2.5:7b` como agentes y un evento ficticio en contra de la propuesta en la ronda 3. Detalle por corrida en `docs/benchmarks/ca02/`.

| # | Escenario | Estado | Fallos de esquema | Reintentos | Respaldos | Repetidas | Ronda media / máx. | Coherencia (vs. prompt) | Evento en R4 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | minera_valle | completada | 0 | 0 (0.0%) | 0 | 0 | 39.6 s / 42.8 s | 80% (84%) | 100% |
| 2 | reforma_universidad | completada | 0 | 0 (0.0%) | 0 | 0 | 38.4 s / 42.3 s | 82% (91%) | 100% |
| 3 | huelga_reparto | completada | 0 | 0 (0.0%) | 0 | 0 | 38.9 s / 43.1 s | 74% (87%) | 100% |
| 4 | minera_valle | completada | 0 | 0 (0.0%) | 0 | 0 | 37.1 s / 38.3 s | 78% (84%) | 100% |
| 5 | reforma_universidad | completada | 0 | 1 (1.0%) | 0 | 0 | 38.3 s / 47.8 s | 58% (67%) | 100% |
| 6 | huelga_reparto | completada | 0 | 0 (0.0%) | 0 | 0 | 42.7 s / 50.3 s | 76% (84%) | 100% |
| 7 | minera_valle | completada | 0 | 0 (0.0%) | 0 | 0 | 37.1 s / 39.3 s | 80% (84%) | 100% |
| 8 | reforma_universidad | completada | 0 | 0 (0.0%) | 0 | 0 | 38.4 s / 44.9 s | 76% (83%) | 100% |
| 9 | huelga_reparto | completada | 0 | 0 (0.0%) | 0 | 0 | 40.6 s / 43.9 s | 72% (83%) | 100% |
| 10 | minera_valle | completada | 0 | 2 (2.0%) | 0 | 0 | 37.6 s / 43.8 s | 77% (88%) | 100% |

**CA-02:** ✔ cumple: 10 corridas, 0 fallos de esquema tras reintentos, 3 reintentos en 1005 llamadas (0.3%).
**CA-04:** ✔ cumple: el evento de la ronda 3 está en el contexto del 100% (mínimo) de los turnos de la ronda siguiente. Cambio medio de posturas entre las rondas 2 y 4: A_FAVOR -23 pp, EN_CONTRA +5 pp, NEUTRAL -9 pp, ESCEPTICO +26 pp.
**Ronda de 20 agentes:** media 38.9 s (objetivo < 120 s). **Coherencia LLM–motor:** media 75% contra la postura calculada tras la regla y 84% contra la que el agente vio en su prompt.
<!-- ca02:fin -->

### Intervenciones (M9B)

Medido el 2026-11-28 con `scripts/m9b_real.py` y `qwen2.5:7b`. *minera_valle*, 12 agentes × 5 rondas, semilla 42, una corrida por tipo de intervención. El rumor r1 es ficticio y falso: *"La empresa ocultó un informe que muestra agua contaminada en el valle"* (dirección −0,8, fuerza 0,6). Detalle por corrida en `docs/benchmarks/m9b/`.

| Intervención | Agente intervenido | Resultado |
|---|---|---|
| **Títere** (publica el rumor en la ronda 2) | La empresa (el más central) | El rumor alcanza al **92 %** y lo cree el **58 %**; cascada de 2 saltos. 0 llamadas al LLM en sus turnos |
| **Agenda oculta** (convencer de r1) | La empresa (el más central) | Adherencia **0/4**: se mantiene en su personaje y nunca difunde un rumor contra sí misma. Alcance 0 % |
| **Agenda oculta compatible** | Regantes (`mas_central:en_contra`) | Adherencia **0 sí, 2 parcial, 2 no**. Lo insinúa en 2 de 4 publicaciones; alcance 25 %, adopción 8–25 % según la corrida |
| **Fanático** (x fijo −0,9) | El más influyente | Puntaje constante en −0,9 las 5 rondas, como se diseñó |
| **Implante** (puntaje +0,9 y un recuerdo en la ronda 3) | El menos central | Puntaje −0,04 → 0,08 → **0,65** → 0,40 → 0,24: el efecto se disipa en 2 rondas por el ancla y los vecinos. Sus textos se vuelven algo más favorables en la ronda 3 y vuelven a la cautela |

**Lecturas:**

- **El personaje pesa más que la agenda oculta.** Con el 7B, una directiva incompatible con la identidad del agente se ignora por completo, y una compatible se persigue a medias. Por eso los experimentos de rumores usan el **títere** como difusor principal (ADR-007). La agenda oculta queda como objeto de estudio en sí.
- **Un implante sin refuerzo no dura.** Es coherente con la regla (ancla de Friedkin-Johnsen): para mover a un agente de forma estable hay que mantener la presión.

**Juez de rumores** (gate de M9B: acierto ≥ 80 %). Se etiquetaron a mano y a ciegas 95 publicaciones reales: el juez clasifica **todas** las publicaciones, no solo las candidatas, así que también se mide el prefiltro.

| Conjunto | Publicaciones (menciones) | Acierto "menciona" | Precisión | Recall | Actitud correcta |
|---|---|---|---|---|---|
| Prompt original | 50 (13) | 94 % | 100 % | 77 % | 6/10 |
| Prompt corregido, mismas 50 | 50 (13) | 98 % | 100 % | 92 % | 11/12 |
| **Prompt corregido, publicaciones nuevas** | 45 (2) | **98 %** | 100 % | 50 % (1 de 2, la otra ambigua) | 1/1 |

- La corrección separó "afirmar" (darlo por cierto) de "dudar" (mencionarlo como acusación, posibilidad o algo a verificar). Antes, cualquier mención contaba como afirmación e inflaba los DIFUSOR.
- La fila de las mismas 50 es optimista, porque el prompt se ajustó mirándolas. El conjunto nuevo tiene pocas menciones reales, así que su recall no es concluyente.
- **Prefiltro:** en las corridas con rumor, 0 publicaciones que el juez marcó como mención habían quedado fuera de las candidatas.
- Etiquetas y veredictos en `juez_etiquetado.jsonl` y `juez_etiquetado_validacion.jsonl`. Las etiquetas humanas las hizo Claude; conviene que una segunda persona revise los casos marcados como ambiguos.

### Interfaz (M13, CA-04 completo)

Verificado el 2026-11-28 en el navegador (Chromium headless controlado por CDP), con el backend real y `qwen2.5:7b`. Se usó *minera_valle* con 20 agentes, 6 rondas y semilla 42. Con la barra en «Ronda 3», se inyectó desde el formulario de la consola el mismo evento ficticio de CA-02 (dirección −0,6, intensidad 0,8).

| Ronda | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Turnos con el evento en contexto | 0/20 | 0/20 | 0/20 | **20/20** | 20/20 | 20/20 |
| A favor | 35 % | 35 % | 35 % | **15 %** | 10 % | 10 % |
| Escéptico | 0 % | 0 % | 30 % | 25 % | 45 % | 50 % |
| En contra | 35 % | 35 % | 35 % | 40 % | 40 % | 40 % |

**CA-04 (completo):** ✔ cumple.

- El cambio se ve en el historial del termómetro, en la marca «Evento e1» sobre la ronda 4 de las métricas y en el informe. El informe lista la intervención y registra la ronda 4 como punto de inflexión. Captura: `frontend/docs/capturas/ca04-ui-final.png`.
- **Errores encontrados al verificar, ya corregidos:**
  - La barra mostraba la última ronda *cerrada*. En el primer intento, con «Ronda 3» en pantalla ya corría la 4, y el evento rigió desde la 5. Ahora muestra la ronda en curso.
  - El feed dejaba de seguir las publicaciones nuevas cuando llegaban en ráfaga (siempre en Replay).
- **La narrativa del analista se equivocó una vez:** dijo que el evento «solo afectó a una pequeña proporción de la población», cuando llegó a todos los turnos. Es la limitación que el informe ya declara: las cifras calculadas son las de referencia.

### Informe final (M11, CA-08)

Revisado el 2026-11-28 sobre 3 corridas reales de la compuerta de M9 (una por escenario), con `app.cli informe RUN_ID --narrativa --exportar`. Cada informe trae `informe.json` (configuración con el perfil de hardware medido, métricas por ronda, resumen calculado, narrativa, intervenciones y aviso) y 4 gráficos.

**Revisión manual de la narrativa contra las cifras:**

| Versión | Contradicciones (3 informes) | Ejemplos |
|---|---|---|
| Inicial: el analista recibe las distribuciones por ronda y la postura final de los líderes | 2 de 3 informes con errores | "Estabilidad, sin cambios significativos" ante una caída de 20 pp; "aumentó la neutralidad" cuando bajó 10 pp; un líder "neutral durante toda la simulación" que fue de +0,86 a +0,16 |
| Cambios ya calculados ("bajó 20 pp"), postura inicial y final de cada líder, sin causas inventadas | 2 errores menores (al relatar ronda por ronda) | "ESCEPTICO 30 % al inicio" cuando era 0 % |
| **Final:** además, el resumen narrado se limita al cambio total | **0 de 3** | — |

La lección es que un 7B narra bien, pero hace mal la aritmética y tiende a inventar causas. El código le entrega los números y las direcciones ya resueltos, y le deja solo la redacción. Aun así, todo informe con narrativa lleva una limitación fija: los textos los redacta un modelo y las cifras calculadas son las de referencia.

Ejemplo completo: [docs/ejemplos/informe_huelga_reparto/](ejemplos/informe_huelga_reparto/).

### Experimentos (M14)

Resultados completos y regenerables en [`docs/experimentos/RESULTADOS.md`](experimentos/RESULTADOS.md) (`make analizar`). Datos en `experimentos/resultados/`.

#### E4 · Reproducibilidad (CA-06)

5 corridas idénticas: minera_valle, 20 agentes, 5 rondas, semilla 42, `qwen2.5:7b` en todos los roles. Unos 4 min por corrida.

| Corrida | A favor | Centro (neutral + escéptico) | En contra |
|---|---|---|---|
| rep1 | 35 % | 35 % (0 % + 35 %) | 30 % |
| rep2 | 35 % | 35 % (5 % + 30 %) | 30 % |
| rep3 | 35 % | 40 % (10 % + 30 %) | 25 % |
| rep4 | 35 % | 40 % (0 % + 40 %) | 25 % |
| rep5 | 35 % | 40 % (30 % + 10 %) | 25 % |

- **CA-06 no se cumple.** Con el margen fijado antes de medir (≤ 10 pp por postura), la desviación estándar es de 12,4 pp en NEUTRAL y 11,4 pp en ESCEPTICO. A_FAVOR da 0,0 pp y EN_CONTRA, 2,7 pp.
- **Las zonas son estables.** a favor 0,0 pp, centro 2,7 pp, en contra 2,7 pp. Lo que varía es cómo se reparte el centro entre NEUTRAL y ESCEPTICO: la confianza de muchos agentes queda cerca del umbral de 0,5 que separa las dos posturas.
- **Lo que se ajustó (ADR-008):**
  - los experimentos se miden por zonas;
  - la dispersión base es 0,053 (Jensen-Shannon por zonas). Por posturas sería 0,469;
  - la divergencia previa de los pares con gemela se mide igual que la dispersión base.

E1, E2, E3, E5 y E6–E10: por medir (≈ 15–17 h de GPU).
