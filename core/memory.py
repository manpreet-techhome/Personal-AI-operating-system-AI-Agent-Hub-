"""Memory — short-term (conversation history) and long-term (preferences),
stored in local SQLite. No sensitive data is persisted unless needed."""
import sqlite3

from core import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preferences (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.DB_PATH)
    c.executescript(_SCHEMA)
    c.commit()
    return c


def add_message(role: str, content: str) -> None:
    from datetime import datetime
    conn = _conn()
    conn.execute("INSERT INTO conversations (ts, role, content) VALUES (?, ?, ?)",
                 (datetime.now().isoformat(timespec="seconds"), role, content))
    conn.commit()
    conn.close()


def history(limit: int = 12) -> list[dict]:
    conn = _conn()
    rows = conn.execute(
        "SELECT role, content FROM conversations ORDER BY id DESC LIMIT ?",
        (limit,)).fetchall()
    conn.close()
    return [{"role": r[0], "content": r[1]} for r in reversed(rows)]


def remember(key: str, value: str) -> None:
    conn = _conn()
    conn.execute(
        "INSERT INTO preferences (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    conn.commit()
    conn.close()


def recall() -> dict[str, str]:
    conn = _conn()
    rows = conn.execute("SELECT key, value FROM preferences").fetchall()
    conn.close()
    return {k: v for k, v in rows}


def clear_chat() -> None:
    conn = _conn()
    conn.execute("DELETE FROM conversations")
    conn.commit()
    conn.close()


def extract_preferences(text: str) -> None:
    """Naive preference mining: 'prefer X', 'use Y', 'likes Z'."""
    import re
    pats = [
        (r"prefer\s+(?:the\s+)?([a-z0-9 .-]+)", "preference"),
        (r"always\s+use\s+([a-z0-9 .-]+)", "preference"),
        (r"meeting(?:s)?\s*(?:of|for)?\s*(\d+)\s*minutes?", "meeting_duration_min"),
        (r"language\s+(?:is|of)?\s*([a-zA-Z]+)", "language"),
    ]
    for pat, key in pats:
        m = re.search(pat, text.lower())
        if m:
            remember(key, m.group(1).strip())
