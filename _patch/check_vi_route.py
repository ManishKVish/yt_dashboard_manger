"""Check the new route without starting a server (Flask test client)."""
import json

import channel_hub_web as hub

client = hub.app.test_client()
r = client.get("/api/video_intelligence")
print("status", r.status_code)
data = r.get_json()
print("keys", sorted(data)[:12])
print("ok", data.get("ok"), "channels", [c["channel"] for c in data.get("channels") or []])
print("videos", data.get("videos"), "measured", data.get("measured_videos"),
      "findings", len(data.get("findings") or []))
print("rights", sorted(data.get("rights") or {}))
page = client.get("/")
html = page.get_data(as_text=True)
print("page", page.status_code, "tab-intel", html.count("tab-intel"),
      "loadVideoIntel", html.count("loadVideoIntel"),
      "pane", html.count('id="tab-intel"'))
if not data.get("ok"):
    print(json.dumps(data)[:400])
