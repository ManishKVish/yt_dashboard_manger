"""Confirm the patched hub imports, registers /api/sync_cookies, and answers it.

Safe only outside the 3-9 AM IST night-batch window; the import starts that
scheduler thread, so this exits immediately after the checks.
"""
import os
import sys
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE))
os.chdir(BASE)

import channel_hub_web as hub

rules = sorted(str(r) for r in hub.app.url_map.iter_rules() if "cookie" in str(r))
print("cookie routes:", rules)
assert "/api/sync_cookies" in rules, "route not registered"

client = hub.app.test_client()

r = client.post("/api/sync_cookies", data="definitely not cookies", content_type="text/plain")
print("junk push:", r.status_code, r.get_json())
assert r.status_code == 400

payload = ("# Netscape HTTP Cookie File\n\n"
           ".facebook.com\tTRUE\t/\tTRUE\t0\tc_user\t999\n"
           ".facebook.com\tTRUE\t/\tTRUE\t0\txs\tabc\n")
r = client.post("/api/sync_cookies?target=facebook", data=payload, content_type="text/plain")
print("good push:", r.status_code, r.get_json())
assert r.status_code == 200 and r.get_json()["ok"]

r = client.post("/api/sync_cookies?target=nope", data=payload, content_type="text/plain")
print("bad target:", r.status_code, r.get_json())
assert r.status_code == 400

# helper wiring used by the download paths
print("yt args:", hub._ytdlp_cookie_args("https://www.youtube.com/shorts/_Lz1x-c6uFA"))
print("fb args:", hub._ytdlp_cookie_args("https://www.facebook.com/watch/?v=1"))
print("yt advice:", hub._ytdlp_cookie_advice_for_test if False else hub._cookie_advice(
    "https://www.youtube.com/shorts/_Lz1x-c6uFA", raw_dir=BASE))

class R:
    stderr = "WARNING: something\nERROR: [youtube] X: Sign in to confirm you're not a bot.\n"
    stdout = ""

print("formatted error:", hub._ytdlp_error(R(), "https://youtu.be/X")[:200])

fake = BASE / "cookies_facebook.txt"
if fake.exists():
    fake.unlink()
    print("removed test jar", fake.name)

print("\nOK: patched hub loads and the sync route works")
os._exit(0)
