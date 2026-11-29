# Resultados de los experimentos (M14)

Generado por `backend/scripts/analizar_experimentos.py` a partir de `experimentos/resultados/`. No editar a mano.

> Simulación exploratoria con agentes sintéticos: los efectos describen a esta población de modelos de lenguaje, no a personas reales.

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

**Regla completa vs. mínima (CA-09):**

- Entropía final: U de Mann-Whitney p = 0.002; δ de Cliff = +0.88 (grande).
- Varianza final: U de Mann-Whitney p = 0.000; δ de Cliff = +1.00 (grande).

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
