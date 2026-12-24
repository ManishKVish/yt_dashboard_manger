import os
import sys
import json
import time
import subprocess
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
OUTPUT_DIR = BASE_DIR / "output"
THUMB_DIR = OUTPUT_DIR / "thumbnails"
THUMB_DIR.mkdir(parents=True, exist_ok=True)


class ReviewQueueManager:
    def __init__(self, base_dir: Path = None):
        self.base_dir = base_dir or BASE_DIR
        self.channels_dir = self.base_dir / "channels"

    def _get_queue_file(self, channel_id: str = "tinytunes") -> Path:
        ch_dir = self.channels_dir / channel_id
        if ch_dir.exists():
            return ch_dir / "queue_database.json"
        return self.base_dir / "queue_database.json"

    def load_queue(self, channel_id: str = "tinytunes") -> list:
        q_file = self._get_queue_file(channel_id)
        if not q_file.exists():
            # If not exists, check root fallback
            root_q = self.base_dir / "queue_database.json"
            if root_q.exists():
                with open(root_q, "r", encoding="utf-8") as f:
                    return json.load(f)
            return []
        try:
            with open(q_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading queue: {e}")
            return []

    def save_queue(self, queue: list, channel_id: str = "tinytunes"):
        q_file = self._get_queue_file(channel_id)
        q_file.parent.mkdir(parents=True, exist_ok=True)
        with open(q_file, "w", encoding="utf-8") as f:
            json.dump(queue, f, indent=2, ensure_ascii=False)
        # Also sync to root fallback
        root_q = self.base_dir / "queue_database.json"
        with open(root_q, "w", encoding="utf-8") as f:
            json.dump(queue, f, indent=2, ensure_ascii=False)

    def extract_thumbnail(self, video_path: Path, thumb_path: Path) -> bool:
        if thumb_path.exists() and thumb_path.stat().st_size > 1000:
            return True
        try:
            cmd = [
                "ffmpeg", "-y", "-ss", "00:00:02.50",
                "-i", str(video_path),
                "-frames:v", "1", "-q:v", "2",
                str(thumb_path)
            ]
            subprocess.run(cmd, capture_output=True, check=True)
            return True
        except Exception as e:
            print(f"Thumbnail extraction failed for {video_path.name}: {e}")
            return False

    def update_status(self, video_id: str, new_status: str, channel_id: str = "tinytunes") -> bool:
        queue = self.load_queue(channel_id)
        updated = False
        for item in queue:
            if item.get("id") == video_id:
                item["status"] = new_status
                item["updated_at"] = datetime.utcnow().isoformat() + "Z"
                updated = True
                break
        if updated:
            self.save_queue(queue, channel_id)
        return updated

    def delete_video(self, video_id: str, channel_id: str = "tinytunes") -> bool:
        queue = self.load_queue(channel_id)
        new_queue = []
        target_item = None
        for item in queue:
            if item.get("id") == video_id:
                target_item = item
            else:
                new_queue.append(item)

        if target_item:
            # Delete physical video and thumbnail if exists
            v_path = Path(target_item.get("video_path", ""))
            if v_path.exists():
                try:
                    v_path.unlink()
                    print(f"Deleted video file: {v_path}")
                except Exception as e:
                    print(f"Error deleting file: {e}")
            t_path = Path(target_item.get("thumbnail_path", ""))
            if t_path.exists():
                try:
                    t_path.unlink()
                except Exception:
                    pass
            self.save_queue(new_queue, channel_id)
            return True
        return False

    def get_next_scheduled(self, channel_id: str = "tinytunes", limit: int = 2) -> list:
        queue = self.load_queue(channel_id)
        scheduled = [item for item in queue if item.get("status") == "SCHEDULED"]
        # Order by order or generated_at
        scheduled.sort(key=lambda x: (x.get("order", 999), x.get("generated_at", "")))
        return scheduled[:limit]

    def mark_published(self, video_id: str, live_urls: dict, channel_id: str = "tinytunes"):
        queue = self.load_queue(channel_id)
        for item in queue:
            if item.get("id") == video_id:
                item["status"] = "PUBLISHED"
                item["published_at"] = datetime.utcnow().isoformat() + "Z"
                item["live_urls"] = live_urls
                break
        self.save_queue(queue, channel_id)

    def populate_initial_queue(self, channel_id: str = "tinytunes") -> list:
        """Scans output directory for safe-zone masters and creates the initial 10 review items."""
        # Load topics catalog
        cat_file = self.channels_dir / channel_id / "topics_catalog.json"
        if not cat_file.exists():
            cat_file = self.base_dir / "topics_catalog.json"

        topics_map = {}
        if cat_file.exists():
            with open(cat_file, "r", encoding="utf-8") as f:
                cat_list = json.load(f)
                for t in cat_list:
                    topics_map[t["slug"]] = t

        # Find masters in output
        existing_masters = [
            ("animals", "PREVIEW_ONLY_animals_safe_zone_master.mp4", "PUBLISHED"),
            ("vehicles", "PREVIEW_ONLY_vehicles_safe_zone_master.mp4", "SCHEDULED"),
            ("abc_phonics", "PREVIEW_ONLY_abc_phonics_safe_zone_master.mp4", "SCHEDULED"),
            ("fruits", "PREVIEW_ONLY_fruits_safe_zone_master.mp4", "SCHEDULED"),
            ("numbers", "PREVIEW_ONLY_numbers_safe_zone_master.mp4", "SCHEDULED"),
            ("colors", "PREVIEW_ONLY_colors_safe_zone_master.mp4", "SCHEDULED"),
            ("shapes", "PREVIEW_ONLY_shapes_safe_zone_master.mp4", "SCHEDULED"),
            ("humpty_dumpty", "PREVIEW_ONLY_humpty_dumpty_safe_zone_master.mp4", "SCHEDULED"),
            ("london_bridge", "PREVIEW_ONLY_london_bridge_johny_style.mp4", "SCHEDULED"),
            ("five_little_monkeys", "PREVIEW_ONLY_five_little_monkeys_johny_style.mp4", "SCHEDULED")
        ]

        current_queue = self.load_queue(channel_id)
        existing_ids = {item.get("id") for item in current_queue}
        new_items = list(current_queue)

        for idx, (slug, filename, def_status) in enumerate(existing_masters):
            v_id = f"vid_{slug}"
            if v_id in existing_ids:
                continue

            v_path = OUTPUT_DIR / filename
            if not v_path.exists():
                continue

            t_file = THUMB_DIR / f"{slug}_thumb.jpg"
            self.extract_thumbnail(v_path, t_file)

            meta = topics_map.get(slug, {})
            title = meta.get("title", f"Learn {slug.replace('_', ' ').title()}")
            hook = meta.get("hook", f"{slug.replace('_', ' ').upper()}!")
            yt_title = meta.get("yt_title", f"{title} | 3D Pixar Nursery Rhyme | Tiny Tunes World #Shorts")
            desc = meta.get("description", f"Sing along with Tiny Tunes World in this 3D Pixar animated educational short!\n\n#TinyTunesWorld #KidsSongs #Shorts")
            tags = meta.get("tags", [slug.replace('_', ' '), "kids songs", "nursery rhymes", "shorts"])

            item = {
                "id": v_id,
                "slug": slug,
                "channel": channel_id,
                "title": title,
                "hook": hook,
                "yt_title": yt_title,
                "description": desc,
                "tags": tags,
                "video_file": filename,
                "video_path": str(v_path),
                "thumbnail_file": t_file.name,
                "thumbnail_path": str(t_file),
                "status": def_status,
                "order": idx + 1,
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "published_at": "2026-11-24T20:01:38Z" if def_status == "PUBLISHED" else None,
                "live_urls": {
                    "youtube": "https://youtube.com/shorts/GmB6p72vGLg" if slug == "animals" else None,
                    "facebook": "https://facebook.com/watch/?v=1685973216569978" if slug == "animals" else None,
                    "instagram": "Published to @tiny_tunes_world_official (17915667888481772)" if slug == "animals" else None,
                    "telegram": "Telegram Channel Delivered (Msg 1830)" if slug == "animals" else None
                }
            }
            new_items.append(item)

        self.save_queue(new_items, channel_id)
        print(f"✅ Review Queue populated with {len(new_items)} items for channel {channel_id}!")
        return new_items


if __name__ == "__main__":
    mgr = ReviewQueueManager()
    q = mgr.populate_initial_queue("tinytunes")
    print(f"Total queue items: {len(q)}")
    for item in q:
        print(f"[{item['status']}] {item['order']}. {item['title']} ({item['video_file']})")
