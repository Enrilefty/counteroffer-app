"""Phone-size walk through the intro and one live negotiation, with screenshots along the way.
It posts one real example job as a guest; hide it afterwards with `admin.py hide <job_id>` (the id is printed).
Usage: arena_test.py [base url] [webkit]     (screenshots go to D:\\Code\\tmp\\counteroffer-qa)"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/"
ENGINE = sys.argv[2] if len(sys.argv) > 2 else "chrome"
OUT = r"D:\Code\tmp\counteroffer-qa"
os.makedirs(OUT, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
errors = []


def shot(page, name):
    page.screenshot(path=os.path.join(OUT, f"arena-{name}.png"))


with sync_playwright() as p:
    if ENGINE == "webkit":
        b = p.webkit.launch()
        ctx = b.new_context(**p.devices["iPhone 14"])
    else:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(viewport={"width": 390, "height": 664}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)[:300]))

    page.goto(URL, wait_until="networkidle")
    page.wait_for_selector("#demoArena .lane", timeout=20000)
    top = page.evaluate("Math.round(document.querySelector('#demoArena').getBoundingClientRect().top)")
    print("example scoreboard starts at y =", top, "of", page.evaluate("innerHeight"), "(first screen)")
    print("intro:", page.inner_text(".ihero h1").replace("\n", " "))
    shot(page, "1-intro-top")
    page.wait_for_timeout(5200)
    page.evaluate("document.querySelector('#demo').scrollIntoView({block: 'start'}); scrollBy(0, -70)")
    page.wait_for_timeout(400)
    shot(page, "2-intro-demo-quotes")
    page.wait_for_timeout(10500)
    shot(page, "3-intro-demo-deal")
    wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    print("intro sideways overflow px:", wide)

    page.evaluate("scrollTo(0, 0)")
    page.fill("#askT", "a logo for my dog-walking business")
    page.click("#askMax")
    page.fill("#askB", "650")
    page.wait_for_timeout(300)
    shot(page, "4-intro-typed")
    page.click("#askGo")
    page.wait_for_selector("#arena .lane", timeout=15000)
    job_id = page.url.split("/job/")[-1][:36]
    print("job:", job_id)
    page.wait_for_timeout(900)
    shot(page, "5-room-picking")
    page.wait_for_selector("#arena .lane:not(.spin) .ls", timeout=30000)
    page.wait_for_function("[...document.querySelectorAll('#arena .lane .lp')].filter(e => /\\d/.test(e.textContent)).length >= 2", timeout=40000)
    page.wait_for_timeout(700)
    shot(page, "6-room-quotes")
    if page.query_selector("#pick [data-pick]"):
        page.click("#pick [data-pick] >> nth=0")
        print("picked:", page.inner_text("#pick"))
    page.wait_for_selector("#stage .msg.buyer", timeout=40000)
    page.wait_for_timeout(600)
    shot(page, "7-room-pushback")
    page.wait_for_function("document.querySelector('#arena .around').textContent.includes('Round 3')", timeout=40000)
    page.wait_for_timeout(1400)
    shot(page, "8-room-final")
    page.wait_for_selector("#arena.deciding", timeout=60000)
    page.wait_for_timeout(500)
    shot(page, "9-room-deciding")
    page.wait_for_selector(".result", timeout=60000)
    page.wait_for_timeout(1600)
    shot(page, "10-room-result")
    print("round label:", page.inner_text("#arena .around"), "| lanes:", page.eval_on_selector_all("#arena .lane", "els => els.map(e => e.innerText.replace(/\\n/g, ' / '))"))
    print("result:", page.inner_text(".result h2"), "|", page.inner_text(".result .k"), "|", page.inner_text(".result .sub2") if page.query_selector(".result .sub2") else "",
          "| accept shown:", bool(page.query_selector("#acceptBtn")), "| transcript hidden:", page.evaluate("document.querySelector('#talk').hidden"))
    print("room sideways overflow px:", page.evaluate("document.documentElement.scrollWidth - innerWidth"))
    page.screenshot(path=os.path.join(OUT, "arena-11-room-full.png"), full_page=True)

    # the agent card, from the winner's lane
    page.click("#arena .lane.win")
    page.wait_for_selector("#sheet .cardstats", timeout=8000)
    print("sheet: focus inside =", page.evaluate("document.querySelector('#sheet').contains(document.activeElement)"),
          "| labelled by:", page.evaluate("(document.getElementById(document.querySelector('#sheet').getAttribute('aria-labelledby')) || {}).textContent"))
    page.wait_for_function("!document.querySelector('#cardJobs .empty') || document.querySelector('#cardJobs .empty').textContent !== 'Loading…'", timeout=10000)
    page.wait_for_timeout(500)
    shot(page, "12-agent-card")
    print("card:", page.inner_text("#sheet h2"), "|", page.inner_text("#sheet .cardstats").replace("\n", " "))
    b.close()
print("ERRORS:", len(errors), errors[:6])
