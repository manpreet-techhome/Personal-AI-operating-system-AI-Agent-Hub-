"""Approval & permission system.

Risk policy:
  LOW    -> run automatically
  MEDIUM -> run automatically unless MEDIUM_RISK_POLICY=always
           (an agent prompt can also force MEDIUM tools into the
            approval queue via `require_approval=True`)
  HIGH   -> ALWAYS require user approval before execution
"""
from core import config, audit


def requires_approval(tool: dict, require_approval: bool = False) -> bool:
    risk = tool.get("risk", "LOW")
    if risk == "HIGH":
        return True
    if risk == "MEDIUM":
        if require_approval:
            return True
        return config.MEDIUM_RISK_POLICY == "always"
    return False


def approve(action_id: str) -> None:
    audit.log(f"APPROVED action {action_id}")


def deny(action_id: str) -> None:
    audit.log(f"DENIED action {action_id}", "warn")
