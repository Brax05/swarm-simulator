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

**Fecha:** pendiente · **Estado:** propuesta · **Módulo:** M3

Se completa al terminar M3 con el modelo, el paralelismo y el contexto elegidos para el perfil `laptop-6gb`.
