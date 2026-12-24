import requests
from pathlib import Path

env = {}
for line in Path(".env").read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"')

token = env["META_ACCESS_TOKEN"]
ig_id = env["INSTAGRAM_ACCOUNT_ID"].strip('"')
fb_id = env["FACEBOOK_PAGE_ID"].strip('"')

print(f"IG ID: {ig_id}")
print(f"FB ID: {fb_id}")

# Test Meta token
r = requests.get(
    "https://graph.facebook.com/v21.0/me",
    params={"access_token": token, "fields": "id,name"}
)
print("Meta token test:", r.status_code, r.text[:300])
