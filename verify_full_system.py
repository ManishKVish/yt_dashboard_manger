import os
import sys
import json
import requests
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
CHANNELS_DIR = BASE_DIR / "channels"

print("=" * 75)
print("🔍 MULTI-CHANNEL AI SHORTS STUDIO — FULL SYSTEM VERIFICATION")
print("=" * 75)

# 1. Server check
try:
    r = requests.get("http://localhost:5050/api/status", timeout=5)
    print(f"[✓] Dashboard Web Server (http://localhost:5050): HTTP {r.status_code}")
    status_data = r.json()
    channels = status_data.get("available_channels", [])
    print(f"[✓] Active Dashboard Channel: [{status_data.get('channel')}] ({status_data.get('channel_name')})")
    print(f"[✓] Registered Channels ({len(channels)}): {channels}")
except Exception as e:
    print(f"[✗] Web Server Check Failed: {e}")
    channels = ["tinytunes", "gta6_central", "sharper_daily"]

# 2. Detailed Channel Audits
for ch in channels:
    print("\n" + "-" * 75)
    print(f"👉 CHANNEL AUDIT: [{ch}]")
    print("-" * 75)
    ch_dir = CHANNELS_DIR / ch
    env_file = ch_dir / ".env"
    token_file = ch_dir / "token.json"
    logo_file = ch_dir / "logo.jpg"
    cat_file = ch_dir / "topics_catalog.json"
    
    # Load env
    env = {}
    if env_file.exists():
        for line in open(env_file, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
                
    ch_name = env.get("CHANNEL_NAME", ch)
    print(f"   * Title:  {ch_name}")
    print(f"   * Handle: {env.get('CHANNEL_HANDLE', 'N/A')}")
    print(f"   * Logo:   {'Found (' + str(logo_file.stat().st_size // 1024) + ' KB)' if logo_file.exists() else 'Missing'}")
    
    # Check Catalog
    if cat_file.exists():
        try:
            cat = json.loads(cat_file.read_text(encoding="utf-8"))
            print(f"   * Topics: {len(cat)} items in catalog")
        except Exception:
            print("   * Topics: Invalid JSON")
    else:
        print("   * Topics: Missing catalog")

    # Switch channel on dashboard
    try:
        requests.post("http://localhost:5050/api/channels/select", json={"channel": ch}, timeout=5)
        st = requests.get("http://localhost:5050/api/status", timeout=5).json()
        print(f"   * Dashboard Credential Status: {st.get('creds')}")
    except Exception as e:
        print(f"   * Dashboard Switch Error: {e}")

    # Telegram Bot
    tg_token = env.get("TELEGRAM_BOT_TOKEN")
    tg_chat = env.get("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        try:
            tg_r = requests.get(f"https://api.telegram.org/bot{tg_token}/getMe", timeout=5)
            if tg_r.status_code == 200 and tg_r.json().get("ok"):
                bot_user = tg_r.json()["result"]["username"]
                print(f"   [✓] Telegram: Connected as @{bot_user} (Chat ID: {tg_chat})")
            else:
                print(f"   [!] Telegram: Response {tg_r.text[:80]}")
        except Exception as e:
            print(f"   [!] Telegram Network Error: {e}")
    else:
        print("   [-] Telegram: Not configured")

    # Meta / Facebook Graph API
    meta_token = env.get("META_ACCESS_TOKEN")
    page_id = env.get("FACEBOOK_PAGE_ID")
    if meta_token and page_id:
        try:
            meta_r = requests.get(f"https://graph.facebook.com/v19.0/{page_id}?fields=name,id&access_token={meta_token}", timeout=5)
            if meta_r.status_code == 200:
                p_data = meta_r.json()
                print(f"   [✓] Facebook Page: \"{p_data.get('name')}\" (ID: {p_data.get('id')})")
            else:
                err_msg = meta_r.json().get("error", {}).get("message", meta_r.text[:80])
                print(f"   [!] Facebook Token Notice: {err_msg}")
        except Exception as e:
            print(f"   [!] Facebook Network Error: {e}")
    else:
        print("   [-] Facebook: Not configured")

    # YouTube OAuth
    if token_file.exists():
        try:
            tok = json.loads(token_file.read_text(encoding="utf-8"))
            cid = tok.get("client_id", "")
            expiry = tok.get("expiry", "N/A")
            print(f"   [✓] YouTube Token: Ready (Expiry: {expiry})")
        except Exception as e:
            print(f"   [!] YouTube Token Read Error: {e}")
    else:
        print("   [!] YouTube Token: Missing token.json")

print("\n" + "=" * 75)
print("🏁 FULL VERIFICATION COMPLETE")
print("=" * 75)
