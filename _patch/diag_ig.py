"""Read-only Instagram/Meta diagnostics. Prints what the token can actually do."""
import json
import os
import sys
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
CH = sys.argv[1] if len(sys.argv) > 1 else "gta6_central"
V = "v21.0"


def load_env(p):
    d = {}
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        d[k.strip()] = v.strip().strip('"').strip("'")
    return d


env = load_env(BASE / "channels" / CH / ".env")
tok = env.get("META_ACCESS_TOKEN", "")
ig = env.get("INSTAGRAM_ACCOUNT_ID", "")
page = env.get("FACEBOOK_PAGE_ID", "")
print(f"channel={CH} token_len={len(tok)} ig_id={ig} page_id={page}")


def get(path, **params):
    params["access_token"] = tok
    r = requests.get(f"https://graph.facebook.com/{V}/{path}", params=params, timeout=15)
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, r.text[:300]


print("\n--- /me ---")
print(get("me", fields="id,name"))

print("\n--- /me/permissions (granted scopes) ---")
code, data = get("me/permissions")
if isinstance(data, dict):
    for p in data.get("data", []):
        print(f"  {p.get('permission')}: {p.get('status')}")
else:
    print(code, data)

print("\n--- debug_token ---")
app_rows = get("app")
print("app:", app_rows)

print("\n--- /me/accounts ---")
code, data = get("me/accounts", fields="id,name,access_token")
if isinstance(data, dict) and "data" in data:
    for a in data["data"]:
        print(f"  page {a.get('id')} {a.get('name')} token_len={len(a.get('access_token') or '')}")
    page_tok = next((a.get("access_token") for a in data["data"] if a.get("id") == page), "")
else:
    page_tok = ""
    print(code, data)

print("\n--- ig account node ---")
print(get(ig, fields="id,username,account_type,media_count"))

print("\n--- page node (linked IG) ---")
print(get(page, fields="id,name,instagram_business_account"))

use = page_tok or tok
print(f"\n--- media create using {'PAGE token' if page_tok else 'channel token'} ---")
r = requests.post(
    f"https://graph.facebook.com/{V}/{ig}/media",
    data={
        "media_type": "REELS",
        "video_url": "https://example.com/test.mp4",
        "caption": "diagnostic",
        "access_token": use,
    },
    timeout=20,
)
print(r.status_code, r.text[:500])
