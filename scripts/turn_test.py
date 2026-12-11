"""Hands-on check against the live project. A seller and a buyer both take the wheel, then play every turn by
hand through the same RPCs the page uses: the opening bid, the pushback target, the final bid and the pick.
Prints what each side was shown, what it sent, and what the transcript recorded.
The agent is named "QA ..." and the buyer "Test Buyer", so `admin.py wipe-tests` removes everything afterwards."""
import json
import sys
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


def guest():
    s, auth = http("POST", "/auth/v1/signup", {"data": {}})
    if s != 200:
        sys.exit(f"guest sign-in failed: {s} {auth}")
    return auth["access_token"]


def waiting(token):
    s, rows = http("GET", "/rest/v1/turns?status=eq.waiting&select=*&order=created_at.asc", token=token)
    return rows if isinstance(rows, list) else []


def job_row(job_id, token):
    s, rows = http("GET", f"/rest/v1/jobs?id=eq.{job_id}&select=status,human,winner_name,winner_price,summary", token=token)
    return rows[0] if isinstance(rows, list) and rows else {}


buyer, seller, stranger = guest(), guest(), guest()
s, out = http("POST", "/rest/v1/rpc/save_agent", {
    "p_name": "QA Wheel Studio", "p_skills": "Underwater basket weaving lessons and team workshops, all materials included",
    "p_style": "fair", "p_rate_ask": 80, "p_rate_floor": 40, "p_contact": "qa-seller@example.com"}, seller)
print("agent saved ->", s)
print("seller takes the wheel ->", http("POST", "/rest/v1/rpc/set_driving", {"p_on": True}, seller)[0],
      "| buyer takes the wheel ->", http("POST", "/rest/v1/rpc/set_driving", {"p_on": True}, buyer)[0])
s, job_id = http("POST", "/rest/v1/rpc/post_job", {
    "p_client_name": "Test Buyer", "p_title": "Underwater basket weaving lesson for my team",
    "p_details": "A two hour beginner lesson for six people at our office pool.", "p_deadline_days": 7,
    "p_budget_max": 900, "p_contact": "test@example.com", "p_priority": "balanced"}, buyer)
print("job:", job_id)
t0 = time.time()
print("negotiate ->", http("POST", "/functions/v1/negotiate", {"job_id": job_id}, buyer, timeout=120)[0])

played, labels, renewed, sent = set(), [], time.time(), {}
while time.time() - t0 < 170:
    time.sleep(0.8)
    if time.time() - renewed > 25:
        http("POST", "/rest/v1/rpc/set_driving", {"p_on": True}, seller)
        http("POST", "/rest/v1/rpc/set_driving", {"p_on": True}, buyer)
        renewed = time.time()
    j = job_row(job_id, buyer)
    if j.get("human") and (not labels or labels[-1] != j["human"]):
        labels.append(j["human"])
    for who, token in (("seller", seller), ("buyer", buyer)):
        for t in waiting(token):
            if t["id"] in played:
                continue
            played.add(t["id"])
            p, kind = t["proposal"], t["kind"]
            if kind == "quote":
                choice = {"price": max(p["min"], p["price"] - 20), "days": p["days"], "revisions": 3}
                shown = f"draft ${p['price']} {p['hours']}h {p['days']}d {p['revisions']}rev, floor ${p['min']}, ceiling ${p['max']}"
            elif kind == "final":
                choice = {"price": max(p["min"], min(p["max"], p["lowest"] - 5)), "days": max(1, p["days"] - 1), "revisions": p["revisions"]}
                shown = f"draft ${p['price']}, opened ${p['opening']['price']}, lowest rival ${p['lowest']}, floor ${p['min']} | buyer said: {p['said'][:70]}"
            elif kind == "push":
                choice = {"target": max(p["min"], p["target"] - 30), "focus": "speed"}
                shown = f"agent's target ${p['target']} (allowed ${p['min']} to ${p['max']}), quotes " + ", ".join(f"{q['name']} ${q['price']}" for q in p["quotes"])
            else:
                other = [o for o in p["offers"] if o["id"] != p["recommended"]]
                choice = {"agent": other[-1]["id"]}
                shown = "recommended " + next(o["name"] for o in p["offers"] if o["id"] == p["recommended"]) + " | offers " + \
                    ", ".join(f"{o['name']} ${o['price']}{' (over)' if o['over'] else ''}" for o in p["offers"]) + f" | picking {other[-1]['name']}"
            if kind == "quote":
                print("  stranger plays the seller's turn ->", http("POST", "/rest/v1/rpc/play_turn", {"p_turn": t["id"], "p_choice": {"price": 1}}, stranger)[1], "(expect False)",
                      "| stranger sees turns:", len(waiting(stranger)), "(expect 0)")
            ok = http("POST", "/rest/v1/rpc/play_turn", {"p_turn": t["id"], "p_choice": choice}, token)
            sent[kind] = choice
            print(f"[{time.time() - t0:5.1f}s] {who:6} {kind:5} {p['seconds']}s | shown: {shown}\n          sent {choice} -> {ok[1]}")
    if j.get("status") in ("decided", "no_deal", "failed"):
        break

print(f"finished after {time.time() - t0:.0f}s:", job_row(job_id, buyer))
print("room saw these waits:", labels)
s, msgs = http("GET", f"/rest/v1/messages?job_id=eq.{job_id}&order=id.asc&select=kind,role,agent_name,body,price,hours,days,revisions,meta", token=stranger)
for m in msgs if isinstance(msgs, list) else []:
    if m["kind"] == "match":
        continue
    by = " [human]" if (m.get("meta") or {}).get("human") else ""
    extra = f" ${m['price']} {m['hours']}h {m['days']}d {m['revisions']}rev" if m.get("price") and m.get("hours") else ""
    print(f"  {m['kind']:9} {m['role']:7} {(m.get('agent_name') or ''):16}{extra}{by} | {m['body'][:110]}")
mine = [m for m in (msgs if isinstance(msgs, list) else []) if m.get("agent_name") == "QA Wheel Studio" and m["role"] == "seller"]
q = next((m for m in mine if m["kind"] == "quote"), None)
f = next((m for m in mine if m["kind"] == "final"), None)
print("opening bid matches what the seller sent:", bool(q and "quote" in sent and q["price"] == sent["quote"]["price"] and q["revisions"] == 3),
      "| final bid matches:", bool(f and "final" in sent and f["price"] == sent["final"]["price"]))
print("late answer to a finished turn ->", http("POST", "/rest/v1/rpc/play_turn", {"p_turn": next(iter(played)), "p_choice": {"price": 5}}, seller)[1] if played else None, "(expect False)")
http("POST", "/rest/v1/rpc/set_driving", {"p_on": False}, seller)
http("POST", "/rest/v1/rpc/set_driving", {"p_on": False}, buyer)
print("cleanup: admin.py wipe-tests")
