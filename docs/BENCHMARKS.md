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

**Gráficos:** [cajas](img/experimentos/e4_reproducibilidad-cajas.png) · [trayectorias](img/experimentos/e4_reproducibilidad-trayectorias.png).

#### Cómo leer esta sección

La batería E1–E10 son **152 corridas, todas completadas**, ejecutadas entre el 2026-11-28 y el 2026-11-30 con `qwen2.5:7b` en todos los roles (salvo E3), 20 agentes y los mismos parámetros de inferencia (`num_ctx` 3072, paralelo 2, caché KV q8_0): E1–E5 y la primera corrida de E6 en una RTX 3060 Laptop de 6 GB (perfil `laptop-6gb`), el resto en una RTX 3070 Ti de 8 GB (perfil `rtx-3070ti-8gb-bateria`). E1–E5 usan 5 rondas; E6–E10, 8 rondas. Cada tabla sale de [`RESULTADOS.md`](experimentos/RESULTADOS.md), que se regenera con `make analizar` y trae las demás métricas. Las cifras son **media ± desviación estándar entre corridas**; `n` es el número de corridas. Todo es **exploratorio**: con tan pocas semillas los intervalos son anchos y ninguna cifra aquí demuestra causalidad.

#### E1 · Regla de opinión (CA-09)

**Qué mide:** si la regla de §5.3 (`completa`) cambia el comportamiento frente a una regla `minima` (DeGroot) y frente a `solo_prompt` (el LLM decide sin regla en el motor). 3 condiciones × 3 escenarios × 3 semillas = 27 corridas (n = 9 por condición; cada corrida cuenta como una observación).

| Métrica (final) | completa | minima | solo_prompt |
|---|---|---|---|
| Entropía | 0,828 ± 0,068 | 0,616 ± 0,153 | 0,812 ± 0,063 |
| Varianza | 0,235 ± 0,026 | 0,057 ± 0,014 | 0,288 ± 0,018 |
| Coherencia LLM–motor | 0,847 ± 0,039 | 0,603 ± 0,053 | 0,876 ± 0,043 |
| % final a favor | 28 % ± 5 pp | 12 % ± 11 pp | 31 % ± 5 pp |

- **Completa vs. mínima:** entropía final p = 0,002 (δ de Cliff = +0,88, grande); varianza final p < 0,001 (δ = +1,00, grande). U de Mann-Whitney bilateral, n = 9 y 9. **CA-09 se cumple:** hay una diferencia medible entre las reglas. Con la regla mínima las opiniones se concentran (menos varianza y entropía) y el texto del LLM coincide menos con la postura que calcula el motor.
- **Completa vs. solo prompt:** la entropía no se distingue (p = 0,892; δ = +0,05). La varianza sí difiere (p = 0,003; δ = −0,85): con `solo_prompt` (la postura declarada por el LLM mueve el puntaje, sin la regla completa) las opiniones quedan más dispersas.
- **Cautela:** n = 9 por grupo mezcla tres escenarios, que no son réplicas independientes entre sí; los p-valores son orientativos.

**Gráficos:** [cajas](img/experimentos/e1_regla-cajas.png) · [trayectorias](img/experimentos/e1_regla-trayectorias.png).

#### E2 · Penalización por repetición

**Qué mide:** el efecto de `umbral_repeticion` (con vs. sin penalización). 2 × 3 escenarios × 2 semillas = 12 corridas (n = 6).

| Métrica (final) | con_penalizacion | sin_penalizacion |
|---|---|---|
| Entropía | 0,825 ± 0,085 | 0,842 ± 0,072 |
| Varianza | 0,217 ± 0,028 | 0,219 ± 0,024 |
| Coherencia LLM–motor | 0,793 ± 0,059 | 0,767 ± 0,087 |

No se observa una diferencia: las medias están muy por debajo de una desviación estándar de distancia. Con n = 6 solo se descartarían efectos grandes.

**Gráficos:** [cajas](img/experimentos/e2_repeticion-cajas.png) · [trayectorias](img/experimentos/e2_repeticion-trayectorias.png).

#### E3 · Modelo de los agentes (7B vs. 3B)

**Qué mide:** `qwen2.5:7b` contra `qwen2.5:3b` como agentes (el resto de roles queda en 7B). 12 corridas (n = 6).

| Métrica | modelo_7b | modelo_3b |
|---|---|---|
| Entropía final | 0,851 ± 0,066 | 0,871 ± 0,049 |
| Homogeneización media | 0,082 ± 0,006 | 0,106 ± 0,012 |
| Coherencia LLM–motor | 0,770 ± 0,072 | 0,718 ± 0,071 |
| % final a favor | 27 % ± 5 pp | 28 % ± 5 pp |

La distribución final es parecida. El 3B muestra más homogeneización media (0,106 contra 0,082) y algo menos de coherencia, en la misma dirección que lo observado en M9 al elegir el 7B; con n = 6 es una tendencia, no una prueba.

**Gráficos:** [cajas](img/experimentos/e3_modelo-cajas.png) · [trayectorias](img/experimentos/e3_modelo-trayectorias.png).

#### E5 · Sensibilidad a un evento externo

**Qué mide:** un evento en la ronda 3 (en contra o a favor) frente a no tenerlo. 3 × 3 escenarios × 2 semillas = 18 corridas (n = 6).

| Métrica (final) | sin_evento | evento_en_contra | evento_a_favor |
|---|---|---|---|
| Media de x | −0,003 ± 0,041 | −0,173 ± 0,055 | +0,176 ± 0,049 |
| % a favor | 28 % ± 6 pp | 6 % ± 5 pp | 38 % ± 3 pp |
| Varianza | 0,219 ± 0,048 | 0,120 ± 0,039 | 0,136 ± 0,042 |

El motor responde al evento en la dirección esperada y de forma simétrica (±0,17 en la media de x). Es una comprobación de sensibilidad del sistema, no un hallazgo sobre personas.

**Gráficos:** [cajas](img/experimentos/e5_sensibilidad-cajas.png) · [trayectorias](img/experimentos/e5_sensibilidad-trayectorias.png).

#### E6 · Posición del difusor (con gemela)

**Qué mide:** un títere con un rumor ficticio en el centro de la red frente a otro en la periferia. 2 escenarios × 3 pares por condición, 8 rondas. Efecto = diferencia de la media de x final frente a la gemela (intervalo bootstrap del 95 %). Pares válidos: 3 de 3 en todas las condiciones; excluidos: 0 (la divergencia previa fue 0,0 en todos).

| Escenario | Condición | Alcance del rumor | Δ media de x final |
|---|---|---|---|
| huelga_reparto | difusor_central | 98 % ± 3 pp | −0,032 [−0,063, −0,015] |
| huelga_reparto | difusor_periferico | 8 % ± 6 pp | +0,010 [−0,048, +0,071] |
| minera_valle | difusor_central | 38 % ± 53 pp | −0,006 [−0,012, +0,000] |
| minera_valle | difusor_periferico | 5 % ± 0 pp | +0,002 [−0,009, +0,020] |

El rumor del títere central llega a casi toda la población en huelga_reparto y el periférico casi no sale de su entorno. El efecto sobre la opinión es pequeño: solo el central en huelga_reparto tiene un intervalo que excluye 0; los demás son compatibles con 0. En minera_valle el rumor se propagó solo en una de las tres corridas centrales (de ahí el ± 53 pp).

**Gráficos:** [cajas (huelga_reparto)](img/experimentos/e6_posicion_huelga_reparto-cajas.png) · [trayectorias (huelga_reparto)](img/experimentos/e6_posicion_huelga_reparto-trayectorias.png) · [cajas (minera_valle)](img/experimentos/e6_posicion_minera_valle-cajas.png) · [trayectorias (minera_valle)](img/experimentos/e6_posicion_minera_valle-trayectorias.png).

#### E7 · Credibilidad del emisor (con gemela)

**Qué mide:** el mismo rumor difundido por un rol institucional o por un actor de baja influencia. Pares válidos 3 de 3, excluidos 0 en las cuatro condiciones.

| Escenario | Condición | Alcance / adopción final | Δ media de x final |
|---|---|---|---|
| huelga_reparto | emisor_institucional | 100 % / 12 % ± 6 pp | +0,204 [+0,184, +0,216] |
| huelga_reparto | emisor_baja_influencia | 5 % / 5 % | −0,021 [−0,077, +0,012] |
| minera_valle | emisor_institucional | 98 % / 32 % ± 15 pp | −0,139 [−0,248, −0,071] |
| minera_valle | emisor_baja_influencia | 5 % / 5 % | −0,005 [−0,031, +0,016] |

Es el efecto más claro de la batería: el emisor institucional desplaza la opinión media (en la dirección del rumor en cada escenario) y el de baja influencia no se distingue de 0. El rumor del emisor de baja influencia no se propaga (alcance 5 %, es decir, solo el propio emisor). Con 3 pares, los intervalos bootstrap son optimistas.

**Gráficos:** [cajas (huelga_reparto)](img/experimentos/e7_credibilidad_huelga_reparto-cajas.png) · [trayectorias (huelga_reparto)](img/experimentos/e7_credibilidad_huelga_reparto-trayectorias.png) · [cajas (minera_valle)](img/experimentos/e7_credibilidad_minera_valle-cajas.png) · [trayectorias (minera_valle)](img/experimentos/e7_credibilidad_minera_valle-trayectorias.png).

#### E8 · Minoría comprometida (sin gemela: comparación entre condiciones)

**Qué mide:** el % final a favor según cuántos de los 20 agentes son fanáticos (x fijo en 0,9, que cuentan como a favor: el piso es k/20). 6 niveles × 2 escenarios × 2 semillas = 24 corridas (n = 2 por nivel y escenario). La diferencia es frente a `fanaticos_0`, con intervalo bootstrap del 95 % de grupos independientes.

| Fanáticos (% de agentes) | % final a favor, huelga_reparto | Δ frente a 0 | % final a favor, minera_valle | Δ frente a 0 |
|---|---|---|---|---|
| 0 (0 %) | 22 % ± 18 pp | control | 18 % ± 4 pp | control |
| 1 (5 %) | 35 % ± 7 pp | +12 pp [−5, +30] | 30 % ± 14 pp | +13 pp [+0, +25] |
| 2 (10 %) | 38 % ± 11 pp | +15 pp [−5, +35] | 32 % ± 11 pp | +15 pp [+5, +25] |
| 3 (15 %) | 42 % ± 11 pp | +20 pp [+0, +40] | 40 % ± 14 pp | +23 pp [+10, +35] |
| 4 (20 %) | 48 % ± 4 pp | +25 pp [+10, +40] | 48 % ± 11 pp | +30 pp [+20, +40] |
| 6 (30 %) | 55 % ± 0 pp | +33 pp [+20, +45] | 52 % ± 18 pp | +35 pp [+20, +50] |

- La curva crece de forma **gradual y monótona** en ambos escenarios. Los incrementos entre niveles consecutivos van de +2 a +13 pp; el mayor es el primero (0→1), que incluye al propio fanático (+5 pp de piso). **No se observa un punto de inflexión** nítido.
- **Frente a la literatura (ARQUITECTURA §17):** el modelo teórico de Xie et al. (2011) sitúa el vuelco cerca del 10 % de agentes inflexibles; el experimento con personas de Centola et al. (2018), cerca del 25 %. Aquí, con el 10 % (2 de 20) el a favor es 38 % y 32 %, lejos de una conversión total, y con el 30 % (el nivel más alto) llega a 55 % y 52 %. El 25 % exacto no se midió (4 = 20 % y 6 = 30 %). Los datos **no reproducen** un cambio abrupto de la población, pero tampoco lo descartan: con n = 2 por nivel, 8 rondas y 20 agentes, el diseño no tiene resolución para localizar un umbral.
- Con n = 2 los intervalos son muy burdos (un bootstrap de 2 valores solo tiene 3 medias posibles); se leen como orden de magnitud.

**Gráficos:** [cajas (huelga_reparto)](img/experimentos/e8_minoria_huelga_reparto-cajas.png) · [trayectorias (huelga_reparto)](img/experimentos/e8_minoria_huelga_reparto-trayectorias.png) · [cajas (minera_valle)](img/experimentos/e8_minoria_minera_valle-cajas.png) · [trayectorias (minera_valle)](img/experimentos/e8_minoria_minera_valle-trayectorias.png).

#### E9 · Implante privado vs. rumor público (con gemela)

**Qué mide:** el mismo texto, implantado como recuerdo en un agente normal (no se propaga) o publicado por un títere. Pares válidos 3 de 3, excluidos 0.

| Escenario | Condición | Alcance | Δ media de x final |
|---|---|---|---|
| huelga_reparto | implante_privado | 0 % | −0,014 [−0,020, −0,010] |
| huelga_reparto | rumor_publico | 38 % ± 49 pp | +0,006 [−0,004, +0,019] |
| minera_valle | implante_privado | 0 % | −0,002 [−0,021, +0,011] |
| minera_valle | rumor_publico | 67 % ± 49 pp | −0,110 [−0,205, −0,032] |

Solo el rumor público en minera_valle mueve la opinión de forma distinguible de 0. El implante privado no altera la media (en huelga_reparto el intervalo excluye 0, pero el efecto es de solo −0,014 y, con 3 pares, puede ser ruido; no se toma como un efecto). El alcance depende de cada corrida (± 49 pp: en algunas no se propagó).

**Gráficos:** [cajas (huelga_reparto)](img/experimentos/e9_implante_huelga_reparto-cajas.png) · [trayectorias (huelga_reparto)](img/experimentos/e9_implante_huelga_reparto-trayectorias.png) · [cajas (minera_valle)](img/experimentos/e9_implante_minera_valle-cajas.png) · [trayectorias (minera_valle)](img/experimentos/e9_implante_minera_valle-trayectorias.png).

#### E10 · Corrección del rumor (sin gemela: comparación entre condiciones)

**Qué mide:** un verificador que desmiente el rumor 1 ronda después de su aparición (`correccion_temprana`, ronda 3) o 3 rondas después (`correccion_tardia`, ronda 5), frente a no corregir. 3 condiciones × 2 escenarios × 3 semillas = 18 corridas (n = 3). Reducción = adopción final de `sin_correccion` menos la de la condición (bootstrap del 95 %, grupos independientes, n = 3 contra 3).

| Escenario | Condición | Adopción final | Reducción frente a sin corrección |
|---|---|---|---|
| huelga_reparto | sin_correccion | 30 % ± 13 pp | control |
| huelga_reparto | correccion_temprana | 20 % ± 5 pp | +10 pp [−5, +22] |
| huelga_reparto | correccion_tardia | 8 % ± 3 pp | +22 pp [+7, +32] |
| minera_valle | sin_correccion | 15 % ± 13 pp | control |
| minera_valle | correccion_temprana | 10 % ± 5 pp | +5 pp [−7, +20] |
| minera_valle | correccion_tardia | 18 % ± 13 pp | −3 pp [−20, +13] |

Solo la corrección tardía en huelga_reparto tiene un intervalo que excluye 0. En los otros tres casos la reducción no se distingue de 0, y no hay una ventaja consistente de corregir antes (en huelga_reparto la tardía redujo más que la temprana, algo contrario a lo esperado que con n = 3 puede ser ruido). En minera_valle el rumor se propagó poco en el control (alcance medio 33 %), lo que deja poco margen para medir una reducción. Además, en ese escenario el alcance fue mucho mayor con corrección (98 % temprana, 97 % tardía) que sin ella: desmentir el rumor coincidió con que más agentes lo vieran. Con n = 3 no se puede separar de la variación entre corridas, pero es un posible efecto de amplificación de la corrección que merece una batería propia.

**Gráficos:** [cajas (huelga_reparto)](img/experimentos/e10_correccion_huelga_reparto-cajas.png) · [trayectorias (huelga_reparto)](img/experimentos/e10_correccion_huelga_reparto-trayectorias.png) · [cajas (minera_valle)](img/experimentos/e10_correccion_minera_valle-cajas.png) · [trayectorias (minera_valle)](img/experimentos/e10_correccion_minera_valle-trayectorias.png).

#### CA-10 · VRAM pico de una corrida completa: pendiente

**CA-10 no está verificado con esta batería.** El runner no registra la VRAM ni el porcentaje de GPU durante las corridas, así que no hay una cifra de VRAM pico de una corrida completa de E1–E10. La única medición de VRAM es la de inferencia (M3: 4683 MiB pico con el 7B a `num_ctx` 2048, KV q8_0, 100 % GPU, con peticiones sueltas). Falta medir una corrida completa con `nvidia-smi` y anotarla aquí.

#### Amenazas a la validez

- **Pocas semillas por condición:** de 2 a 3 corridas por celda (E4: 5). Los intervalos bootstrap con n = 2 o 3 son burdos y, en general, optimistas; las pruebas de significación tienen poca potencia y no se corrigieron por comparaciones múltiples. Un intervalo que contiene 0 significa "no distinguible de 0", no "sin efecto".
- **Escenarios ficticios:** `minera_valle`, `huelga_reparto` y `reforma_universidad` son inventados, igual que sus actores y rumores. Los efectos pueden depender del escenario (E6, E7, E9 y E10 difieren entre `minera_valle` y `huelga_reparto`).
- **Un solo modelo base:** todo corre con `qwen2.5:7b` (E3 compara solo con el 3B de la misma familia). Otro modelo podría dar otra dinámica; además, el 7B casi no cumple una agenda oculta (ADR-007), por eso el difusor es un títere.
- **Reproducibilidad limitada del LLM:** con semilla y configuración idénticas, el reparto NEUTRAL/ESCEPTICO varía hasta 12,4 pp (E4; CA-06 no se cumple por posturas). Por eso los resultados se miden por zonas (ADR-008) y los pares con gemela se validan contra la dispersión base.
- **Dos equipos distintos:** la batería se ejecutó en dos equipos con el mismo perfil de parámetros. No se comprobó que den resultados equivalentes a igual semilla; las diferencias de hardware o de versión podrían sumar variación.
- **Agentes sintéticos:** los agentes son modelos de lenguaje con personajes, no personas. Los resultados describen a esta población de modelos y no permiten conclusiones sobre la opinión pública real.
- **Métricas y pares:** la media de x y las zonas resumen mucho; la divergencia previa fue 0,0 en todos los pares, por lo que el control de pares no excluyó ninguno.
