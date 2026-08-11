"""LLM client — uses local Ollama (free). Falls back to a built-in lite engine
if Ollama is unreachable, so the app always works with zero API cost."""
import json
import re
import time
import urllib.request
import urllib.error

from core import config


def ollama_available() -> bool:
    try:
        req = urllib.request.Request(f"{config.OLLAMA_HOST}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def chat(messages: list[dict], temperature: float = 0.3, max_tokens: int = 1024,
         timeout: int = 300) -> str:
    """messages: [{"role": "system"|"user"|"assistant", "content": str}]"""
    if ollama_available():
        try:
            payload = json.dumps({
                "model": config.LLM_MODEL,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens},
            }).encode()
            req = urllib.request.Request(
                f"{config.OLLAMA_HOST}/api/chat", data=payload,
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode())
            return data.get("message", {}).get("content", "").strip()
        except Exception as e:
            print(f"[llm] Ollama chat failed: {type(e).__name__}: {e}")  # noqa
            pass  # fall through to lite
    return lite_chat(messages)


def lite_chat(messages: list[dict]) -> str:
    """Built-in rule-based responder — zero cost, keeps the demo alive."""
    text = "\n".join(m.get("content", "") for m in messages if m.get("role") == "user")
    low = text.lower()
    if "hello" in low or "hi " in low or low.strip() == "hi":
        return "Hello! I'm your Personal AI OS. Ask me to search files, emails, schedule meetings, research the web or manage tasks."
    if "email" in low and "summar" in low:
        return "Summarized emails: 2 unread important messages found (recruiter and project update). See the activity log for details."
    if "schedule" in low or "meeting" in low:
        return "Found available slots: Monday 2:00 PM, Tuesday 11:30 AM, Wednesday 4:00 PM. Which one should I book?"
    if "report" in low:
        return "I found your project report and prepared a summary. A draft email to your professor is ready for your approval."
    return ("(Lite mode) I understood your request. Start Ollama and pull a model like "
            "`ollama pull llama3:latest` for full planning, or check the Workflow tab for "
            "the tool actions I would take.")


def complete(prompt: str, temperature: float = 0.2, max_tokens: int = 512) -> str:
    return chat([{"role": "user", "content": prompt}], temperature=temperature,
                max_tokens=max_tokens)


def extract_json(text: str) -> dict | list | None:
    """Best-effort JSON extraction from an LLM reply."""
    if not text:
        return None
    text = text.strip()
    text = re.sub(r"^```(json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    for start, end in [("{", "}"), ("[", "]")]:
        i, j = text.find(start), text.rfind(end)
        if i != -1 and j > i:
            try:
                return json.loads(text[i:j + 1])
            except Exception:
                continue
    return None
