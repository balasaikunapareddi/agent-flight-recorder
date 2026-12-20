"""Scope lock + injection defence. The deciding core is deterministic code."""
from .schemas import CaseInput, screen_injection

ALLOWED_LABELS = {"late_delivery", "damaged_item", "wrong_item", "billing", "other"}
ALLOWED_TOOLS = {"get_order", "get_carrier_events", "get_policy"}

class ScopeError(ValueError):
    pass

def check_case(case: CaseInput) -> dict:
    """Validate typed input; flag injection attempts without obeying them.
    A flagged message is still classified as data, but the flag is recorded
    in the trace so a reviewer can see it."""
    case.validate()
    hits = screen_injection(case.message)
    return {"injection_flags": hits, "flagged": bool(hits)}

def check_label(label: str) -> str:
    if label not in ALLOWED_LABELS:
        raise ScopeError(f"label {label!r} is outside the allowed scope {sorted(ALLOWED_LABELS)}")
    return label

def check_tool(name: str) -> str:
    if name not in ALLOWED_TOOLS:
        raise ScopeError(f"tool {name!r} is not in the allow-list {sorted(ALLOWED_TOOLS)}")
    return name
