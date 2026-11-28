#!/usr/bin/env bash
# Backend para las pruebas e2e: modo mock (sin GPU ni LLM), base de datos propia con la corrida
# real de ejemplo importada, en el puerto que indique E2E_PUERTO_BACKEND (8010 por defecto).
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export SIM_MOCK=1
export SIM_DB_PATH="$RAIZ/backend/data/e2e.db"
rm -f "$SIM_DB_PATH" "$SIM_DB_PATH-wal" "$SIM_DB_PATH-shm"
mkdir -p "$RAIZ/backend/data"
cd "$RAIZ/backend"
uv run python -m app.cli importar "$RAIZ/frontend/src/pruebas/fixtures/corrida_real_rumor.jsonl" >/dev/null
exec uv run uvicorn app.main:app --port "${E2E_PUERTO_BACKEND:-8010}"
