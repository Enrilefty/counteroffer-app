"""List models through the relay and time a small structured call on a few candidates."""
import json
import sys
import time
import urllib.request

URL = "https://trialtwin-jam.netlify.app/api/cx"
KEY = [l.split("=", 1)[1].strip() for l in open(r"D:\Code\projects\counteroffer\.env.local") if l.startswith("CX_PROXY_KEY=")][0]


def call(method, payload=None, timeout=40):
    req = urllib.request.Request(URL, method=method, headers={"x-cx-key": KEY, "content-type": "application/json"},
                                 data=json.dumps(payload).encode() if payload else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


if len(sys.argv) > 1 and sys.argv[1] == "list":
    status, body = call("GET")
    ids = body.get("ids", []) if isinstance(body, dict) else []
    print(status, len(ids), "models")
    keep = [i for i in ids if not any(x in i for x in ("embed", "tts", "whisper", "dall", "image", "audio", "realtime", "transcribe", "moderation", "sora", "search", "ft:"))]
    print("\n".join(keep))
    sys.exit()

schema = {"type": "object", "additionalProperties": False, "required": ["hours", "price", "pitch"],
          "properties": {"hours": {"type": "integer"}, "price": {"type": "integer"}, "pitch": {"type": "string"}}}
for spec in sys.argv[1:]:
    model, _, extra = spec.partition("+")
    body = {"model": model, "messages": [
        {"role": "system", "content": "You are a freelance designer's bidding agent. Floor $60/hour. Plain English."},
        {"role": "user", "content": "Job: logo for a coffee cart, needed in 5 days. Give hours, a fixed price and a pitch under 30 words."}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "quote", "strict": True, "schema": schema}}}
    if extra:
        body.update(json.loads(extra))
    t = time.time()
    status, out = call("POST", {"path": "chat/completions", "body": body})
    dt = time.time() - t
    if status == 200:
        print(f"{spec}: {dt:.1f}s ->", out["choices"][0]["message"]["content"][:160], "| usage", out.get("usage", {}).get("completion_tokens"))
    else:
        print(f"{spec}: {dt:.1f}s -> HTTP {status} {str(out)[:220]}")
