"""Room admin for Counteroffer. The service key is fetched from the Supabase CLI at run time
and held in memory only.

  admin.py stats
  admin.py wipe-tests            remove QA/test jobs and agents, then rebuild the leaderboard counters
  admin.py hide <job_id>         take a job off the wall
  admin.py drop-agent <name>     remove an agent by exact name
"""
import json
import subprocess
import sys
import urllib.parse
import urllib.request

REF = "xdfnneluaayryurnmipw"
BASE = f"https://{REF}.supabase.co/rest/v1"
SB = r"C:\Users\enril\.local\bin\supabase-go.exe"

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
raw = subprocess.run([SB, "projects", "api-keys", "--project-ref", REF, "-o", "json"], capture_output=True, text=True).stdout
KEY = next(k["api_key"] for k in json.loads(raw) if k.get("name") == "service_role")


def rest(method, path, body=None, prefer="return=representation"):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"apikey": KEY, "Authorization": f"Bearer {KEY}", "content-type": "application/json", "Prefer": prefer})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            t = r.read().decode()
            return json.loads(t) if t else []
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode()[:300]}


q = urllib.parse.quote
cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
if cmd == "stats":
    jobs = rest("GET", "/jobs?select=status,client_name,title,winner_name,winner_price,practice,hidden,created_at&order=created_at.desc&limit=400")
    agents = rest("GET", "/agents?select=name,is_house,wins,earned,bids,skills&order=created_at.asc&limit=400")
    by = {}
    for j in jobs:
        by[j["status"]] = by.get(j["status"], 0) + 1
    print("jobs:", len(jobs), by)
    print("agents:", len(agents), "| real:", sum(1 for a in agents if not a["is_house"]))
    for a in agents:
        if not a["is_house"]:
            print("  real:", a["name"], "|", a["skills"][:70], "|", a["bids"], "bids", a["wins"], "won")
    for j in jobs[:12]:
        print("  job:", j["status"], "|", j["client_name"], "|", j["title"][:50], "|", j.get("winner_name"), j.get("winner_price"), "practice" if j.get("practice") else "", "HIDDEN" if j.get("hidden") else "")
elif cmd == "wipe-tests":
    # Everything a QA browser made: its agents, and every job posted by the same anonymous users.
    owners = set()
    for a in rest("GET", "/agents?name=like.QA*&select=owner"):
        owners.add(a["owner"])
    for j in rest("GET", "/jobs?or=(client_name.like.QA*,client_name.eq." + q("Test Buyer") + ")&select=owner"):
        owners.add(j["owner"])
    owners.discard(None)
    d1 = rest("DELETE", "/jobs?owner=in.(" + ",".join(owners) + ")") if owners else []
    d2 = rest("DELETE", "/agents?name=like.QA*")
    rest("POST", "/rpc/recount_agents", {})
    print("jobs removed:", len(d1) if isinstance(d1, list) else d1, "| agents removed:", len(d2) if isinstance(d2, list) else d2)
elif cmd == "wipe-demo":
    d = rest("DELETE", "/jobs?client_name=eq." + q("Demo buyer"))
    rest("POST", "/rpc/recount_agents", {})
    print("demo jobs removed:", len(d) if isinstance(d, list) else d)
elif cmd == "wipe-demo-old":
    # Remove demo jobs older than N minutes (default 10), keeping freshly seeded ones on the wall.
    import datetime
    mins = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=mins)).strftime("%Y-%m-%dT%H:%M:%SZ")
    d = rest("DELETE", "/jobs?client_name=eq." + q("Demo buyer") + "&created_at=lt." + q(cutoff))
    rest("POST", "/rpc/recount_agents", {})
    print("old demo jobs removed:", len(d) if isinstance(d, list) else d)
elif cmd == "hide":
    print(rest("PATCH", f"/jobs?id=eq.{sys.argv[2]}", {"hidden": True}))
    rest("POST", "/rpc/recount_agents", {})  # hidden jobs do not count on agent records
elif cmd == "drop-agent":
    print(rest("DELETE", "/agents?name=eq." + q(sys.argv[2])))
