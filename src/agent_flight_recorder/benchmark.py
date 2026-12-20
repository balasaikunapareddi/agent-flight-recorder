"""Fair benchmark: can you reproduce yesterday's agent run today?

30 scenarios. Each one: run the agent once in the original world, then try
to reproduce that exact outcome the next day after the world moved on.

  Baseline  - structured logs + live rerun: you kept the final outcome and
              the tool names, so you rerun the agent against today's live
              dependencies (changed API values, a tool now timing out, or
              carrier events arriving in a different order).
  Proposed  - recorded replay: rerun the same agent code feeding it the
              recorded model/tool/clock answers. No live calls.

Same agent, same cases, same step budget for both. The only difference is
where dependency answers come from. "Reproduced" means the decision (action, amount, label) matches the original. The classifier here is a deterministic
stand-in for the model so the benchmark is reproducible offline; the live
path (CLI `live`, the UI) calls the real Gemini model. World changes are
scripted and listed per scenario - nothing is hidden.
"""
from __future__ import annotations
import copy
from .agent import LiveDeps, run_agent
from .replay import record_run, replay
from .schemas import CaseInput
from .world import World

def _classifier(req):
    return {"label": "late_delivery", "confidence": 0.93, "model": "benchmark-stand-in"}

def _scenario(i: int):
    """Return (category, original_world, changed_world, change_description)."""
    amount = 40 + (i * 7) % 90            # $40-$129, under the $150 cap
    delay = 55 + (i * 3) % 40             # 55-94h, over the 48h threshold
    base_order = {"order_id": f"ORD-{2000+i}", "amount_usd": float(amount),
                  "item": "parcel", "status": "shipped"}
    base_carrier = {"delay_hours": delay, "events": [
        {"status": "delayed_at_hub", "at": "2026-12-18T09:00:00Z"},
        {"status": "shipped", "at": "2026-12-15T08:00:00Z"}]}
    policy = {"refund_threshold_hours": 48, "max_auto_refund_usd": 150.0}
    original = World(copy.deepcopy(base_order), copy.deepcopy(base_carrier), dict(policy))
    cat = i % 3
    if cat == 0:  # API value changed overnight
        changed = World(copy.deepcopy(base_order), copy.deepcopy(base_carrier), dict(policy))
        if i in (0, 3):   # benign: delay moves but stays over threshold
            changed.carrier["delay_hours"] = delay + 5
            desc = f"carrier delay {delay}h -> {delay+5}h (still over threshold)"
        else:             # material: parcel finally delivered / delay corrected
            changed.carrier["delay_hours"] = 6
            changed.carrier["events"][0] = {"status": "delivered", "at": "2026-12-19T10:00:00Z"}
            desc = f"carrier now reports delivered, delay {delay}h -> 6h"
        return "api_value_changed", original, changed, desc
    if cat == 1:  # a tool times out today
        tool = ["get_order", "get_carrier_events", "get_policy"][(i // 3) % 3]
        changed = World(copy.deepcopy(base_order), copy.deepcopy(base_carrier), dict(policy),
                        fail_tools={tool})
        return "tool_timeout", original, changed, f"{tool} times out on rerun"
    # carrier events reordered: 'delivered' scan arrives first today
    changed_carrier = {"delay_hours": delay, "events": [
        {"status": "delivered", "at": "2026-12-19T10:00:00Z"},
        {"status": "delayed_at_hub", "at": "2026-12-18T09:00:00Z"},
        {"status": "shipped", "at": "2026-12-15T08:00:00Z"}]}
    if i in (2, 5):  # benign reorder of the older events only
        changed_carrier = {"delay_hours": delay, "events": list(reversed(base_carrier["events"]))}
        # reversed puts 'shipped' first - still not delivered, delay unchanged
        desc = "older carrier events reordered (latest status still not delivered)"
    else:
        desc = "new 'delivered' carrier event arrives first"
    changed = World(copy.deepcopy(base_order), changed_carrier, dict(policy))
    return "event_reordering", original, changed, desc

def run_benchmark(n: int = 30) -> dict:
    rows = []
    for i in range(n):
        cat, original, changed, desc = _scenario(i)
        case = CaseInput(f"case-{i}", "My parcel is days late, where is it?", f"ORD-{2000+i}")
        trace = record_run(case, _classifier, original, model_id="benchmark-stand-in")
        # Baseline: structured log kept outcome+tool names; rerun live today.
        _log = {"outcome": trace.outcome, "tools": [e.name for e in trace.events if e.kind == "tool"]}
        baseline_outcome = run_agent(case, LiveDeps(), model_fn=_classifier, world=changed)
        # Proposed: replay recorded answers.
        rep = replay(trace)
        def decision(o): return (o.get("action"), o.get("amount_usd"), o.get("label"))
        rows.append({"scenario": i, "category": cat, "change": desc,
                     "original_action": trace.outcome["action"],
                     "baseline_action": baseline_outcome["action"],
                     "baseline_reproduced": decision(baseline_outcome) == decision(trace.outcome),
                     "replay_action": rep["outcome"]["action"],
                     "replay_reproduced": rep["reproduced"]})
    def agg(key):
        return sum(1 for r in rows if r[key])
    by_cat = {}
    for cat in sorted({r["category"] for r in rows}):
        sub = [r for r in rows if r["category"] == cat]
        by_cat[cat] = {"n": len(sub),
                       "baseline_reproduced": sum(r["baseline_reproduced"] for r in sub),
                       "replay_reproduced": sum(r["replay_reproduced"] for r in sub)}
    return {"n": n, "baseline_reproduced": agg("baseline_reproduced"),
            "replay_reproduced": agg("replay_reproduced"),
            "by_category": by_cat, "rows": rows}

if __name__ == "__main__":
    import json
    r = run_benchmark()
    print(json.dumps({k: r[k] for k in ("n", "baseline_reproduced", "replay_reproduced", "by_category")}, indent=2))
    for row in r["rows"]:
        print(row)
