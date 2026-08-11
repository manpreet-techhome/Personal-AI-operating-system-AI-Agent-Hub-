"""Task manager tool — local SQLite tasks with priorities."""
import sqlite3
from datetime import datetime

from core import config, audit

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    priority TEXT DEFAULT 'medium',
    done INTEGER DEFAULT 0,
    created TEXT NOT NULL
);
"""


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.DB_PATH)
    c.executescript(_SCHEMA)
    c.commit()
    return c


def seed_demo() -> None:
    conn = _conn()
    if conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
        demo = [
            ("Finish project report", "high"),
            ("Review pull request", "medium"),
            ("Submit assignment", "high"),
            ("Prepare presentation", "low"),
        ]
        conn.executemany(
            "INSERT INTO tasks (title, priority, created) VALUES (?,?,?)",
            [(t, p, datetime.now().isoformat(timespec="seconds")) for t, p in demo])
        conn.commit()
    conn.close()


def list_tasks(include_done: bool = False) -> dict:
    seed_demo()
    conn = _conn()
    q = "SELECT id, title, priority, done FROM tasks" + ("" if include_done else " WHERE done=0")
    q += " ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, id"
    rows = conn.execute(q).fetchall()
    conn.close()
    tasks = [{"id": r[0], "title": r[1], "priority": r[2], "done": bool(r[3])} for r in rows]
    audit.log(f"tasks.list -> {len(tasks)} tasks")
    return {"tasks": tasks}


def add(title: str, priority: str = "medium") -> dict:
    audit.log(f"tasks.add called: {title}")
    conn = _conn()
    conn.execute("INSERT INTO tasks (title, priority, created) VALUES (?,?,?)",
                 (title, priority, datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    conn.close()
    return {"added": True, "title": title, "priority": priority}


def complete(task_id: int) -> dict:
    audit.log(f"tasks.complete called: id={task_id}")
    conn = _conn()
    conn.execute("UPDATE tasks SET done=1 WHERE id=?", (task_id,))
    conn.commit()
    conn.close()
    return {"completed": True, "task_id": task_id}
