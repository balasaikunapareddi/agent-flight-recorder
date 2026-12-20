"""Simple local web UI (stdlib only). Run: python -m agent_flight_recorder ui
Then open http://127.0.0.1:8765

Buttons: record a live run (real Gemini call), replay it deterministically,
run a counterfactual (carrier delay 74h -> 6h), and run the 30-scenario
benchmark. Replay/counterfactual/benchmark work offline; the live run
needs GEMINI_API_KEY and says so plainly if it is missing.
"""
from __future__ import annotations
import copy, html, json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from .benchmark import run_benchmark
from .model import MODEL_ID, gemini_classify
from .prompts import SYSTEM_PROMPT
from .replay import counterfactual, record_run, replay
from .schemas import CaseInput, Trace
from .world import World

STATE = {"trace": None}
DEFAULT_MSG = "My headphones were due three days ago and tracking has not moved. Where are they?"

def _page(result_html=""):
    trace = STATE["trace"]
    trace_html = ""
    if trace:
        rows = "".join(f"<tr><td>{e.seq}</td><td>{html.escape(e.kind)}</td>"
                       f"<td>{html.escape(e.name)}</td><td><code>{html.escape(json.dumps(e.response)[:140])}</code></td>"
                       f"<td><code>{e.hash}</code></td></tr>" for e in trace.events)
        trace_html = (f"<h2>Recorded trace {html.escape(trace.trace_id)}</h2>"
                      f"<p>Hash chain valid: <b>{trace.verify_chain()}</b> · model: {html.escape(trace.model_id)}</p>"
                      f"<table><tr><th>#</th><th>kind</th><th>name</th><th>response</th><th>hash</th></tr>{rows}</table>"
                      f"<p>Outcome: <code>{html.escape(json.dumps(trace.outcome))}</code></p>")
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Agent Flight Recorder</title>
<style>body{{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#1c2733}}
h1{{color:#16324f}} button{{background:#16324f;color:#fff;border:0;padding:.6rem 1rem;border-radius:6px;margin:.2rem;cursor:pointer}}
button.alt{{background:#b35c1e}} table{{border-collapse:collapse;width:100%;font-size:.85rem}}
td,th{{border:1px solid #cbd5e1;padding:.35rem;text-align:left}} pre{{background:#f1f5f9;padding:1rem;overflow:auto;border-radius:6px}}
textarea{{width:100%}} .card{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:1rem;margin:1rem 0}}</style></head>
<body><h1>Agent Flight Recorder</h1>
<p>Your agent failed yesterday. Can you reproduce it today? Record every model, tool and
clock answer, replay the run deterministically, then change <b>one</b> dependency and see
where the outcome first diverges.</p>
<div class="card"><form method="post">
<label>Customer message<br><textarea name="message" rows="3">{html.escape(DEFAULT_MSG)}</textarea></label>
<p><button name="action" value="live">1 · Record live run (Gemini {MODEL_ID})</button>
<button class="alt" name="action" value="replay">2 · Replay recorded trace</button>
<button class="alt" name="action" value="counterfactual">3 · Counterfactual: carrier delay 74h → 6h</button>
<button class="alt" name="action" value="benchmark">4 · Run 30-scenario benchmark</button></p>
</form></div>
{result_html}{trace_html}
<div class="card"><h2>System prompt (prompts.py)</h2><pre>{html.escape(SYSTEM_PROMPT)}</pre></div>
</body></html>"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, body):
        data = body.encode(); self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data))); self.end_headers()
        self.wfile.write(data)
    def do_GET(self): self._send(_page())
    def do_POST(self):
        form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
        action = form.get("action", [""])[0]
        message = form.get("message", [DEFAULT_MSG])[0]
        try:
            if action == "live":
                case = CaseInput("case-live", message, "ORD-1042")
                STATE["trace"] = record_run(case, gemini_classify, World(), model_id=MODEL_ID)
                result = f"<div class='card'><h2>Live run recorded</h2><pre>{html.escape(json.dumps(STATE['trace'].outcome, indent=2))}</pre></div>"
            elif action in ("replay", "counterfactual"):
                if STATE["trace"] is None:
                    raise RuntimeError("Record a live run first (step 1), then replay it.")
                if action == "replay":
                    r = replay(STATE["trace"])
                    result = f"<div class='card'><h2>Deterministic replay</h2><pre>{html.escape(json.dumps(r, indent=2))}</pre></div>"
                else:
                    seq = next(e.seq for e in STATE["trace"].events if e.name == "get_carrier_events")
                    new = copy.deepcopy(STATE["trace"].events[seq].response); new["delay_hours"] = 6
                    r = counterfactual(STATE["trace"], seq, new, fallback_world=World())
                    result = f"<div class='card'><h2>Counterfactual replay</h2><pre>{html.escape(json.dumps(r, indent=2, default=str))}</pre></div>"
            elif action == "benchmark":
                r = run_benchmark()
                result = ("<div class='card'><h2>Benchmark: reproduce yesterday's decision today</h2>"
                          f"<p>Structured logs + live rerun: <b>{r['baseline_reproduced']}/{r['n']}</b> reproduced<br>"
                          f"Recorded replay: <b>{r['replay_reproduced']}/{r['n']}</b> reproduced</p>"
                          f"<pre>{html.escape(json.dumps(r['by_category'], indent=2))}</pre></div>")
            else:
                result = ""
        except Exception as exc:
            result = f"<div class='card'><h2>Could not run</h2><pre>{html.escape(str(exc))}</pre></div>"
        self._send(_page(result))

def serve(port=8765):
    print(f"Agent Flight Recorder UI: http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
