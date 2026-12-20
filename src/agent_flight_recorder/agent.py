"""Demo agent: delivery-support triage.

The model only classifies. Every money decision is deterministic code over
tool data, so a replayed trace must land on exactly the same decision -
and if it does not, the first diverging step tells you why.

`deps` is anything with .model/.tool/.state/.clock: a FlightRecorder for a
live run, ReplayDeps for replay, or a plain live provider for the baseline.
"""
from __future__ import annotations
from .guardrails import check_case, check_label, check_tool
from .schemas import CaseInput
from .prompts import SYSTEM_PROMPT  # shown in the UI; the prompt lives in prompts.py
from .recorder import DivergenceError

def decide(label, confidence, order, carrier, policy) -> dict:
    if confidence < 0.5:
        return {"action": "escalate_human", "reason": "low classification confidence"}
    if label != "late_delivery":
        return {"action": "route_to_specialist", "reason": f"label={label}"}
    latest = carrier["events"][0]["status"] if carrier.get("events") else "unknown"
    delay = carrier["delay_hours"]
    if latest == "delivered":
        return {"action": "close_no_refund", "reason": "carrier reports delivered"}
    if delay >= policy["refund_threshold_hours"]:
        if order["amount_usd"] <= policy["max_auto_refund_usd"]:
            return {"action": "refund", "amount_usd": order["amount_usd"],
                    "reason": f"delay {delay}h >= {policy['refund_threshold_hours']}h threshold"}
        return {"action": "escalate_human",
                "reason": f"delay {delay}h but amount ${order['amount_usd']} exceeds auto-refund cap"}
    return {"action": "wait_and_monitor",
            "reason": f"delay {delay}h below {policy['refund_threshold_hours']}h threshold"}

def run_agent(case: CaseInput, deps, model_fn=None, world=None) -> dict:
    flags = check_case(case)
    try:
        deps.state("input_flags", flags)
        cls = deps.model("classify", {"message": case.message},
                         (lambda req: model_fn(req)) if model_fn else None)
        label = check_label(cls["label"]); confidence = float(cls["confidence"])
        order = deps.tool(check_tool("get_order"), {"order_id": case.order_id},
                          world.tool_fn("get_order") if world else None)
        carrier = deps.tool(check_tool("get_carrier_events"), {"order_id": case.order_id},
                            world.tool_fn("get_carrier_events") if world else None)
        policy = deps.tool(check_tool("get_policy"), {"order_id": case.order_id},
                           world.tool_fn("get_policy") if world else None)
        deps.clock()
    except DivergenceError:
        raise  # replay mismatch is a finding, not a dependency failure
    except Exception as exc:
        # A dependency failed (live or replayed). Escalate, and say so -
        # the trace already holds the exact failure at the exact step.
        return {"action": "escalate_human", "reason": f"dependency_error: {exc}",
                "label": None, "flagged": flags["flagged"]}
    outcome = decide(label, confidence, order, carrier, policy)
    outcome.update({"label": label, "confidence": confidence, "flagged": flags["flagged"]})
    return outcome

class LiveDeps:
    """No recording at all - just call the dependencies. This is what a
    structured-logs-plus-rerun workflow effectively does tomorrow."""
    def model(self, name, request, fn): return fn(request)
    def tool(self, name, request, fn): return fn(request)
    def state(self, name, snapshot): return snapshot
    def clock(self, fn=None): return {"now": 0}
