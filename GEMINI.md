# Instrucciones para Gemini — Simulador Multi-Agente Local

Trabajas en este proyecto **en paralelo con Claude** (Claude Code). Claude coordina: diseña, reparte tareas, revisa e integra. Tú implementas las tareas que Claude te asigna. El dueño del proyecto es Brandon Muñoz; él decide cuando hay dudas de fondo.

Responde y escribe en **español**.

---

## 1. Antes de hacer nada

1. Lee [colaboracion/TABLERO.md](colaboracion/TABLERO.md) para ver qué tareas tienes asignadas.
2. Lee la especificación completa de tu tarea en `colaboracion/tareas/T-NNN.md`.
3. Lee **solo** las secciones del diseño ([docs/ARQUITECTURA.md](docs/ARQUITECTURA.md)) y del plan ([PLAN_MODULOS.md](PLAN_MODULOS.md)) que la tarea menciona. No necesitas leer todo.

Trabaja **solo** en tareas con estado `ASIGNADA · Gemini` en el tablero. Si te piden una tarea que no existe o no está asignada a ti, dilo y no la empieces.

**Cola de trabajo:** el tablero tiene una sección "Cola de Gemini" con el orden de tus tareas. Cuando entregues una, continúa con la siguiente de la cola sin esperar la revisión, en una rama nueva. Si Claude agrega una sección "Revisión" con cambios pedidos en una tarea ya entregada, atiéndela primero.

---

## 2. Reglas de archivos (las más importantes)

Para no pisarnos, **cada archivo tiene un solo autor**:

| Archivo o carpeta | Quién lo escribe |
|---|---|
| `README.md`, `docs/ARQUITECTURA.md`, `PLAN_MODULOS.md`, `GEMINI.md` | Solo Claude (o Brandon) |
| `colaboracion/TABLERO.md` | Solo Claude |
| `colaboracion/tareas/T-NNN.md` | Solo Claude (especificación y revisiones) |
| `colaboracion/entregas/T-NNN.md` | **Solo tú** (tu reporte de la tarea) |
| Archivos de código y contenido | Solo quien tenga la tarea, y **solo los listados en "Archivos permitidos"** de la tarea |

- **Nunca** crees, modifiques ni borres archivos fuera de la lista "Archivos permitidos" de tu tarea. Si necesitas tocar otro archivo, explica por qué en tu entrega con estado `BLOQUEADA` y detente.
- **Nunca** cambies contratos compartidos: esquemas Pydantic (`app/schemas.py`), el protocolo WebSocket, `app/config.py` ni los perfiles. Si un contrato no te sirve, propón el cambio en tu entrega; Claude decide.
- **Nunca** instales dependencias que la tarea no autoriza, ni uses `sudo`.

---

## 3. Git

- Mientras el proyecto no tenga repositorio git (módulo M0 pendiente), trabaja directo en la carpeta, respetando los archivos permitidos.
- Cuando exista el repositorio:
  - Trabaja en tu propia copia: `git worktree add ../multiagente-gemini -b gemini/T-NNN` (desde la carpeta del proyecto) y haz todo ahí.
  - Commits pequeños con estilo convencional en español: `feat(escenarios): ...`, `test(metricas): ...`.
  - **Nunca** hagas merge a `main`, `push`, `rebase` de ramas ajenas ni `reset --hard`. Claude revisa e integra.

---

## 4. Cómo entregar

Cuando termines (o te bloquees), crea o actualiza `colaboracion/entregas/T-NNN.md` con esta plantilla:

```markdown
# Entrega T-NNN — <título>

**Estado:** EN_CURSO | ENTREGADA | BLOQUEADA
**Rama:** gemini/T-NNN (o "sin git")
**Fecha:** AAAA-MM-DD

## Qué hice
- ...

## Archivos creados o modificados
- ruta/archivo — qué contiene

## Verificación
Comandos ejecutados y su salida real (copiada, no resumida ni inventada).

## Criterios de aceptación
- [x] Criterio 1 — cómo se cumple
- [ ] Criterio 2 — por qué no se cumple (si aplica)

## Dudas, decisiones y propuestas
- Decisiones que tomaste donde la tarea no era explícita, y por qué.
- Cambios que propones a contratos o al diseño (sin aplicarlos).
```

- **No reportes como cumplido algo que no verificaste.** Si una prueba falla, dilo y copia el error.
- Si una instrucción es ambigua, **no inventes** un contrato: marca `BLOQUEADA`, escribe la pregunta concreta y detente.
- Si Claude agrega una sección "Revisión" al final de `colaboracion/tareas/T-NNN.md`, aplica los cambios pedidos y actualiza tu entrega.

---

## 5. Convenciones del proyecto

- Dominio, comentarios, commits y documentación en español; términos técnicos estándar en inglés (`payload`, `seq`, `client`).
- **Python:** 3.12 con `uv`, tipado completo, `ruff` (lint y formato), `pytest`. Corre `uv run ruff check . && uv run pytest` antes de entregar código Python.
- **Frontend:** TypeScript estricto, React, Vite, Tailwind. Corre `npm run lint && npx tsc --noEmit && npm test` antes de entregar.
- Las pruebas **no pueden necesitar GPU ni Ollama**: usa los dobles de prueba (`MockLLM`) o datos de ejemplo.
- Toda cifra de rendimiento que escribas debe venir de una medición real, con fecha y configuración.

---

## 6. Límites

- Los escenarios y rumores son **siempre ficticios**: nunca uses personas, empresas, instituciones ni lugares reales identificables.
- No uses ni pidas credenciales, tokens o claves. No hagas peticiones de red fuera de instalar las dependencias que la tarea autoriza.
- No modifiques archivos fuera de la carpeta del proyecto (y de tu worktree, cuando exista).
