import sys
import json
import os
import time

KIDS_DIR = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
sys.path.insert(0, KIDS_DIR)

from pipeline import upload_to_youtube
from topic_queue_manager import mark_topic_as_posted

db_file = os.path.join(KIDS_DIR, "topics_database.json")
with open(db_file, "r", encoding="utf-8") as f:
    topics = json.load(f)

videos_to_upload = [
    (1, os.path.join(KIDS_DIR, "output", "tinytunes_1_1795163674.mp4")),
    (2, os.path.join(KIDS_DIR, "output", "tinytunes_2_1795163974.mp4")),
    (3, os.path.join(KIDS_DIR, "output", "tinytunes_3_1795164012.mp4")),
    (4, os.path.join(KIDS_DIR, "output", "tinytunes_4_1795163734.mp4")),
    (5, os.path.join(KIDS_DIR, "output", "tinytunes_5_1795163797.mp4"))
]

uploaded_results = []
for tid, vpath in videos_to_upload:
    t = topics[tid - 1]
    title = t["title"]
    desc = f"{title}\n\nSing, dance, and learn with Tiny Tunes World! 🦕🎶\n{t.get('hook', '')}\n\n#TinyTunesWorld #NurseryRhymes #KidsSongs #Shorts #Reels"
    tags = t.get("tags", ["Tiny Tunes World", "nursery rhymes", "kids songs", "shorts"])
    print(f"\n==========================================")
    print(f"Uploading #{tid}: {title}")
    print(f"File: {vpath} (Size: {os.path.getsize(vpath)} bytes)")
    try:
        res = upload_to_youtube(vpath, title, desc, tags)
        vid_id = res.get("id")
        short_url = f"https://youtube.com/shorts/{vid_id}"
        print(f"SUCCESS: Uploaded #{tid} -> {short_url}")
        uploaded_results.append({"topic_id": tid, "title": title, "video_id": vid_id, "url": short_url})
        mark_topic_as_posted(tid, title, {"youtube": {"id": vid_id, "url": short_url}}, vpath)
    except Exception as e:
        print(f"ERROR on #{tid}: {e}")
        uploaded_results.append({"topic_id": tid, "error": str(e)})
    time.sleep(3)

print("\n\n==========================================")
print("FINAL UPLOAD SUMMARY:")
print(json.dumps(uploaded_results, indent=2))
