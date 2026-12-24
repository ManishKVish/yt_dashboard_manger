"""
GTA 6 Central — Dashboard Funny Moments Producer
Generates 9:16 funny moments with viral meme SFX (faaa, vine_boom, bruh, bonk, gta_wasted, etc.)
and populates channels/gta6_central/queue_database.json for the Multi-Channel Studio dashboard.
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime

SCRATCH = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch")
BASE_DIR = SCRATCH / "kids-shorts-automator"
STUDIO_DIR = SCRATCH / "gta6-central-studio"

sys.path.insert(0, str(STUDIO_DIR))
sys.path.insert(0, str(BASE_DIR))

from funny_moments_automator import render_funny_moment, OUT_DIR
from review_queue_manager import ReviewQueueManager
from footage_registry import RightsError, require_allowed
from sfx_registry import verified_names


def produce_gta6_funny_batch(count: int = 6, progress_cb=None) -> list:
    catalog_path = BASE_DIR / "channels" / "gta6_central" / "funny_moments_catalog.json"
    if not catalog_path.exists():
        raise FileNotFoundError(f"Missing catalog: {catalog_path}")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    mgr = ReviewQueueManager(BASE_DIR)
    queue = mgr.load_queue("gta6_central")

    # Drop old broken NEEDS_RENDER placeholders so dashboard stays clean
    queue = [q for q in queue if q.get("status") != "NEEDS_RENDER"]
    # Audio provenance: Content ID matches sound automatically. Warn always,
    # refuse to render when STRICT_SFX=1 is set.
    verified = verified_names()
    unverified_sfx = sorted({
        x[0] for c in catalog for x in (c.get("sfx") or []) if x[0] not in verified
    })
    if unverified_sfx:
        msg = f"{len(unverified_sfx)} SFX with no licence note: {', '.join(unverified_sfx)}"
        if (os.getenv("STRICT_SFX") or "").strip().lower() in ("1", "true", "yes", "on"):
            raise RuntimeError(msg + " — fix with: python sfx_registry.py --set <name> --licence '...'")
        if progress_cb:
            progress_cb(f"⚠️  Audio provenance: {msg} (audit: python sfx_registry.py --audit)")

    existing_slugs = {q.get("slug") for q in queue}

    # Stop at the end of the catalogue. The old fallback ("candidates = catalog")
    # re-rendered the same six clips forever, which is how gta6_florida_man_faaa
    # was produced twice; re-cutting exhausted footage is also what the reused-
    # content policy penalises, so stopping is the correct behaviour.
    candidates = [c for c in catalog if c["slug"] not in existing_slugs]
    if not candidates:
        if progress_cb:
            progress_cb(
                f"No unused footage left: all {len(catalog)} catalogue clips are already "
                f"in the queue. Add new source footage and catalogue entries instead of re-cutting."
            )
        return []

    targets = candidates[:count]
    added = []

    for idx, item in enumerate(targets, 1):
        slug = item["slug"]
        src = Path(item["src_file"])
        if not src.exists():
            if progress_cb:
                progress_cb(f"Skipping {slug}: source missing ({src.name})")
            continue

        # Default-deny provenance gate. Unregistered footage, or footage marked
        # third_party without ALLOW_THIRD_PARTY_CLIPS=1, never reaches a render.
        try:
            footage = require_allowed(src)
        except RightsError as e:
            if progress_cb:
                progress_cb(f"Skipping {slug}: {e}")
            continue

        if progress_cb:
            progress_cb(f"[{idx}/{len(targets)}] Rendering funny moment + meme SFX: {item['title']}")

        out_name = f"{slug}_master.mp4"
        rendered = render_funny_moment(
            src_video=src,
            out_name=out_name,
            hook_top=item["hook_top"],
            hook_sub=item["hook_sub"],
            cta_bottom=item["cta_bottom"],
            sfx_events=[tuple(x) for x in item["sfx"]],
            trim_start=item.get("trim_start", 0.0),
            target_duration=item.get("duration", 11.5),
            add_bgm=True,
        )

        # Copy/point into kids-shorts-automator/output so dashboard video player serves it cleanly
        dash_video = BASE_DIR / "output" / out_name
        dash_video.parent.mkdir(parents=True, exist_ok=True)
        dash_video.write_bytes(rendered.read_bytes())

        thumb_path = BASE_DIR / "output" / "thumbnails" / f"{slug}_thumb.jpg"
        mgr.extract_thumbnail(dash_video, thumb_path)

        q_item = {
            "id": f"gta6_{slug}",
            "slug": slug,
            "channel": "gta6_central",
            "title": item["title"],
            "hook": item["hook_top"],
            "yt_title": item["yt_title"],
            "description": item["description"],
            "tags": item["tags"],
            "ig_caption": item["ig_caption"],
            "fb_caption": item["fb_caption"],
            "fb_title": item["title"],
            "video_file": dash_video.name,
            "video_path": str(dash_video),
            "footage_sha256": footage.get("sha256", ""),
            "footage_source": footage.get("source", ""),
            "thumbnail_file": thumb_path.name,
            "thumbnail_path": str(thumb_path),
            "status": "SCHEDULED",
            "order": len(queue) + idx,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "published_at": None,
            "live_urls": {
                "youtube": None,
                "facebook": None,
                "instagram": None,
                "telegram": None
            }
        }
        try:
            from growth_optimizer import apply_growth_metadata
            apply_growth_metadata(q_item, "gta6_central")
        except Exception as ge:
            if progress_cb:
                progress_cb(f"⚠️ growth metadata skipped for {slug}: {ge}")

        queue.append(q_item)
        mgr.save_queue(queue, "gta6_central")
        added.append(q_item)

    return added


if __name__ == "__main__":
    res = produce_gta6_funny_batch(count=6, progress_cb=print)
    print(f"Done! Added {len(res)} funny moments to gta6_central dashboard queue.")
