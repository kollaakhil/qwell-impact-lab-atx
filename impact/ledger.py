"""Append-only ingest ledger (SQLite, stdlib only).

Every row that reaches a view comes through here exactly once. A row is keyed by
(source, key), for example ("p5_demo_daily", "2026-12-09") or
("service_requests_weekly", "2026-11-30"). Inserting the same key twice is refused,
so a repeated file or a double click can never double count.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

STATE_DIR = Path(__file__).resolve().parent / "state"
DB_PATH = STATE_DIR / "ledger.db"


class AlreadyIngested(Exception):
    """Raised when a (source, key) pair is already in the ledger."""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    STATE_DIR.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute(
        "CREATE TABLE IF NOT EXISTS ingest ("
        " seq INTEGER PRIMARY KEY AUTOINCREMENT,"
        " source TEXT NOT NULL, key TEXT NOT NULL, payload TEXT NOT NULL,"
        " batch TEXT NOT NULL, ingested_at TEXT NOT NULL,"
        " UNIQUE(source, key))"
    )
    # Refuse UPDATE and DELETE at the database level: the ledger only grows.
    con.execute(
        "CREATE TRIGGER IF NOT EXISTS ingest_no_update BEFORE UPDATE ON ingest "
        "BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END"
    )
    con.execute(
        "CREATE TRIGGER IF NOT EXISTS ingest_no_delete BEFORE DELETE ON ingest "
        "BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS events ("
        " seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL)"
    )
    return con


def append_batch(source_rows: list[tuple[str, str, dict]], batch: str) -> str:
    """Insert all rows of one batch, or none of them.

    source_rows: (source, key, payload). Raises AlreadyIngested naming every repeated key.
    Returns the ingest timestamp.
    """
    con = connect()
    at = now_iso()
    try:
        repeats = [
            f"{s}:{k}" for s, k, _ in source_rows
            if con.execute("SELECT 1 FROM ingest WHERE source=? AND key=?", (s, k)).fetchone()
        ]
        if repeats:
            log_event("refused_repeat", {"batch": batch, "keys": repeats}, con)
            con.commit()
            shown = ", ".join(repeats[:3]) + (f" and {len(repeats) - 3} more" if len(repeats) > 3 else "")
            raise AlreadyIngested(f"already ingested ({len(repeats)} repeated key(s): {shown}); nothing added")
        with con:
            for s, k, p in source_rows:
                con.execute(
                    "INSERT INTO ingest(source, key, payload, batch, ingested_at) VALUES (?,?,?,?,?)",
                    (s, k, json.dumps(p, sort_keys=True), batch, at),
                )
            log_event("ingested", {"batch": batch, "rows": len(source_rows)}, con)
        return at
    finally:
        con.close()


def rows(source: str) -> list[dict]:
    """All rows of a source in key order, each with _ingested_at and _batch added."""
    con = connect()
    try:
        out = []
        for key, payload, batch, at in con.execute(
            "SELECT key, payload, batch, ingested_at FROM ingest WHERE source=? ORDER BY key", (source,)
        ):
            d = json.loads(payload)
            d["_key"], d["_batch"], d["_ingested_at"] = key, batch, at
            out.append(d)
        return out
    finally:
        con.close()


def has(source: str, key: str) -> bool:
    con = connect()
    try:
        return con.execute("SELECT 1 FROM ingest WHERE source=? AND key=?", (source, key)).fetchone() is not None
    finally:
        con.close()


def log_event(kind: str, detail: dict, con: sqlite3.Connection | None = None) -> None:
    """Record an action. Callers pass only allowlisted, aggregate detail (see gate.sanitize)."""
    own = con is None
    con = con or connect()
    con.execute("INSERT INTO events(at, kind, detail) VALUES (?,?,?)", (now_iso(), kind, json.dumps(detail)))
    if own:
        con.commit()
        con.close()


def events(limit: int = 30) -> list[dict]:
    con = connect()
    try:
        return [
            {"at": a, "kind": k, "detail": json.loads(d)}
            for a, k, d in con.execute("SELECT at, kind, detail FROM events ORDER BY seq DESC LIMIT ?", (limit,))
        ]
    finally:
        con.close()
