"""Prueba de humo: el paquete y todos sus módulos se importan sin errores."""

import importlib
import pkgutil

import app


def test_todos_los_modulos_se_importan() -> None:
    nombres = [m.name for m in pkgutil.iter_modules(app.__path__)]
    assert nombres, "el paquete app no tiene módulos"
    for nombre in nombres:
        modulo = importlib.import_module(f"app.{nombre}")
        assert modulo.__doc__, f"app.{nombre} no tiene docstring"
