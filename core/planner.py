"""Planner — converts a natural-language request into an ordered tool plan.

Uses the local LLM when available; falls back to keyword intent matching
so the app always works offline.
"""
import json
from core import llm, audit
from core.tools import registry

SYSTEM_PROMPT = """You are the planner of a Personal AI Operating System.
Break the user's request into a JSON plan with this exact shape:
{{"intent": "short label", "steps": [{{"tool": "<tool_name>", "args": {{..., "description": "why"}}}}]}}
Available tools:
__TOOLS__
Use the fewest tools needed. Only include steps the user asked for.
Never invent tools. Respond with JSON only."""


def _keyword_plan(request: str) -> dict:
    low = request.lower()
    steps: list[dict] = []
    intent = "general"
    if any(k in low for k in ["email", "mail", "inbox", "gmail"]):
        intent = "email"
        steps.append({"tool": "email.search", "args": {"query": "important", "description": "Search emails"}})
        if "send" in low or "reply" in low:
            steps.append({"tool": "email.send", "args": {"description": "Send email (needs approval)"}})
        elif "draft" in low or "write" in low or "compose" in low:
            steps.append({"tool": "email.draft", "args": {"description": "Draft email"}})
    elif any(k in low for k in ["meeting", "schedule", "calendar", "book", "slot"]):
        intent = "calendar"
        steps.append({"tool": "calendar.find_slots", "args": {"duration_min": 30, "description": "Find free slots"}})
        if "create" in low or "book" in low or "schedule" in low:
            steps.append({"tool": "calendar.create_event", "args": {"description": "Create event"}})
    elif any(k in low for k in ["file", "report", "document", "resume", "drive", "pdf", "find my"]):
        intent = "files"
        steps.append({"tool": "files.search", "args": {"query": request, "description": "Search documents"}})
        if "summar" in low:
            steps.append({"tool": "files.summarize", "args": {"description": "Summarize found document"}})
    elif any(k in low for k in ["research", "search web", "latest", "news", "web", "investigate"]):
        intent = "web"
        steps.append({"tool": "web.search", "args": {"query": request, "description": "Research on the web"}})
        if "report" in low or "summary" in low:
            steps.append({"tool": "files.create", "args": {"name": "research_report.md", "description": "Save report"}})
    elif any(k in low for k in ["github", "repo", "issue", "repository"]):
        intent = "github"
        steps.append({"tool": "github.list_issues", "args": {"description": "List open issues"}})
    elif any(k in low for k in ["task", "todo", "what should i work on", "plan my day"]):
        intent = "tasks"
        steps.append({"tool": "tasks.list", "args": {"description": "List my tasks"}})
    elif any(k in low for k in ["project", "knowledge", "final year", "my resume data"]):
        intent = "knowledge"
        steps.append({"tool": "kb.search", "args": {"query": request, "description": "Search knowledge base"}})
    else:
        intent = "general"
        steps.append({"tool": "web.search", "args": {"query": request, "description": "Research the request"}})
    return {"intent": intent, "steps": steps}


def plan(request: str) -> dict:
    audit.log("Planner: parsing request")
    tools_desc = registry.describe_for_llm()
    try:
        reply = llm.chat([
            {"role": "system", "content": SYSTEM_PROMPT.replace("__TOOLS__", tools_desc)},
            {"role": "user", "content": request},
        ], temperature=0.1, max_tokens=800, timeout=200)
        parsed = llm.extract_json(reply)
        if isinstance(parsed, dict) and isinstance(parsed.get("steps"), list) and parsed["steps"]:
            cleaned = [s for s in parsed["steps"]
                       if registry.get(s.get("tool")) and isinstance(s.get("args"), dict)]
            if cleaned:
                low = request.lower()
                if any(k in low for k in ["send", "reply"]):
                    for s in cleaned:
                        if s["tool"] == "email.draft":
                            s["tool"] = "email.send"
                            s["args"].setdefault("description", "Send email (needs approval)")
                audit.log(f"Planner: LLM plan created ({len(cleaned)} steps)")
                return {"intent": parsed.get("intent", "general"), "steps": cleaned, "source": "llm"}
    except Exception:
        pass
    plan = _keyword_plan(request)
    plan["source"] = "rules"
    audit.log(f"Planner: rule-based plan created ({len(plan['steps'])} steps)")
    return plan
