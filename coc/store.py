"""Run store.

SQLite for the sprint. The interface is deliberately narrow so a Postgres
implementation can be dropped in without touching the runtime.

A file path persists runs across restarts; `:memory:` is used by tests.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import RunResult

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id        TEXT PRIMARY KEY,
    prompt        TEXT NOT NULL,
    status        TEXT NOT NULL,
    model_profile TEXT NOT NULL,
    payload       TEXT NOT NULL,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS baselines (
    run_id  TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs (created_at DESC);
"""


class RunStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def save(self, result: RunResult) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO runs"
            " (run_id, prompt, status, model_profile, payload, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (
                result.run_id,
                result.prompt,
                result.status.value,
                result.model_profile,
                result.model_dump_json(),
                result.created_at.isoformat(),
            ),
        )
        self._conn.commit()

    def get(self, run_id: str) -> RunResult | None:
        row = self._conn.execute(
            "SELECT payload FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        return RunResult.model_validate_json(row[0]) if row else None

    def save_baseline(self, run_id: str, result: RunResult) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO baselines (run_id, payload) VALUES (?,?)",
            (run_id, result.model_dump_json()),
        )
        self._conn.commit()

    def get_baseline(self, run_id: str) -> RunResult | None:
        row = self._conn.execute(
            "SELECT payload FROM baselines WHERE run_id = ?", (run_id,)
        ).fetchone()
        return RunResult.model_validate_json(row[0]) if row else None

    def list_runs(self, limit: int = 50) -> list[dict]:
        rows = self._conn.execute(
            "SELECT run_id, prompt, status, model_profile, created_at FROM runs"
            " ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            {
                "run_id": r[0],
                "prompt": r[1],
                "status": r[2],
                "model_profile": r[3],
                "created_at": r[4],
            }
            for r in rows
        ]

    def delete(self, run_id: str) -> bool:
        cur = self._conn.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
        self._conn.execute("DELETE FROM baselines WHERE run_id = ?", (run_id,))
        self._conn.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        self._conn.close()
