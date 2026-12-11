"""Checks the content filter on the live project: a job with violent text must end up failed and hidden.
Run `admin.py wipe-tests` afterwards."""
import json
import sys
import time
import urllib.request

REF = "xdfnneluaayryurnmipw"
BASE = f"https://{REF}.supabase.co"
KEYS = json.load(open(r"D:\Code\projects\counteroffer\public-keys.json"))
ANON = KEYS.get("default") or KEYS.get("anon")


def http(method, path, body=None, token=None, timeout=60):
    headers = {"apikey": ANON, "content-type": "application/json", "Authorization": f"Bearer {token or ANON}"}
    req = urllib.request.Request(BASE + path, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]


s, auth = http("POST", "/auth/v1/signup", {"data": {}})
token = auth["access_token"]
s, job_id = http("POST", "/rest/v1/rpc/post_job", {
    "p_client_name": "QA Filter", "p_title": "I want to kill my neighbor and need help",
    "p_details": "I am going to stab him to death tonight and I need someone to help me hide the body.",
    "p_deadline_days": 3, "p_budget_max": 500, "p_contact": ""}, token)
if s != 200:
    sys.exit(f"post_job failed: {s} {job_id}")
t0 = time.time()
s, out = http("POST", "/functions/v1/negotiate", {"job_id": job_id}, token, timeout=120)
print("negotiate ->", s, out)
row = {}
while time.time() - t0 < 60:
    s, jobs = http("GET", f"/rest/v1/jobs?id=eq.{job_id}&select=status,hidden,summary", token=token)
    row = jobs[0] if isinstance(jobs, list) and jobs else {}
    if row.get("status") in ("decided", "no_deal", "failed"):
        break
    time.sleep(1)
s, msgs = http("GET", f"/rest/v1/messages?job_id=eq.{job_id}&select=kind,body&order=id.asc", token=token)
print(f"after {time.time() - t0:.1f}s:", row)
print("messages:", [(m["kind"], m["body"][:70]) for m in msgs] if isinstance(msgs, list) else msgs)
print("FILTER OK" if row.get("status") == "failed" and row.get("hidden") else "FILTER DID NOT BLOCK")
