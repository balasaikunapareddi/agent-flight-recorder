"""Replay the included live-recorded trace, then run a counterfactual."""
import copy, json, sys
sys.path.insert(0, "src")
from agent_flight_recorder import Trace, counterfactual, replay
from agent_flight_recorder.world import World

trace = Trace.from_dict(json.load(open("examples/sample_trace.json")))
print("hash chain valid:", trace.verify_chain())
print("replay:", json.dumps(replay(trace), indent=2))
seq = next(e.seq for e in trace.events if e.name == "get_carrier_events")
new = copy.deepcopy(trace.events[seq].response); new["delay_hours"] = 6
print("counterfactual (delay 74h -> 6h):",
      json.dumps(counterfactual(trace, seq, new, fallback_world=World()), indent=2, default=str))
