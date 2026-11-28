# Resultados de los experimentos (M14)

Generado por `backend/scripts/analizar_experimentos.py` a partir de `experimentos/resultados/`. No editar a mano.

> Simulación exploratoria con agentes sintéticos: los efectos describen a esta población de modelos de lenguaje, no a personas reales.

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
