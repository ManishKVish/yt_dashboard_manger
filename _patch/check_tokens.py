from pathlib import Path
import requests
BASE = Path(__file__).resolve().parent.parent

def load_env(p):
    d = {}
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        d[k.strip()] = v.strip().strip('"').strip("'")
    return d

for ch in sorted(p.name for p in (BASE/"channels").iterdir() if p.is_dir()):
    f = BASE/"channels"/ch/".env"
    if not f.exists():
        print(f"{ch}: no .env"); continue
    e = load_env(f)
    t = e.get("META_ACCESS_TOKEN", "")
    ig = e.get("INSTAGRAM_ACCOUNT_ID", "")
    if not t:
        print(f"{ch}: NO TOKEN"); continue
    r = requests.get("https://graph.facebook.com/v21.0/me",
                     params={"access_token": t, "fields": "id,name"}, timeout=15).json()
    if "error" in r:
        print(f"{ch}: DEAD ig={ig} -> {r['error'].get('message','')[:110]}")
    else:
        print(f"{ch}: OK ig={ig} -> {r.get('id')} {r.get('name')}")
