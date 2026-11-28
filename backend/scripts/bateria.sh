#!/usr/bin/env bash
# Batería de experimentos de M14 (E1–E10): la levanta o la retoma donde quedó.
#
#   make bateria            (o backend/scripts/bateria.sh)
#
# - Si Ollama no está corriendo, lo inicia con las variables del perfil de hardware
#   (SIM_PERFIL, laptop-6gb por defecto): paralelo 2, caché KV q8_0, flash attention.
# - Corre en segundo plano: sigue aunque cierres la terminal. Después de un reinicio del PC,
#   basta con volver a ejecutarlo; el runner salta las corridas ya guardadas.
# - Registro en backend/data/bateria.log. Avance: make progreso.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PERFIL="${SIM_PERFIL:-laptop-6gb}"
DATOS="$RAIZ/backend/data"
mkdir -p "$DATOS"

corriendo() { ps -eo args | grep -q "[s]cripts\.experimentos"; }

if [ "${1:-}" = "--correr" ]; then
    # Proceso en segundo plano: un experimento tras otro, en el orden de scripts/progreso.py.
    set +e
    cd "$RAIZ/backend"
    ORDEN="$(uv run python -c 'from scripts.progreso import ORDEN; print(*ORDEN)')"
    for e in $ORDEN; do
        echo "=== $(date '+%F %T') · $e"
        SIM_PERFIL="$PERFIL" uv run python -m scripts.experimentos "../experimentos/$e.yaml" \
            || echo "✘ $e terminó con error (sigo con el siguiente)"
        uv run python -m scripts.analizar_experimentos >/dev/null 2>&1
    done
    echo "=== $(date '+%F %T') · batería terminada"
    exit 0
fi

if corriendo; then
    echo "La batería ya está corriendo. Mira el avance con: make progreso"
    exit 0
fi

if curl -s --max-time 2 http://localhost:11434/api/version >/dev/null; then
    echo "• Ollama ya está corriendo: se usa tal cual (para el perfil $PERFIL debe tener sus variables)."
else
    echo "• Iniciando Ollama con la configuración del perfil $PERFIL…"
    LEER_PERFIL='
import sys
from app.config import cargar_perfil
print("\n".join(f"export {k}={v}" for k, v in cargar_perfil(sys.argv[1]).entorno_servidor.items()))
'
    eval "$(cd "$RAIZ/backend" && uv run python -c "$LEER_PERFIL" "$PERFIL")"
    setsid nohup ollama serve >>"$DATOS/ollama.log" 2>&1 </dev/null &
    for _ in $(seq 1 60); do
        curl -s --max-time 1 http://localhost:11434/api/version >/dev/null && break
        sleep 0.5
    done
    curl -s --max-time 2 http://localhost:11434/api/version >/dev/null \
        || { echo "✘ Ollama no respondió; revisa $DATOS/ollama.log" >&2; exit 1; }
fi

setsid nohup "$0" --correr >>"$DATOS/bateria.log" 2>&1 </dev/null &
echo "✔ Batería en marcha en segundo plano (sigue aunque cierres la terminal)."
echo "  Avance: make progreso · registro: backend/data/bateria.log"
