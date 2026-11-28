"""Configuración común de las pruebas."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _sin_llm_real(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Toda prueba sin la marca `gpu` usa MockLLM aunque cree `Settings()` sin `mock=True`.

    Sin esto, una prueba que llegue a `crear_cliente(Settings())` habla con el Ollama real: se
    vuelve lenta, depende de la máquina y se cuelga si el servidor no responde.
    """
    if request.node.get_closest_marker("gpu") is None:
        monkeypatch.setenv("SIM_MOCK", "1")
