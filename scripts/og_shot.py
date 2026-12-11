"""Render scripts/og.html to public/og.png (1200x630) for link previews."""
import pathlib

from playwright.sync_api import sync_playwright

root = pathlib.Path(__file__).resolve().parent.parent
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    page = b.new_page(viewport={"width": 1200, "height": 630})
    page.goto((root / "scripts" / "og.html").as_uri(), wait_until="networkidle")
    page.wait_for_timeout(600)
    page.screenshot(path=str(root / "public" / "og.png"))
    b.close()
print("og.png written", (root / "public" / "og.png").stat().st_size, "bytes")
