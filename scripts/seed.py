"""Post a few clearly labelled demo jobs so the wall is not empty when the first people arrive."""
import json
import sys
import threading
import time
import urllib.request

REF = "xdfnneluaayryurnmipw"
BASE = f"https://{REF}.supabase.co"
KEYS = json.load(open(r"D:\Code\projects\counteroffer\public-keys.json"))
ANON = KEYS.get("default") or KEYS.get("anon")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

JOBS = [
    ("Landing page for a dog-walking app", "One page with a sign-up form, mobile friendly. The copy is written.", 1400, 7),
    ("30-second demo video of my hackathon project", "Screen recording provided. Needs captions, music and a title card.", 800, 2),
    ("Chatbot that answers questions from our help docs", "About 40 help articles. Needs to run inside our web app.", 2500, 14),
]


def http(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"apikey": ANON, "content-type": "application/json", "Authorization": f"Bearer {token or ANON}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            t = r.read().decode()
            return r.status, (json.loads(t) if t else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def run(job):
    title, details, budget, days = job
    s, auth = http("POST", "/auth/v1/signup", {"data": {}})
    token = auth["access_token"]
    s, job_id = http("POST", "/rest/v1/rpc/post_job", {"p_client_name": "Demo buyer", "p_title": title, "p_details": details,
                                                        "p_deadline_days": days, "p_budget_max": budget, "p_contact": ""}, token)
    http("POST", "/functions/v1/negotiate", {"job_id": job_id}, token)
    for _ in range(60):
        s, rows = http("GET", f"/rest/v1/jobs?id=eq.{job_id}&select=status,winner_name,winner_price,saved", token=token)
        if isinstance(rows, list) and rows and rows[0]["status"] in ("decided", "no_deal", "failed"):
            print(title[:44], "->", rows[0])
            return
        time.sleep(1)
    print(title[:44], "-> timed out")


threads = [threading.Thread(target=run, args=(j,)) for j in JOBS]
for t in threads:
    t.start(); time.sleep(4)
for t in threads:
    t.join()
