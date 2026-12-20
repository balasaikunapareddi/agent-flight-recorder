"""CLI: live | replay <trace.json> | counterfactual <trace.json> | benchmark | ui"""
from __future__ import annotations
import argparse, copy, json, sys
from .benchmark import run_benchmark
from .model import MODEL_ID, gemini_classify
from .replay import counterfactual, record_run, replay
from .schemas import CaseInput, Trace
from .world import World

def main(argv=None):
    p = argparse.ArgumentParser(prog="agent-flight-recorder")
    sub = p.add_subparsers(dest="cmd", required=True)
    live = sub.add_parser("live", help="record one live run (real Gemini call)")
    live.add_argument("--message", default="My headphones were due three days ago and tracking has not moved. Where are they?")
    live.add_argument("--out", default="trace.json")
    for name in ("replay", "counterfactual"):
        s = sub.add_parser(name); s.add_argument("trace")
    sub.add_parser("benchmark")
    ui = sub.add_parser("ui"); ui.add_argument("--port", type=int, default=8765)
    args = p.parse_args(argv)

    if args.cmd == "live":
        case = CaseInput("case-live", args.message, "ORD-1042")
        trace = record_run(case, gemini_classify, World(), model_id=MODEL_ID)
        with open(args.out, "w") as f: json.dump(trace.to_dict(), f, indent=2)
        print(json.dumps({"trace_id": trace.trace_id, "model": MODEL_ID,
                          "events": [(e.seq, e.kind, e.name) for e in trace.events],
                          "hash_chain_valid": trace.verify_chain(),
                          "outcome": trace.outcome, "saved": args.out}, indent=2))
    elif args.cmd == "replay":
        trace = Trace.from_dict(json.load(open(args.trace)))
        print(json.dumps(replay(trace), indent=2))
    elif args.cmd == "counterfactual":
        trace = Trace.from_dict(json.load(open(args.trace)))
        seq = next(e.seq for e in trace.events if e.name == "get_carrier_events")
        new = copy.deepcopy(trace.events[seq].response); new["delay_hours"] = 6
        print(json.dumps(counterfactual(trace, seq, new, fallback_world=World()), indent=2, default=str))
    elif args.cmd == "benchmark":
        r = run_benchmark()
        print(json.dumps({k: r[k] for k in ("n", "baseline_reproduced", "replay_reproduced", "by_category")}, indent=2))
    elif args.cmd == "ui":
        from .ui import serve; serve(args.port)
    return 0

if __name__ == "__main__":
    sys.exit(main())
