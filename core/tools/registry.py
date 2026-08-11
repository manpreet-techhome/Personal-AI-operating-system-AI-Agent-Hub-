"""Tool Registry — every tool has name, description, schema, permission &
risk level. This is the single source of truth for what the agent may do."""
from core.tools import (
    web_tool, file_tool, email_tool, calendar_tool, github_tool, tasks_tool,
)

RISK_LEVELS = {
    "LOW": "Runs automatically",
    "MEDIUM": "May ask for approval (configurable)",
    "HIGH": "Always requires user approval",
}

TOOLS = [
    # ---------------- Web ----------------
    {"name": "web.search", "description": "Search the web for current information",
     "schema": {"query": "str"}, "risk": "LOW", "handler": web_tool.search},
    {"name": "web.fetch", "description": "Fetch and read a web page's text content",
     "schema": {"url": "str"}, "risk": "LOW", "handler": web_tool.fetch},
    # ---------------- Files / Drive ----------------
    {"name": "files.search", "description": "Search the document workspace for files",
     "schema": {"query": "str"}, "risk": "LOW", "handler": file_tool.search},
    {"name": "files.read", "description": "Read a file's content",
     "schema": {"path": "str"}, "risk": "LOW", "handler": file_tool.read},
    {"name": "files.summarize", "description": "Summarize a document with the LLM",
     "schema": {"path": "str", "query": "str"}, "risk": "LOW", "handler": file_tool.summarize},
    {"name": "files.create", "description": "Create / save a document in the workspace",
     "schema": {"name": "str", "content": "str"}, "risk": "MEDIUM", "handler": file_tool.create},
    # ---------------- Email ----------------
    {"name": "email.search", "description": "Search the inbox for emails",
     "schema": {"query": "str"}, "risk": "LOW", "handler": email_tool.search},
    {"name": "email.read", "description": "Read one email's full content",
     "schema": {"email_id": "int"}, "risk": "LOW", "handler": email_tool.read},
    {"name": "email.summarize", "description": "Summarize / classify unread emails",
     "schema": {"query": "str"}, "risk": "LOW", "handler": email_tool.summarize},
    {"name": "email.draft", "description": "Draft an email (does NOT send)",
     "schema": {"to": "str", "subject": "str", "body": "str"}, "risk": "LOW", "handler": email_tool.draft},
    {"name": "email.send", "description": "Send an email (demo mode: queues it)",
     "schema": {"to": "str", "subject": "str", "body": "str"}, "risk": "HIGH", "handler": email_tool.send},
    # ---------------- Calendar ----------------
    {"name": "calendar.find_slots", "description": "Find free time slots in the calendar",
     "schema": {"duration_min": "int", "days": "int"}, "risk": "LOW", "handler": calendar_tool.find_slots},
    {"name": "calendar.list_events", "description": "List upcoming calendar events",
     "schema": {"days": "int"}, "risk": "LOW", "handler": calendar_tool.list_events},
    {"name": "calendar.create_event", "description": "Create a calendar event",
     "schema": {"title": "str", "start": "str", "duration_min": "int"}, "risk": "HIGH", "handler": calendar_tool.create_event},
    {"name": "calendar.delete_event", "description": "Delete a calendar event",
     "schema": {"event_id": "int"}, "risk": "HIGH", "handler": calendar_tool.delete_event},
    # ---------------- GitHub ----------------
    {"name": "github.list_issues", "description": "List open issues of a repository",
     "schema": {"repo": "str"}, "risk": "LOW", "handler": github_tool.list_issues},
    {"name": "github.search_repo", "description": "Search GitHub repositories",
     "schema": {"query": "str"}, "risk": "LOW", "handler": github_tool.search_repo},
    {"name": "github.create_issue", "description": "Create an issue in a repository",
     "schema": {"repo": "str", "title": "str", "body": "str"}, "risk": "HIGH", "handler": github_tool.create_issue},
    # ---------------- Tasks ----------------
    {"name": "tasks.list", "description": "List current tasks",
     "schema": {}, "risk": "LOW", "handler": tasks_tool.list_tasks},
    {"name": "tasks.add", "description": "Add a new task",
     "schema": {"title": "str", "priority": "str"}, "risk": "MEDIUM", "handler": tasks_tool.add},
    {"name": "tasks.complete", "description": "Mark a task as completed",
     "schema": {"task_id": "int"}, "risk": "MEDIUM", "handler": tasks_tool.complete},
    # ---------------- Knowledge base ----------------
    {"name": "kb.search", "description": "Search the personal knowledge base (RAG)",
     "schema": {"query": "str"}, "risk": "LOW", "handler": file_tool.kb_search},
    {"name": "kb.add", "description": "Add a document to the knowledge base",
     "schema": {"title": "str", "content": "str"}, "risk": "MEDIUM", "handler": file_tool.kb_add},
]


def get(name: str) -> dict | None:
    return next((t for t in TOOLS if t["name"] == name), None)


def describe_for_llm() -> str:
    return "\n".join(
        f"- {t['name']} ({t['risk']} risk): {t['description']} args={t['schema']}"
        for t in TOOLS)
