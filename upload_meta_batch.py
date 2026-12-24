import os
import sys
import json
import time

KIDS_DIR = r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator"
sys.path.insert(0, KIDS_DIR)

from multi_publisher import upload_to_facebook_reels, upload_to_instagram_reels
from topic_queue_manager import load_topics, save_topics

topics = [
    {
        "id": 2,
        "title": "Five Little Monkeys Jumping on the Bed! 🎶🦕 #TinyTunesWorld",
        "video_path": os.path.join(KIDS_DIR, "output", "tinytunes_2_1795163974.mp4"),
        "caption": "Five Little Monkeys Jumping on the Bed! 🎶🦕 #TinyTunesWorld #KidsSongs #Reels #NurseryRhymes\n\nSing and dance with Tiny Tunes World!"
    },
    {
        "id": 3,
        "title": "Twinkle Twinkle Little Star Bedtime Lullaby! 🎶🦕 #TinyTunesWorld",
        "video_path": os.path.join(KIDS_DIR, "output", "tinytunes_3_1795164012.mp4"),
        "caption": "Twinkle Twinkle Little Star Bedtime Lullaby! 🎶🦕 #TinyTunesWorld #KidsSongs #Reels #Lullaby\n\nSing along with Tiny Tunes World!"
    },
    {
        "id": 4,
        "title": "Old MacDonald Had a Farm! 🎶🦕 #TinyTunesWorld",
        "video_path": os.path.join(KIDS_DIR, "output", "tinytunes_4_1795163734.mp4"),
        "caption": "Old MacDonald Had a Farm! 🎶🦕 #TinyTunesWorld #KidsSongs #Reels #FarmAnimals\n\nSing along with Tiny Tunes World!"
    },
    {
        "id": 5,
        "title": "Baa Baa Black Sheep Have You Any Wool! 🎶🦕 #TinyTunesWorld",
        "video_path": os.path.join(KIDS_DIR, "output", "tinytunes_5_1795163797.mp4"),
        "caption": "Baa Baa Black Sheep Have You Any Wool! 🎶🦕 #TinyTunesWorld #KidsSongs #Reels #NurseryRhymes\n\nSing along with Tiny Tunes World!"
    }
]

# First update Topic 1 with the already published Meta URLs
db_topics = load_topics()
for t in db_topics:
    if t["id"] == 1:
        if "live_urls" not in t:
            t["live_urls"] = {}
        t["live_urls"]["facebook"] = {"id": "1866989944344597", "url": "https://www.facebook.com/reel/1866989944344597"}
        t["live_urls"]["instagram"] = {"id": "18034813337863363", "url": "https://www.instagram.com/reel/18034813337863363"}
save_topics(db_topics)
print("Updated Topic #1 in database with Facebook and Instagram URLs.")

results = []

for item in topics:
    tid = item["id"]
    title = item["title"]
    vpath = item["video_path"]
    caption = item["caption"]
    
    print(f"\n==========================================")
    print(f"Publishing #{tid}: '{title}' to Facebook & Instagram...")
    
    fb_id = None
    ig_id = None
    
    # Facebook Reels
    try:
        fb_id = upload_to_facebook_reels(vpath, caption)
        print(f"FB Result for #{tid}: {fb_id}")
    except Exception as e:
        print(f"FB Error for #{tid}: {e}")
        
    time.sleep(3)
    
    # Instagram Reels
    try:
        ig_id = upload_to_instagram_reels(vpath, caption)
        print(f"IG Result for #{tid}: {ig_id}")
    except Exception as e:
        print(f"IG Error for #{tid}: {e}")
        
    res_entry = {
        "id": tid,
        "title": title,
        "facebook_id": fb_id,
        "facebook_url": f"https://www.facebook.com/reel/{fb_id}" if fb_id else None,
        "instagram_id": ig_id,
        "instagram_url": f"https://www.instagram.com/reel/{ig_id}" if ig_id else None
    }
    results.append(res_entry)
    
    # Update database
    db_topics = load_topics()
    for t in db_topics:
        if t["id"] == tid:
            if "live_urls" not in t:
                t["live_urls"] = {}
            if fb_id:
                t["live_urls"]["facebook"] = {"id": fb_id, "url": f"https://www.facebook.com/reel/{fb_id}"}
            if ig_id:
                t["live_urls"]["instagram"] = {"id": ig_id, "url": f"https://www.instagram.com/reel/{ig_id}"}
            break
    save_topics(db_topics)
    print(f"Saved live URLs for #{tid} to topics_database.json")
    time.sleep(5)

print("\n\n==========================================")
print("FINAL META PUBLISHING SUMMARY:")
print(json.dumps(results, indent=2))
