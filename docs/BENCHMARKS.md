# Benchmarks

Resultados **medidos** del simulador. Toda cifra lleva fecha, perfil de hardware, versión de Ollama y configuración. Mientras una sección diga "por medir", sus valores en el README son estimaciones de diseño.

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

Por medir.

### Experimentos (M14)

Por medir.
