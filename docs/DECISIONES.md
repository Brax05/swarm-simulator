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

## ADR-002 — Configuración elegida por el benchmark

**Fecha:** pendiente · **Estado:** propuesta · **Módulo:** M3

Se completa al terminar M3 con el modelo, el paralelismo y el contexto elegidos para el perfil `laptop-6gb`.
