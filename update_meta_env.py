import requests

user_tok = "EAAYtTjwtTKMBTFmCiAW69XWq1TZBt6FmIbk1iFGctps6vAPdg2KE2MN3RJS9FiTzGbvG3zTQ4t4q8FAQnEZA3xh1mNoic1dndjf0eFf5jEgJEwZBYdkIshwWOPJsZCdhQmGzoc39mPInZCnSWwppC5cZAECZAXLTISe1vSzbYYrS5iVNEMF9pHTdWGVEUYv3pORalkM2AxZAmEXgPtynnmAGDtTrYfQqAtUyGFyXd0SPzE8kIeJvAGj4JSkuxlzk7PC9cZBTZAZATBSGQmbBsJOVyxaxPiDYvvlhAVomgZDZD"
page_id = "1441643909035205"
ig_id = "17841468458303215"

r_page = requests.get(f"https://graph.facebook.com/v21.0/{page_id}", params={"fields": "name,access_token", "access_token": user_tok})
page_data = r_page.json()
page_tok = page_data.get("access_token")
print(f"[*] Page query: {r_page.status_code} {page_data.get('name')} | len: {len(page_tok or '')}")

if not page_tok:
    print(f"❌ Failed to get Page Token: {page_data}")
    exit(1)

r_ig = requests.get(f"https://graph.facebook.com/v21.0/{ig_id}", params={"fields": "username", "access_token": page_tok})
print(f"[*] Instagram query: {r_ig.status_code} {r_ig.json().get('username')}")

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
print("[+] Successfully updated .env with fresh Page Access Token!")
