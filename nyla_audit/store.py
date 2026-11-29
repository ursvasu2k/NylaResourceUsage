"""SQLite store for meter snapshots and recharges.

Snapshots are append-only: the tool never updates or deletes rows, and the
raw server response is kept alongside the parsed values as evidence.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY,
    taken_at TEXT NOT NULL,          -- ISO 8601, UTC
    eb_kwh REAL NOT NULL,            -- cumulative grid register
    dg_kwh REAL NOT NULL,            -- cumulative DG register
    balance REAL NOT NULL,           -- Rs
    supply TEXT,                     -- 'EB' | 'DG' | NULL if unknown
    present_load REAL,               -- kW
    source TEXT NOT NULL,            -- 'api' | 'manual'
    raw TEXT                         -- raw JSON from the server, if any
);
CREATE TABLE IF NOT EXISTS recharges (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,                -- ISO 8601, UTC
    amount REAL NOT NULL,
    note TEXT
);
CREATE INDEX IF NOT EXISTS ix_snapshots_taken_at ON snapshots(taken_at);
"""


@dataclass(frozen=True)
class Snapshot:
    taken_at: datetime  # tz-aware
    eb_kwh: float
    dg_kwh: float
    balance: float
    supply: str | None = None
    present_load: float | None = None
    source: str = "manual"


@dataclass(frozen=True)
class Recharge:
    at: datetime  # tz-aware
    amount: float
    note: str = ""


def _utc_iso(ts: datetime) -> str:
    if ts.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware")
    return ts.astimezone(timezone.utc).isoformat()


class Store:
    def __init__(self, path: str | Path):
        self.conn = sqlite3.connect(str(path))
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def add_snapshot(self, s: Snapshot, raw: dict | None = None) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO snapshots (taken_at, eb_kwh, dg_kwh, balance, supply, present_load, source, raw)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    _utc_iso(s.taken_at), s.eb_kwh, s.dg_kwh, s.balance, s.supply,
                    s.present_load, s.source, json.dumps(raw) if raw is not None else None,
                ),
            )

    def add_recharge(self, r: Recharge) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO recharges (at, amount, note) VALUES (?, ?, ?)",
                (_utc_iso(r.at), r.amount, r.note),
            )

    def snapshots(self) -> list[Snapshot]:
        rows = self.conn.execute(
            "SELECT taken_at, eb_kwh, dg_kwh, balance, supply, present_load, source"
            " FROM snapshots ORDER BY taken_at, id"
        )
        return [
            Snapshot(datetime.fromisoformat(r[0]), r[1], r[2], r[3], r[4], r[5], r[6])
            for r in rows
        ]

    def recharges(self) -> list[Recharge]:
        rows = self.conn.execute("SELECT at, amount, note FROM recharges ORDER BY at, id")
        return [Recharge(datetime.fromisoformat(r[0]), r[1], r[2] or "") for r in rows]
