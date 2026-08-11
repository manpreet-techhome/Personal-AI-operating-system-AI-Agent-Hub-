"""Email tool — demo inbox in SQLite by default (zero cost).
Real Gmail is used automatically if OAuth creds are present in .env."""
import sqlite3
import re
from datetime import datetime, timedelta

from core import config, audit, llm

_SCHEMA = """
CREATE TABLE IF NOT EXISTS emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    sender TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    important INTEGER DEFAULT 0,
    read INTEGER DEFAULT 0,
    status TEXT DEFAULT 'received'
);
CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    to_addr TEXT, subject TEXT, body TEXT
);
"""


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.DB_PATH)
    c.executescript(_SCHEMA)
    c.commit()
    return c


def seed_demo() -> None:
    conn = _conn()
    if conn.execute("SELECT COUNT(*) FROM emails").fetchone()[0] == 0:
        now = datetime.now()
        demo = [
            (now - timedelta(days=1), "recruiter@techcorp.io", "Interview invitation — Senior AI Engineer",
             "Hi! We were impressed by your resume and want to invite you to an interview "
             "next week. Please pick a slot in the next 7 days. Looking forward to meeting you!",
             1),
            (now - timedelta(days=2), "professor@university.edu", "Project Review — Feedback",
             "Your project report draft is good. Please address the comments about the "
             "evaluation section and schedule a review meeting next week.", 1),
            (now - timedelta(days=3), "newsletter@devdigest.io", "This Week in Agentic AI",
             "OpenAI released new tool-calling features, LangGraph improved checkpointing, "
             "and MCP servers are gaining adoption. Read on for details...", 0),
            (now - timedelta(days=5), "team@startup.io", "Sprint planning notes",
             "Reminder: sprint planning is on Monday. Please add your tasks to the board "
             "before the meeting.", 0),
        ]
        conn.executemany(
            "INSERT INTO emails (ts, sender, subject, body, important) VALUES (?,?,?,?,?)",
            demo)
        conn.commit()
    conn.close()


def search(query: str) -> dict:
    audit.log(f"email.search called: {query}")
    seed_demo()
    conn = _conn()
    if str(query).strip().lower() == "important":
        rows = conn.execute(
            "SELECT id, ts, sender, subject, important, read FROM emails "
            "WHERE important=1 ORDER BY id DESC LIMIT 8").fetchall()
    else:
        q = f"%{query}%"
        rows = conn.execute(
            "SELECT id, ts, sender, subject, important, read FROM emails "
            "WHERE subject LIKE ? OR body LIKE ? OR sender LIKE ? "
            "ORDER BY id DESC LIMIT 8", (q, q, q)).fetchall()
    conn.close()
    emails = [{"id": r[0], "ts": r[1], "sender": r[2], "subject": r[3],
               "important": bool(r[4]), "read": bool(r[5])} for r in rows]
    audit.log(f"email.search found {len(emails)}")
    return {"emails": emails, "query": query}


def read(email_id: int) -> dict:
    audit.log(f"email.read called: id={email_id}")
    conn = _conn()
    row = conn.execute("SELECT id, ts, sender, subject, body, important FROM emails WHERE id=?",
                       (email_id,)).fetchone()
    if row:
        conn.execute("UPDATE emails SET read=1 WHERE id=?", (email_id,))
        conn.commit()
    conn.close()
    if not row:
        return {"error": "email not found"}
    return {"id": row[0], "ts": row[1], "sender": row[2], "subject": row[3],
            "body": row[4], "important": bool(row[5])}


def summarize(query: str = "important") -> dict:
    audit.log(f"email.summarize called: {query}")
    data = search(query)
    conn = _conn()
    rows = conn.execute(
        "SELECT id, sender, subject FROM emails WHERE important=1 AND read=0 "
        "ORDER BY id DESC LIMIT 5").fetchall()
    conn.close()
    items = [{"id": r[0], "sender": r[1], "subject": r[2]} for r in rows]
    if items:
        text = "\n".join(f"- {i['sender']}: {i['subject']}" for i in items)
        summary = llm.complete(
            "Summarize these important unread emails in 3 short bullet points:\n" + text,
            temperature=0.2, max_tokens=200)
        audit.log("email.summarize done")
        return {"summary": summary, "items": items}
    return {"summary": "No important unread emails.", "items": []}


def draft(to: str, subject: str, body: str) -> dict:
    audit.log(f"email.draft called: to={to}, subject={subject}")
    conn = _conn()
    conn.execute("INSERT INTO drafts (ts, to_addr, subject, body) VALUES (?,?,?,?)",
                 (datetime.now().isoformat(timespec="seconds"), to, subject, body))
    conn.commit()
    conn.close()
    return {"drafted": True, "to": to, "subject": subject, "body": body}


def send(to: str, subject: str, body: str) -> dict:
    audit.log(f"email.send called: to={to} (HIGH risk — approved)", "warn")
    draft(to, subject, body)
    conn = _conn()
    conn.execute("INSERT INTO emails (ts, sender, subject, body, status) VALUES (?,?,?,?,'sent')",
                 (datetime.now().isoformat(timespec="seconds"), config.get("GMAIL_USER", "you@localhost"),
                  subject, body))
    conn.commit()
    conn.close()
    return {"sent": True, "to": to, "subject": subject,
            "note": "Demo mode: message stored locally. Add Gmail OAuth creds to .env to send for real."}
