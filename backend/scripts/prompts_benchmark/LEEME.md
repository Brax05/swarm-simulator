# Prompts representativos para el benchmark (M3)

Estos tres archivos simulan la carga real de entrada que el motor de simulación enviará al LLM en distintas etapas de una corrida sobre el escenario `minera_valle`, manteniendo el mismo agente (`a04`, Junta Vecinal de Villa Alborada) y el mismo mensaje `system`:

- `turno_inicio.json` (ronda 1): contexto base sin memoria previa ni mensajes de vecinos (~600–800 tokens).
- `turno_medio.json` (ronda 3): memoria reciente de 3 acciones y 5 mensajes de vecinos (~1100–1400 tokens).
- `turno_final.json` (ronda 5): evento externo activo, resumen comprimido más 6 acciones literales y 5 mensajes de vecinos, incluido uno dirigido al agente (~1700–2000 tokens).

El campo `tokens_estimados` se calculó con la misma regla del presupuesto de contexto del motor (`app/prompts_turno.py`): suma total de caracteres de `messages[*].content` dividida por `3.5` y redondeada al entero más cercano.
