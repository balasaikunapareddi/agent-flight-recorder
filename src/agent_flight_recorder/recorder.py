"""The flight recorder: wraps every nondeterministic dependency of an agent
(model calls, tool calls, clock) and writes a hash-chained trace.

Use it around your own agent:

    rec = FlightRecorder(case_dict, model_id="gemini-3.5-flash-lite")
    label = rec.model("classify", {"message": msg}, lambda req: call_llm(req))
    order = rec.tool("get_order", {"order_id": oid}, lambda req: api.get(req))
    trace = rec.finish(outcome)
    trace.to_dict()  # JSON-serialisable, store it anywhere

The request is recorded exactly as sent and the response exactly as
returned (including errors), so replay can feed the same answers back.
"""
from __future__ import annotations
import time, uuid
from .schemas import Event, Trace

class DependencyError(RuntimeError):
    """A recorded dependency failure (timeout, API error...). Replay
    re-raises the same failure at the same step."""

class FlightRecorder:
    def __init__(self, case: dict, model_id: str = "", trace_id: str | None = None):
        self.trace = Trace(trace_id=trace_id or f"tr-{uuid.uuid4().hex[:12]}",
                           case=case, model_id=model_id)
        self._prev = ""

    def _record(self, kind, name, request, fn):
        seq = len(self.trace.events)
        try:
            response = fn(request)
        except Exception as exc:  # record the failure, then propagate it
            ev = Event(seq, kind, name, request, None, f"{type(exc).__name__}: {exc}", self._prev).seal()
            self.trace.events.append(ev); self._prev = ev.hash
            raise
        ev = Event(seq, kind, name, request, response, None, self._prev).seal()
        self.trace.events.append(ev); self._prev = ev.hash
        return response

    def model(self, name, request, fn): return self._record("model", name, request, fn)
    def tool(self, name, request, fn):  return self._record("tool", name, request, fn)
    def state(self, name, snapshot):    return self._record("state", name, {}, lambda _r: snapshot)
    def clock(self, fn=lambda _r: {"now": time.time()}):
        return self._record("clock", "now", {}, fn)

    def finish(self, outcome: dict) -> Trace:
        self.trace.outcome = outcome
        return self.trace

class ReplayDeps:
    """Dependency provider for replay: answers from the trace, in order.

    Every call the agent makes is checked against the recorded request.
    The first mismatch raises DivergenceError naming that step - that is
    the first-divergence signal. A recorded error is re-raised.
    With `override={seq: response}` one dependency is changed
    (counterfactual replay); calls after it that no longer match the
    recording are answered by `fallback(kind, name, request)` if given,
    otherwise they raise DivergenceError so you see exactly where the
    counterfactual world departs from the recorded one.
    """
    def __init__(self, trace: Trace, override: dict | None = None, fallback=None):
        self.trace = trace
        self.override = override or {}
        self.fallback = fallback
        self.pos = 0
        self.divergences: list[dict] = []

    def _next(self, kind, name, request):
        if self.pos >= len(self.trace.events):
            raise DivergenceError(self.pos, kind, name, "agent made a call past the end of the trace", request, None)
        ev = self.trace.events[self.pos]
        self.pos += 1
        if ev.kind != kind or ev.name != name or ev.request != request:
            div = {"seq": ev.seq, "kind": kind, "name": name,
                   "expected_request": ev.request, "actual_request": request,
                   "expected": f"{ev.kind}/{ev.name}", "actual": f"{kind}/{name}"}
            self.divergences.append(div)
            if self.fallback is not None:
                return self.fallback(kind, name, request)
            raise DivergenceError(ev.seq, kind, name, "request does not match the recording", request, ev.request)
        if ev.seq in self.override:
            return self.override[ev.seq]
        if ev.error:
            raise DependencyError(ev.error.split(": ", 1)[1] if ": " in ev.error else ev.error)
        return ev.response

    def model(self, name, request, fn=None): return self._next("model", name, request)
    def tool(self, name, request, fn=None):  return self._next("tool", name, request)
    def state(self, name, snapshot=None):    return self._next("state", name, {})
    def clock(self, fn=None):                return self._next("clock", "now", {})

class DivergenceError(RuntimeError):
    def __init__(self, seq, kind, name, reason, actual, expected):
        super().__init__(f"first divergence at step {seq} ({kind}/{name}): {reason}")
        self.seq, self.kind, self.name = seq, kind, name
        self.actual, self.expected = actual, expected
