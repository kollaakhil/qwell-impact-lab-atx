"""Rendered-contrast check for the React civic view: load the built app in headless Chrome (if installed),
read every heat-map cell's actual background and text colour from the rendered DOM, and compute WCAG ratios.
Needs `python -m impact serve` running. Skips cleanly when Chrome or the server isn't available."""
from __future__ import annotations

import re
import shutil
import subprocess
import urllib.request

CHROME = [p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("chromium") or "",
                      shutil.which("google-chrome") or "") if p and shutil.os.path.exists(p)]


def _lum(rgb):
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(x / 255) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _rgb(css: str):
    css = css.strip()
    if css.startswith("#"):
        return tuple(int(css[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(int(x) for x in re.findall(r"\d+", css)[:3])


def ratio(a, b):
    x, y = sorted((_lum(_rgb(a)), _lum(_rgb(b))), reverse=True)
    return (x + 0.05) / (y + 0.05)


def check(base: str = "http://127.0.0.1:8000") -> tuple[str, float | None]:
    if not CHROME:
        return "skipped (no Chrome found)", None
    try:
        urllib.request.urlopen(base + "/app/", timeout=3)
    except Exception:
        return "skipped (start python -m impact serve first)", None
    worst = 99.0
    n = 0
    for theme in ("light", "dark"):
        dom = subprocess.run([CHROME[0], "--headless=new", "--disable-gpu", "--virtual-time-budget=5000", "--dump-dom",
                              f"{base}/app/?theme={theme}#/civic"], capture_output=True, text=True, timeout=60).stdout
        for bg, fg in re.findall(r'style="background:\s*([^;"]+);\s*color:\s*([^;"]+)', dom):
            worst = min(worst, ratio(bg, fg))
            n += 1
    if n == 0:
        return "no cells found in the rendered page", None
    msg = f"{n} rendered civic cells checked in light and dark; lowest {worst:.2f}:1"
    # Every text element on each page (and one widget detail), composited over its translucent layers.
    import json
    for page in ("leadership", "leadership/w/connect-people-who-ask-for-help-with-a-resource", "sponsor", "civic"):
        for theme in ("light", "dark"):
            dom = subprocess.run([CHROME[0], "--headless=new", "--disable-gpu", "--virtual-time-budget=6000", "--dump-dom",
                                  f"{base}/app/?theme={theme}&audit=contrast#/{page}"], capture_output=True, text=True, timeout=60).stdout
            m = re.search(r'<pre id="contrast-audit" hidden="">([^<]*)</pre>', dom)
            if not m:
                return f"text check did not run on {page} ({theme})", 0.0
            res = json.loads(m.group(1).replace("&quot;", '"').replace("&amp;", "&"))
            if res["worst"] < worst:
                worst = res["worst"]
                msg += f"; lowest page text {res['worst']}:1 on {page} ({theme}): {res['where']!r}"
    return msg + f"; overall lowest {worst:.2f}:1", worst
