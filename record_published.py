import json
import datetime

db_path = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\topics_database.json"
db = json.load(open(db_path, encoding="utf-8"))
now_str = datetime.datetime.now().strftime("%Y-%m-%d %I:%M %p IST")

for t in db:
    if t.get("id") == 17:
        t["status"] = "posted"
        t["posted_at"] = now_str
        t["live_urls"] = {
            "youtube": {"id": "HtwfjlnhqR4", "url": "https://youtube.com/shorts/HtwfjlnhqR4"},
            "facebook": {"id": "964068013250129", "url": "https://www.facebook.com/reel/964068013250129"},
            "instagram": {"id": "18025575044949182", "url": "https://www.instagram.com/reel/DgDEq3toe-O/"}
        }
        t["video_path"] = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\output\PREVIEW_ONLY_london_bridge_johny_style.mp4"
    elif t.get("id") == 2:
        t["status"] = "posted"
        t["posted_at"] = now_str
        t["live_urls"] = {
            "youtube": {"id": "MDv8Yjl3sSc", "url": "https://youtube.com/shorts/MDv8Yjl3sSc"},
            "facebook": {"id": "1395273762485948", "url": "https://www.facebook.com/reel/1395273762485948"},
            "instagram": {"id": "18498909622129620", "url": "https://www.instagram.com/reel/18498909622129620/"}
        }
        t["video_path"] = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\output\PREVIEW_ONLY_five_little_monkeys_johny_style.mp4"

with open(db_path, "w", encoding="utf-8") as f:
    json.dump(db, f, indent=2)

print("topics_database.json updated successfully!")
