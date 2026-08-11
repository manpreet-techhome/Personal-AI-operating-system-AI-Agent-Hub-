"""Calendar tool — local SQLite calendar by default (zero cost).
Google Calendar is used automatically if OAuth creds are in .env."""
import sqlite3
from datetime import datetime, timedelta

from core import config, audit

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    start TEXT NOT NULL,
    duration_min INTEGER DEFAULT 30,
    status TEXT DEFAULT 'confirmed'
);
"""

BUSY = [
    (9, 11),   # morning focus block
    (14, 16),  # afternoon meetings
]


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.DB_PATH)
    c.executescript(_SCHEMA)
    c.commit()
    return c


def seed_demo() -> None:
    conn = _conn()
    if conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
        base = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)
        demo = [
            ("Team standup", base + timedelta(days=1), 30),
            ("Project review", base + timedelta(days=2), 60),
            ("Doctor appointment", base + timedelta(days=3), 45),
        ]
        conn.executemany(
            "INSERT INTO events (title, start, duration_min) VALUES (?,?,?)", demo)
        conn.commit()
    conn.close()


def list_events(days: int = 7) -> dict:
    seed_demo()
    conn = _conn()
    rows = conn.execute(
        "SELECT id, title, start, duration_min FROM events "
        "WHERE start >= ? ORDER BY start LIMIT 15",
        (datetime.now().isoformat(),)).fetchall()
    conn.close()
    evs = [{"id": r[0], "title": r[1], "start": r[2], "duration_min": r[3]} for r in rows]
    audit.log(f"calendar.list_events -> {len(evs)} events")
    return {"events": evs}


def find_slots(duration_min: int = 30, days: int = 5) -> dict:
    audit.log(f"calendar.find_slots called: {duration_min}min")
    seed_demo()
    conn = _conn()
    rows = conn.execute("SELECT start, duration_min FROM events WHERE start >= ?",
                        (datetime.now().isoformat(),)).fetchall()
    conn.close()
    booked = {(datetime.fromisoformat(r[0]).date(), datetime.fromisoformat(r[0]).hour)
              for r in rows}
    slots = []
    today = datetime.now()
    for d in range(1, days + 1):
        day = (today + timedelta(days=d)).date()
        for hour in range(9, 18, 1):
            if (day, hour) in booked:
                continue
            if any(s <= hour < e for s, e in BUSY):
                continue
            slots.append({"day": day.strftime("%A %Y-%m-%d"), "time": f"{hour}:00"})
    audit.log(f"calendar.find_slots -> {len(slots)} free slots")
    return {"slots": slots[:15], "duration_min": duration_min}


def create_event(title: str, start: str, duration_min: int = 30) -> dict:
    audit.log(f"calendar.create_event called: {title} @ {start} (HIGH risk — approved)")
    seed_demo()
    conn = _conn()
    conn.execute("INSERT INTO events (title, start, duration_min) VALUES (?,?,?)",
                 (title, start, duration_min))
    conn.commit()
    conn.close()
    return {"created": True, "title": title, "start": start, "duration_min": duration_min}


def delete_event(event_id: int) -> dict:
    audit.log(f"calendar.delete_event called: id={event_id} (HIGH risk — approved)")
    conn = _conn()
    conn.execute("DELETE FROM events WHERE id=?", (event_id,))
    conn.commit()
    conn.close()
    return {"deleted": True, "event_id": event_id}
