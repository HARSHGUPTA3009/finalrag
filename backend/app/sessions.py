from __future__ import annotations

import json
import sqlite3
import threading
import time

from .config import settings

TTL = 7 * 24 * 3600
_lock = threading.Lock()


def _db() -> sqlite3.Connection:
    settings.sessions_db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(settings.sessions_db, check_same_thread=False)
    con.execute("""CREATE TABLE IF NOT EXISTS turns (
        session_id TEXT, ts REAL, question TEXT, answer TEXT, route TEXT, meta TEXT)""")
    return con


def save_turn(session_id: str, question: str, result: dict) -> None:
    meta = {k: result.get(k) for k in ("guardrail", "scores", "latency_ms", "tokens", "sql")}
    with _lock, _db() as con:
        con.execute("INSERT INTO turns VALUES (?,?,?,?,?,?)",
                    (session_id, time.time(), question, result.get("answer", ""),
                     result.get("route") or "", json.dumps(meta, default=str)))
        con.execute("DELETE FROM turns WHERE ts < ?", (time.time() - TTL,))


def history(session_id: str | None, turns: int = 3) -> str:
    if not session_id:
        return ""
    with _lock, _db() as con:
        rows = con.execute("SELECT question, answer FROM turns WHERE session_id=? "
                           "ORDER BY ts DESC LIMIT ?", (session_id, turns)).fetchall()
    return "\n".join(f"User: {q}\nAssistant: {a[:600]}" for q, a in reversed(rows))
