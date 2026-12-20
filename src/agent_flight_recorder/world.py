"""Demo dependency world: order / carrier / policy data behind tool-shaped
functions. Replace these three functions with your real APIs - the recorder
does not care where answers come from, only that it sees them.

A World can also be mutated (value changed, a tool timing out, carrier
events reordered) to simulate 'the world moved on since yesterday', which
is exactly what breaks a live rerun and what the benchmark measures.
"""
from __future__ import annotations
import copy

class World:
    def __init__(self, order=None, carrier=None, policy=None, fail_tools=()):
        self.order = order or {"order_id": "ORD-1042", "amount_usd": 86.40,
                               "item": "wireless headphones", "status": "shipped"}
        self.carrier = carrier or {"delay_hours": 74, "events": [
            {"status": "delayed_at_hub", "at": "2026-12-18T09:00:00Z"},
            {"status": "out_for_delivery", "at": "2026-12-16T08:00:00Z"},
            {"status": "shipped", "at": "2026-12-15T08:00:00Z"}]}
        self.policy = policy or {"refund_threshold_hours": 48, "max_auto_refund_usd": 150.0}
        self.fail_tools = set(fail_tools)

    def _maybe_fail(self, name):
        if name in self.fail_tools:
            raise TimeoutError(f"{name} timed out after 5000ms")

    def get_order(self, req):
        self._maybe_fail("get_order"); return copy.deepcopy(self.order)
    def get_carrier_events(self, req):
        self._maybe_fail("get_carrier_events"); return copy.deepcopy(self.carrier)
    def get_policy(self, req):
        self._maybe_fail("get_policy"); return copy.deepcopy(self.policy)

    def tool_fn(self, name):
        return {"get_order": self.get_order,
                "get_carrier_events": self.get_carrier_events,
                "get_policy": self.get_policy}[name]
