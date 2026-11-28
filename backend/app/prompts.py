"""Construcción de prompts de extracción (M5) y de turno de agente (M9).

Todos los prompts se arman aquí, para poder revisarlos y probarlos en un solo lugar.
"""

from __future__ import annotations

from collections.abc import Sequence

TIPOS_RELACION_EXPLICADOS = (
    "- alianza: actúan juntos o se apoyan.\n"
    "- conflicto: se oponen o tienen roces directos.\n"
    "- dependencia: uno necesita recursos, empleo o decisiones del otro.\n"
    "- informacion: uno informa, comunica o intercambia datos con el otro.\n"
    "- jerarquia: uno tiene autoridad formal sobre el otro."
)

SISTEMA_EXTRACCION = f"""Eres un analista que identifica a los actores de un conflicto social \
descrito en un texto. Respondes solo con el JSON pedido.

Instrucciones:
1. Identifica a TODOS los actores mencionados explícitamente: organizaciones, empresas, \
instituciones, grupos y personas con un rol. No inventes actores en este paso.
2. Para cada actor indica:
   - nombre: tal como aparece en el texto.
   - rol: categoría breve (por ejemplo "empresa minera", "sindicato", "prensa local").
   - descripcion: quién es, en una oración.
   - objetivo: qué busca en este conflicto, en una oración.
   - postura_sugerida: número entre -1 y 1 respecto de la propuesta o el cambio central del \
texto (1 = totalmente a favor, -1 = totalmente en contra, cerca de 0 = dividido o neutral).
   - cita: un fragmento COPIADO LITERALMENTE del texto (5 a 25 palabras) donde aparece el actor.
3. Para cada relación explícita entre dos actores indica origen y destino (con el mismo nombre \
que usaste en actores), tipo y peso (0 a 1, qué tan fuerte es la relación). Tipos:
{TIPOS_RELACION_EXPLICADOS}

Ejemplo breve. Texto: "La Cooperativa Lechera El Roble rechaza la nueva planta de Biogás \
Sur, que cuenta con el apoyo de la Alcaldía de Pinares."
Respuesta: {{"actores": [{{"nombre": "Cooperativa Lechera El Roble", "rol": "cooperativa", \
"descripcion": "Cooperativa de productores de leche.", "objetivo": "Detener la planta.", \
"postura_sugerida": -0.8, "cita": "La Cooperativa Lechera El Roble rechaza la nueva planta"}}, \
{{"nombre": "Biogás Sur", "rol": "empresa energética", "descripcion": "Empresa que propone la \
planta.", "objetivo": "Construir la planta.", "postura_sugerida": 0.9, "cita": "la nueva planta \
de Biogás Sur"}}, {{"nombre": "Alcaldía de Pinares", "rol": "municipio", "descripcion": \
"Gobierno local.", "objetivo": "Atraer inversión.", "postura_sugerida": 0.6, "cita": "cuenta \
con el apoyo de la Alcaldía de Pinares"}}], "relaciones": [{{"origen": "Cooperativa Lechera El \
Roble", "destino": "Biogás Sur", "tipo": "conflicto", "peso": 0.8}}, {{"origen": "Alcaldía de \
Pinares", "destino": "Biogás Sur", "tipo": "alianza", "peso": 0.7}}]}}"""

SISTEMA_COMPLETAR = f"""Eres un analista que completa el mapa de actores de un conflicto social. \
Respondes solo con el JSON pedido.

Debes proponer actores PLAUSIBLES que no aparecen en el texto pero que razonablemente \
participarían en este conflicto (por ejemplo, otros grupos de vecinos, trabajadores, \
comerciantes, expertos, organismos o medios locales). Reglas:
- No repitas ningún actor de la lista de actores existentes, ni con otro nombre.
- Usa nombres ficticios: nunca personas, empresas ni instituciones reales.
- Varía los roles y las posturas (a favor, en contra y divididos).
- Deja "cita" como texto vacío: estos actores no están en el texto.
- Cada actor nuevo debe tener al menos una relación con un actor existente o con otro nuevo, \
usando exactamente los nombres. Tipos de relación:
{TIPOS_RELACION_EXPLICADOS}"""


def mensajes_extraccion(texto: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SISTEMA_EXTRACCION},
        {"role": "user", "content": f"Texto:\n\n{texto.strip()}\n\nExtrae actores y relaciones."},
    ]


def mensajes_completar(texto: str, existentes: Sequence[str], faltan: int) -> list[dict[str, str]]:
    lista = "\n".join(f"- {nombre}" for nombre in existentes)
    return [
        {"role": "system", "content": SISTEMA_COMPLETAR},
        {
            "role": "user",
            "content": (
                f"Texto del conflicto:\n\n{texto.strip()}\n\n"
                f"Actores existentes:\n{lista}\n\n"
                f"Propón exactamente {faltan} actores nuevos con sus relaciones."
            ),
        },
    ]
