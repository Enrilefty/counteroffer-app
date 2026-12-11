"""Bidding-window check against the live project. A buyer posts a job and keeps bidding open; after it is decided,
a second person adds an agent, which makes one late offer. Prints the transcript tail and the job row.
The agent is named "QA ..." so `admin.py wipe-tests` removes it; hide the job with `admin.py hide <job_id>`."""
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


def http(method, path, body=None, token=None, timeout=60):
    headers = {"apikey": ANON, "content-type": "application/json", "Authorization": f"Bearer {token or ANON}"}
    req = urllib.request.Request(BASE + path, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def signin():
    s, auth = http("POST", "/auth/v1/signup", {"data": {}})
    if s != 200:
        sys.exit(f"sign-in failed: {s} {auth}")
    return auth["access_token"]


def job_row(job_id, token):
    s, rows = http("GET", f"/rest/v1/jobs?id=eq.{job_id}&select=status,winner_name,winner_price,saved,summary,open_until", token=token)
    return rows[0] if isinstance(rows, list) and rows else {}


def messages(job_id, token):
    s, rows = http("GET", f"/rest/v1/messages?job_id=eq.{job_id}&order=id.asc", token=token)
    return rows if isinstance(rows, list) else []


buyer, seller = signin(), signin()
s, job_id = http("POST", "/rest/v1/rpc/post_job", {
    "p_client_name": "Test Buyer", "p_title": "Product photos for a candle shop",
    "p_details": "Twelve candles on a plain background plus four lifestyle shots, retouched, for an online store.",
    "p_deadline_days": 7, "p_budget_max": 900, "p_contact": "test@example.com"}, buyer)
print("job:", job_id)
print("stranger sets the window ->", http("POST", "/rest/v1/rpc/set_job_window", {"p_job": job_id, "p_minutes": 10}, seller)[0], "(expect 400)")
print("buyer sets the window ->", http("POST", "/rest/v1/rpc/set_job_window", {"p_job": job_id, "p_minutes": 10}, buyer))

t0 = time.time()
http("POST", "/functions/v1/negotiate", {"job_id": job_id}, buyer, timeout=120)
while time.time() - t0 < 90 and job_row(job_id, buyer).get("status") not in ("decided", "no_deal", "failed"):
    time.sleep(1.5)
first = job_row(job_id, buyer)
print(f"first result after {time.time() - t0:.0f}s:", first)
before = len(messages(job_id, buyer))

s, out = http("POST", "/rest/v1/rpc/save_agent", {
    "p_name": "QA Lens Studio", "p_skills": "Product photography: studio shots on plain backgrounds, lifestyle photos, retouching, online store listings",
    "p_style": "hungry", "p_rate_ask": 60, "p_rate_floor": 35, "p_contact": "qa-seller@example.com"}, seller)
print("agent saved ->", s)
t1 = time.time()
# Four calls at the same moment: only one may claim the job, and only one late offer may be written.
results = []
threads = [threading.Thread(target=lambda: results.append(http("POST", "/functions/v1/negotiate", {"challenge": True}, seller, timeout=120)))
           for _ in range(4)]
for t in threads:
    t.start()
for t in threads:
    t.join()
claimed = sum(1 for st, out in results if st == 200 and isinstance(out, dict) and job_id in (out.get("jobs") or []))
print("four late-offer calls at once -> statuses", sorted(st for st, _ in results), "| calls that claimed the job:", claimed, "(expect 1)")
done = False
while time.time() - t1 < 60 and not done:
    time.sleep(1.5)
    tail = messages(job_id, buyer)[before:]
    done = any(m["kind"] == "match" and ("the lead" in m["body"] or "stands" in m["body"]) for m in tail)
for m in messages(job_id, buyer)[before:]:
    extra = f" ${m['price']} {m['hours']}h {m['days']}d" if m.get("price") and m.get("hours") else ""
    print(f"  {m['kind']:9} {m['role']:7} {(m.get('agent_name') or ''):15}{extra} | {m['body'][:200]}")
print(f"after the late offer ({time.time() - t1:.0f}s):", job_row(job_id, buyer))
late = [m for m in messages(job_id, buyer)[before:] if m["kind"] == "quote"]
print("late quotes written:", len(late), "(expect 1) | any 'held' flag in the transcript:", any(m.get("held") for m in messages(job_id, buyer)), "(expect False)")
print("second late offer call ->", http("POST", "/functions/v1/negotiate", {"challenge": True}, seller, timeout=60), "(expect no jobs)")
now = job_row(job_id, buyer)
print("accept with a stale price ->", http("POST", "/rest/v1/rpc/accept_offer", {"p_job": job_id, "p_price": int(now.get("winner_price") or 0) + 1}, buyer), "(expect 400, offer changed)")
print("buyer accepts ->", http("POST", "/rest/v1/rpc/accept_offer", {"p_job": job_id, "p_price": now.get("winner_price")}, buyer)[0], "| open_until now:", job_row(job_id, buyer).get("open_until"))
print("cleanup: admin.py wipe-tests ; admin.py hide", job_id)
