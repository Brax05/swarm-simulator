# Tablero de tareas — Claude + Gemini

Lo mantiene **solo Claude**. Gemini comunica su avance en `entregas/T-NNN.md`, y Claude actualiza este tablero al revisar.

**Estados:** `PENDIENTE` (aún no asignada) · `ASIGNADA · Gemini` / `ASIGNADA · Claude` · `EN REVISIÓN` (Gemini entregó, Claude revisa) · `CAMBIOS` (hay una sección "Revisión" en la tarea) · `BLOQUEADA` · `✅ INTEGRADA`

---

## Flujo de trabajo

```mermaid
flowchart LR
    A[Claude escribe<br/>tareas/T-NNN.md] --> B[Brandon abre Gemini:<br/>'Realiza la tarea T-NNN']
    B --> C[Gemini implementa y<br/>escribe entregas/T-NNN.md]
    C --> D[Brandon avisa a Claude:<br/>'Gemini entregó T-NNN']
    D --> E{Claude revisa}
    E -- cambios --> F[Claude agrega 'Revisión'<br/>en tareas/T-NNN.md] --> B
    E -- aprobada --> G[Claude integra<br/>y marca ✅]
```

Mientras Gemini trabaja en su tarea, Claude avanza en paralelo con los módulos que tiene asignados.

---

## Tareas activas

| ID | Tarea | Módulo | Responsable | Depende de | Estado |
|---|---|---|---|---|---|
| T-001 | Escenarios ficticios + actores esperados | M5 | Gemini | — | `✅ INTEGRADA` |
| T-002 | Prompts representativos para el benchmark | M3 | Gemini | T-001 | `✅ INTEGRADA` |
| T-003 | Stopwords en español + textos de prueba para métricas y rumores | M8, M9B | Gemini | T-001 | `✅ INTEGRADA` |
| T-004 | Esqueleto del frontend (Vite + React + TS + Tailwind) | M12 | Gemini | M0 ✅ | `✅ INTEGRADA` |
| T-005 | Persistencia y bus de eventos (es el módulo M7) | M7 | Gemini | M1 ✅ | `✅ INTEGRADA` |
| T-006 | Componentes de visualización: grafo, feed y termómetro (M13, parte 1) | M13 | Gemini | T-004 ✅, tipos ✅ | `✅ INTEGRADA` |
| T-007 | Piezas puras del motor: memoria y selección de mensajes (M9) | M9 | Gemini | M1 ✅ | `✅ INTEGRADA` |
| T-008 | Constructor de prompts de turno con presupuesto de tokens (M9) | M9 | Gemini | M1 ✅, T-002 ✅ | `✅ INTEGRADA` |
| T-009 | CI del frontend y control de esquemas al día | M12 | Gemini | T-004 ✅ | `✅ INTEGRADA` |
| T-010 | Consola de control, panel de métricas e informe final (M13, parte 2) | M13 | Gemini | T-006 | `✅ INTEGRADA` |
| T-011 | Estado de la simulación, hook del WebSocket y conexión con el backend (M12, resto) | M12 | Gemini | M10 ✅, T-009 ✅ | `✅ INTEGRADA` |
| T-012 | Exportación del informe: JSON y gráficos (M11, parte 2) | M11 | Gemini | M11 parte 1 ✅ | `✅ INTEGRADA` |
| T-013 | Runner de experimentos y exportación a CSV (M14, infraestructura) | M14 | Claude | M9 ✅, M9B, M11 | `APROBADA ✅` |
| T-014 | Interfaz conectada al backend real, intervenciones y rumores (M12 cierre + M13 parte 3) | M12, M13 | Claude | T-006 ✅, T-010 ✅, T-011 ✅ | `APROBADA ✅` |
| — | M0 · Entorno y esqueleto del repositorio | M0 | Claude | — | `✅ INTEGRADA` |
| — | M1 · Configuración, perfiles de hardware y esquemas | M1 | Claude | M0 | `✅ INTEGRADA` |
| — | M2 · Cliente LLM (multi-endpoint) y MockLLM | M2 | Claude | M1 | `✅ INTEGRADA` |
| — | M3 · Benchmark de hardware | M3 | Claude | M2, T-002 | `✅ INTEGRADA` (ADR-002) |
| — | M4 · Regla de opinión | M4 | Claude | M1 | `✅ INTEGRADA` |
| — | M5 · Graph Builder | M5 | Claude | M2, M3 | `✅ INTEGRADA` (CA-01 real, ADR-006) |
| — | M6 · Agent Factory | M6 | Claude | M4, M5 | `✅ INTEGRADA` |
| — | M8 · Métricas por ronda | M8 | Claude | M4 | `✅ INTEGRADA` |
| — | M9 · Motor de simulación + CLI | M9 | Claude | M2, M4–M8, T-007, T-008 | `✅ INTEGRADA` (CA-02 y CA-04 cumplidos) |
| — | M10 · API WebSocket, Replay y reconexión | M10 | Claude | M7, M9 | `✅ INTEGRADA` |
| — | M9B · Intervenciones, rumores y corrida gemela | M9B | Claude | M9 | `✅ INTEGRADA` (validación real, juez 98 %, ADR-007) |
| — | M11 · Analista e informe final | M11 | Claude | M9 | `✅ INTEGRADA` (CA-08) |

## Cola de Gemini

Trabaja las tareas en este orden. **Al entregar una, sigue con la siguiente sin esperar la revisión**, cada una en su propia rama (desde `main`, salvo que la tarea diga otra cosa). Si Claude pide cambios en una tarea ya entregada, atiéndelos antes de seguir con la cola.

Sin tareas por ahora: Gemini se quedó sin tokens y Claude tomó T-013 y T-014. Cuando vuelva, Claude le asignará tareas nuevas en esta cola.

T-006 (revisada), T-010, T-011 y T-012 están entregadas: Claude las revisa ahora. Si alguna necesita cambios, aparecerá una sección "Revisión" en su archivo de tarea y pasará a ser la primera de la cola.

T-007 y T-008 quedaron integradas sin cambios.

Historial del orden anterior: T-001 → T-002 → T-003 → T-004 → T-005 (todas integradas).

**Sobre git (desde 2026-11-28 el proyecto ya tiene repositorio):**

- **T-001, T-002 y T-003** se empezaron antes de que existiera git: termínalas **en la carpeta principal**, sin hacer commits. Claude las revisa y las integra.
- **Desde T-004 en adelante**, trabaja en tu propio worktree, como indica [GEMINI.md](../GEMINI.md) §3:
  `git worktree add ../multiagente-gemini -b gemini/T-004 main`

---

## Reparto propuesto por módulo

Es una propuesta que se ajusta según cómo resulten las primeras tareas. El criterio: **Claude** se queda con el núcleo científico y los contratos (regla de opinión, motor, protocolo, intervenciones); **Gemini** toma piezas bien delimitadas, con especificación cerrada y verificables por separado.

| Módulo | Responsable principal | Apoyo de Gemini |
|---|---|---|
| M0 Entorno | Claude | — |
| M1 Configuración y esquemas | Claude | — |
| M2 Cliente LLM | Claude | — |
| M3 Benchmark | Claude | T-002 (prompts de carga) |
| M4 Regla de opinión | Claude | — |
| M5 Graph Builder | Claude | T-001 (escenarios y actores esperados) |
| M6 Agent Factory | Claude | — |
| M7 Persistencia y bus | **Gemini** | Claude revisa (especificación cerrada en el plan) |
| M8 Métricas | Claude | T-003 (stopwords y textos de prueba) |
| M9 Motor de simulación | Claude | — |
| M9B Intervenciones | Claude | Archivos YAML de experimentos, fixtures de rumores |
| M10 API WebSocket | Claude | — |
| M11 Analista e informe | Claude | — |
| M12 Frontend base | Claude (tipos, estado, hook WebSocket) | T-004 (esqueleto, layout, tema) |
| M13 Frontend visualización | **Gemini** (componentes) | Claude entrega eventos de ejemplo y revisa |
| M14 Experimentos | Claude | Configuración YAML de experimentos |
| M15 Documentación | Gemini (borradores) + Brandon (GIF) | Claude revisa y cierra |
| M16 Escalado | Claude | `OpenAICompatCliente` podría ser de Gemini |

---

## Historial

| Fecha | Evento |
|---|---|
| 2026-11-28 | Se crea el tablero. T-001, T-002 y T-003 asignadas a Gemini; T-004 bloqueada hasta M0 |
| 2026-11-28 | M0 integrado en `main` (commit 961a49a). T-004 desbloqueada. Claude empieza M1 |
| 2026-11-28 | M1 integrado (c4ad69e): esquema de decisión por turno y persuasión en niveles (ADR-004/005). T-001 aprobada e integrada (194f1f3). T-002 con un cambio pedido por el nuevo formato |
| 2026-11-28 | T-003 aprobada e integrada. Su análisis de paráfrasis cambió el prefiltro de rumores de M9B |
| 2026-11-28 | M2 integrado (6390b2d). T-002 aprobada tras su revisión e integrada; Gemini trabaja T-004 en su worktree |
| 2026-11-28 | T-004 aprobada e integrada (frontend base: Vite, React 19, TS estricto, Tailwind 4). Gemini sin tareas pendientes; Claude en M3 (benchmark en curso) |
| 2026-11-28 | T-005 (módulo M7 completo) asignada a Gemini |
| 2026-11-28 | M4 y M8 integrados. T-005 (M7) aprobada e integrada, con una corrección de rollback. M5 y M6 programados, a la espera de la prueba real cuando termine el benchmark |
| 2026-11-28 | Tipos TypeScript del protocolo en main (adelanto de M12). T-006 asignada a Gemini |
| 2026-11-28 | Cola de Gemini ampliada: T-007, T-008 (piezas del motor M9), T-009 (CI) y T-010 (resto de M13) |
| 2026-11-28 | T-006 revisada: código y pruebas aprobados; cambios visuales pedidos en el grafo (zoom, altura, colisión de etiquetas) |
| 2026-11-28 | M3 integrado: agentes y juez en qwen2.5:3b, extracción y analista en 7B (ADR-002). M5, M6, M9 (motor) y M10 integrados; ADR-006 (postura verbal y cuotas) tras el gate de M6 |
| 2026-11-28 | T-007 y T-008 aprobadas e integradas sin cambios; conectadas al motor en `app/componentes.py`. CLI de M9 lista. Primera simulación real 20×5: 0 fallos de esquema, ~23 s por ronda |
| 2026-11-28 | T-009 aprobada e integrada (CI de frontend; Claude agregó `scripts/` a mypy). T-011 asignada: estado y hook del WebSocket, con una fixture de la primera corrida real. `src/estado/` y `src/hooks/` pasan a Gemini |
| 2026-11-28 | Agentes en qwen2.5:7b (ADR-002 revisada). M9B y M11 (parte 1) listos en la rama de Claude, a la espera de la compuerta de M9. T-012 asignada |
| 2026-11-28 | **M9 ✅**: CA-02 (10 corridas reales, 0 fallos de esquema, 0,3 % de reintentos) y CA-04 (evento en el 100 % de la ronda 4). M9B y M11 parte 1 fusionados en `main`. T-012 desbloqueada |
| 2026-11-28 | Claude ajustó `app/prompts_turno.py` (de T-008): la instrucción explica cuándo usar RESPONDER (medido: respuestas 3 % → 7 % sin perder coherencia). `tests/conftest.py` impide que una prueba sin la marca `gpu` use el LLM real |
| 2026-11-28 | Gemini entregó la revisión de T-006, T-010, T-011 y T-012 (en revisión). T-013 (runner de experimentos de M14) asignada |
| 2026-11-28 | T-012 aprobada. T-011 con cambios: el reducer no avanza `ultimoSeq` con los eventos nuevos de M9B y entraría en un ciclo de RESUME. Nueva fixture real con rumor |
| 2026-11-28 | T-006 (revisada), T-010 y T-012 aprobadas e integradas. Corregido en `main` un choque de nombres en los tipos (`AccionGuionada`) que rompía la compilación del frontend |
| 2026-11-28 | **M9B ✅**: validación real de cada intervención, juez de rumores validado a mano (98 %), adherencia baja a la agenda oculta → el títere es el difusor de los experimentos (ADR-007) |
| 2026-11-28 | **M11 ✅**: exportación desde la CLI y narrativa revisada a mano en 3 corridas reales (0 contradicciones tras ajustar el resumen del analista) |
| 2026-11-28 | M14: definiciones de E1–E10 (E6–E10 generadas por script, con títeres y rumores por escenario), análisis estadístico listo. Selectores `institucional` y `menos_influyente`; verificador guionado que desmiente. Falta el runner (T-013) |
| 2026-11-28 | T-011 revisada aprobada e integrada (44 pruebas de frontend). T-014 asignada: interfaz conectada al backend, intervenciones y rumores |
| 2026-11-28 | M15 (parcial): `./iniciar.sh`, `make demo` (Replay de una corrida real sin GPU) y `cli importar`. Claude agregó `Repositorio.importar_eventos` en `app/database.py` (de T-005) |
| 2026-11-28 | Gemini sin tokens: Claude toma T-013 (runner) y T-014 (interfaz conectada) |
| 2026-11-28 | T-013 y T-014 terminadas por Claude. **M12 ✅**. E4 medido: CA-06 no se cumple por el vaivén NEUTRAL/ESCEPTICO; las zonas son estables → ADR-008, los experimentos se miden por zonas |
| 2026-11-28 | **M13 ✅**: CA-04 desde la interfaz (evento en la ronda 3 → 20/20 turnos de la ronda 4, A favor 35 % → 10 %) y e2e con Playwright en CI. Corregidos la ronda de la barra y el seguimiento del feed. M15: README de portada con GIF y especificación en `docs/ARQUITECTURA.md`. Batería de M14 (E1–E10) lanzada |
