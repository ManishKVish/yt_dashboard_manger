"""
Exchange short-lived Meta user access token for a 60-day long-lived token,
and get permanent page access tokens.
"""

import os
import sys
import requests
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")

# Meta App credentials (from client settings or app dashboard)
# Default App ID if known or user-provided
APP_ID = "61596836037586"  # or meta app id
APP_SECRET = ""  # can be passed as argument

def exchange_token(short_token, app_id=None, app_secret=None):
    if app_id and app_secret:
        url = "https://graph.facebook.com/v21.0/oauth/access_token"
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": short_token
        }
        r = requests.get(url, params=params).json()
        if "access_token" in r:
            long_token = r["access_token"]
            print("✅ Successfully exchanged for 60-Day Long-Lived Token!")
            return long_token
        else:
            print("Notice:", r)
    return short_token

def inspect_and_distribute_token(token):
    print("Fetching all connected pages and linked Instagram accounts...")
    r = requests.get(
        "https://graph.facebook.com/v21.0/me/accounts",
        params={"fields": "name,id,access_token,instagram_business_account", "access_token": token}
    ).json()
    
    if "data" not in r:
        print("❌ Token error:", r.get("error", {}).get("message", r))
        return False
        
    pages = r["data"]
    print(f"\n🎉 Successfully authenticated! Found {len(pages)} connected page(s):\n")
    
    for p in pages:
        p_name = p.get("name")
        p_id = p.get("id")
        p_token = p.get("access_token") # Never-expiring Page Token!
        ig_id = p.get("instagram_business_account", {}).get("id")
        
        print(f"📄 Page: '{p_name}'")
        print(f"   - Page ID: {p_id}")
        print(f"   - Linked Instagram ID: {ig_id or 'None (Not linked yet)'}")
        print(f"   - Permanent Page Token: {p_token[:20]}...{p_token[-10:]}")
        
        # Auto-match to channels
        target_channel = None
        if "Tiny Tunes" in p_name:
            target_channel = "tinytunes"
        elif "GTA" in p_name:
            target_channel = "gta6_central"
        elif "1%" in p_name or "Sharper" in p_name:
            target_channel = "sharper_daily"
            
        if target_channel:
            ch_env = BASE_DIR / "channels" / target_channel / ".env"
            if ch_env.exists():
                lines = ch_env.read_text(encoding="utf-8").splitlines()
                new_lines = []
                for line in lines:
                    if line.startswith("META_ACCESS_TOKEN="):
                        new_lines.append(f'META_ACCESS_TOKEN="{p_token}"')
                    elif line.startswith("FACEBOOK_PAGE_ID="):
                        new_lines.append(f'FACEBOOK_PAGE_ID="{p_id}"')
                    elif ig_id and line.startswith("INSTAGRAM_ACCOUNT_ID="):
                        new_lines.append(f'INSTAGRAM_ACCOUNT_ID="{ig_id}"')
                    else:
                        new_lines.append(line)
                ch_env.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
                print(f"   --> ✅ Automatically updated {target_channel}/.env with permanent page token!\n")
    return True

if __name__ == "__main__":
    if len(sys.argv) > 1:
        tok = sys.argv[1].strip().strip('"')
        inspect_and_distribute_token(tok)
    else:
        print("Usage: python exchange_long_lived_token.py <YOUR_NEW_TOKEN>")
