# Atajos del simulador. Todos se ejecutan desde la raíz del repositorio.
.PHONY: iniciar demo pruebas e2e verificar tipos experimentos analizar bateria progreso

iniciar:            ## Simulación real (GPU + Ollama)
	./iniciar.sh

demo:               ## Sin GPU: Replay de una corrida real incluida
	./iniciar.sh demo

pruebas:            ## Pruebas del backend y del frontend
	cd backend && uv run pytest -q
	cd frontend && npm test

e2e:                ## Pruebas e2e en Chromium (Replay y simulación con LLM simulado, sin GPU)
	cd frontend && npm run e2e

verificar:          ## Lo mismo que el CI: formato, tipos, lint y pruebas
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app tests scripts && uv run pytest -q
	cd frontend && npm run lint && npm run typecheck && npm test && npm run build && npm run e2e

tipos:              ## Regenera el esquema del protocolo y los tipos TypeScript
	cd backend && uv run python -m scripts.export_schema
	cd frontend && npm run gen:tipos

experimentos:       ## Regenera los YAML de los experimentos de intervención (E6–E10)
	cd backend && uv run python -m scripts.generar_experimentos

analizar:           ## Analiza los resultados de los experimentos (docs/experimentos/RESULTADOS.md)
	cd backend && uv run python -m scripts.analizar_experimentos

bateria:            ## Lanza o retoma la batería de experimentos de M14 en segundo plano (inicia Ollama si hace falta)
	./backend/scripts/bateria.sh

progreso:           ## Progreso de la batería de experimentos (se actualiza cada 30 s; Ctrl+C para salir)
	cd backend && uv run python -m scripts.progreso --seguir
