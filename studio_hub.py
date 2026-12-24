"""
================================================================================
🎬 AI SHORTS AUTO-STUDIO: MULTI-CHANNEL CONTROL HUB 🎬
A simple, single place to produce, publish, and schedule videos across multiple channels.
================================================================================
"""

import os
import sys
import time
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
ACTIVE_CONFIG_FILE = BASE_DIR / "active_channel.json"
OUTPUT_DIR = BASE_DIR / "output"

# Ensure core paths
sys.path.insert(0, str(BASE_DIR))
from pipeline_engine import KidsShortsPipeline


def get_available_channels():
    if not CHANNELS_DIR.exists():
        return ["tinytunes"]
    channels = [d.name for d in CHANNELS_DIR.iterdir() if d.is_dir() and not d.name.startswith("_")]
    return sorted(channels) if channels else ["tinytunes"]


def get_active_channel():
    if ACTIVE_CONFIG_FILE.exists():
        try:
            name = json.loads(ACTIVE_CONFIG_FILE.read_text(encoding="utf-8")).get("active_channel", "tinytunes")
            if (CHANNELS_DIR / name).exists():
                return name
        except Exception:
            pass
    channels = get_available_channels()
    return channels[0] if channels else "tinytunes"


def set_active_channel(channel_name):
    with open(ACTIVE_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({"active_channel": channel_name, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ")}, f, indent=2)
    print(f"\n✅ Active channel switched to: [{channel_name}]")


def get_channel_dir(channel_name=None):
    if channel_name is None:
        channel_name = get_active_channel()
    ch_dir = CHANNELS_DIR / channel_name
    if ch_dir.exists():
        return ch_dir
    return BASE_DIR


def run_single_video():
    ch_name = get_active_channel()
    ch_dir = get_channel_dir(ch_name)
    catalog_path = ch_dir / "topics_catalog.json"
    if not catalog_path.exists():
        catalog_path = BASE_DIR / "topics_catalog.json"

    if not catalog_path.exists():
        print("✗ topics_catalog.json not found!")
        return

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    cursor_file = ch_dir / "queue_cursor.json"
    idx = 0
    if cursor_file.exists():
        try:
            idx = json.loads(cursor_file.read_text(encoding="utf-8")).get("current_index", 0)
        except Exception:
            idx = 0

    topic = catalog[idx % len(catalog)]
    print(f"\n{'='*70}")
    print(f"🚀 Producing & Publishing Video for Channel: [{ch_name}]")
    print(f"📌 Topic: {topic['title']}")
    print(f"{'='*70}")

    pipeline = KidsShortsPipeline()
    # Override env if channel-specific .env exists
    ch_env = ch_dir / ".env"
    if ch_env.exists():
        pipeline.env_file = ch_env
        pipeline._load_env()

    master_path = pipeline.produce_and_publish_topic(topic)

    # Advance cursor
    with open(cursor_file, "w", encoding="utf-8") as f:
        json.dump({"current_index": idx + 1, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ")}, f, indent=2)

    print(f"\n🎉 DONE! Finished producing & publishing: {master_path.name}")


def run_continuous_daemon(interval_hours=6.0):
    ch_name = get_active_channel()
    print(f"\n{'='*70}")
    print(f"🔄 STARTING 24/7 AUTOPILOT DAEMON FOR: [{ch_name}]")
    print(f"⏰ Frequency: Produces and posts a new video every {interval_hours} hours")
    print(f"🛑 Press Ctrl+C anytime to stop.")
    print(f"{'='*70}\n")

    while True:
        try:
            print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Auto-triggering next video in queue...")
            run_single_video()
        except Exception as e:
            print(f"⚠️ Error during pipeline run: {e}")

        print(f"\n⏳ Sleeping for {interval_hours} hours until next video release...")
        time.sleep(interval_hours * 3600)


def view_published_history():
    print(f"\n{'='*70}")
    print("📊 RECENTLY PUBLISHED VIDEOS & LIVE LINKS")
    print(f"{'='*70}\n")

    # YouTube published
    yt_log = BASE_DIR / "output" / "yt_published_educational_masters.json"
    if yt_log.exists():
        print("🔴 YouTube Shorts:")
        try:
            data = json.loads(yt_log.read_text(encoding="utf-8"))
            for k, v in data.items():
                print(f"   • {k[:35]}... -> {v.get('url')}")
        except Exception as e:
            print(f"   Error reading: {e}")

    # Facebook published
    db_file = BASE_DIR / "published_database.json"
    if db_file.exists():
        print("\n🔵 Multi-Platform Database Entries:")
        try:
            entries = json.loads(db_file.read_text(encoding="utf-8"))
            for item in entries[-8:]:
                res = item.get("results", {})
                fb_url = res.get("facebook", {}).get("url", "N/A") if res.get("facebook") else "N/A"
                yt_url = res.get("youtube", {}).get("url", "N/A") if res.get("youtube") else "N/A"
                print(f"   • [{item.get('timestamp')[:10]}] {item.get('title', item.get('file'))}")
                if yt_url != "N/A":
                    print(f"       YT: {yt_url}")
                if fb_url != "N/A":
                    print(f"       FB: {fb_url}")
        except Exception as e:
            print(f"   Error reading: {e}")

    # Also list finished video files
    print("\n📁 Finished Master Files in output/:")
    masters = list(OUTPUT_DIR.glob("PREVIEW_ONLY_*_safe_zone_master.mp4"))
    for m in masters:
        print(f"   ✓ {m.name} ({m.stat().st_size/1024/1024:.1f} MB)")


def switch_or_add_channel():
    channels = get_available_channels()
    active = get_active_channel()

    print(f"\n{'='*60}")
    print("📁 CHANNEL MANAGER")
    print(f"{'='*60}")
    print(f"Currently Active: [{active}]\n")
    print("Available Channels:")
    for i, ch in enumerate(channels, 1):
        mark = " (ACTIVE)" if ch == active else ""
        print(f"  [{i}] {ch}{mark}")
    print(f"  [{len(channels)+1}] ➕ Add New Channel from Template")
    print(f"  [0] Back to Main Menu")

    choice = input("\nEnter selection: ").strip()
    if choice == "0":
        return

    try:
        c_idx = int(choice)
        if 1 <= c_idx <= len(channels):
            set_active_channel(channels[c_idx - 1])
        elif c_idx == len(channels) + 1:
            new_name = input("Enter new channel folder name (e.g. animal_facts): ").strip().lower().replace(" ", "_")
            if new_name:
                import shutil
                new_dir = CHANNELS_DIR / new_name
                template_dir = CHANNELS_DIR / "_template"
                if template_dir.exists():
                    shutil.copytree(template_dir, new_dir)
                else:
                    new_dir.mkdir(parents=True, exist_ok=True)
                print(f"\n✅ Created channel directory: channels/{new_name}")
                print(f"👉 Copy your .env, logo.jpg, and topics_catalog.json into channels/{new_name}/")
                set_active_channel(new_name)
    except ValueError:
        print("Invalid choice.")


def test_social_credentials():
    print(f"\n{'='*60}")
    print("🔑 TESTING SOCIAL MEDIA CREDENTIALS")
    print(f"{'='*60}\n")

    pipeline = KidsShortsPipeline()
    ch_name = get_active_channel()
    ch_dir = get_channel_dir(ch_name)
    if (ch_dir / ".env").exists():
        pipeline.env_file = ch_dir / ".env"
        pipeline._load_env()

    # 1. Replicate
    rep_tok = pipeline.replicate_token
    print(f"• Replicate API Token: {'✓ Present' if rep_tok else '✗ Missing'}")

    # 2. Meta (Facebook/Instagram)
    meta_tok = pipeline.meta_token
    print(f"• Meta Access Token: {'✓ Present' if meta_tok else '✗ Missing'}")
    if meta_tok:
        import requests
        try:
            r = requests.get("https://graph.facebook.com/v21.0/me", params={"access_token": meta_tok, "fields": "id,name"}, timeout=10)
            if r.status_code == 200:
                print(f"   ✅ Meta Live Login: {r.json().get('name')} (ID: {r.json().get('id')})")
            else:
                print(f"   ✗ Meta Token Expired / Error: {r.text[:120]}")
        except Exception as e:
            print(f"   ✗ Meta Connection Error: {e}")

    # 4. Telegram
    tg_tok = pipeline.telegram_bot_token
    tg_chat = pipeline.telegram_chat_id
    print(f"• Telegram Bot Token: {'✓ Present' if tg_tok else '✗ Missing'}")
    print(f"• Telegram Chat ID: {tg_chat if tg_chat else '✗ Missing'}")
    if tg_tok and tg_chat:
        import requests
        try:
            r = requests.get(f"https://api.telegram.org/bot{tg_tok}/getMe", timeout=10)
            if r.status_code == 200:
                print(f"   ✅ Telegram Bot Online: @{r.json().get('result', {}).get('username')}")
        except Exception as e:
            print(f"   ✗ Telegram Error: {e}")


def main_menu():
    while True:
        active = get_active_channel()
        print("\n" + "=" * 65)
        print("🎬  AI SHORTS AUTO-STUDIO: CONTROL CENTER  🎬")
        print("=" * 65)
        print(f"📁 Current Channel: [{active}] (channels/{active})")
        print("=" * 65)
        print("  [1] 🚀 Generate & Publish 1 Video Right Now (Hands-Free)")
        print("  [2] 🔄 Start 24/7 Autopilot Mode (Posts every 6 hours)")
        print("  [3] ⏰ Start Daily 12 PM Scheduler (Generates & Posts 2 Videos Daily)")
        print("  [4] 📊 View Published Videos & Live Links")
        print("  [5] 📁 Switch / Add Channel (Multi-Channel Setup)")
        print("  [6] 🔑 Test Social Media Credentials (YT, FB, IG, Telegram)")
        print("  [7] ❌ Exit")
        print("=" * 65)

        choice = input("Enter choice [1-7]: ").strip()
        if choice == "1":
            run_single_video()
        elif choice == "2":
            hrs = input("Enter posting interval in hours (press Enter for 6 hours): ").strip()
            interval = float(hrs) if hrs else 6.0
            run_continuous_daemon(interval)
        elif choice == "3":
            from daily_scheduler import start_scheduler
            start_scheduler()
        elif choice == "4":
            view_published_history()
        elif choice == "5":
            switch_or_add_channel()
        elif choice == "6":
            test_social_credentials()
        elif choice == "7":
            print("\nGoodbye!\n")
            break
        else:
            print("\nInvalid choice. Please select 1 through 6.")


if __name__ == "__main__":
    main_menu()
