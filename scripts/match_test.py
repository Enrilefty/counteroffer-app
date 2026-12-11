"""Compares the two shortlists for a job text on the live project: word overlap alone (candidate_agents)
and meaning plus word overlap (candidate_agents_hybrid). Keys are read at run time and never printed.
Usage: match_test.py "<job text>" """
import json
import pathlib
import subprocess
import sys
import urllib.request

REF = "xdfnneluaayryurnmipw"
BASE = f"https://{REF}.supabase.co/rest/v1"
SB = r"C:\Users\enril\.local\bin\supabase-go.exe"
RELAY = "https://trialtwin-jam.netlify.app/api/cx"
root = pathlib.Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

env = dict(line.split("=", 1) for line in (root / ".env.local").read_text(encoding="utf-8").splitlines() if "=" in line)
raw = subprocess.run([SB, "projects", "api-keys", "--project-ref", REF, "-o", "json"], capture_output=True, text=True).stdout
KEY = next(k["api_key"] for k in json.loads(raw) if k.get("name") == "service_role")


def post(url, body, headers):
    req = urllib.request.Request(url, method="POST", data=json.dumps(body).encode(), headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode()[:300]}


text = sys.argv[1] if len(sys.argv) > 1 else "30-second demo video of my product"
sb = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
emb = post(RELAY, {"path": "embeddings", "body": {"model": "text-embedding-3-small", "input": [text], "dimensions": 512}},
           {"x-cx-key": env["CX_PROXY_KEY"].strip()})
if "data" not in emb:
    sys.exit(f"embedding failed: {str(emb)[:200]}")
vec = emb["data"][0]["embedding"]
old = post(BASE + "/rpc/candidate_agents", {"p_text": text, "p_exclude": None, "p_limit": 8}, sb)
new = post(BASE + "/rpc/candidate_agents_hybrid", {"p_text": text, "p_embedding": vec, "p_exclude": None, "p_limit": 8}, sb)
print("job:", text)
print("words only :", [(r["name"], round(r["score"], 3)) for r in old] if isinstance(old, list) else old)
print("by meaning :", [(r["name"], round(r["score"], 3)) for r in new] if isinstance(new, list) else new)
