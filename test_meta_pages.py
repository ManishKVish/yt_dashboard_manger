import requests
from pathlib import Path

env_file = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\channels\tinytunes\.env")
token = ""
for line in env_file.read_text(encoding="utf-8").splitlines():
    if line.startswith("META_ACCESS_TOKEN="):
        token = line.split("=", 1)[1].strip().strip('"').strip("'")
        break

print("Testing token on https://graph.facebook.com/v21.0/me/accounts...")
r = requests.get(
    "https://graph.facebook.com/v21.0/me/accounts",
    params={"fields": "name,id,access_token,instagram_business_account", "access_token": token}
)
print("HTTP Status:", r.status_code)
if r.status_code == 200:
    data = r.json()
    items = data.get("data", [])
    print(f"Found {len(items)} page(s) accessible by this token:")
    for item in items:
        p_name = item.get("name")
        p_id = item.get("id")
        ig = item.get("instagram_business_account", {}).get("id")
        print(f"  * Page: '{p_name}' (ID: {p_id}) | Linked IG ID: {ig}")
else:
    print("Error response:", r.text)
