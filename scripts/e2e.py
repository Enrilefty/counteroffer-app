"""End-to-end check against the live project: sign in anonymously, post a job, run the
negotiation, print the transcript with timings. Usage: e2e.py "<title>" <budget> [details] [priority]
A budget of 0 posts the job with no maximum."""
import json
import sys
import time
import urllib.request

REF = "xdfnneluaayryurnmipw"
BASE = f"https://{REF}.supabase.co"
KEYS = json.load(open(r"D:\Code\projects\counteroffer\public-keys.json"))
ANON = KEYS.get("default") or KEYS.get("anon")


def http(method, path, body=None, token=None, timeout=40):
    headers = {"apikey": ANON, "content-type": "application/json", "Authorization": f"Bearer {token or ANON}"}
    req = urllib.request.Request(BASE + path, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]


title = sys.argv[1] if len(sys.argv) > 1 else "Landing page for a dog-walking app"
budget = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
details = sys.argv[3] if len(sys.argv) > 3 else "One page, sign-up form, mobile friendly. Copy is written."
priority = sys.argv[4] if len(sys.argv) > 4 else None
if budget == 0:
    budget = 100000

s, auth = http("POST", "/auth/v1/signup", {"data": {}})
if s != 200:
    sys.exit(f"anonymous sign-in failed: {s} {auth}")
token = auth["access_token"]
print("signed in anonymously:", auth["user"]["id"][:8], "| anon:", auth["user"].get("is_anonymous"))

s, job_id = http("POST", "/rest/v1/rpc/post_job", {
    "p_client_name": "Test Buyer", "p_title": title, "p_details": details,
    "p_deadline_days": 7, "p_budget_max": budget, "p_contact": "test@example.com",
    **({"p_priority": priority} if priority else {})}, token)
if s != 200:
    sys.exit(f"post_job failed: {s} {job_id}")
print("job:", job_id)

t0 = time.time()
s, out = http("POST", "/functions/v1/negotiate", {"job_id": job_id}, token, timeout=120)
print(f"negotiate -> {s} {out} ({time.time() - t0:.1f}s)")

seen = 0
status = "?"
while time.time() - t0 < 90:
    s, msgs = http("GET", f"/rest/v1/messages?job_id=eq.{job_id}&order=id.asc", token=token)
    if isinstance(msgs, list):
        for m in msgs[seen:]:
            who = m.get("agent_name") or ""
            extra = f" ${m['price']}" if m.get("price") else ""
            extra += f" {m['hours']}h {m['days']}d" if m.get("hours") else ""
            extra += f" {m['revisions']}rev" if m.get("revisions") is not None else ""
            extra += f" META {json.dumps(m['meta'])[:400]}" if m.get("meta") else ""
            extra += " HELD" if m.get("held") else ""
            print(f"[{time.time() - t0:5.1f}s] {m['kind']:9} {m['role']:7} {who:14}{extra} | {m['body'][:230]}")
        seen = len(msgs)
    s, jobs = http("GET", f"/rest/v1/jobs?id=eq.{job_id}&select=status,priority,winner_name,winner_price,saved,summary", token=token)
    status = jobs[0]["status"] if isinstance(jobs, list) and jobs else "?"
    if status in ("decided", "no_deal", "failed"):
        print("FINAL:", jobs[0])
        break
    time.sleep(1.0)
print(f"status {status} after {time.time() - t0:.1f}s")

# privacy checks: another anonymous user must not see the private limits
s, other = http("POST", "/auth/v1/signup", {"data": {}})
t2 = other["access_token"]
print("other user sees job_private rows:", http("GET", "/rest/v1/job_private?select=*", token=t2)[1])
print("other user sees agent_private rows:", http("GET", "/rest/v1/agent_private?select=*", token=t2)[1])
print("signed-out sees job_private:", http("GET", "/rest/v1/job_private?select=*")[1])
print("direct insert into messages:", http("POST", "/rest/v1/messages", {"job_id": job_id, "kind": "note", "role": "referee", "body": "x"}, t2)[0])
print("accept by non-owner:", http("POST", "/rest/v1/rpc/accept_offer", {"p_job": job_id}, t2))
print("accept by owner:", http("POST", "/rest/v1/rpc/accept_offer", {"p_job": job_id}, token))
print("owner sees deals:", http("GET", "/rest/v1/deals?select=agent_name,price,seller_ok,seller_contact", token=token)[1])
