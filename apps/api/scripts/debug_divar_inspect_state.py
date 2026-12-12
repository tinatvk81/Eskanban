"""Diagnostic-only: inspects the PRELOADED_STATE top-level shape and raw
HTML markers for one of the 27KB 'empty' samples saved by
debug_divar_fetch.py, to identify what kind of page Divar actually served."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ingest import divar as d

SAMPLE = Path("/tmp/divar_debug/sample_2.html")  # یکی از نمونه‌های 27704 بایتی
html = SAMPLE.read_text(encoding="utf-8")

print(f"=== file: {SAMPLE}  len={len(html)} ===\n")

parser = d._load_page(html)
state = d._preloaded_state(parser)

print(f"state is None: {state is None}")
if state is not None:
    print(f"top-level keys: {list(state.keys())}")
    print(json.dumps(state, ensure_ascii=False, indent=2)[:3000])

print("\n--- raw HTML keyword scan ---")
for kw in ["captcha", "robot", "ربات", "نصب اپلیکیشن", "دانلود اپلیکیشن",
           "صفحه مورد نظر", "در دسترس نیست", "Access Denied", "rate limit",
           "<title>", "interstitial", "app-only", "please install"]:
    if kw.lower() in html.lower():
        idx = html.lower().find(kw.lower())
        print(f"FOUND '{kw}' at {idx}: ...{html[max(0,idx-60):idx+100]}...")

print("\n--- <title> tag content ---")
import re
m = re.search(r"<title>(.*?)</title>", html, re.S)
print(m.group(1) if m else "NOT FOUND")
