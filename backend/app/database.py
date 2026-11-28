"""Persistencia en SQLite (WAL) para simulaciones, agentes, eventos y métricas (M7)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import time
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import aiosqlite

from app.schemas import (
    ADAPTADOR_ENVOLTURA,
    VERSION_PROTOCOLO,
    Envoltura,
    Payload,
    PerfilAgente,
    crear_envoltura,
)

VERSION_ESQUEMA = 1
EstadoSimulacion = Literal["en_curso", "completada", "fallida", "cancelada"]

_SQL_ESQUEMA_V1 = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS simulations (
    run_id TEXT PRIMARY KEY,
    creado_en TEXT NOT NULL,
    texto_semilla TEXT NOT NULL,
    semilla INTEGER NOT NULL,
    config TEXT NOT NULL,
    estado TEXT NOT NULL CHECK (estado IN ('en_curso', 'completada', 'fallida', 'cancelada')),
    version_esquema INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS agents (
    run_id TEXT NOT NULL REFERENCES simulations(run_id),
    agent_id TEXT NOT NULL,
    perfil TEXT NOT NULL,
    origen TEXT NOT NULL,
    PRIMARY KEY (run_id, agent_id)
);

CREATE TABLE IF NOT EXISTS events (
    run_id TEXT NOT NULL REFERENCES simulations(run_id),
    seq INTEGER NOT NULL,
    tipo TEXT NOT NULL,
    ts REAL NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (run_id, seq)
);

CREATE TABLE IF NOT EXISTS metrics (
    run_id TEXT NOT NULL REFERENCES simulations(run_id),
    ronda INTEGER,
    agent_id TEXT,
    nombre TEXT NOT NULL,
    valor REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_metrics ON metrics (run_id, ronda);
"""


def nuevo_run_id(ahora: datetime | None = None) -> str:
    """Genera un identificador único con formato `AAAA-MM-DDTHH-MM-SS_xxxx`."""
    instante = datetime.now(UTC) if ahora is None else ahora
    return f"{instante.strftime('%Y-%m-%dT%H-%M-%S')}_{secrets.token_hex(2)}"


class Repositorio:
    """Capa de persistencia asíncrona sobre una única conexión SQLite en modo WAL."""

    def __init__(self, conn: aiosqlite.Connection, ruta: Path) -> None:
        self._conn = conn
        self._ruta = ruta
        self._lock_escritura = asyncio.Lock()
        self._locks_corrida: dict[str, asyncio.Lock] = {}
        self._contadores_seq: dict[str, int] = {}

    @classmethod
    async def abrir(cls, ruta: Path) -> Repositorio:
        """Crea la carpeta si falta, abre la conexión, aplica los PRAGMA y ejecuta `migrar()`."""
        ruta.parent.mkdir(parents=True, exist_ok=True)
        conn = await aiosqlite.connect(ruta)
        await conn.execute("PRAGMA journal_mode = WAL")
        await conn.execute("PRAGMA synchronous = NORMAL")
        await conn.execute("PRAGMA foreign_keys = ON")
        repo = cls(conn, ruta)
        await repo.migrar()
        return repo

    async def cerrar(self) -> None:
        """Cierra la conexión SQLite."""
        await self._conn.close()

    async def migrar(self) -> None:
        """Crea el esquema si no existe y registra la versión actual. Idempotente."""
        async with self._lock_escritura:
            await self._conn.executescript(_SQL_ESQUEMA_V1)
            cursor = await self._conn.execute("SELECT COUNT(*) FROM schema_version")
            fila = await cursor.fetchone()
            await cursor.close()
            if fila is None or int(fila[0]) == 0:
                await self._conn.execute(
                    "INSERT INTO schema_version (version) VALUES (?)",
                    (VERSION_ESQUEMA,),
                )
            await self._conn.commit()

    async def crear_simulacion(
        self,
        run_id: str,
        texto_semilla: str,
        semilla: int,
        config: dict[str, Any],
    ) -> None:
        """Registra una nueva corrida con estado inicial `en_curso` y `creado_en` en UTC."""
        creado_en = datetime.now(UTC).isoformat()
        config_json = json.dumps(config, ensure_ascii=False)
        async with self._lock_escritura:
            await self._conn.execute(
                """
                INSERT INTO simulations
                    (run_id, creado_en, texto_semilla, semilla, config, estado, version_esquema)
                VALUES (?, ?, ?, ?, ?, 'en_curso', ?)
                """,
                (run_id, creado_en, texto_semilla, semilla, config_json, VERSION_ESQUEMA),
            )
            await self._conn.commit()

    async def actualizar_estado(self, run_id: str, estado: EstadoSimulacion) -> None:
        """Actualiza el estado de una simulación existente."""
        async with self._lock_escritura:
            await self._conn.execute(
                "UPDATE simulations SET estado = ? WHERE run_id = ?",
                (estado, run_id),
            )
            await self._conn.commit()

    async def guardar_agentes(self, run_id: str, perfiles: Sequence[PerfilAgente]) -> None:
        """Persiste los perfiles inmutables de los agentes de una simulación."""
        filas = [
            (
                run_id,
                perfil.id,
                json.dumps(perfil.model_dump(mode="json"), ensure_ascii=False),
                perfil.origen.value,
            )
            for perfil in perfiles
        ]
        async with self._lock_escritura:
            await self._conn.executemany(
                "INSERT INTO agents (run_id, agent_id, perfil, origen) VALUES (?, ?, ?, ?)",
                filas,
            )
            await self._conn.commit()

    async def anexar_evento(self, run_id: str, payload: Payload) -> Envoltura:
        """Asigna el siguiente `seq` de la corrida, persiste el evento y devuelve su envoltura."""
        lock_corrida = self._locks_corrida.setdefault(run_id, asyncio.Lock())
        async with lock_corrida:
            if run_id not in self._contadores_seq:
                self._contadores_seq[run_id] = await self.ultimo_seq(run_id)

            siguiente_seq = self._contadores_seq[run_id] + 1
            ts = time.time()
            envoltura = crear_envoltura(run_id, siguiente_seq, ts, payload)
            payload_json = json.dumps(
                envoltura.payload.model_dump(mode="json"),
                ensure_ascii=False,
            )

            async with self._lock_escritura:
                try:
                    await self._conn.execute(
                        """
                        INSERT INTO events (run_id, seq, tipo, ts, payload)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (run_id, siguiente_seq, envoltura.type, ts, payload_json),
                    )
                    await self._conn.commit()
                except Exception:
                    # Sin esto, un INSERT ejecutado cuyo commit falló quedaría en la transacción
                    # abierta y el siguiente commit lo guardaría con un seq que se reutilizará.
                    await self._conn.rollback()
                    raise

            self._contadores_seq[run_id] = siguiente_seq
            return envoltura

    async def eventos_desde(self, run_id: str, seq_min: int = 0) -> AsyncIterator[Envoltura]:
        """Itera los eventos de `run_id` con `seq > seq_min`, en orden de `seq`."""
        cursor = await self._conn.execute(
            """
            SELECT seq, tipo, ts, payload
            FROM events
            WHERE run_id = ? AND seq > ?
            ORDER BY seq ASC
            """,
            (run_id, seq_min),
        )
        try:
            async for seq, tipo, ts, payload_json in cursor:
                yield ADAPTADOR_ENVOLTURA.validate_python(
                    {
                        "v": VERSION_PROTOCOLO,
                        "run_id": run_id,
                        "seq": int(seq),
                        "ts": float(ts),
                        "type": str(tipo),
                        "payload": json.loads(payload_json),
                    }
                )
        finally:
            await cursor.close()

    async def importar_eventos(self, envolturas: Sequence[Envoltura]) -> None:
        """Guarda envolturas ya numeradas tal como vienen (mismo `seq` y `ts`), en una sola
        transacción. Es para importar una corrida exportada en JSONL; la simulación debe existir.
        """
        async with self._lock_escritura:
            try:
                await self._conn.executemany(
                    "INSERT INTO events (run_id, seq, tipo, ts, payload) VALUES (?, ?, ?, ?, ?)",
                    [
                        (e.run_id, e.seq, e.type, e.ts,
                         json.dumps(e.payload.model_dump(mode="json"), ensure_ascii=False))
                        for e in envolturas
                    ],
                )  # fmt: skip
                await self._conn.commit()
            except Exception:
                await self._conn.rollback()
                raise
        for e in envolturas:
            self._contadores_seq[e.run_id] = max(self._contadores_seq.get(e.run_id, 0), e.seq)

    async def ultimo_seq(self, run_id: str) -> int:
        """Devuelve el mayor `seq` guardado para `run_id`, o 0 si no tiene eventos."""
        cursor = await self._conn.execute(
            "SELECT COALESCE(MAX(seq), 0) FROM events WHERE run_id = ?",
            (run_id,),
        )
        fila = await cursor.fetchone()
        await cursor.close()
        return 0 if fila is None else int(fila[0])

    async def guardar_metricas(
        self,
        run_id: str,
        ronda: int,
        filas: Sequence[tuple[str | None, str, float]],
    ) -> None:
        """Guarda métricas globales (`agent_id=None`) o por agente para una ronda."""
        registros = [(run_id, ronda, agent_id, nombre, valor) for agent_id, nombre, valor in filas]
        async with self._lock_escritura:
            await self._conn.executemany(
                """
                INSERT INTO metrics (run_id, ronda, agent_id, nombre, valor)
                VALUES (?, ?, ?, ?, ?)
                """,
                registros,
            )
            await self._conn.commit()

    async def metricas(self, run_id: str) -> list[dict[str, Any]]:
        """Devuelve todas las métricas registradas para `run_id` ordenadas por ronda."""
        cursor = await self._conn.execute(
            """
            SELECT ronda, agent_id, nombre, valor
            FROM metrics
            WHERE run_id = ?
            ORDER BY ronda ASC, agent_id ASC, nombre ASC
            """,
            (run_id,),
        )
        filas = await cursor.fetchall()
        await cursor.close()
        return [
            {
                "ronda": ronda,
                "agent_id": agent_id,
                "nombre": str(nombre),
                "valor": float(valor),
            }
            for ronda, agent_id, nombre, valor in filas
        ]

    async def listar_simulaciones(self) -> list[dict[str, Any]]:
        """Lista las simulaciones más recientes primero con su conteo de eventos."""
        cursor = await self._conn.execute(
            """
            SELECT s.run_id, s.creado_en, s.estado, s.semilla, COUNT(e.seq) AS eventos
            FROM simulations s
            LEFT JOIN events e ON e.run_id = s.run_id
            GROUP BY s.run_id
            ORDER BY s.creado_en DESC, s.rowid DESC
            """
        )
        filas = await cursor.fetchall()
        await cursor.close()
        return [
            {
                "run_id": str(run_id),
                "creado_en": str(creado_en),
                "estado": str(estado),
                "semilla": int(semilla),
                "eventos": int(eventos),
            }
            for run_id, creado_en, estado, semilla, eventos in filas
        ]

    async def obtener_simulacion(self, run_id: str) -> dict[str, Any] | None:
        """Devuelve una simulación con `config` decodificado y la lista de perfiles de agentes."""
        cursor = await self._conn.execute(
            """
            SELECT run_id, creado_en, texto_semilla, semilla, config, estado, version_esquema
            FROM simulations
            WHERE run_id = ?
            """,
            (run_id,),
        )
        fila = await cursor.fetchone()
        await cursor.close()
        if fila is None:
            return None

        cursor_agentes = await self._conn.execute(
            "SELECT perfil FROM agents WHERE run_id = ? ORDER BY agent_id ASC",
            (run_id,),
        )
        filas_agentes = await cursor_agentes.fetchall()
        await cursor_agentes.close()
        agentes = [PerfilAgente.model_validate(json.loads(p[0])) for p in filas_agentes]

        return {
            "run_id": str(fila[0]),
            "creado_en": str(fila[1]),
            "texto_semilla": str(fila[2]),
            "semilla": int(fila[3]),
            "config": json.loads(fila[4]),
            "estado": str(fila[5]),
            "version_esquema": int(fila[6]),
            "agentes": agentes,
        }

    async def hash_eventos(self, run_id: str) -> str:
        """Calcula el SHA-256 hex del JSON canónico de `[seq, type, ts, payload]` ordenados."""
        cursor = await self._conn.execute(
            """
            SELECT seq, tipo, ts, payload
            FROM events
            WHERE run_id = ?
            ORDER BY seq ASC
            """,
            (run_id,),
        )
        filas = await cursor.fetchall()
        await cursor.close()
        eventos = [
            [int(seq), str(tipo), float(ts), json.loads(payload_json)]
            for seq, tipo, ts, payload_json in filas
        ]
        canonico = json.dumps(
            eventos,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return hashlib.sha256(canonico.encode("utf-8")).hexdigest()
