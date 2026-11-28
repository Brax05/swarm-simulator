#!/usr/bin/env bash
# Inicio rápido del simulador multi-agente.
#
#   ./iniciar.sh          simulación real: GPU + Ollama con el perfil de hardware (SIM_PERFIL)
#   ./iniciar.sh demo     sin GPU: carga una corrida real incluida para verla con Replay
#
# Levanta el backend (http://localhost:8000) y el frontend (http://localhost:5173).
# Ctrl+C detiene todo lo que este script inició.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODO="${1:-real}"
PERFIL="${SIM_PERFIL:-laptop-6gb}"
DEMO_JSONL="$RAIZ/frontend/src/pruebas/fixtures/corrida_real_rumor.jsonl"
PIDS=()

falta() { echo "✘ $1" >&2; exit 1; }
nota() { echo "• $1"; }
limpiar() {
    # Cada proceso y sus hijos (npm y uv lanzan procesos propios que no siempre heredan la señal).
    for pid in "${PIDS[@]}"; do
        pkill -TERM -P "$pid" 2>/dev/null || true
        kill "$pid" 2>/dev/null || true
    done
}
trap limpiar EXIT INT TERM

[ "$MODO" = "real" ] || [ "$MODO" = "demo" ] || falta "Modo desconocido: $MODO (usa: real o demo)"
command -v uv >/dev/null || falta "Falta uv: https://docs.astral.sh/uv/getting-started/installation/"
command -v npm >/dev/null || falta "Falta Node.js 22 o superior (npm)"

nota "Instalando dependencias (solo la primera vez tarda)…"
(cd "$RAIZ/backend" && uv sync -q)
[ -d "$RAIZ/frontend/node_modules" ] || (cd "$RAIZ/frontend" && npm ci --no-audit --no-fund >/dev/null)

if [ "$MODO" = "demo" ]; then
    export SIM_MOCK=1
    export SIM_DB_PATH="$RAIZ/backend/data/demo.db"
    nota "Modo demo: sin GPU. Se carga una corrida real con un rumor sembrado por un títere."
    (cd "$RAIZ/backend" && uv run python -m app.cli importar "$DEMO_JSONL" >/dev/null 2>&1) || true
else
    command -v ollama >/dev/null || falta "Falta Ollama: https://ollama.com/download"
    command -v nvidia-smi >/dev/null || nota "No encontré nvidia-smi: sin GPU NVIDIA la simulación será muy lenta."
    # Modelos y variables del servidor salen del perfil de hardware (backend/perfiles/$PERFIL.yaml).
    LEER_PERFIL='
import sys
from app.config import cargar_perfil
p = cargar_perfil(sys.argv[1])
if sys.argv[2] == "modelos":
    print("\n".join(sorted(set(p.modelos.model_dump().values()))))
else:
    print("\n".join(f"export {k}={v}" for k, v in p.entorno_servidor.items()))
'
    MODELOS="$(cd "$RAIZ/backend" && uv run python -c "$LEER_PERFIL" "$PERFIL" modelos)"
    for modelo in $MODELOS; do
        ollama list 2>/dev/null | grep -q "^$modelo" || falta "Falta el modelo $modelo: ollama pull $modelo"
    done
    if curl -s --max-time 2 http://localhost:11434/api/version >/dev/null; then
        nota "Ollama ya está corriendo: se usa tal cual (para el perfil $PERFIL, reinícialo con sus variables)."
    else
        nota "Iniciando Ollama con la configuración del perfil $PERFIL…"
        eval "$(cd "$RAIZ/backend" && uv run python -c "$LEER_PERFIL" "$PERFIL" entorno)"
        mkdir -p "$RAIZ/backend/data"
        ollama serve >"$RAIZ/backend/data/ollama.log" 2>&1 &
        PIDS+=($!)
        for _ in $(seq 1 30); do curl -s http://localhost:11434/api/version >/dev/null && break; sleep 0.5; done
    fi
fi

mkdir -p "$RAIZ/backend/data"
nota "Backend en http://localhost:8000"
(cd "$RAIZ/backend" && SIM_PERFIL="$PERFIL" exec uv run uvicorn app.main:app --port 8000 \
    >"$RAIZ/backend/data/backend.log" 2>&1) &
PIDS+=($!)
nota "Frontend en http://localhost:5173"
(cd "$RAIZ/frontend" && exec ./node_modules/.bin/vite --port 5173 \
    >"$RAIZ/backend/data/frontend.log" 2>&1) &
PIDS+=($!)

echo
if [ "$MODO" = "demo" ]; then
    echo "Abre http://localhost:5173, pestaña Replay de la consola, y reproduce la corrida."
    echo "Para ver la interfaz con datos de ejemplo animados: http://localhost:5173/?demo"
else
    echo "Abre http://localhost:5173 e inicia una simulación desde la consola."
fi
echo "Registros en backend/data/*.log. Ctrl+C para detener."
wait
