"""Phone-sized browser run of the live site: add an agent, post a job, watch the negotiation,
accept the offer. Saves screenshots to D:\\Code\\tmp\\counteroffer-qa."""
import os
import sys
import time

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://counteroffer-jam.netlify.app/"
OUT = r"D:\Code\tmp\counteroffer-qa"
os.makedirs(OUT, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
errors = []


def watch(page, tag):
    page.on("console", lambda m: errors.append(f"[{tag}] console {m.type}: {m.text[:200]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"[{tag}] pageerror: {str(e)[:300]}"))


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)

    # --- seller on a phone: adds an agent that should match design jobs
    seller_ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    seller = seller_ctx.new_page(); watch(seller, "seller")
    seller.goto(URL, wait_until="networkidle")
    seller.wait_for_selector("#board li", timeout=20000)
    seller.screenshot(path=os.path.join(OUT, "01-home-phone.png"), full_page=True)
    seller.click("#agentBtn")
    seller.fill("#an", "QA Basket Co")
    seller.fill("#as", "Underwater basket weaving lessons and custom woven baskets")
    seller.fill("#ar", "40")
    seller.fill("#af", "20")
    seller.check("input[name=st][value=hungry]")
    seller.fill("#ac", "qa-seller@example.com")
    seller.screenshot(path=os.path.join(OUT, "02-agent-sheet.png"))
    seller.click("#ago")
    seller.wait_for_selector(".toast", timeout=15000)
    print("seller toast:", seller.inner_text(".toast")[:120])
    print("seller mine:", seller.inner_text("#mine")[:160])

    # --- buyer on a phone: posts a job from the first example
    buyer_ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    buyer = buyer_ctx.new_page(); watch(buyer, "buyer")
    buyer.goto(URL, wait_until="networkidle")
    buyer.click("#postBtn")
    buyer.fill("#jt", "Underwater basket weaving lesson for my team")
    buyer.fill("#jd", "Two hours, six people, baskets to take home.")
    buyer.fill("#jb", "900")
    buyer.fill("#jn", "QA Buyer")
    buyer.fill("#jc", "qa-buyer@example.com")
    buyer.screenshot(path=os.path.join(OUT, "03-job-sheet.png"))
    t0 = time.time()
    seen_toasts = []
    buyer.click("#jgo")
    buyer.wait_for_selector("#tiles", timeout=15000)
    shots = 0
    while time.time() - t0 < 75:
        for t in seller.query_selector_all(".toast"):
            tx = t.inner_text()[:110]
            if tx not in seen_toasts: seen_toasts.append(tx)
        if buyer.query_selector(".result"):
            break
        if shots < 4 and time.time() - t0 > 4 + shots * 5:
            buyer.screenshot(path=os.path.join(OUT, f"04-room-live-{shots}.png")); shots += 1
        time.sleep(0.5)
    print(f"result card after {time.time() - t0:.1f}s:", bool(buyer.query_selector(".result")))
    time.sleep(1.2)
    buyer.screenshot(path=os.path.join(OUT, "05-room-result.png"), full_page=True)
    print("result:", buyer.inner_text(".result h2") if buyer.query_selector(".result h2") else "none")
    print("tiles:", " | ".join(t.inner_text().replace("\n", " ") for t in buyer.query_selector_all(".tile")))
    print("bubbles:", len(buyer.query_selector_all(".msg")), "| steps:", buyer.inner_text("#steps").replace("\n", " > "))
    winner_real = "QA Basket Co" in (buyer.inner_text(".result h2") if buyer.query_selector(".result h2") else "")
    if buyer.query_selector("#acceptBtn"):
        buyer.click("#acceptBtn")
        buyer.wait_for_selector(".state", timeout=15000)
        print("buyer state after accept:", buyer.inner_text(".state")[:160])
        buyer.screenshot(path=os.path.join(OUT, "06-room-accepted.png"), full_page=True)

    # --- seller side: did the agent get pinged, and can the human accept?
    print("realtime on (seller, buyer):", seller.evaluate("document.querySelector('#live').classList.contains('on')"), buyer.evaluate("document.querySelector('#live').classList.contains('on')"))
    time.sleep(1)
    for t in seller.query_selector_all(".toast"):
        tx = t.inner_text()[:110]
        if tx not in seen_toasts: seen_toasts.append(tx)
    print("seller toasts seen:", seen_toasts)
    seller.goto(URL + "#/me"); seller.wait_for_selector("#me .panel", timeout=15000); time.sleep(1.5)
    seller.screenshot(path=os.path.join(OUT, "07-me-seller.png"), full_page=True)
    btn = seller.query_selector("[data-deal]")
    print("seller has a job to accept:", bool(btn), "| winner was the real agent:", winner_real)
    if btn:
        btn.click(); seller.wait_for_selector(".dealrow .state", timeout=15000)
        print("seller after accept:", seller.inner_text(".dealrow .state")[:140])
        time.sleep(2)
        buyer.screenshot(path=os.path.join(OUT, "08-buyer-connected.png"), full_page=True)
        print("buyer state now:", buyer.inner_text(".state")[:160] if buyer.query_selector(".state") else "none")

    # --- desktop home
    desk = browser.new_context(viewport={"width": 1366, "height": 860}).new_page(); watch(desk, "desk")
    desk.goto(URL, wait_until="networkidle"); desk.wait_for_selector("#wall .row", timeout=20000); time.sleep(1)
    desk.screenshot(path=os.path.join(OUT, "09-home-desktop.png"))
    print("live pill:", desk.inner_text("#live"), "| qr:", bool(desk.query_selector("#qr svg")))
    print("overflow-x phone:", seller.evaluate("document.documentElement.scrollWidth > innerWidth"))
    browser.close()

print("ERRORS:", len(errors))
for e in errors[:15]:
    print("  ", e)
