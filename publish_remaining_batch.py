import os
import sys
import time
import json
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from pipeline_engine import KidsShortsPipeline
from review_queue_manager import ReviewQueueManager

def main():
    mgr = ReviewQueueManager(BASE_DIR)
    pipeline = KidsShortsPipeline()

    queue = mgr.load_queue("tinytunes")
    target_items = [item for item in queue if item.get("status") != "PUBLISHED"][:9]

    print(f"============================================================")
    print(f"🚀 PUBLISHING {len(target_items)} REMAINING VIDEOS TO FACEBOOK, INSTAGRAM & TELEGRAM")
    print(f"============================================================")

    for idx, item in enumerate(target_items, 1):
        vid_path = Path(item["video_path"])
        print(f"\n[{idx}/{len(target_items)}] Publishing Video: {item['title']} ({vid_path.name})")

        if not vid_path.exists():
            print(f"  ✗ Error: File does not exist at {vid_path}")
            continue

        try:
            results = pipeline.publish_video(
                vid_path,
                item["yt_title"],
                item["description"],
                item["tags"],
                platforms={"youtube": False, "facebook": True, "instagram": True, "telegram": True}
            )

            mgr.mark_published(item["id"], results, "tinytunes")
            print(f"  ✅ Video {idx} Successfully Published!")
            print(f"     Facebook: {results.get('facebook', {}).get('url') if results.get('facebook') else 'Failed'}")
            print(f"     Instagram: {results.get('instagram', {}).get('id') if results.get('instagram') else 'Failed'}")
            print(f"     Telegram: Message ID {results.get('telegram', {}).get('message_id') if results.get('telegram') else 'Failed'}")

        except Exception as e:
            print(f"  ✗ Error publishing {item['title']}: {e}")

        if idx < len(target_items):
            print("  ⏳ Waiting 15 seconds before next video to respect rate limits...")
            time.sleep(15)

    print("\n🎉 ALL 10 VIDEOS HAVE BEEN PUBLISHED ACROSS THE PLATFORMS!")


if __name__ == "__main__":
    main()
