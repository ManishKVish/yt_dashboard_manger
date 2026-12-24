import requests
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")

env = {}
for line in (BASE / ".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"')

bot_token = env.get("TELEGRAM_BOT_TOKEN")
chat_id = env.get("TELEGRAM_CHAT_ID")

vpath = BASE / "output" / "PREVIEW_ONLY_vehicles_safe_zone_master.mp4"
caption = (
    "🚒 <b>LEARN VEHICLE NAMES!</b> 🚔🚂✈️\n\n"
    "Sing along with Tiny Tunes World in 3D Pixar animation!\n"
    "• 🚒 Fire Truck is rolling (Wee-woo!)\n"
    "• 🚔 Police Car is zooming (Beep-beep!)\n"
    "• 🚂 Steam Train is chugging down the track!\n"
    "• ✈️ Airplane is flying high!\n\n"
    "🎵 <i>AI Melodic Vocal Song with Poppins Bold Karaoke Subtitles</i>\n"
    "📺 <a href='https://youtube.com/shorts/GXYqaXXOPqY'>Watch on YouTube Shorts</a>\n"
    "📘 <a href='https://facebook.com/watch/?v=1478965377771051'>Watch on Facebook Reels</a>\n\n"
    "<b>Keywords:</b> vehicle names, nursery rhymes, toddler learning, 3D cartoons\n"
    "#TinyTunesWorld #VehicleNames #KidsSongs #NurseryRhymes #ToddlerLearning #Shorts #Reels"
)

print(f"Sending {vpath.name} ({vpath.stat().st_size/1024/1024:.1f} MB) to Telegram Chat {chat_id}...")
with open(vpath, "rb") as f:
    r = requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendVideo",
        data={
            "chat_id": chat_id,
            "caption": caption[:1024],
            "parse_mode": "HTML",
            "supports_streaming": "true"
        },
        files={"video": (vpath.name, f, "video/mp4")},
        timeout=180
    )

res = r.json()
print("Telegram sendVideo response:", r.status_code, "OK:", res.get("ok"))
if res.get("ok"):
    msg_id = res["result"]["message_id"]
    print(f"✅ Video delivered directly to Telegram! Message ID: {msg_id}")
else:
    print(f"✗ Telegram error: {res}")
