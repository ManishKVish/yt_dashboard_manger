"""
Tiny Tunes World - Autonomous Studio Daemon & Scheduler
Runs hands-free production and auto-posting for kids shorts.
"""

import os
import sys
import time
import json
import argparse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pipeline_engine import KidsShortsPipeline

CATALOG_FILE = BASE_DIR / "topics_catalog.json"
QUEUE_STATE_FILE = BASE_DIR / "queue_cursor.json"
DB_FILE = BASE_DIR / "published_database.json"
OUTPUT_DIR = BASE_DIR / "output"


def get_queue_index() -> int:
    if QUEUE_STATE_FILE.exists():
        try:
            return json.loads(QUEUE_STATE_FILE.read_text(encoding="utf-8")).get("current_index", 0)
        except Exception:
            return 0
    return 0


def set_queue_index(idx: int):
    with open(QUEUE_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"current_index": idx, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ")}, f, indent=2)


def get_catalog() -> list:
    if CATALOG_FILE.exists():
        return json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
    return []


def run_next_topic():
    catalog = get_catalog()
    if not catalog:
        print("✗ No topics found in topics_catalog.json!")
        return

    idx = get_queue_index() % len(catalog)
    topic = catalog[idx]
    print(f"\n🚀 Running Topic [{idx+1}/{len(catalog)}]: {topic['title']}")

    pipeline = KidsShortsPipeline()
    master_path = pipeline.produce_and_publish_topic(topic)

    # Advance queue index
    set_queue_index(idx + 1)
    print(f"✅ Success! Advanced queue index to {idx + 1}")
    return master_path


def run_specific_topic(slug: str):
    catalog = get_catalog()
    topic = next((t for t in catalog if t["slug"] == slug), None)
    if not topic:
        print(f"✗ Topic '{slug}' not found in catalog!")
        return
    pipeline = KidsShortsPipeline()
    return pipeline.produce_and_publish_topic(topic)


def publish_all_pending():
    pipeline = KidsShortsPipeline()
    masters = list(OUTPUT_DIR.glob("PREVIEW_ONLY_*_safe_zone_master.mp4"))
    print(f"Found {len(masters)} safe-zone master videos in output/")

    for m in masters:
        name_clean = m.stem.replace("PREVIEW_ONLY_", "").replace("_safe_zone_master", "").replace("_", " ").title()
        title = f"{name_clean}! 🎶 | AI Educational Rhyme | Tiny Tunes World #Shorts"
        desc = (
            f"Enjoy {name_clean} with Tiny Tunes World! 3D Pixar animation and catchy rhymes for toddlers!\n\n"
            f"🔔 Subscribe for daily baby tunes!\n\n"
            f"#TinyTunesWorld #{name_clean.replace(' ', '')} #KidsSongs #ToddlerLearning #Shorts"
        )
        tags = [name_clean.lower(), "kids songs", "nursery rhymes", "tiny tunes world", "shorts"]
        print(f"\n📤 Auto-Publishing {m.name}...")
        pipeline.publish_video(m, title, desc, tags)
        time.sleep(10)


def start_daemon(interval_hours: float):
    interval_sec = int(interval_hours * 3600)
    print(f"🔄 Starting Autonomous Studio Daemon (interval: every {interval_hours} hours / {interval_sec} seconds)")
    print("Press Ctrl+C to terminate.")

    while True:
        try:
            print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] Auto-triggering next video in queue...")
            run_next_topic()
        except Exception as e:
            print(f"⚠️ Error during pipeline run: {e}")

        print(f"⏳ Sleeping for {interval_hours} hours until next release...")
        time.sleep(interval_sec)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tiny Tunes World Autonomous Studio Daemon")
    parser.add_argument("--next", action="store_true", help="Produce and post next topic in catalog")
    parser.add_argument("--topic", type=str, help="Produce and post a specific topic slug")
    parser.add_argument("--publish-pending", action="store_true", help="Publish all completed masters to platforms")
    parser.add_argument("--daemon", action="store_true", help="Run continuously in background schedule")
    parser.add_argument("--interval-hours", type=float, default=6.0, help="Daemon interval in hours (default 6)")

    args = parser.parse_args()

    if args.topic:
        run_specific_topic(args.topic)
    elif args.publish_pending:
        publish_all_pending()
    elif args.daemon:
        start_daemon(args.interval_hours)
    else:
        run_next_topic()
