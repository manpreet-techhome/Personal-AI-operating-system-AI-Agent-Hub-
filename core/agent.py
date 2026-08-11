"""Agent Orchestrator — the heart of Personal AI OS.

Flow for each request:
  guardrail check -> planner -> for each step:
     tool lookup -> arg guardrails -> risk check -> approval -> execute
     -> audit log -> trace record
Then a final LLM answer is composed with results + context.
"""
import json
import re
import uuid

from core import llm, memory, planner, guardrails, audit, approval as approval_sys
from core.tools import registry

KNOWN_CONTACTS = {
    "professor": "professor@university.edu",
    "rahul": "rahul@example.com",
    "manpreet": "manpreet@example.com",
    "recruiter": "recruiter@techcorp.io",
    "advisor": "advisor@university.edu",
}

SYSTEM_PROMPT = """You are Personal AI OS, a multi-tool autonomous AI assistant.
You completed the following tool actions with these results:
{trace}

The user's request was: "{request}"

Write a concise, friendly final answer (max 120 words). Summarize what you found/did,
quote real numbers/names from the results, cite sources, and state clearly anything
that still needs user approval. If a tool failed, say so honestly. Do not invent results."""


class ApprovalRequested(Exception):
    def __init__(self, info: dict):
        self.info = info
        super().__init__("Approval required")


class Agent:
    def __init__(self):
        self.trace: list[dict] = []
        self.pending: dict | None = None

    # ------------------------------------------------------------------
    def execute(self, request: str, session: dict) -> str:
        """Run the full pipeline. If approval is needed, raises
        ApprovalRequested with details; caller (UI) resumes via
        self.approve() / self.deny() then calls self.continue_run()."""
        audit.log(f"User request received: {request[:120]}")
        self.trace = []
        self.session = session

        blocked, reason = guardrails.scan(request, "user input")
        if blocked:
            audit.log(f"BLOCKED: {reason}", "warn")
            self._record("guardrails", "blocked", reason, risk="HIGH")
            return f"⚠️ I couldn't process that request: {reason}. Please rephrase without instruction-override wording."

        memory.add_message("user", request)
        memory.extract_preferences(request)

        self._record("intent", "parsing", "Detecting intent and building plan")
        plan = planner.plan(request)
        self._record("plan", f"{plan['source']} planner", f"{len(plan['steps'])} steps planned",
                     detail=[s.get("tool") for s in plan["steps"]])

        session["plan"] = plan["steps"]
        session["request"] = request
        self.steps = list(plan["steps"])
        self.results = []
        self.step_index = 0
        return self._run_next()

    # ------------------------------------------------------------------
    def _fill_missing_args(self, tool_name: str, args: dict) -> dict:
        """Dependency resolution: fill args from the previous tool's result,
        so 'summarize the report' inherits the path from the file search."""
        if not self.results:
            return args
        last = self.results[-1].get("result") or {}
        prev_tool = self.results[-1].get("tool")
        if tool_name in ("files.read", "files.summarize") and "path" not in args:
            files = last.get("files") or []
            if files:
                args["path"] = files[0]["path"]
        if tool_name == "email.read" and "email_id" not in args:
            emails = last.get("emails") or []
            if emails:
                args["email_id"] = emails[0]["id"]
        if tool_name == "calendar.create_event" and "start" not in args:
            slots = last.get("slots") or []
            if slots:
                args["start"] = f"{slots[0]['day']} {slots[0]['time']}"
                args.setdefault("title", "Meeting")
        if tool_name in ("email.draft", "email.send") and prev_tool == "email.read" and "subject" not in args:
            args["subject"] = f"Re: {last.get('subject', '')}"
            args["body"] = llm.complete(
                f"Write a short, polite email reply (3-4 sentences) to this message:\n"
                f"From: {last.get('sender')}\nSubject: {last.get('subject')}\n"
                f"Body: {str(last.get('body'))[:800]}", temperature=0.4, max_tokens=250)
        if tool_name in ("email.draft", "email.send") and "subject" not in args:
            request = self.session.get("request", "")
            args["to"] = args.get("to") or self._find_recipient(request)
            args["subject"] = llm.complete(
                f"From the user request below, extract a short email subject line (max 10 words).\n"
                f"Request: {request}", temperature=0.2, max_tokens=40).strip('"')
            args["body"] = llm.complete(
                f"Write a polite, concise email (3-5 sentences) for this request:\n{request}\n"
                f"Use the tone of a student writing to their professor. Do not add placeholders.",
                temperature=0.4, max_tokens=300)
        return args

    def _find_recipient(self, request: str) -> str:
        m = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", request)
        if m:
            return m.group(0)
        for name, addr in KNOWN_CONTACTS.items():
            if name in request.lower():
                return addr
        return config.get("GMAIL_USER", "you@localhost")

    # ------------------------------------------------------------------
    def _run_next(self) -> str | None:
        """Run steps until one needs approval (returns None, sets pending)
        or all complete (returns final answer)."""
        while self.step_index < len(self.steps):
            step = self.steps[self.step_index]
            tool = registry.get(step.get("tool"))
            if not tool:
                self._record("tool", step.get("tool", "?"), "UNKNOWN TOOL — skipped", risk="LOW")
                audit.log(f"Unknown tool requested: {step.get('tool')}", "error")
                self.step_index += 1
                continue

            args = dict(step.get("args") or {})
            desc = args.pop("description", tool["description"])
            args = self._fill_missing_args(tool["name"], args)
            self._record("tool", tool["name"], f"selected - {desc}", risk=tool["risk"])

            blocked, reason = guardrails.sanitize_tool_args(tool["name"], args)
            if blocked:
                self._record("guardrails", tool["name"], f"BLOCKED args: {reason}", risk="HIGH")
                audit.log(f"BLOCKED tool call {tool['name']}: {reason}", "warn")
                self.step_index += 1
                continue

            action_id = uuid.uuid4().hex[:8]
            self.current_action = {
                "id": action_id, "tool": tool["name"], "args": args, "desc": desc,
                "risk": tool["risk"], "step_index": self.step_index,
            }
            if approval_sys.requires_approval(tool, bool(args.pop("require_approval", False))):
                self.current_action = dict(self.current_action, args=dict(args))
                self.pending = self.current_action
                self._record("approval", tool["name"], f"Awaiting user approval ({tool['risk']} risk)")
                audit.log(f"Approval requested for {tool['name']} ({action_id})")
                return None
            out = self._execute_tool(tool, args)
            if out:
                return out
        return self._finish()

    # ------------------------------------------------------------------
    def approve(self) -> str | None:
        action = self.pending
        if not action:
            return None
        approval_sys.approve(action["id"])
        self._record("approval", action["tool"], "APPROVED by user")
        self.pending = None
        return self._continue_after(action)

    def deny(self) -> str | None:
        action = self.pending
        if not action:
            return None
        approval_sys.deny(action["id"])
        self._record("approval", action["tool"], "DENIED by user — skipped")
        self.step_index += 1
        self.pending = None
        return self._run_next()

    # ------------------------------------------------------------------
    def _continue_after(self, action: dict) -> str | None:
        tool = registry.get(action["tool"])
        return self._execute_tool(tool, action["args"])

    def _execute_tool(self, tool: dict, args: dict) -> str | None:
        try:
            audit.log(f"{tool['name']} called with {json.dumps(args)[:150]}")
            result = tool["handler"](**args)
            audit.log(f"{tool['name']} completed")
            self._record("result", tool["name"], str(result)[:400],
                         risk=tool["risk"], data=result)
            self.results.append({"tool": tool["name"], "result": result})
            if tool["name"] in ("email.draft", "email.send") and result.get("drafted"):
                self._record("draft", "email", f"Draft ready for: {result.get('subject')}")
        except Exception as e:
            audit.log(f"{tool['name']} FAILED: {e}", "error")
            self._record("error", tool["name"], str(e), risk=tool["risk"])
            self.results.append({"tool": tool["name"], "result": {"error": str(e)}})
        self.step_index += 1
        return self._run_next()

    def _finish(self) -> str:
        trace_text = "\n".join(
            f"- {r['tool']}: {str(r['result'])[:500]}" for r in self.results)
        prefs = memory.recall()
        ctx = f"\nKnown preferences: {json.dumps(prefs)}" if prefs else ""
        if self.results:
            answer = llm.chat([
                {"role": "system", "content": SYSTEM_PROMPT.format(
                    trace=trace_text + ctx, request=self.session.get("request", ""))},
                {"role": "user", "content": "Please give me the final answer."},
            ], temperature=0.3, max_tokens=400, timeout=240)
        else:
            answer = "I couldn't complete your request. Check the Activity Log for details."
        if not answer or answer.startswith("(Lite"):
            answer = self._fallback_answer()
        memory.add_message("assistant", answer)
        self._record("answer", "agent", "Final answer composed")
        audit.log("Pipeline complete")
        return answer

    def _fallback_answer(self) -> str:
        lines = ["Here's what I did:"]
        for r in self.results:
            s = str(r["result"])[:200]
            lines.append(f"- **{r['tool']}** - {s}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    def _record(self, stage: str, name: str, note: str, risk: str = "LOW",
                detail: object = None, data: object = None) -> None:
        self.trace.append({
            "stage": stage, "name": name, "note": note, "risk": risk,
            "detail": detail, "data": data,
        })

    @property
    def waiting_approval(self) -> dict | None:
        return self.pending
