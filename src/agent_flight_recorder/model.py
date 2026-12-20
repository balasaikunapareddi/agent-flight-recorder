"""Live Gemini client (stdlib only). No key -> a clear error, never a fake answer."""
from __future__ import annotations
import json, os, urllib.request, urllib.error
from .prompts import classify_prompt
from .guardrails import check_label

MODEL_ID = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

def gemini_classify(request: dict) -> dict:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set. Get a free key from Google AI Studio "
                           "and run: GEMINI_API_KEY=... python -m agent_flight_recorder live")
    body = {"contents": [{"parts": [{"text": classify_prompt(request["message"])}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    req = urllib.request.Request(ENDPOINT.format(model=MODEL_ID),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini HTTP {e.code}: {e.read().decode(errors='replace')[:300]}") from e
    text = payload["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(text)
    return {"label": check_label(str(parsed["label"])),
            "confidence": float(parsed.get("confidence", 0.0)), "model": MODEL_ID}
