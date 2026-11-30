# Simulador Multi-Agente Local

**Dinámicas de opinión con 15–30 agentes LLM autónomos, 100 % en una GPU de 6 GB.**

![Replay de una corrida real: un evento externo en la ronda 3 lleva a los agentes a favor hacia el escepticismo](docs/img/demo.gif)

<sub>Replay de una corrida real (20 agentes, 6 rondas) acelerado 10×. En la ronda 3 se inyectó desde la consola un evento ficticio en contra del proyecto: desde la ronda 4, A favor pasa de 35 % a 10 % y Escéptico llega al 50 %.</sub>

A partir de un texto de 2 a 3 párrafos, el sistema extrae a los actores y sus relaciones, crea una población de agentes con perfil, memoria y sesgo propios, y los deja conversar durante varias rondas. Todo corre en local con Ollama y `qwen2.5:7b`. La postura de cada agente no la decide el LLM: la calcula una **regla de opinión verificable en código**, inspirada en Friedkin-Johnsen y Hegselmann-Krause. El LLM aporta lo que dicen los agentes y cuánto los persuade lo que leen.

> **Aviso:** es una **simulación exploratoria** con agentes sintéticos. No predice fenómenos reales y sus resultados no son evidencia sobre personas. Los escenarios y rumores incluidos son ficticios.

---

## Qué se puede hacer

- **Ver la conversación en vivo:** grafo de influencia, feed de publicaciones y respuestas, termómetro de posturas y métricas por ronda.
- **Intervenir durante la corrida:**
  - inyectar eventos externos;
  - controlar agentes: títere con guion, agenda oculta o fanático;
  - sembrar rumores y seguir su cascada;
  - implantar creencias o recuerdos.
- **Medir el efecto causal** con una **corrida gemela**: misma semilla, grafo y población, pero sin la intervención.
- **Reproducir cualquier corrida sin GPU** (Replay desde el log de eventos, 0 llamadas al LLM).
- **Obtener un informe final** con las métricas calculadas, gráficos y una narrativa redactada por el analista. El informe marca qué cifras son calculadas y cuáles redactadas.

## Resultados destacados

Medidos en una RTX 3060 Laptop de 6 GB. El detalle completo está en [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

| Qué | Resultado |
|---|---|
| Estabilidad del esquema | **0 fallos** en 10 corridas reales de 20 agentes × 5 rondas. Hubo 3 reintentos en 1.005 llamadas |
| Velocidad | Ronda de 20 agentes en **38,9 s** de media; 100 % en GPU, VRAM pico 4,6 GB |
| Evento externo en la ronda 3 | Llega al contexto del **100 %** de los turnos siguientes. A favor baja **23 pp**; la mayoría pasa a escéptico (**+26 pp**), no al extremo contrario |
| Rumor sembrado por un títere | Llega al **92 %** de la población y lo cree el **58 %**, con una cascada de 2 saltos |
| Agenda oculta | El 7B **se mantiene en su personaje**: una directiva incompatible con su identidad se cumple 0 de 4 veces |
| Juez de rumores | **98 %** de acierto en publicaciones etiquetadas a mano que no se usaron para ajustarlo |
| Reproducibilidad (5 corridas idénticas) | Las zonas a favor, centro y en contra varían ≤ 2,7 pp. **La división NEUTRAL/ESCEPTICO no es estable** (hasta 12,4 pp), así que los experimentos se miden por zonas ([ADR-008](docs/DECISIONES.md)) |

![Distribución de posturas por ronda en una corrida real (huelga_reparto)](docs/ejemplos/informe_huelga_reparto/posturas.png)

**Experimentos E1–E10** (batería completa: 152 corridas con `qwen2.5:7b`, exploratorias y con pocas semillas; detalle y amenazas a la validez en [BENCHMARKS.md](docs/BENCHMARKS.md#experimentos-m14) y [RESULTADOS.md](docs/experimentos/RESULTADOS.md)):

- **La regla de opinión importa (E1):** frente a la regla mínima (DeGroot), la regla completa conserva más dispersión (varianza final 0,235 vs. 0,057, p < 0,001; entropía p = 0,002) y más coherencia LLM–motor (0,847 vs. 0,603).
- **La credibilidad del emisor importa (E7):** un rumor desde un rol institucional llega al 98–100 % y mueve la opinión media +0,204 [+0,184, +0,216] (huelga_reparto) y −0,139 [−0,248, −0,071] (minera_valle) frente a su gemela; desde un actor de baja influencia no se propaga y su efecto no se distingue de 0.
- **Minoría comprometida (E8):** el % final a favor sube de forma gradual con los fanáticos (de 22 % con 0 a 55 % con 6 de 20 en huelga_reparto; de 18 % a 52 % en minera_valle), no se observa el vuelco del ~10 % (modelo teórico) ni el punto de inflexión del ~25 % (experimento con personas) citados en la literatura, pero con 2 corridas por nivel el diseño no puede descartarlos.
- **Corregir un rumor (E10):** solo la corrección tardía en huelga_reparto redujo la adopción de forma distinguible de 0 (+22 pp [+7, +32]); corregir antes no mostró ventaja.

![E7: trayectorias medias de posturas con el rumor de un emisor institucional o de baja influencia, frente a su gemela sin intervención (huelga_reparto)](docs/img/experimentos/e7_credibilidad_huelga_reparto-trayectorias.png)

## Inicio rápido

**Sin GPU: Replay de una corrida real incluida**

```bash
git clone https://github.com/Brax05/swarm-simulator.git && cd swarm-simulator
./iniciar.sh demo
# abre http://localhost:5173 → en la consola, pestaña Replay → marca la corrida de la lista → Reproducir
```

Solo necesita `git`, [uv](https://docs.astral.sh/uv/) y Node.js 22: ni GPU ni Ollama. El backend queda en `http://localhost:8000`; para comprobar que responde y que la corrida de ejemplo está cargada:

```bash
curl http://localhost:8000/api/salud
curl http://localhost:8000/api/simulaciones
```

No confundir con `http://localhost:5173/?demo`: es otra cosa, una animación con datos de ejemplo que funciona sin backend y no usa la corrida cargada por `./iniciar.sh demo`.

**Con GPU: simulación real**

```bash
ollama pull qwen2.5:7b
./iniciar.sh            # levanta Ollama con el perfil laptop-6gb, el backend y el frontend
# abre http://localhost:5173 → elige un escenario → Iniciar
```

También hay una CLI: `cd backend && uv run python -m app.cli simular --help`.

## Requisitos

| | Mínimo probado |
|---|---|
| GPU | NVIDIA con 6 GB de VRAM (RTX 3060 Laptop). Solo para la simulación real; la demo no la usa |
| Software | [uv](https://docs.astral.sh/uv/) y Node.js 22 (para todo, también la demo); [Ollama](https://ollama.com) solo para la simulación real (probado con 0.40.15) |
| Modelo | `qwen2.5:7b` (Q4_K_M, ~4,7 GB) |

Con otro hardware se usa otro **perfil** (`backend/perfiles/*.yaml`), sin tocar el código: otra GPU, varios servidores de la red local o un backend compatible con OpenAI, como vLLM. Ver [§11.6](docs/ARQUITECTURA.md#116-escalar-a-hardware-más-potente).

## Instalación en un PC nuevo (Linux)

Desde un equipo sin nada instalado:

```bash
# 1. Driver de NVIDIA: debe responder con la GPU y su VRAM
nvidia-smi

# 2. Herramientas
sudo apt install -y git curl
curl -LsSf https://astral.sh/uv/install.sh | sh         # uv (Python y dependencias del backend)
curl -fsSL https://ollama.com/install.sh | sh           # Ollama
# Node.js 22 o superior: https://nodejs.org/en/download (solo para la interfaz)

# 3. Repositorio, dependencias y modelo
git clone https://github.com/Brax05/swarm-simulator.git && cd swarm-simulator
(cd backend && uv sync)
ollama pull qwen2.5:7b

# 4. Ollama queda como servicio y arranca solo; detenlo para que iniciar.sh
#    y make bateria lo levanten con las variables del perfil
sudo systemctl stop ollama

# 5. Probar
./iniciar.sh
```

Para seguir la batería de experimentos en otro PC sin perder lo ya corrido, ver [docs/experimentos/CONTINUAR_EN_OTRO_PC.md](docs/experimentos/CONTINUAR_EN_OTRO_PC.md).

## La interfaz

Capturas de una corrida real con 12 agentes y 5 rondas, en la que un títere sembró en la ronda 2 un rumor ficticio contra la empresa minera.

**Grafo y termómetro.** Arriba, la distribución de posturas al cierre de la ronda y su historial. En el grafo, cada nodo es un agente: el color de relleno indica su estado frente al rumor y el borde, su postura. Las flechas naranjas muestran por dónde se propagó el rumor, y el anillo morado marca al agente controlado.

![Grafo de agentes con la cascada del rumor y el termómetro de posturas por ronda](frontend/docs/capturas/secciones/grafo-rumor.png)

**Panel de rumores.** Cuántos agentes ignoran, creen, difunden, dudan o rechazan el rumor en cada ronda, y la curva de adopción.

![Panel del rumor r1: estados por ronda y adopción de 58 %](frontend/docs/capturas/secciones/panel-rumores.png)

**Feed en vivo.** Las publicaciones y respuestas de cada agente a medida que el modelo las genera, con su rol, ronda y postura. Se puede filtrar por agente y por tipo de acción.

<img src="frontend/docs/capturas/secciones/feed.png" alt="Feed en vivo con publicaciones de los agentes" width="390"/>

**Métricas por ronda.** Entropía, varianza, bimodalidad y homogeneización del lenguaje, con una marca en cada ronda donde hubo una intervención.

![Gráficos de entropía, varianza, bimodalidad y homogeneización por ronda](frontend/docs/capturas/secciones/metricas.png)

**Informe final.** El código calcula las cifras y el analista (el mismo LLM) las redacta: síntesis, líderes, puntos de inflexión y limitaciones.

![Informe final con síntesis narrativa, líderes emergentes, puntos de inflexión y limitaciones](frontend/docs/capturas/secciones/informe.png)

**Consola de control.** Inicia una simulación, inyecta eventos externos durante la corrida, interviene agentes o reproduce una corrida guardada.

![Consola de control con la configuración de la simulación y el formulario de eventos externos](frontend/docs/capturas/secciones/consola.png)

## Arquitectura

```mermaid
flowchart LR
    subgraph FE["Frontend · React 19 + TypeScript"]
        G[Grafo] --- F[Feed] --- C[Consola e intervenciones] --- R[Replay]
    end
    subgraph BE["Backend · FastAPI + asyncio + Pydantic v2"]
        GB[Extracción → grafo] --> SE[Motor de rondas<br/>regla de opinión en código]
        SE --> DB[(SQLite<br/>log de eventos)]
        SE --> AN[Analista e informe]
    end
    LLM["Ollama · qwen2.5:7b<br/>JSON Schema por turno"]
    FE <-- "WebSocket · eventos con seq" --> BE
    BE -- "HTTP async" --> LLM
```

- **Salida estructurada en todo:** cada turno usa un JSON Schema generado para ese turno, con los autores que el agente leyó y los rumores a los que estuvo expuesto. Los números que el modelo no sabe respetar (persuasión, intensidad) se piden como niveles verbales.
- **Eventos inmutables con secuencia:** permiten Replay determinista, reconectar sin perder eventos y auditar cada intervención.
- **El LLM opina, el código decide:** la postura sale de la regla (§5.3), y la coherencia entre lo que el agente dice y lo que el motor calcula se mide en cada ronda.

Especificación completa en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md). Las decisiones de diseño y sus motivos están en [docs/DECISIONES.md](docs/DECISIONES.md).

## Calidad

- **Backend:** ~470 pruebas y cobertura del 98 %; Ruff, y mypy con todas las funciones tipadas. Las pruebas que usan el modelo real llevan la marca `gpu` y el CI no las corre.
- **Frontend:** TypeScript estricto y pruebas con Vitest. Los tipos del protocolo se generan desde los esquemas Pydantic (`make tipos`).
- `make verificar` corre lo mismo que el CI.

## Limitaciones

- Los agentes reproducen patrones del modelo de lenguaje, incluidos sus sesgos. Sus opiniones no representan a poblaciones reales.
- Los parámetros de la regla son elecciones de diseño, no valores calibrados con datos.
- Con el 7B, la confianza de muchos agentes queda cerca del umbral entre neutral y escéptico, y esa distinción varía entre corridas idénticas (ADR-008).
- El 7B casi no responde a otros agentes (≈ 7 % de las acciones) y apenas sigue agendas ocultas. Los experimentos de rumores usan títeres con guion por eso (ADR-007).
- Los experimentos de desinformación estudian una población **sintética**. No sirven para diseñar campañas reales, y los rumores se escriben solo sobre escenarios ficticios.

## Trabajo relacionado

- **Dinámica de opinión:** DeGroot (1974), Friedkin y Johnsen (1990), Deffuant et al. (2000) y Hegselmann y Krause (2002).
- **Agentes LLM:** Generative Agents (Park et al., 2023) y OASIS (CAMEL-AI).
- **Rumores:** el modelo de Daley y Kendall (1964).
- **Minorías comprometidas:** Xie et al. (2011) y Centola et al. (2018).

**En qué se diferencia:** corre 100 % en local en una GPU de consumo. La dinámica es verificable en código. Los efectos se miden contra corridas gemelas, con métricas definidas antes de implementar.

## Licencia

[MIT](LICENSE) · Brandon Muñoz
