#!/usr/bin/env python3
"""Check the tape: CLI report, route JSON, and the rendered tab HTML."""
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from video_intelligence import build_report  # noqa: E402

report = build_report()
print("--- tape (matrix) ---")
for r in report["matrix"]:
    print(f"{r['channel']:14s} videos {r['videos']:3d} nums {r['measured']:3d} "
          f"median {r['median_views']} best {(r['best'] or {}).get('views')} "
          f"shares {r['shares']} subs {r['subs']} comm {r['comments']} "
          f"blind {r['blind'] or 'none'}")
    print(f"   gap: {r['gap']}")

print("\n--- next actions ---")
for ch in report["channels"]:
    print(ch["channel"])
    for a in ch["next_actions"]:
        print(f"  [{a['level']}] {a['do']}\n           why: {a['why']}")

print("\n--- html / route ---")
import channel_hub_web as hub  # noqa: E402

client = hub.app.test_client()
page = client.get("/")
html = page.get_data(as_text=True)
print("index", page.status_code, "viMatrix" in html, "All-Channel Tape" in html,
      "const mx = document.getElementById('viMatrix')" in html,
      "Next video: change this" in html)

api = client.get("/api/video_intelligence")
data = api.get_json()
print("api", api.status_code, data.get("ok"), "matrix rows", len(data.get("matrix") or []),
      "total views", data.get("total_views"))
print("actions per channel",
      {c["channel"]: len(c["next_actions"]) for c in data["channels"]})

# The tab must still be wired: one button, one pane, one call.
print("tab-intel button", html.count('data-tab="tab-intel"'),
      "pane", html.count('id="tab-intel"'),
      "switch hook", "if (tabId === 'tab-intel') loadVideoIntel();" in html)
