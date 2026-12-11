"""Phone-size walk through hands-on control and the account sheets, with screenshots.

  1. A guest adds an agent, takes the wheel, runs a practice job and sets the opening bid and the final bid by hand.
  2. A guest posts a job with hands-on on, sets the pushback target and overrules the agent's pick.
  3. The account sheets. The two sign-in requests are answered inside this script, so the test email and
     password never leave this machine; everything else talks to the real backend.

The agent is named "QA ...", so `admin.py wipe-tests` removes part 1. Part 2 prints its job id: `admin.py hide <id>`.
Usage: hands_test.py [base url] [webkit] [parts, e.g. 13]   (screenshots go to D:\\Code\\tmp\\counteroffer-qa)"""
import base64
import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/"
ENGINE = sys.argv[2] if len(sys.argv) > 2 else "chrome"
PARTS = sys.argv[3] if len(sys.argv) > 3 else "123"
OUT = r"D:\Code\tmp\counteroffer-qa"
os.makedirs(OUT, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
errors = []


def shot(page, name):
    page.screenshot(path=os.path.join(OUT, f"hands-{name}.png"))


def panel(page):
    return " | ".join(x.strip() for x in page.inner_text("#move .mv").split("\n") if x.strip())[:420]


def new_page(p, b, drive=False):
    if ENGINE == "webkit":
        ctx = b.new_context(**p.devices["iPhone 14"])
    else:
        ctx = b.new_context(viewport={"width": 390, "height": 664}, device_scale_factor=2, is_mobile=True, has_touch=True)
    if drive:
        ctx.add_init_script("try { localStorage.setItem('cx_drive', '1'); } catch (e) {}")
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)[:300]))
    return ctx, page


def wait_move(page, label, timeout=70000):
    page.wait_for_function(
        "l => { const k = document.querySelector('#move.open .mk'); return k && k.textContent.includes(l) && document.querySelector('#mvSend'); }",
        arg=label, timeout=timeout)
    page.wait_for_timeout(450)


with sync_playwright() as p:
    b = p.webkit.launch() if ENGINE == "webkit" else p.chromium.launch(channel="chrome", headless=True)

    if "1" in PARTS:
        print("--- 1. seller at the wheel (practice job) ---")
        ctx, page = new_page(p, b)
        page.goto(URL + "#/me", wait_until="networkidle")
        page.wait_for_selector("#editAgent", timeout=20000)
        page.click("#editAgent")
        page.fill("#an", "QA Hand Studio")
        page.fill("#as", "Logo design, brand identity and simple one-page websites for small local shops")
        page.fill("#ar", "90")
        page.fill("#af", "55")
        page.click("#ago")
        page.wait_for_selector("#pracDrive", timeout=20000)
        page.wait_for_timeout(400)
        shot(page, "0-agent-live")
        page.click("#pracLater")
        page.wait_for_selector("#mePrac", timeout=20000)
        print("guest strip:", page.inner_text(".acct p")[:120])
        page.click("#meDrive")
        page.wait_for_function("document.querySelector('#meDrive') && /Hand it back/.test(document.querySelector('#meDrive').textContent)", timeout=10000)
        page.wait_for_timeout(700)
        shot(page, "1-me")
        page.click("#mePrac")
        page.wait_for_selector("#arena", timeout=40000)
        print("practice job:", page.url.split("/job/")[-1][:36])
        wait_move(page, "Opening bid")
        print("opening panel:", panel(page))
        box = page.evaluate("(() => { const r = document.querySelector('#move .mv').getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height), innerHeight]; })()")
        print("panel top / height / screen:", box, "| wheel strip:", page.inner_text("#wheel").replace("\n", " ")[:120])
        shot(page, "2-your-move-opening")
        page.click("#move [data-v] >> nth=1")
        page.click("#move [data-dr='1']")
        page.click("#move [data-dr='1']")
        page.click("#move [data-dd='-1']")
        page.wait_for_timeout(250)
        sent1 = page.inner_text("#mvSend")
        shot(page, "3-your-move-opening-set")
        page.click("#mvSend")
        page.wait_for_selector("#move .mdone", timeout=8000)
        print("sent:", sent1, "->", page.inner_text("#move .mdone"))
        wait_move(page, "Best and final", 90000)
        print("final panel:", panel(page))
        shot(page, "4-your-move-final")
        page.click("#move [data-dp='-1']")
        page.click("#move [data-dp='-1']")
        page.wait_for_timeout(250)
        sent2 = page.inner_text("#mvSend")
        page.click("#mvSend")
        page.wait_for_selector("#move .mdone", timeout=8000)
        print("sent:", sent2, "->", page.inner_text("#move .mdone"))
        page.wait_for_selector("#result .result", timeout=120000)
        page.wait_for_timeout(1500)
        print("result:", page.inner_text("#result .k"), "|", page.inner_text("#result h2").replace("\n", " "))
        print("by-hand lanes:", page.locator("#arena .ltag.byh").count(), "| by-hand transcript lines:", page.locator("#talk .hand").count(),
              "| panel closed:", not page.evaluate("document.querySelector('#move').classList.contains('open')"))
        page.evaluate("scrollTo(0, 0)")
        shot(page, "5-room-after")
        print("sideways overflow px:", page.evaluate("document.documentElement.scrollWidth - innerWidth"))
        ctx.close()

    if "2" in PARTS:
        print("--- 2. buyer at the wheel ---")
        ctx, page = new_page(p, b, drive=True)
        page.goto(URL, wait_until="networkidle")
        page.wait_for_selector("#askT", timeout=20000)
        page.fill("#askT", "a simple one-page website for my mobile dog grooming van")
        page.click("#askMax")
        page.fill("#askB", "900")
        page.click("#askGo")
        page.wait_for_selector("#arena", timeout=20000)
        print("job:", page.url.split("/job/")[-1][:36])
        page.wait_for_selector("#wheel p", timeout=20000)
        print("wheel strip:", page.inner_text("#wheel").replace("\n", " ")[:140])
        wait_move(page, "Pushback", 80000)
        print("push panel:", panel(page))
        shot(page, "6-your-move-push")
        page.click("#move [data-dp='-1']")
        page.click("#move [data-dp='-1']")
        page.click("#move [data-f='speed']")
        page.wait_for_timeout(250)
        sent = page.inner_text("#mvSend")
        page.click("#mvSend")
        page.wait_for_selector("#move .mdone", timeout=8000)
        print("sent:", sent, "->", page.inner_text("#move .mdone"))
        page.wait_for_timeout(2500)
        print("room says:", (page.inner_text("#stage") or "").replace("\n", " ")[:120])
        wait_move(page, "Pick the winner", 110000)
        print("pick panel:", panel(page))
        box = page.evaluate("(() => { const r = document.querySelector('#move .mv').getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height), innerHeight]; })()")
        print("panel top / height / screen:", box)
        shot(page, "7-your-move-pick")
        page.click("#move .mopt >> nth=1")
        page.wait_for_timeout(250)
        sent = page.inner_text("#mvSend")
        shot(page, "8-your-move-pick-changed")
        page.click("#mvSend")
        page.wait_for_selector("#move .mdone", timeout=8000)
        print("sent:", sent, "->", page.inner_text("#move .mdone"))
        page.wait_for_selector("#result .result", timeout=120000)
        page.wait_for_timeout(1500)
        print("result:", page.inner_text("#result .k"), "|", page.inner_text("#result h2").replace("\n", " "), "|", page.inner_text("#result .why")[:160])
        shot(page, "9-buyer-result")
        ctx.close()

    if "3" in PARTS:
        print("--- 3. account sheets (sign-in requests answered locally) ---")
        ctx, page = new_page(p, b)
        seen = {"put": 0, "token": 0}

        def fake_update(route):
            seen["put"] += 1
            body = json.loads(route.request.post_data or "{}")
            tok = route.request.headers.get("authorization", "").split(" ")[-1].split(".")
            sub = json.loads(base64.urlsafe_b64decode(tok[1] + "=" * (-len(tok[1]) % 4)))["sub"] if len(tok) == 3 else "0"
            route.fulfill(status=200, content_type="application/json", body=json.dumps({
                "id": sub, "aud": "authenticated", "role": "authenticated", "email": body.get("email"), "is_anonymous": False,
                "app_metadata": {"provider": "email", "providers": ["email"]}, "user_metadata": {}, "identities": [],
                "created_at": "2026-12-11T00:00:00Z", "updated_at": "2026-12-11T00:00:00Z"}))

        def fake_token(route):
            if "grant_type=password" not in route.request.url:
                return route.continue_()
            seen["token"] += 1
            route.fulfill(status=400, content_type="application/json",
                          body=json.dumps({"code": 400, "error_code": "invalid_credentials", "msg": "Invalid login credentials"}))

        page.route("**/auth/v1/user", lambda r: fake_update(r) if r.request.method == "PUT" else r.continue_())
        page.route("**/auth/v1/token**", fake_token)
        page.goto(URL + "#/me", wait_until="networkidle")
        page.wait_for_selector("#mkAcct", timeout=20000)
        shot(page, "10-me-guest")
        page.click("#mkAcct")
        page.wait_for_selector("#acForm", timeout=5000)
        page.wait_for_timeout(400)
        shot(page, "11-create-account")
        page.fill("#ae", "not-an-email")
        page.fill("#ap", "x")
        page.click("#acGo")
        print("bad email ->", page.inner_text("#acErr"))
        page.fill("#ae", "qa-local@example.test")
        page.fill("#ap", "short")
        page.click("#acGo")
        print("short password ->", page.inner_text("#acErr"), "| requests sent so far:", seen["put"])
        page.fill("#ap", "local-test-only-1")
        page.click("#acGo")
        page.wait_for_selector("#signOut", timeout=8000)
        print("after create ->", page.inner_text(".acct").replace("\n", " ")[:120], "| sheet closed:",
              not page.evaluate("document.querySelector('#veil').classList.contains('open')"), "| update requests:", seen["put"])
        page.wait_for_timeout(600)
        shot(page, "12-me-signed-in")
        page.click("#signOut")
        page.wait_for_selector("#signIn", timeout=20000)
        print("after sign out -> guest again:", page.inner_text(".acct p")[:60])
        page.click("#signIn")
        page.wait_for_selector("#acForm", timeout=5000)
        page.fill("#ae", "qa-local@example.test")
        page.fill("#ap", "local-test-only-1")
        page.wait_for_timeout(300)
        shot(page, "13-sign-in")
        page.click("#acGo")
        page.wait_for_function("document.querySelector('#acErr').textContent.length > 0", timeout=8000)
        print("wrong password ->", page.inner_text("#acErr"), "| button:", page.inner_text("#acGo"), "| sign-in requests:", seen["token"])
        focus = page.evaluate("document.querySelector('#sheet').contains(document.activeElement)")
        print("focus inside sheet:", focus, "| sheet label:", page.evaluate("document.querySelector('#sheet').getAttribute('aria-labelledby')"))
        ctx.close()

    if "4" in PARTS:
        print("--- 4. nobody answers: the agent moves, and the wheel is handed back ---")
        ctx, page = new_page(p, b, drive=True)
        page.goto(URL + "#/me", wait_until="networkidle")
        page.wait_for_selector("#editAgent", timeout=20000)
        page.click("#editAgent")
        page.fill("#an", "QA Idle Studio")
        page.fill("#as", "Bookkeeping clean-up and monthly reports for small restaurants")
        page.fill("#ar", "70")
        page.fill("#af", "45")
        page.click("#ago")
        page.wait_for_selector("#pracGo", timeout=20000)
        page.click("#pracGo")
        page.wait_for_selector("#arena", timeout=40000)
        wait_move(page, "Opening bid")
        print("panel open, hands off the screen…")
        page.wait_for_selector("#move .mdone", timeout=30000)
        print("when the clock ran out:", page.inner_text("#move .mdone"))
        page.wait_for_timeout(2600)
        print("panel closed:", not page.evaluate("document.querySelector('#move').classList.contains('open')"),
              "| wheel strip:", page.inner_text("#wheel").replace(chr(10), " ")[:90])
        page.wait_for_selector("#result .result", timeout=150000)
        print("finished:", page.inner_text("#result .k"), "| turns this page was asked:", page.evaluate("S.turnSeen.size"), "(expect 1)",
              "| by-hand marks:", page.locator("#talk .hand").count(), "(expect 0)")
        ctx.close()

    b.close()
print("console errors:", len(errors), errors[:5])
