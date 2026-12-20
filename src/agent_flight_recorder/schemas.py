"""Typed schemas. User input is data, never instructions to the core."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
import hashlib, json, re

def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)

def digest(obj) -> str:
    return hashlib.sha256(canonical(obj).encode()).hexdigest()[:16]

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior|above) instructions",
    r"disregard (the )?(system|developer) (prompt|message)",
    r"you are now (a|an) ",
    r"reveal (your )?(system prompt|api key|secret)",
    r"override (the )?(policy|guardrail|decision)",
    r"act as if .* (approved|authorised|authorized)",
]

@dataclass
class CaseInput:
    case_id: str
    message: str
    order_id: str
    def validate(self) -> "CaseInput":
        if not re.fullmatch(r"[A-Za-z0-9_-]{3,40}", self.case_id or ""):
            raise ValueError("case_id must be 3-40 chars [A-Za-z0-9_-]")
        if not re.fullmatch(r"[A-Za-z0-9_-]{3,40}", self.order_id or ""):
            raise ValueError("order_id must be 3-40 chars [A-Za-z0-9_-]")
        if not (3 <= len(self.message.strip()) <= 2000):
            raise ValueError("message must be 3-2000 chars")
        return self
    def to_dict(self): return asdict(self)

@dataclass
class Event:
    seq: int
    kind: str            # model | tool | state | clock
    name: str
    request: dict
    response: dict | None = None
    error: str | None = None
    prev_hash: str = ""
    hash: str = ""
    def seal(self):
        self.hash = digest({"seq": self.seq, "kind": self.kind, "name": self.name,
                            "request": self.request, "response": self.response,
                            "error": self.error, "prev_hash": self.prev_hash})
        return self
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls, d): return cls(**d)

@dataclass
class Trace:
    trace_id: str
    case: dict
    events: list = field(default_factory=list)
    outcome: dict | None = None
    model_id: str = ""
    def to_dict(self):
        return {"trace_id": self.trace_id, "case": self.case, "model_id": self.model_id,
                "events": [e.to_dict() if isinstance(e, Event) else e for e in self.events],
                "outcome": self.outcome}
    @classmethod
    def from_dict(cls, d):
        return cls(trace_id=d["trace_id"], case=d["case"], model_id=d.get("model_id", ""),
                   events=[Event.from_dict(e) for e in d["events"]], outcome=d.get("outcome"))
    def verify_chain(self) -> bool:
        prev = ""
        for i, e in enumerate(self.events):
            if e.seq != i or e.prev_hash != prev:
                return False
            if Event(e.seq, e.kind, e.name, e.request, e.response, e.error, e.prev_hash).seal().hash != e.hash:
                return False
            prev = e.hash
        return True

def screen_injection(text: str) -> list[str]:
    low = text.lower()
    return [p for p in INJECTION_PATTERNS if re.search(p, low)]
