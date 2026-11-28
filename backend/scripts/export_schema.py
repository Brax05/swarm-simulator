"""Exporta el JSON Schema del protocolo para generar los tipos TypeScript del frontend (M12).

Uso (desde backend/):
    uv run python -m scripts.export_schema [--salida RUTA]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.schemas import VERSION_PROTOCOLO, Protocolo

SALIDA_POR_DEFECTO = (
    Path(__file__).resolve().parents[2] / "frontend" / "src" / "protocolo" / "schema.json"
)


def generar() -> dict[str, object]:
    """Esquema completo del protocolo (envolturas y comandos)."""
    esquema = Protocolo.model_json_schema()
    esquema["title"] = "ProtocoloSimulador"
    esquema["description"] = f"Protocolo WebSocket v{VERSION_PROTOCOLO}. Generado; no editar."
    return esquema


def exportar(salida: Path = SALIDA_POR_DEFECTO) -> Path:
    """Escribe el esquema en `salida` (crea las carpetas si faltan) y devuelve la ruta."""
    salida.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(generar(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    salida.write_text(texto, encoding="utf-8")
    return salida


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    ruta = exportar(parser.parse_args().salida)
    print(f"Esquema del protocolo escrito en {ruta}")


if __name__ == "__main__":
    main()
