"""Browser check of bidding windows at phone size. A buyer posts a job that stays open ten minutes; once it is decided,
a second phone adds an agent, which makes a late offer while the buyer watches.
Usage: window_ui_test.py [base url] [id of an older job with a late offer, to check the replay]
Creates a job and a "QA ..." agent: afterwards run admin.py hide <job id> and admin.py wipe-tests."""
import os
import sys
import time

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://counteroffer-jam.netlify.app/"
OLD = sys.argv[2] if len(sys.argv) > 2 else ""
OUT = r"D:\Code\tmp\counteroffer-qa"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
errors = []


def text(page, sel):
    e = page.query_selector(sel)
    return e.inner_text().replace("\n", " ").strip() if e else ""


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)

    def phone():
        page = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True).new_page()
        page.on("console", lambda m: errors.append(m.text[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        return page

    buyer, seller = phone(), phone()

    if OLD:
        buyer.goto(URL + "#/job/" + OLD)
        buyer.wait_for_selector("#skip button", timeout=20000)
        buyer.click("#skip button")
        buyer.wait_for_selector(".result", timeout=20000)
        print("replay boxes:", [e.inner_text() for e in buyer.query_selector_all("#talk .msg.ref .cap")], "| tiles:", [t.inner_text().replace("\n", " ") for t in buyer.query_selector_all("#arena .lane")])
        print("replay result:", text(buyer, ".result h2"), "| first in ranking:", text(buyer, ".rank li >> nth=0")[:80])
        buyer.screenshot(path=os.path.join(OUT, "22-late-replay.png"), full_page=True)

    buyer.goto(URL + "#/room")
    buyer.wait_for_selector("#postBtn", timeout=20000)
    buyer.wait_for_timeout(1500)
    buyer.click("#postBtn")
    buyer.wait_for_selector("#jobForm")
    buyer.click("[data-ex] >> nth=0")
    print("bidding choices:", [o.inner_text() for o in buyer.query_selector_all("#jo option")])
    buyer.select_option("#jo", "10")
    buyer.locator("#jo").scroll_into_view_if_needed()
    buyer.wait_for_timeout(300)
    buyer.screenshot(path=os.path.join(OUT, "22-job-form.png"))
    buyer.click("#jgo")
    buyer.wait_for_selector("#arena .lane", timeout=20000)
    job_id = buyer.url.split("#/job/")[-1][:36]
    print("job:", job_id)
    t0 = time.time()
    while time.time() - t0 < 90 and not buyer.query_selector(".result"):
        time.sleep(0.4)
    print(f"first result after {time.time() - t0:.0f}s:", text(buyer, ".result .k"), "|", text(buyer, ".result h2"), "|", text(buyer, ".openline")[:120])
    buyer.wait_for_timeout(1200)
    buyer.locator(".result").screenshot(path=os.path.join(OUT, "22-open-result.png"))

    seller.goto(URL + "#/room")
    seller.wait_for_selector("#agentBtn", timeout=20000)
    seller.wait_for_timeout(1500)
    print("wall row while open:", text(seller, "#wall .row >> nth=0")[:150])
    seller.click("#agentBtn")
    seller.wait_for_selector("#agForm")
    seller.click("#agEx [data-ag] >> nth=0")
    seller.fill("#an", "QA Late Studio")
    seller.click("#ago")
    t1 = time.time()
    seen = []
    while time.time() - t1 < 25 and not any("late offer" in s for s in seen):
        for t in seller.query_selector_all(".toast"):
            tx = t.inner_text().replace("\n", " ")[:120]
            if tx not in seen:
                seen.append(tx)
        time.sleep(0.4)
    print("seller pings:", seen)

    t2 = time.time()
    while time.time() - t2 < 45 and "the lead" not in (buyer.inner_text("#talk") or ""):
        time.sleep(0.5)
    buyer.wait_for_timeout(4000)
    print(f"late offer shown to the buyer after {time.time() - t1:.0f}s | boxes:", [e.inner_text() for e in buyer.query_selector_all("#talk .msg.ref .cap")])
    print("last referee line:", (buyer.query_selector_all("#talk .msg.ref .bub")[-1].inner_text().replace("\n", " ")[:200]) if buyer.query_selector_all("#talk .msg.ref .bub") else "")
    print("tiles:", [t.inner_text().replace("\n", " ") for t in buyer.query_selector_all("#arena .lane")])
    print("result now:", text(buyer, ".result .k"), "|", text(buyer, ".result h2"), "| ranking:", [e.inner_text().replace("\n", " ")[:60] for e in buyer.query_selector_all(".rank li")])
    print("buyer pings:", [t.inner_text().replace("\n", " ")[:100] for t in buyer.query_selector_all(".toast")])
    print("overflow-x:", buyer.evaluate("document.documentElement.scrollWidth > innerWidth"))
    buyer.screenshot(path=os.path.join(OUT, "22-late-live.png"), full_page=True)
    b.close()
print("ERRORS:", len(errors), errors[:5])
print("cleanup: admin.py hide", job_id, "; admin.py wipe-tests")
