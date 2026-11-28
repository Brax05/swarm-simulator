# Atajos del simulador. Todos se ejecutan desde la raíz del repositorio.
.PHONY: iniciar demo pruebas verificar tipos experimentos analizar

iniciar:            ## Simulación real (GPU + Ollama)
	./iniciar.sh

demo:               ## Sin GPU: Replay de una corrida real incluida
	./iniciar.sh demo

pruebas:            ## Pruebas del backend y del frontend
	cd backend && uv run pytest -q
	cd frontend && npm test

verificar:          ## Lo mismo que el CI: formato, tipos, lint y pruebas
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app tests scripts && uv run pytest -q
	cd frontend && npm run lint && npm run typecheck && npm test && npm run build

tipos:              ## Regenera el esquema del protocolo y los tipos TypeScript
	cd backend && uv run python -m scripts.export_schema
	cd frontend && npm run gen:tipos

experimentos:       ## Regenera los YAML de los experimentos de intervención (E6–E10)
	cd backend && uv run python -m scripts.generar_experimentos

analizar:           ## Analiza los resultados de los experimentos (docs/experimentos/RESULTADOS.md)
	cd backend && uv run python -m scripts.analizar_experimentos
