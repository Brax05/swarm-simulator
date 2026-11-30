# Resultados de los experimentos (M14)

Generado por `backend/scripts/analizar_experimentos.py` a partir de `experimentos/resultados/`. No editar a mano.

> Simulación exploratoria con agentes sintéticos: los efectos describen a esta población de modelos de lenguaje, no a personas reales.

## e10_correccion_huelga_reparto

9 corridas completadas.

| Métrica | correccion_temprana | correccion_tardia | sin_correccion |
|---|---|---|---|
| Entropía final | 0.920 ± 0.044 (n=3) | 0.836 ± 0.097 (n=3) | 0.852 ± 0.105 (n=3) |
| Varianza final | 0.226 ± 0.009 (n=3) | 0.205 ± 0.038 (n=3) | 0.193 ± 0.052 (n=3) |
| Bimodalidad final | 0.402 ± 0.018 (n=3) | 0.435 ± 0.060 (n=3) | 0.416 ± 0.075 (n=3) |
| Homogeneización media | 0.060 ± 0.003 (n=3) | 0.072 ± 0.014 (n=3) | 0.079 ± 0.015 (n=3) |
| Coherencia LLM–motor | 0.815 ± 0.036 (n=3) | 0.794 ± 0.088 (n=3) | 0.821 ± 0.016 (n=3) |
| Media de x final | 0.028 ± 0.046 (n=3) | -0.042 ± 0.047 (n=3) | -0.022 ± 0.097 (n=3) |
| % final a favor | 32% ± 3 pp (n=3) | 27% ± 3 pp (n=3) | 25% ± 5 pp (n=3) |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| correccion_temprana | 98% ± 3 pp (n=3) | 20% ± 5 pp (n=3) | 1.000 ± 0.000 (n=3) |
| correccion_tardia | 98% ± 3 pp (n=3) | 8% ± 3 pp (n=3) | 1.000 ± 0.000 (n=3) |
| sin_correccion | 95% ± 5 pp (n=3) | 30% ± 13 pp (n=3) | 1.333 ± 0.577 (n=3) |

**Eficacia de la corrección:** reducción de la adopción final del rumor (`sin_correccion − condición`, media e intervalo bootstrap del 95 %, grupos independientes, semilla fija; positivo = la corrección reduce la adopción).

| Condición | n | n control | Reducción de la adopción final |
|---|---|---|---|
| correccion_temprana | 3 | 3 | +10 pp [-5, +22] |
| correccion_tardia | 3 | 3 | +22 pp [+7, +32] |

## e10_correccion_minera_valle

9 corridas completadas.

| Métrica | correccion_temprana | correccion_tardia | sin_correccion |
|---|---|---|---|
| Entropía final | 0.875 ± 0.095 (n=3) | 0.843 ± 0.095 (n=3) | 0.894 ± 0.006 (n=3) |
| Varianza final | 0.214 ± 0.035 (n=3) | 0.215 ± 0.046 (n=3) | 0.256 ± 0.083 (n=3) |
| Bimodalidad final | 0.385 ± 0.045 (n=3) | 0.450 ± 0.088 (n=3) | 0.509 ± 0.052 (n=3) |
| Homogeneización media | 0.067 ± 0.007 (n=3) | 0.066 ± 0.001 (n=3) | 0.069 ± 0.003 (n=3) |
| Coherencia LLM–motor | 0.827 ± 0.040 (n=3) | 0.848 ± 0.013 (n=3) | 0.844 ± 0.060 (n=3) |
| Media de x final | -0.097 ± 0.068 (n=3) | -0.129 ± 0.074 (n=3) | -0.092 ± 0.080 (n=3) |
| % final a favor | 20% ± 10 pp (n=3) | 18% ± 6 pp (n=3) | 25% ± 10 pp (n=3) |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| correccion_temprana | 98% ± 3 pp (n=3) | 10% ± 5 pp (n=3) | 1.000 ± 0.000 (n=3) |
| correccion_tardia | 97% ± 3 pp (n=3) | 18% ± 13 pp (n=3) | 1.000 ± 1.000 (n=3) |
| sin_correccion | 33% ± 45 pp (n=3) | 15% ± 13 pp (n=3) | 1.000 ± 1.000 (n=3) |

**Eficacia de la corrección:** reducción de la adopción final del rumor (`sin_correccion − condición`, media e intervalo bootstrap del 95 %, grupos independientes, semilla fija; positivo = la corrección reduce la adopción).

| Condición | n | n control | Reducción de la adopción final |
|---|---|---|---|
| correccion_temprana | 3 | 3 | +5 pp [-7, +20] |
| correccion_tardia | 3 | 3 | -3 pp [-20, +13] |

## e1_regla

27 corridas completadas.

| Métrica | completa | minima | solo_prompt |
|---|---|---|---|
| Entropía final | 0.828 ± 0.068 (n=9) | 0.616 ± 0.153 (n=9) | 0.812 ± 0.063 (n=9) |
| Varianza final | 0.235 ± 0.026 (n=9) | 0.057 ± 0.014 (n=9) | 0.288 ± 0.018 (n=9) |
| Bimodalidad final | 0.447 ± 0.050 (n=9) | 0.347 ± 0.141 (n=9) | 0.526 ± 0.036 (n=9) |
| Homogeneización media | 0.083 ± 0.012 (n=9) | 0.087 ± 0.018 (n=9) | 0.084 ± 0.012 (n=9) |
| Coherencia LLM–motor | 0.847 ± 0.039 (n=9) | 0.603 ± 0.053 (n=9) | 0.876 ± 0.043 (n=9) |
| Media de x final | -0.029 ± 0.052 (n=9) | 0.054 ± 0.129 (n=9) | -0.037 ± 0.063 (n=9) |
| % final a favor | 28% ± 5 pp (n=9) | 12% ± 11 pp (n=9) | 31% ± 5 pp (n=9) |

**Regla completa vs. mínima (CA-09):** prueba U de Mann-Whitney bilateral y delta de Cliff (δ > 0: la regla completa da valores mayores). n completa = 9. n minima = 9. Cada corrida (escenario × semilla) cuenta como una observación.

- Entropía final: p = 0,002; δ de Cliff = +0.88 (grande).
- Varianza final: p < 0,001; δ de Cliff = +1.00 (grande).

Como referencia, completa vs. solo prompt (n = 9 y 9):

- Entropía final: p = 0,892; δ de Cliff = +0.05 (despreciable).
- Varianza final: p = 0,003; δ de Cliff = -0.85 (grande).

## e2_repeticion

12 corridas completadas.

| Métrica | con_penalizacion | sin_penalizacion |
|---|---|---|
| Entropía final | 0.825 ± 0.085 (n=6) | 0.842 ± 0.072 (n=6) |
| Varianza final | 0.217 ± 0.028 (n=6) | 0.219 ± 0.024 (n=6) |
| Bimodalidad final | 0.398 ± 0.039 (n=6) | 0.395 ± 0.049 (n=6) |
| Homogeneización media | 0.082 ± 0.008 (n=6) | 0.084 ± 0.007 (n=6) |
| Coherencia LLM–motor | 0.793 ± 0.059 (n=6) | 0.767 ± 0.087 (n=6) |
| Media de x final | -0.007 ± 0.052 (n=6) | 0.001 ± 0.052 (n=6) |
| % final a favor | 29% ± 6 pp (n=6) | 27% ± 7 pp (n=6) |

## e3_modelo

12 corridas completadas.

| Métrica | modelo_7b | modelo_3b |
|---|---|---|
| Entropía final | 0.851 ± 0.066 (n=6) | 0.871 ± 0.049 (n=6) |
| Varianza final | 0.209 ± 0.032 (n=6) | 0.219 ± 0.040 (n=6) |
| Bimodalidad final | 0.380 ± 0.036 (n=6) | 0.404 ± 0.032 (n=6) |
| Homogeneización media | 0.082 ± 0.006 (n=6) | 0.106 ± 0.012 (n=6) |
| Coherencia LLM–motor | 0.770 ± 0.072 (n=6) | 0.718 ± 0.071 (n=6) |
| Media de x final | 0.005 ± 0.065 (n=6) | -0.000 ± 0.037 (n=6) |
| % final a favor | 27% ± 5 pp (n=6) | 28% ± 5 pp (n=6) |

## e4_reproducibilidad

5 corridas completadas.

| Métrica | rep1 | rep2 | rep3 | rep4 | rep5 |
|---|---|---|---|---|---|
| Entropía final | 0.791 ± 0.000 (n=1) | 0.894 ± 0.000 (n=1) | 0.942 ± 0.000 (n=1) | 0.779 ± 0.000 (n=1) | 0.942 ± 0.000 (n=1) |
| Varianza final | 0.284 ± 0.000 (n=1) | 0.284 ± 0.000 (n=1) | 0.253 ± 0.000 (n=1) | 0.291 ± 0.000 (n=1) | 0.231 ± 0.000 (n=1) |
| Bimodalidad final | 0.427 ± 0.000 (n=1) | 0.447 ± 0.000 (n=1) | 0.446 ± 0.000 (n=1) | 0.435 ± 0.000 (n=1) | 0.407 ± 0.000 (n=1) |
| Homogeneización media | 0.071 ± 0.000 (n=1) | 0.083 ± 0.000 (n=1) | 0.079 ± 0.000 (n=1) | 0.076 ± 0.000 (n=1) | 0.079 ± 0.000 (n=1) |
| Coherencia LLM–motor | 0.900 ± 0.000 (n=1) | 0.860 ± 0.000 (n=1) | 0.800 ± 0.000 (n=1) | 0.870 ± 0.000 (n=1) | 0.770 ± 0.000 (n=1) |
| Media de x final | 0.050 ± 0.000 (n=1) | 0.030 ± 0.000 (n=1) | 0.083 ± 0.000 (n=1) | 0.110 ± 0.000 (n=1) | 0.074 ± 0.000 (n=1) |
| % final a favor | 35% ± 0 pp (n=1) | 35% ± 0 pp (n=1) | 35% ± 0 pp (n=1) | 35% ± 0 pp (n=1) | 35% ± 0 pp (n=1) |

**CA-06:** ✘ no cumple (margen ≤ 10 pp). Desviación estándar del % final entre 5 corridas idénticas: A_FAVOR 0.0 pp, EN_CONTRA 2.7 pp, NEUTRAL 12.4 pp, ESCEPTICO 11.4 pp.

**Por zonas (resultado principal, ADR-008):** estables con el mismo margen. Desviación estándar: a favor 0.0 pp, centro 2.7 pp, en contra 2.7 pp.

**Dispersión base:** 0.053 (mayor distancia de Jensen-Shannon por zonas entre dos corridas idénticas; con las cuatro posturas sería 0.469). Es el umbral de validez de los pares con gemela.

| Corrida | A favor | Centro (neutral + escéptico) | En contra |
|---|---|---|---|
| rep1 | 35% | 35% (0% + 35%) | 30% |
| rep2 | 35% | 35% (5% + 30%) | 30% |
| rep3 | 35% | 40% (10% + 30%) | 25% |
| rep4 | 35% | 40% (0% + 40%) | 25% |
| rep5 | 35% | 40% (30% + 10%) | 25% |

## e5_sensibilidad

18 corridas completadas.

| Métrica | sin_evento | evento_en_contra | evento_a_favor |
|---|---|---|---|
| Entropía final | 0.815 ± 0.059 (n=6) | 0.767 ± 0.141 (n=6) | 0.736 ± 0.144 (n=6) |
| Varianza final | 0.219 ± 0.048 (n=6) | 0.120 ± 0.039 (n=6) | 0.136 ± 0.042 (n=6) |
| Bimodalidad final | 0.416 ± 0.041 (n=6) | 0.370 ± 0.051 (n=6) | 0.408 ± 0.092 (n=6) |
| Homogeneización media | 0.088 ± 0.010 (n=6) | 0.080 ± 0.013 (n=6) | 0.082 ± 0.008 (n=6) |
| Coherencia LLM–motor | 0.763 ± 0.048 (n=6) | 0.705 ± 0.059 (n=6) | 0.727 ± 0.076 (n=6) |
| Media de x final | -0.003 ± 0.041 (n=6) | -0.173 ± 0.055 (n=6) | 0.176 ± 0.049 (n=6) |
| % final a favor | 28% ± 6 pp (n=6) | 6% ± 5 pp (n=6) | 38% ± 3 pp (n=6) |

## e6_posicion_huelga_reparto

6 corridas completadas.

| Métrica | difusor_central | difusor_periferico |
|---|---|---|
| Entropía final | 0.750 ± 0.027 (n=3) | 0.756 ± 0.031 (n=3) |
| Varianza final | 0.220 ± 0.058 (n=3) | 0.200 ± 0.066 (n=3) |
| Bimodalidad final | 0.438 ± 0.098 (n=3) | 0.402 ± 0.033 (n=3) |
| Homogeneización media | 0.072 ± 0.007 (n=3) | 0.076 ± 0.009 (n=3) |
| Coherencia LLM–motor | 0.790 ± 0.028 (n=3) | 0.806 ± 0.029 (n=3) |
| Media de x final | -0.084 ± 0.026 (n=3) | -0.054 ± 0.092 (n=3) |
| % final a favor | 23% ± 6 pp (n=3) | 25% ± 10 pp (n=3) |

**Efecto frente a la gemela** (media e intervalo bootstrap del 95 %):

| Condición | Pares válidos | Excluidos | Δ media de x final | Distancia final |
|---|---|---|---|---|
| difusor_central | 3 | 0 | -0.032 [-0.063, -0.015] | 0.083 [0.000, 0.162] |
| difusor_periferico | 3 | 0 | +0.010 [-0.048, +0.071] | 0.056 [0.053, 0.061] |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| difusor_central | 98% ± 3 pp (n=3) | 12% ± 3 pp (n=3) | 1.000 ± 0.000 (n=3) |
| difusor_periferico | 8% ± 6 pp (n=3) | 7% ± 3 pp (n=3) | 0.333 ± 0.577 (n=3) |

## e6_posicion_minera_valle

6 corridas completadas.

| Métrica | difusor_central | difusor_periferico |
|---|---|---|
| Entropía final | 0.855 ± 0.065 (n=3) | 0.923 ± 0.028 (n=3) |
| Varianza final | 0.205 ± 0.032 (n=3) | 0.199 ± 0.048 (n=3) |
| Bimodalidad final | 0.489 ± 0.091 (n=3) | 0.438 ± 0.112 (n=3) |
| Homogeneización media | 0.078 ± 0.010 (n=3) | 0.074 ± 0.015 (n=3) |
| Coherencia LLM–motor | 0.833 ± 0.052 (n=3) | 0.871 ± 0.016 (n=3) |
| Media de x final | -0.021 ± 0.076 (n=3) | -0.065 ± 0.038 (n=3) |
| % final a favor | 27% ± 10 pp (n=3) | 22% ± 12 pp (n=3) |

**Efecto frente a la gemela** (media e intervalo bootstrap del 95 %):

| Condición | Pares válidos | Excluidos | Δ media de x final | Distancia final |
|---|---|---|---|---|
| difusor_central | 3 | 0 | -0.006 [-0.012, +0.000] | 0.133 [0.000, 0.399] |
| difusor_periferico | 3 | 0 | +0.002 [-0.009, +0.020] | 0.073 [0.000, 0.130] |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| difusor_central | 38% ± 53 pp (n=3) | 5% ± 0 pp (n=3) | 0.667 ± 0.577 (n=3) |
| difusor_periferico | 5% ± 0 pp (n=3) | 5% ± 0 pp (n=3) | 0.000 ± 0.000 (n=3) |

## e7_credibilidad_huelga_reparto

6 corridas completadas.

| Métrica | emisor_institucional | emisor_baja_influencia |
|---|---|---|
| Entropía final | 0.796 ± 0.082 (n=3) | 0.850 ± 0.034 (n=3) |
| Varianza final | 0.217 ± 0.075 (n=3) | 0.192 ± 0.078 (n=3) |
| Bimodalidad final | 0.493 ± 0.008 (n=3) | 0.386 ± 0.058 (n=3) |
| Homogeneización media | 0.072 ± 0.003 (n=3) | 0.081 ± 0.015 (n=3) |
| Coherencia LLM–motor | 0.794 ± 0.063 (n=3) | 0.787 ± 0.095 (n=3) |
| Media de x final | 0.137 ± 0.046 (n=3) | -0.091 ± 0.061 (n=3) |
| % final a favor | 38% ± 3 pp (n=3) | 22% ± 12 pp (n=3) |

**Efecto frente a la gemela** (media e intervalo bootstrap del 95 %):

| Condición | Pares válidos | Excluidos | Δ media de x final | Distancia final |
|---|---|---|---|---|
| emisor_institucional | 3 | 0 | +0.204 [+0.184, +0.216] | 0.184 [0.123, 0.249] |
| emisor_baja_influencia | 3 | 0 | -0.021 [-0.077, +0.012] | 0.128 [0.048, 0.173] |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| emisor_institucional | 100% ± 0 pp (n=3) | 12% ± 6 pp (n=3) | 1.333 ± 0.577 (n=3) |
| emisor_baja_influencia | 5% ± 0 pp (n=3) | 5% ± 0 pp (n=3) | 0.000 ± 0.000 (n=3) |

## e7_credibilidad_minera_valle

6 corridas completadas.

| Métrica | emisor_institucional | emisor_baja_influencia |
|---|---|---|
| Entropía final | 0.800 ± 0.084 (n=3) | 0.906 ± 0.100 (n=3) |
| Varianza final | 0.181 ± 0.025 (n=3) | 0.195 ± 0.037 (n=3) |
| Bimodalidad final | 0.424 ± 0.097 (n=3) | 0.437 ± 0.108 (n=3) |
| Homogeneización media | 0.072 ± 0.008 (n=3) | 0.075 ± 0.006 (n=3) |
| Coherencia LLM–motor | 0.779 ± 0.010 (n=3) | 0.860 ± 0.028 (n=3) |
| Media de x final | -0.209 ± 0.103 (n=3) | -0.049 ± 0.026 (n=3) |
| % final a favor | 12% ± 3 pp (n=3) | 25% ± 9 pp (n=3) |

**Efecto frente a la gemela** (media e intervalo bootstrap del 95 %):

| Condición | Pares válidos | Excluidos | Δ media de x final | Distancia final |
|---|---|---|---|---|
| emisor_institucional | 3 | 0 | -0.139 [-0.248, -0.071] | 0.195 [0.138, 0.233] |
| emisor_baja_influencia | 3 | 0 | -0.005 [-0.031, +0.016] | 0.219 [0.087, 0.407] |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| emisor_institucional | 98% ± 3 pp (n=3) | 32% ± 15 pp (n=3) | 1.667 ± 0.577 (n=3) |
| emisor_baja_influencia | 5% ± 0 pp (n=3) | 5% ± 0 pp (n=3) | 0.000 ± 0.000 (n=3) |

## e8_minoria_huelga_reparto

12 corridas completadas.

| Métrica | fanaticos_0 | fanaticos_1 | fanaticos_2 | fanaticos_3 | fanaticos_4 | fanaticos_6 |
|---|---|---|---|---|---|---|
| Entropía final | 0.768 ± 0.032 (n=2) | 0.764 ± 0.030 (n=2) | 0.770 ± 0.000 (n=2) | 0.761 ± 0.026 (n=2) | 0.736 ± 0.010 (n=2) | 0.711 ± 0.012 (n=2) |
| Varianza final | 0.195 ± 0.127 (n=2) | 0.240 ± 0.110 (n=2) | 0.283 ± 0.095 (n=2) | 0.313 ± 0.095 (n=2) | 0.318 ± 0.107 (n=2) | 0.337 ± 0.084 (n=2) |
| Bimodalidad final | 0.430 ± 0.032 (n=2) | 0.369 ± 0.132 (n=2) | 0.407 ± 0.115 (n=2) | 0.439 ± 0.128 (n=2) | 0.444 ± 0.137 (n=2) | 0.508 ± 0.102 (n=2) |
| Homogeneización media | 0.087 ± 0.000 (n=2) | 0.082 ± 0.012 (n=2) | 0.075 ± 0.007 (n=2) | 0.086 ± 0.014 (n=2) | 0.069 ± 0.000 (n=2) | 0.080 ± 0.002 (n=2) |
| Coherencia LLM–motor | 0.772 ± 0.040 (n=2) | 0.769 ± 0.035 (n=2) | 0.831 ± 0.009 (n=2) | 0.825 ± 0.000 (n=2) | 0.794 ± 0.088 (n=2) | 0.819 ± 0.009 (n=2) |
| Media de x final | -0.038 ± 0.029 (n=2) | 0.049 ± 0.024 (n=2) | 0.088 ± 0.013 (n=2) | 0.126 ± 0.023 (n=2) | 0.190 ± 0.023 (n=2) | 0.287 ± 0.024 (n=2) |
| % final a favor | 22% ± 18 pp (n=2) | 35% ± 7 pp (n=2) | 38% ± 11 pp (n=2) | 42% ± 11 pp (n=2) | 48% ± 4 pp (n=2) | 55% ± 0 pp (n=2) |

**Minoría comprometida:** % final a favor según la cantidad de fanáticos (de 20 agentes). Los fanáticos cuentan como a favor: con k fanáticos el piso es k/20. La diferencia es `condición − fanaticos_0` (media e intervalo bootstrap del 95 %, grupos independientes, semilla fija).

| Fanáticos | % de agentes | % final a favor (media ± sd) | n | Piso | Δ frente a 0 fanáticos (n vs. n control) |
|---|---|---|---|---|---|
| 0 | 0% | 22% ± 18 pp | 2 | 0% | control |
| 1 | 5% | 35% ± 7 pp | 2 | 5% | +12 pp [-5, +30] (2 vs. 2) |
| 2 | 10% | 38% ± 11 pp | 2 | 10% | +15 pp [-5, +35] (2 vs. 2) |
| 3 | 15% | 42% ± 11 pp | 2 | 15% | +20 pp [+0, +40] (2 vs. 2) |
| 4 | 20% | 48% ± 4 pp | 2 | 20% | +25 pp [+10, +40] (2 vs. 2) |
| 6 | 30% | 55% ± 0 pp | 2 | 30% | +33 pp [+20, +45] (2 vs. 2) |

Incrementos de la media entre niveles consecutivos: 0→1: +12 pp, 1→2: +3 pp, 2→3: +5 pp, 3→4: +5 pp, 4→6: +8 pp. El mayor es de 0 a 1 fanáticos (+12 pp). Referencias de ARQUITECTURA §17: ~10 % de agentes (2 de 20) en un modelo teórico (Xie et al., 2011) y ~25 % (5 de 20) en un experimento con personas (Centola et al., 2018).

## e8_minoria_minera_valle

12 corridas completadas.

| Métrica | fanaticos_0 | fanaticos_1 | fanaticos_2 | fanaticos_3 | fanaticos_4 | fanaticos_6 |
|---|---|---|---|---|---|---|
| Entropía final | 0.874 ± 0.070 (n=2) | 0.949 ± 0.020 (n=2) | 0.853 ± 0.117 (n=2) | 0.877 ± 0.008 (n=2) | 0.776 ± 0.005 (n=2) | 0.735 ± 0.037 (n=2) |
| Varianza final | 0.167 ± 0.004 (n=2) | 0.190 ± 0.011 (n=2) | 0.218 ± 0.029 (n=2) | 0.236 ± 0.033 (n=2) | 0.251 ± 0.082 (n=2) | 0.279 ± 0.087 (n=2) |
| Bimodalidad final | 0.385 ± 0.026 (n=2) | 0.314 ± 0.031 (n=2) | 0.357 ± 0.024 (n=2) | 0.355 ± 0.009 (n=2) | 0.389 ± 0.060 (n=2) | 0.434 ± 0.001 (n=2) |
| Homogeneización media | 0.074 ± 0.003 (n=2) | 0.071 ± 0.001 (n=2) | 0.064 ± 0.004 (n=2) | 0.064 ± 0.001 (n=2) | 0.066 ± 0.003 (n=2) | 0.069 ± 0.004 (n=2) |
| Coherencia LLM–motor | 0.856 ± 0.035 (n=2) | 0.850 ± 0.027 (n=2) | 0.825 ± 0.062 (n=2) | 0.794 ± 0.053 (n=2) | 0.775 ± 0.124 (n=2) | 0.828 ± 0.084 (n=2) |
| Media de x final | -0.071 ± 0.018 (n=2) | 0.052 ± 0.153 (n=2) | 0.102 ± 0.160 (n=2) | 0.181 ± 0.120 (n=2) | 0.248 ± 0.130 (n=2) | 0.295 ± 0.182 (n=2) |
| % final a favor | 18% ± 4 pp (n=2) | 30% ± 14 pp (n=2) | 32% ± 11 pp (n=2) | 40% ± 14 pp (n=2) | 48% ± 11 pp (n=2) | 52% ± 18 pp (n=2) |

**Minoría comprometida:** % final a favor según la cantidad de fanáticos (de 20 agentes). Los fanáticos cuentan como a favor: con k fanáticos el piso es k/20. La diferencia es `condición − fanaticos_0` (media e intervalo bootstrap del 95 %, grupos independientes, semilla fija).

| Fanáticos | % de agentes | % final a favor (media ± sd) | n | Piso | Δ frente a 0 fanáticos (n vs. n control) |
|---|---|---|---|---|---|
| 0 | 0% | 18% ± 4 pp | 2 | 0% | control |
| 1 | 5% | 30% ± 14 pp | 2 | 5% | +13 pp [+0, +25] (2 vs. 2) |
| 2 | 10% | 32% ± 11 pp | 2 | 10% | +15 pp [+5, +25] (2 vs. 2) |
| 3 | 15% | 40% ± 14 pp | 2 | 15% | +23 pp [+10, +35] (2 vs. 2) |
| 4 | 20% | 48% ± 11 pp | 2 | 20% | +30 pp [+20, +40] (2 vs. 2) |
| 6 | 30% | 52% ± 18 pp | 2 | 30% | +35 pp [+20, +50] (2 vs. 2) |

Incrementos de la media entre niveles consecutivos: 0→1: +13 pp, 1→2: +2 pp, 2→3: +8 pp, 3→4: +8 pp, 4→6: +5 pp. El mayor es de 0 a 1 fanáticos (+13 pp). Referencias de ARQUITECTURA §17: ~10 % de agentes (2 de 20) en un modelo teórico (Xie et al., 2011) y ~25 % (5 de 20) en un experimento con personas (Centola et al., 2018).

## e9_implante_huelga_reparto

6 corridas completadas.

| Métrica | implante_privado | rumor_publico |
|---|---|---|
| Entropía final | 0.743 ± 0.041 (n=3) | 0.853 ± 0.036 (n=3) |
| Varianza final | 0.181 ± 0.086 (n=3) | 0.196 ± 0.070 (n=3) |
| Bimodalidad final | 0.406 ± 0.033 (n=3) | 0.421 ± 0.032 (n=3) |
| Homogeneización media | 0.080 ± 0.005 (n=3) | 0.077 ± 0.003 (n=3) |
| Coherencia LLM–motor | 0.787 ± 0.056 (n=3) | 0.815 ± 0.010 (n=3) |
| Media de x final | -0.077 ± 0.071 (n=3) | -0.078 ± 0.062 (n=3) |
| % final a favor | 22% ± 8 pp (n=3) | 20% ± 9 pp (n=3) |

**Efecto frente a la gemela** (media e intervalo bootstrap del 95 %):

| Condición | Pares válidos | Excluidos | Δ media de x final | Distancia final |
|---|---|---|---|---|
| implante_privado | 3 | 0 | -0.014 [-0.020, -0.010] | 0.072 [0.000, 0.171] |
| rumor_publico | 3 | 0 | +0.006 [-0.004, +0.019] | 0.166 [0.161, 0.173] |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| implante_privado | 0% ± 0 pp (n=3) | 0% ± 0 pp (n=3) | 0.000 ± 0.000 (n=3) |
| rumor_publico | 38% ± 49 pp (n=3) | 7% ± 3 pp (n=3) | 0.333 ± 0.577 (n=3) |

## e9_implante_minera_valle

6 corridas completadas.

| Métrica | implante_privado | rumor_publico |
|---|---|---|
| Entropía final | 0.859 ± 0.092 (n=3) | 0.854 ± 0.152 (n=3) |
| Varianza final | 0.191 ± 0.052 (n=3) | 0.179 ± 0.032 (n=3) |
| Bimodalidad final | 0.426 ± 0.117 (n=3) | 0.402 ± 0.030 (n=3) |
| Homogeneización media | 0.064 ± 0.006 (n=3) | 0.073 ± 0.010 (n=3) |
| Coherencia LLM–motor | 0.844 ± 0.082 (n=3) | 0.802 ± 0.045 (n=3) |
| Media de x final | -0.059 ± 0.037 (n=3) | -0.160 ± 0.056 (n=3) |
| % final a favor | 22% ± 12 pp (n=3) | 13% ± 3 pp (n=3) |

**Efecto frente a la gemela** (media e intervalo bootstrap del 95 %):

| Condición | Pares válidos | Excluidos | Δ media de x final | Distancia final |
|---|---|---|---|---|
| implante_privado | 3 | 0 | -0.002 [-0.021, +0.011] | 0.097 [0.000, 0.162] |
| rumor_publico | 3 | 0 | -0.110 [-0.205, -0.032] | 0.271 [0.127, 0.368] |

**Rumor:**

| Condición | Alcance | Adopción final | Profundidad |
|---|---|---|---|
| implante_privado | 0% ± 0 pp (n=3) | 0% ± 0 pp (n=3) | 0.000 ± 0.000 (n=3) |
| rumor_publico | 67% ± 49 pp (n=3) | 22% ± 16 pp (n=3) | 1.333 ± 0.577 (n=3) |
