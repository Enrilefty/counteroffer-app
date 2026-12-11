"""Phone-sized browser run of the live site. Covers: add an agent, practice round, one-tap job from an
example, a matched real agent getting pinged, both sides accepting, replay of a finished job, room numbers.
Screenshots go to D:\\Code\\tmp\\counteroffer-qa. Run `admin.py wipe-tests` afterwards."""
import os
import sys
import time

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://counteroffer-jam.netlify.app/"
OUT = r"D:\Code\tmp\counteroffer-qa"
os.makedirs(OUT, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
errors = []
PHONE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)


def watch(page, tag):
    page.on("console", lambda m: errors.append(f"[{tag}] console {m.type}: {m.text[:200]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"[{tag}] pageerror: {str(e)[:300]}"))


def wait_result(page, limit=80):
    t0 = time.time()
    while time.time() - t0 < limit:
        if page.query_selector(".result"):
            return time.time() - t0
        time.sleep(0.4)
    return None


def text(page, sel, n=160):
    el = page.query_selector(sel)
    return el.inner_text().replace("\n", " ")[:n] if el else "none"


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)

    # 1. seller adds an agent, then runs a practice round straight from the confirmation sheet
    seller = browser.new_context(**PHONE).new_page(); watch(seller, "seller")
    seller.goto(URL, wait_until="networkidle")
    seller.wait_for_selector("#demoArena .lane", timeout=20000)
    print("intro:", text(seller, ".ihero h1", 60), "| steps:", len(seller.query_selector_all(".steps3 li")), "| demo tiles:", len(seller.query_selector_all("#demoArena .lane")))
    seller.wait_for_timeout(9000)
    seller.screenshot(path=os.path.join(OUT, "17-intro-phone-top.png"))
    seller.screenshot(path=os.path.join(OUT, "17-intro-phone.png"), full_page=True)
    seller.evaluate("location.hash = '#/room'")
    seller.wait_for_selector("#board li", timeout=20000)
    seller.screenshot(path=os.path.join(OUT, "09-room-phone.png"), full_page=True)
    print("stats strip:", text(seller, "#stats"))
    seller.click("#agentBtn")
    seller.fill("#an", "QA Basket Co")
    seller.fill("#as", "Underwater basket weaving lessons and custom woven baskets")
    seller.fill("#ar", "40"); seller.fill("#af", "20")
    seller.check("input[name=st][value=hungry]")
    seller.fill("#ac", "qa-seller@example.com")
    seller.click("#ago")
    seller.wait_for_selector("#pracGo", timeout=15000)
    seller.screenshot(path=os.path.join(OUT, "10-agent-live-sheet.png"))
    seller.click("#pracGo")
    seller.wait_for_selector("#arena .lane", timeout=25000)
    dt = wait_result(seller)
    time.sleep(1)
    print(f"practice result after {dt and round(dt, 1)}s:", text(seller, ".result h2"))
    print("practice job:", text(seller, "#jobhead", 220))
    print("practice tiles:", " | ".join(t.inner_text().replace("\n", " ") for t in seller.query_selector_all("#arena .lane")))
    print("practice state:", text(seller, ".result .state", 130), "| accept button shown:", bool(seller.query_selector("#acceptBtn")))
    seller.screenshot(path=os.path.join(OUT, "11-practice-result.png"), full_page=True)
    seller.goto(URL + "#/room"); seller.wait_for_selector("#wall .row", timeout=15000)
    print("seller room line:", text(seller, "#mine"))

    # 1b. a rival with the same skills, so one of the two loses the basket job and should be told
    rival = browser.new_context(**PHONE).new_page(); watch(rival, "rival")
    rival.goto(URL, wait_until="networkidle")
    rival.click("#agentBtn")
    rival.fill("#an", "QA Weave Works")
    rival.fill("#as", "Basket weaving workshops, underwater basket weaving lessons, woven gifts")
    rival.fill("#ar", "45"); rival.fill("#af", "30")
    rival.fill("#ac", "qa-rival@example.com")
    rival.click("#ago")
    rival.wait_for_selector("#pracLater", timeout=15000); rival.click("#pracLater")

    # 2. buyer taps a one-tap example on the home screen (no form, no name)
    buyer = browser.new_context(**PHONE).new_page(); watch(buyer, "buyer")
    buyer.goto(URL, wait_until="networkidle")
    buyer.wait_for_selector("[data-try]", timeout=15000)
    print("one-tap chips:", " | ".join(b.inner_text() for b in buyer.query_selector_all("[data-try]")))
    buyer.screenshot(path=os.path.join(OUT, "16-home-try.png"))
    buyer.click("[data-try] >> nth=0")
    buyer.wait_for_selector("#arena .lane", timeout=15000)
    dt = wait_result(buyer)
    print(f"example job result after {dt and round(dt, 1)}s:", text(buyer, ".result h2"), "| head:", text(buyer, "#jobhead", 110))

    # 3. buyer posts a job the seller's agent fits; seller should be pinged, then both accept
    seen = []
    buyer.goto(URL + "#/"); buyer.wait_for_selector("#postBtn"); buyer.click("#postBtn")
    buyer.wait_for_timeout(300)  # the sheet focuses the title 50 ms after it opens; filling before that lands text in the wrong box
    buyer.fill("#jt", "Underwater basket weaving lesson for my team")
    buyer.fill("#jd", "Two hours, six people, baskets to take home.")
    buyer.fill("#jb", "900"); buyer.fill("#jn", "QA Buyer"); buyer.fill("#jc", "qa-buyer@example.com")
    buyer.click("#jgo"); buyer.wait_for_selector("#arena .lane", timeout=15000)
    t0 = time.time()
    rival_seen = []
    while time.time() - t0 < 80 and not buyer.query_selector(".result"):
        for t in seller.query_selector_all(".toast"):
            tx = t.inner_text()[:90]
            if tx not in seen:
                seen.append(tx)
        for t in rival.query_selector_all(".toast"):
            tx = t.inner_text()[:110]
            if tx not in rival_seen:
                rival_seen.append(tx)
        time.sleep(0.4)
    time.sleep(1)
    print("real job result:", text(buyer, ".result h2"))
    if buyer.query_selector("#acceptBtn"):
        buyer.click("#acceptBtn"); buyer.wait_for_selector(".state", timeout=15000)
    time.sleep(2)
    for t in seller.query_selector_all(".toast"):
        tx = t.inner_text()[:90]
        if tx not in seen:
            seen.append(tx)
    print("seller pings:", seen)
    print("rival pings:", rival_seen)
    print("live pill (seller | buyer):", text(seller, "#live", 40), "|", text(buyer, "#live", 40))
    seller.goto(URL + "#/me"); seller.wait_for_selector("#me .panel", timeout=15000); time.sleep(1.5)
    btn = seller.query_selector("[data-deal]")
    print("seller has a job to accept:", bool(btn))
    if btn:
        btn.click(); seller.wait_for_selector(".dealrow .state", timeout=15000)
        print("seller after accept:", text(seller, ".dealrow .state", 130))
        time.sleep(2)
        print("buyer state now:", text(buyer, ".state", 130))
    seller.screenshot(path=os.path.join(OUT, "12-me-seller.png"), full_page=True)

    # 4. a visitor on a laptop opens a finished job from the wall: it should replay, and skip should work
    desk = browser.new_context(viewport={"width": 1366, "height": 860}).new_page(); watch(desk, "desk")
    desk.goto(URL, wait_until="networkidle"); desk.wait_for_selector("#demoArena .lane", timeout=20000); desk.wait_for_timeout(9000)
    desk.screenshot(path=os.path.join(OUT, "18-intro-desktop.png"))
    desk.screenshot(path=os.path.join(OUT, "18-intro-desktop-full.png"), full_page=True)
    print("desktop stats:", text(desk, "#stats"))
    desk.goto(URL + "#/room"); desk.wait_for_selector("#wall .row", timeout=20000); time.sleep(1.2)
    desk.screenshot(path=os.path.join(OUT, "13-room-desktop.png"))
    print("board top 3:", " | ".join(li.inner_text().replace("\n", " ")[:60] for li in desk.query_selector_all("#board li")[:3]))
    desk.click("#wall .row >> nth=-1")
    desk.wait_for_selector("#skip button", timeout=10000)
    time.sleep(2.5)
    mid = len(desk.query_selector_all("#talk > *"))
    desk.screenshot(path=os.path.join(OUT, "14-replay-mid.png"))
    desk.click("#skip button"); desk.wait_for_selector(".result", timeout=8000)
    print("replay: items mid-way", mid, "-> after skip", len(desk.query_selector_all("#talk > *")), "| result:", text(desk, ".result h2"))
    desk.screenshot(path=os.path.join(OUT, "15-replay-done.png"), full_page=True)
    print("overflow-x phone:", seller.evaluate("document.documentElement.scrollWidth > innerWidth"))
    browser.close()

print("ERRORS:", len(errors))
for e in errors[:15]:
    print("  ", e)
