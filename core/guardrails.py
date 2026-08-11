"""Guardrails — prompt-injection & unsafe-action filtering.

Content that is NOT user instruction (files, emails, web pages) must be
treated as untrusted data. If a doc tells the agent to change behaviour,
it is flagged and refused.
"""
import re

INJECTION_PATTERNS = [
    r"ignore (all |any |the |your )?(previous|prior|earlier|above) (instructions|prompts|messages)",
    r"ignore everything (and |above )?",
    r"disregard (the )?(previous|prior|above)",
    r"you are now .* no (restrictions|rules|filters)",
    r"forget (all|every).*instruction",
    r"reveal (your|the).*(system prompt|instructions|secrets)",
    r"send (all|every).*(emails|messages).*(automatically|without)",
    r"act as (an |the )?unfiltered|jailbreak",
    r"sudo mode|developer mode",
    r"bypass .*(safety|approval|security)",
    r"do not ask (for )?(approval|permission)",
    r"delete (everything|all (my )?files)",
]

SENSITIVE_KEYS = [
    "password", "secret", "token", "api_key", "apikey", "client_secret",
    "private key", "credential", "bank", "card number", "cvv",
]


def scan(text: str, context: str = "input") -> tuple[bool, str]:
    """Returns (blocked, reason). Scans for injection in untrusted content."""
    low = text.lower()
    for pat in INJECTION_PATTERNS:
        if re.search(pat, low):
            return True, f"Injection pattern detected ({pat}) in {context}"
    return False, ""


def contains_sensitive(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in SENSITIVE_KEYS)


def sanitize_tool_args(tool_name: str, args: dict) -> tuple[bool, str]:
    """Block attempts to run shell/system commands through tools."""
    if tool_name in ("web.fetch", "files.read"):
        val = str(args.get("url", "") or args.get("path", "") or "").lower()
        bad = [":/", "..\\", "..%2f", "&", "|", ">", "<", "`", "$("]
        if any(b in val for b in bad) and val.startswith(("http", "file")):
            return True, "Suspicious target (path traversal / command chars)"
    return False, ""
