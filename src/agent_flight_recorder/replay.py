"""Deterministic replay + counterfactual replay on top of a recorded trace."""
from __future__ import annotations
from .agent import run_agent
from .recorder import FlightRecorder, ReplayDeps
from .schemas import CaseInput, Trace

def record_run(case: CaseInput, model_fn, world, model_id="") -> Trace:
    rec = FlightRecorder(case.to_dict(), model_id=model_id)
    outcome = run_agent(case, rec, model_fn=model_fn, world=world)
    return rec.finish(outcome)

def replay(trace: Trace) -> dict:
    """Re-run the agent feeding it only recorded answers. No model, no
    tools, no network, no clock - so the outcome must match exactly."""
    case = CaseInput(**trace.case)
    deps = ReplayDeps(trace)
    outcome = run_agent(case, deps)
    return {"outcome": outcome, "reproduced": outcome == trace.outcome,
            "steps_consumed": deps.pos, "steps_recorded": len(trace.events)}

def counterfactual(trace: Trace, seq: int, new_response, fallback_world=None,
                   fallback_model=None) -> dict:
    """Change ONE recorded dependency answer and re-run.

    Steps after the change that still match the recording keep their
    recorded answers. Steps whose request no longer matches are answered
    by the fallback world/model if supplied (and listed as divergences),
    so you can see both the new outcome and where the counterfactual
    world first departed from the recorded one.
    """
    def fallback(kind, name, request):
        if kind == "tool" and fallback_world is not None:
            return fallback_world.tool_fn(name)(request)
        if kind == "model" and fallback_model is not None:
            return fallback_model(request)
        if kind == "clock":
            return {"now": 0}
        if kind == "state":
            return {}
        raise RuntimeError(f"no fallback for {kind}/{name} after counterfactual change")

    case = CaseInput(**trace.case)
    deps = ReplayDeps(trace, override={seq: new_response}, fallback=fallback)
    outcome = run_agent(case, deps)
    changed = trace.events[seq]
    return {"changed_step": {"seq": seq, "kind": changed.kind, "name": changed.name,
                             "was": changed.response, "now": new_response},
            "outcome": outcome, "original_outcome": trace.outcome,
            "outcome_changed": outcome != trace.outcome,
            "first_divergence": ({"seq": seq, "kind": changed.kind, "name": changed.name}
                                 if outcome != trace.outcome or deps.divergences else None),
            "downstream_divergences": deps.divergences}
