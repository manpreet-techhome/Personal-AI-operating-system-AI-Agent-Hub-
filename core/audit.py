"""Audit log — every event is written to SQLite AND appended to session.md."""
import sqlite3
from datetime import datetime

from core import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    level TEXT DEFAULT 'info',
    event TEXT NOT NULL
);
"""


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.DB_PATH)
    c.executescript(_SCHEMA)
    c.commit()
    return c


def log(event: str, level: str = "info") -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn = _conn()
        conn.execute("INSERT INTO audit_log (ts, level, event) VALUES (?, ?, ?)",
                     (ts, level, event))
        conn.commit()
        conn.close()
    except Exception:
        pass
    try:
        with open(config.SESSION_FILE, "a", encoding="utf-8") as f:
            f.write(f"- `{ts}` [{level}] {event}\n")
    except Exception:
        pass


def fetch(limit: int = 200) -> list[dict]:
    conn = _conn()
    rows = conn.execute(
        "SELECT ts, level, event FROM audit_log ORDER BY id DESC LIMIT ?",
        (limit,)).fetchall()
    conn.close()
    return [{"ts": r[0], "level": r[1], "event": r[2]} for r in rows]
