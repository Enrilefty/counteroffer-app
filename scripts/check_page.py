"""Syntax-check the page's inline script with Node before a deploy. Exits non-zero on a syntax error."""
import pathlib
import re
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parent.parent
html = (root / "public" / "index.html").read_text(encoding="utf-8")
js = re.findall(r"<script>(.*?)</script>", html, re.S)[-1]
out = root / "scripts" / "_inline.js"
out.write_text(js, encoding="utf-8")
r = subprocess.run(["node", "--check", str(out)], capture_output=True, text=True)
if r.returncode != 0:
    print(r.stderr[:1500])
    sys.exit(1)
print("page syntax ok")
