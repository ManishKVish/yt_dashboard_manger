import os
import sys
import time
import json
import argparse
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from pipeline_engine import KidsShortsPipeline, OUTPUT_DIR, TEMP_DIR, CACHE_IMG_DIR
from review_queue_manager import ReviewQueueManager

def extract_thumbnail(video_path: Path, thumb_path: Path):
    import subprocess
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-ss", "00:00:03.000",
        "-i", str(video_path),
        "-vframes", "1",
        "-q:v", "2",
        str(thumb_path)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def run_letter_pipeline(letter_item: dict, pipeline: KidsShortsPipeline, queue_mgr: ReviewQueueManager, delete_master_after_post: bool = True, review_only: bool = False):
    slug = letter_item["slug"]
    letter = letter_item["letter"]
    title = letter_item["title"]

    print(f"\n{'='*75}")
    mode_tag = "[REVIEW ONLY]" if review_only else "[AUTO-PUBLISH]"
    print(f"🔤 PRODUCING ALPHABET REEL: LETTER {letter} - {title.upper()} {mode_tag}")
    print(f"{'='*75}")

    # Step 1: Generate Master Video via KidsShortsPipeline
    # We do generation first without immediate auto-publish inside produce_and_publish_topic,
    # or we can use the pipeline methods directly for clean control.

    # 1. Images
    print(f"\n[Phase 1] Generating 4 3D Pixar Scene Visuals for Letter {letter}...")
    scene_images = []
    for i, sc in enumerate(letter_item["scenes"]):
        img_path = CACHE_IMG_DIR / f"{slug}_scene{i+1}.jpg"
        pipeline.generate_scene_image(sc["prompt"], img_path)
        scene_images.append(img_path)

    # 2. AI Sung Song
    print(f"\n[Phase 2] Generating Melodic AI Sung Rhyme for Letter {letter}...")
    raw_song_mp3 = TEMP_DIR / f"{slug}_sung_raw.mp3"
    pipeline.generate_ai_song(letter_item["song_lyrics"], raw_song_mp3)

    import subprocess
    dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(raw_song_mp3)]
    dur_out = subprocess.run(dur_cmd, capture_output=True, text=True).stdout.strip()
    song_duration = float(dur_out) if dur_out else 30.0
    print(f"    ✅ Song Duration: {song_duration:.2f}s")

    # 3. Master Audio (-17.8 LUFS)
    print(f"\n[Phase 3] Studio Mastering (-17.8 LUFS)...")
    mastered_aac = TEMP_DIR / f"{slug}_mastered.aac"
    pipeline.master_audio(raw_song_mp3, mastered_aac, song_duration)

    # 4. 2.5D Parallax Motion Video (Audio-Synced to Sung Words)
    print(f"\n[Phase 4] 2.5D Parallax Motion Video (WhisperX Word-Level Sync)...")
    scene_starts, durations, verse_windows = pipeline.align_scenes_to_audio(raw_song_mp3, letter_item["scenes"], song_duration)
    print(f"    ✓ Synced Scene Durations: {durations} (Total: {sum(durations):.2f}s)")
    raw_video = pipeline.render_parallax_video(scene_images, durations, slug)

    # 5. Safe-Zone Subtitles Layout
    print(f"\n[Phase 5] Safe-Zone Subtitle Layout & Glowing Word Karaoke...")
    ass_path = TEMP_DIR / f"{slug}_safe_zone.ass"
    lyric_events = []
    for i, sc in enumerate(letter_item["scenes"]):
        t, v_end = verse_windows[i]
        dur = max(1.5, v_end - t)
        verse_text = sc["text"]
        words = verse_text.split()
        half = len(words) // 2
        w1 = " ".join(words[:half]) if half > 0 else verse_text
        w2 = " ".join(words[half:]) if half > 0 else ""
        part1_dur = min(dur * 0.45, 2.2)
        lyric_events.append((t, t + part1_dur, w1, len(w1.split()) - 1))
        if w2:
            part2_dur = min(dur - part1_dur - 0.1, 2.8)
            lyric_events.append((t + part1_dur, t + part1_dur + part2_dur, w2, len(w2.split()) - 1))

    chorus_anchor = verse_windows[-1][1] + 0.5
    if song_duration > chorus_anchor + 2.0:
        chorus_start = chorus_anchor
        c_dur = (song_duration - chorus_start) / 2
        lyric_events.append((chorus_start, chorus_start + c_dur, f"LETTER {letter.upper()} IS FUN!", 2))
        lyric_events.append((chorus_start + c_dur, song_duration - 0.5, "TINY TUNES WORLD!", 1))

    pipeline.generate_safe_zone_subtitles(letter_item["hook"], lyric_events, ass_path, letter=letter)

    # 6. Final Branded Master Encode
    print(f"\n[Phase 6] Final Branded Master Encode (1080x1920 60fps)...")
    # Generate master video
    out_master = OUTPUT_DIR / f"{slug}_safe_zone_master.mp4"
    pipeline.encode_master(raw_video, mastered_aac, ass_path, out_master, song_duration)

    # ---------------------------------------------------------------------
    # Add visible timestamp overlay and rename file with timestamp in the name
    # ---------------------------------------------------------------------
    timestamp_str = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
    timestamped_name = f"{slug}_safe_zone_master_{timestamp_str}.mp4"
    timestamped_path = OUTPUT_DIR / timestamped_name
    # Use a font from the assets folder (fallback to system if missing)
    font_path = None
    try:
        from pipeline_engine import FONTS_DIR
        possible = list(FONTS_DIR.glob("*.ttf"))
        if possible:
            font_path = possible[0]
    except Exception:
        pass
    font_opt = ""
    if font_path:
        escaped_font = font_path.as_posix().replace(":", "\\:")
        font_opt = f"fontfile='{escaped_font}':"
    drawtext = (
        f"drawtext={font_opt}text='%{{localtime\\:%Y-%m-%d %H\\\\\\:%M\\\\\\:%S}}':"
        "fontcolor=white:fontsize=28:box=1:boxcolor=black@0.5:boxborderw=6:x=20:y=20"
    )
    overlay_cmd = [
        "ffmpeg", "-y", "-i", str(out_master), "-vf", drawtext,
        "-c:a", "copy",
        str(timestamped_path)
    ]
    res = subprocess.run(overlay_cmd, capture_output=True, text=True)
    if res.returncode == 0 and timestamped_path.exists():
        out_master = timestamped_path
    else:
        print(f"    ⚠️ Timestamp overlay failed: {res.stderr[-300:] if res.stderr else 'unknown error'}")

    # 7. Extract Thumbnail for Dashboard
    thumb_path = OUTPUT_DIR / "thumbnails" / f"{slug}_thumb.jpg"
    extract_thumbnail(out_master, thumb_path)

    # 8. Register in Queue as SCHEDULED initially
    item_id = f"vid_{slug}"
    queue_item = {
        "id": item_id,
        "slug": slug,
        "channel": "tinytunes",
        "title": title,
        "hook": letter_item["hook"],
        "yt_title": letter_item["yt_title"],
        "description": letter_item["description"],
        "tags": letter_item["tags"],
        "video_file": out_master.name,
        "video_path": str(out_master),
        "thumbnail_file": thumb_path.name,
        "thumbnail_path": str(thumb_path),
        "status": "SCHEDULED",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "published_at": None,
        "live_urls": {"youtube": None, "facebook": None, "instagram": None, "telegram": None}
    }

    # Save into queue_database
    queue = queue_mgr.load_queue("tinytunes")
    # Replace existing or append
    queue = [q for q in queue if q["id"] != item_id]
    queue.append(queue_item)
    queue_mgr.save_queue(queue, "tinytunes")

    pub_results = {}
    if not review_only:
        # 9. Auto-Publishing across Platforms
        print(f"\n[Phase 7] Multi-Platform Auto-Publishing (Facebook, Instagram, Telegram)...")
        pub_results = pipeline.publish_video(
            out_master,
            letter_item["yt_title"],
            letter_item["description"],
            letter_item["tags"]
        )

        # Update Queue Status to PUBLISHED
        queue_mgr.mark_published(item_id, pub_results, "tinytunes")
    else:
        print(f"\n[Phase 7] REVIEW MODE ACTIVE: Auto-publishing skipped. Master MP4 saved for review.")
        print(f"    ✓ Video registered in queue as SCHEDULED.")
        print(f"    ✓ Master Path: {out_master}")

    # Copy to artifacts directory if available so user can view/play
    try:
        artifact_dir = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")
        if artifact_dir.exists() and out_master.exists():
            import shutil
            shutil.copy2(out_master, artifact_dir / out_master.name)
            if thumb_path.exists():
                shutil.copy2(thumb_path, artifact_dir / thumb_path.name)
    except Exception as e:
        print(f"  Note copying to artifacts: {e}")

    # 10. Memory & Storage Cleanup (To keep laptop lean)
    print(f"\n[Cleanup] Purging intermediate raw video & temporary audio slices...")
    try:
        if raw_video.exists():
            raw_video.unlink()
        if raw_song_mp3.exists():
            raw_song_mp3.unlink()
        if mastered_aac.exists():
            mastered_aac.unlink()
        if ass_path.exists():
            ass_path.unlink()
        for f in TEMP_DIR.glob(f"*{slug}*"):
            try: f.unlink()
            except: pass
    except Exception as e:
        print(f"  Note during cleanup: {e}")

    if delete_master_after_post and not review_only:
        print(f"[Cleanup] Deleting local published master MP4 ({out_master.name}) to save disk space...")
        try:
            if out_master.exists():
                out_master.unlink()
            print(f"  ✅ Local MP4 deleted. Live URL & thumbnail preserved on Dashboard.")
        except Exception as e:
            print(f"  Note deleting master: {e}")

    print(f"\n🎉 LETTER {letter} COMPLETE! STATUS: {'SCHEDULED (READY FOR REVIEW)' if review_only else 'PUBLISHED'}")
    return pub_results


def main():
    parser = argparse.ArgumentParser(description="Produce and publish A-Z Alphabet videos")
    parser.add_argument("--letter", type=str, help="Specific letter to produce (e.g. A, B, C)")
    parser.add_argument("--start", type=str, default="A", help="Starting letter (default: A)")
    parser.add_argument("--end", type=str, default="Z", help="Ending letter (default: Z)")
    parser.add_argument("--count", type=int, help="Max number of letters to produce")
    parser.add_argument("--keep-master", action="store_true", help="Keep master MP4 on disk after publishing")
    parser.add_argument("--review-only", action="store_true", help="Generate and queue as SCHEDULED for review without auto-publishing")
    args = parser.parse_args()

    pipeline = KidsShortsPipeline()
    queue_mgr = ReviewQueueManager(BASE_DIR)

    cat_path = BASE_DIR / "alphabet_catalog_26.json"
    if not cat_path.exists():
        print(f"Error: {cat_path} does not exist.")
        sys.exit(1)

    catalog = json.loads(cat_path.read_text("utf-8"))

    if args.letter:
        target_letters = [item for item in catalog if item["letter"].upper() == args.letter.upper()]
    else:
        start_idx = ord(args.start.upper())
        end_idx = ord(args.end.upper())
        target_letters = [item for item in catalog if start_idx <= ord(item["letter"].upper()) <= end_idx]
        if args.count:
            target_letters = target_letters[:args.count]

    print(f"Loaded {len(target_letters)} target letters: {[i['letter'] for i in target_letters]}")

    for idx, item in enumerate(target_letters, 1):
        letter = item["letter"]
        print(f"\n============================================================")
        print(f"🚀 PROGRESS: LETTER {letter} ({idx}/{len(target_letters)})")
        print(f"============================================================")

        try:
            run_letter_pipeline(item, pipeline, queue_mgr, delete_master_after_post=not (args.keep_master or args.review_only), review_only=args.review_only)
        except Exception as e:
            print(f"✗ Error producing letter {letter}: {e}")

        if idx < len(target_letters):
            print("\n⏳ Cooling down 20 seconds before next letter to respect platform rate limits...")
            time.sleep(20)

    print("\n🏁 ALPHABET PRODUCTION RUN FINISHED!")


if __name__ == "__main__":
    main()
