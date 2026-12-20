"""Compare two traces and pinpoint the first step where they part ways."""
from __future__ import annotations
from .schemas import Trace

def _diff(a, b, path=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            out += _diff(a.get(k), b.get(k), f"{path}.{k}" if path else k)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append({"field": f"{path}.length", "a": len(a), "b": len(b)})
        for i, (x, y) in enumerate(zip(a, b)):
            out += _diff(x, y, f"{path}[{i}]")
    elif a != b:
        out.append({"field": path, "a": a, "b": b})
    return out

def first_divergence(a: Trace, b: Trace) -> dict | None:
    """Return the first differing step between two traces, or None if the
    recorded dependency traffic is identical. Outcome differences are
    reported separately so you can see cause (step) vs effect (outcome)."""
    for ea, eb in zip(a.events, b.events):
        if (ea.kind, ea.name, ea.request, ea.response, ea.error) != \
           (eb.kind, eb.name, eb.request, eb.response, eb.error):
            return {"seq": ea.seq, "kind": ea.kind, "name": ea.name,
                    "request_diff": _diff(ea.request, eb.request),
                    "response_diff": _diff(ea.response, eb.response),
                    "error_a": ea.error, "error_b": eb.error}
    if len(a.events) != len(b.events):
        longer = a if len(a.events) > len(b.events) else b
        ev = longer.events[min(len(a.events), len(b.events))]
        return {"seq": ev.seq, "kind": ev.kind, "name": ev.name,
                "request_diff": [], "response_diff": [{"field": "trace_length",
                "a": len(a.events), "b": len(b.events)}], "error_a": None, "error_b": None}
    return None

def compare(a: Trace, b: Trace) -> dict:
    div = first_divergence(a, b)
    return {"identical_traffic": div is None, "first_divergence": div,
            "outcome_diff": _diff(a.outcome, b.outcome),
            "same_outcome": a.outcome == b.outcome}
