"""Quick visual check of the live site at phone size. Makes no jobs or agents.
Usage: shot.py intro | room | invite | tv     (screenshots go to D:\\Code\\tmp\\counteroffer-qa)"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = "https://counteroffer-jam.netlify.app/"
OUT = r"D:\Code\tmp\counteroffer-qa"
os.makedirs(OUT, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
what = sys.argv[1] if len(sys.argv) > 1 else "home"
errors = []

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    if what == "tv":
        page = b.new_context(viewport={"width": 1440, "height": 810}).new_page()
    else:
        page = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True).new_page()
    page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)[:300]))
    if what == "tv":
        page.goto(URL + "#/tv", wait_until="networkidle")
        page.wait_for_selector("#arena .lane:not(.spin)", timeout=20000)
        page.wait_for_timeout(5000)
        page.screenshot(path=os.path.join(OUT, "tv-1.png"))
        first = page.inner_text("#jobhead h1")
        page.wait_for_selector(".result", timeout=40000)
        page.wait_for_timeout(1500)
        page.screenshot(path=os.path.join(OUT, "tv-2.png"))
        page.wait_for_function("t => document.querySelector('#jobhead h1') && document.querySelector('#jobhead h1').innerText !== t", arg=first, timeout=30000)
        page.wait_for_timeout(2500)
        print("tv moved on from:", first, "->", page.inner_text("#jobhead h1"))
        page.screenshot(path=os.path.join(OUT, "tv-3.png"))
    else:
        page.goto(URL, wait_until="networkidle")
        page.wait_for_selector("#demoArena .lane", timeout=20000)
        print("intro:", page.inner_text(".ihero h1").replace("\n", " "), "| steps:", len(page.query_selector_all(".steps3 li")))
        if what == "room":
            page.evaluate("location.hash = '#/room'")
            page.wait_for_selector("#board li", timeout=20000)
            page.wait_for_selector("#wall .row", timeout=20000)
            print("room:", page.inner_text(".roomh").replace("\n", " "), "| jobs shown:", len(page.query_selector_all("#wall .row")), "| agents shown:", len(page.query_selector_all("#board li")))
        if what == "invite":
            page.click("#inviteBtn")
            page.wait_for_selector(".bigqr svg", timeout=8000)
            page.wait_for_timeout(500)
            print("invite sheet:", page.inner_text("#sheet").replace("\n", " | ")[:200])
        page.screenshot(path=os.path.join(OUT, f"shot-{what}.png"))
    b.close()
print("ERRORS:", len(errors), errors[:5])
