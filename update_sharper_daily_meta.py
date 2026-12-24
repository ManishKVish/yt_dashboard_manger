import sys
import requests
from pathlib import Path

PAGE_ID = "1436885516178307"
IG_ID = "17841471844646360"
ENV_PATH = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\channels\sharper_daily\.env")
SCRATCH_ENV_PATH = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\20-second-puzzle\.env")

def link_sharper_daily(user_token):
    print("=" * 65)
    print("🔗 LINKING FACEBOOK & INSTAGRAM FOR [sharper_daily]")
    print("=" * 65)
    print(f"Target Facebook Page ID: {PAGE_ID}")
    print(f"Target Instagram Account ID: {IG_ID}")
    
    # 1. Fetch Page Token
    print("\n[1/3] Querying Facebook Graph API for Page Access Token...")
    url = f"https://graph.facebook.com/v21.0/{PAGE_ID}"
    r = requests.get(url, params={"fields": "name,access_token,instagram_business_account", "access_token": user_token})
    
    if r.status_code != 200:
        print(f"❌ Failed to get Page Token: {r.status_code} {r.text}")
        return False
        
    pdata = r.json()
    page_name = pdata.get("name")
    page_token = pdata.get("access_token")
    linked_ig = pdata.get("instagram_business_account", {}).get("id")
    
    print(f"✅ Found Page: '{page_name}'")
    print(f"✅ Page Token Received (Length: {len(page_token or '')})")
    print(f"📌 Linked Instagram on Page: {linked_ig or 'Not detected directly on page'}")
    
    # 2. Verify Instagram Access
    actual_ig_id = linked_ig or IG_ID
    print(f"\n[2/3] Verifying Instagram Account ({actual_ig_id})...")
    r_ig = requests.get(
        f"https://graph.facebook.com/v21.0/{actual_ig_id}",
        params={"fields": "username,name", "access_token": page_token or user_token}
    )
    if r_ig.status_code == 200:
        ig_user = r_ig.json().get("username")
        print(f"✅ Instagram Verified: @{ig_user}")
    else:
        print(f"⚠️ Instagram Notice: {r_ig.text[:120]}")

    # 3. Update both .env locations
    print("\n[3/3] Saving Permanent Page Token to sharper_daily .env files...")
    token_to_save = page_token or user_token
    
    for p in [ENV_PATH, SCRATCH_ENV_PATH]:
        if p.exists():
            lines = p.read_text(encoding="utf-8").splitlines()
            new_lines = []
            for line in lines:
                if line.startswith("META_ACCESS_TOKEN="):
                    new_lines.append(f'META_ACCESS_TOKEN="{token_to_save}"')
                elif line.startswith("META_PAGE_ACCESS_TOKEN="):
                    new_lines.append(f'META_PAGE_ACCESS_TOKEN="{token_to_save}"')
                elif linked_ig and line.startswith("INSTAGRAM_ACCOUNT_ID="):
                    new_lines.append(f'INSTAGRAM_ACCOUNT_ID="{linked_ig}"')
                else:
                    new_lines.append(line)
            p.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
            print(f"✅ Updated: {p}")

    print("\n🎉 SUCCESS! sharper_daily is now fully connected for automated publishing!")
    return True

if __name__ == "__main__":
    if len(sys.argv) > 1:
        tok = sys.argv[1].strip().strip('"').strip("'")
        link_sharper_daily(tok)
    else:
        print("Usage: python update_sharper_daily_meta.py <USER_TOKEN>")
