import requests
import json

user_tok = "EAAYtTjwtTKMBTJpY67fdIZAXU9izomG08QtI00SlF6Rp4JdutTDzOEsl2C1tdec7JqvJFYKtkhdHo2DJjUGN1uUizhsMQviqWMjEhA3s2pusQdUZBtvL4bCgCaMTS9xVtTqHkyaYTVdTIPU17dxDCTe4y5XqmgbPNl6uAociDyGbpAMZBxy5ns9xN4MfF4oQwKWtVIZBwpAMUVDdIXW8Icc4MZCzQqAPgTswIJRI6Pnb5kojHAQEZD"
page_id = "1441643909035205"
ig_id = "17841468458303215"

# 1. Fetch fresh Page Access Token
r_page = requests.get(f"https://graph.facebook.com/v21.0/{page_id}", params={"fields": "name,access_token", "access_token": user_tok})
page_tok = r_page.json().get("access_token")
print(f"[*] Page query: {r_page.status_code} {r_page.json().get('name')} | len: {len(page_tok or '')}")

# 2. Update .env
env_path = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\.env"
with open(env_path, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if line.startswith("META_ACCESS_TOKEN="):
        new_lines.append(f'META_ACCESS_TOKEN="{page_tok}"\n')
    else:
        new_lines.append(line)

with open(env_path, "w", encoding="utf-8") as f:
    f.writelines(new_lines)
print("[+] Updated .env with fresh Page Access Token!")

# 3. Update Facebook Page About & Description
new_about = "The sweetest 3D Pixar animated nursery rhymes and soothing toddler learning songs for babies and preschoolers. Follow Tiny Tunes World for daily peaceful sing-alongs! 🎶🧸"
r_fb = requests.post(f"https://graph.facebook.com/v21.0/{page_id}", data={
    "about": new_about,
    "description": new_about,
    "access_token": page_tok
})
print("[*] Update FB About response:", r_fb.status_code, r_fb.json())

# 4. Check if website link can be set on Page
r_web = requests.post(f"https://graph.facebook.com/v21.0/{page_id}", data={
    "website": "https://youtube.com/@tinytunesworld",
    "access_token": page_tok
})
print("[*] Update FB Website response:", r_web.status_code, r_web.json())
