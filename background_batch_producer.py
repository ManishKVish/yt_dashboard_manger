import sys
import json
import threading
import subprocess
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from pipeline_engine import KidsShortsPipeline
from review_queue_manager import ReviewQueueManager

_batch_lock = threading.Lock()
# One worker per channel. A single shared worker meant a tinytunes batch blocked
# every other channel: on 2026-12-10 a gta6 click answered "A batch production is
# already running!" while a tinytunes batch was rendering. Each channel writes its
# own queue file, so two channels can generate at the same time.
_active_batch_threads = {}
_batch_progress = {}
_batch_order = []


def _new_progress(channel_id: str) -> dict:
    return {
        "running": False,
        "channel": channel_id,
        "total": 0,
        "completed": 0,
        "current_topic": "",
        "logs": []
    }


def _say(progress: dict, message: str) -> None:
    """Write one line to the console and to the progress log."""
    print(message)
    progress["logs"].append(message)


def get_batch_progress(channel_id: str = None):
    """Progress for one channel; with no channel, the batch that is running.

    The hub polls this without a channel, so it keeps seeing a live batch first and
    the most recently started one otherwise.
    """
    if channel_id:
        return _batch_progress.setdefault(channel_id, _new_progress(channel_id))
    with _batch_lock:
        for ch in reversed(_batch_order):
            prog = _batch_progress.get(ch)
            if prog and prog.get("running"):
                return prog
        if _batch_order:
            return _batch_progress[_batch_order[-1]]
    return _new_progress("tinytunes")


def _run_batch_worker(channel_id: str, count: int):
    progress = _batch_progress.setdefault(channel_id, _new_progress(channel_id))
    progress.update({"running": True, "channel": channel_id, "total": count, "completed": 0})
    _say(progress, f"Starting batch production of {count} videos for {channel_id}...")
    try:
        if channel_id == "gta6_central":
            _run_gta6_batch(progress, count)
        else:
            _run_pixar_batch(channel_id, progress, count)
    except Exception as e:
        _say(progress, f"✗ Batch production failed for {channel_id}: {e}")
    finally:
        # A worker that dies must not stay "running": that blocks the channel
        # until the hub restarts.
        progress["running"] = False


def _run_gta6_batch(progress: dict, count: int):
    from gta6_funny_producer import produce_gta6_funny_batch

    def _cb(message):
        _say(progress, message)
        progress["current_topic"] = message

    added = produce_gta6_funny_batch(count=count, progress_cb=_cb)
    if not added:
        # The funny-moments catalogue is empty. Use the original news producer:
        # our own script + generated poster art + TTS, no third-party footage.
        _say(progress, "Funny moment catalogue has no unused footage; running the original news producer...")
        try:
            proc = subprocess.run(
                [sys.executable, str(BASE_DIR / "gta6_news_producer.py"), "--limit", str(max(1, count))],
                cwd=str(BASE_DIR), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=1500,
            )
            for ln in (proc.stdout or "").splitlines():
                if ln.strip():
                    _say(progress, ln.rstrip())
            if proc.returncode != 0:
                err = ((proc.stderr or "").strip().splitlines() or [f"exit {proc.returncode}"])[-1]
                _say(progress, f"✗ News producer failed: {err[:200]}")
            else:
                added = [ln for ln in (proc.stdout or "").splitlines() if ln.startswith("[+]")]
                progress["completed"] = len(added)
        except Exception as e:
            _say(progress, f"✗ News producer error: {e}")
    else:
        progress["completed"] = len(added)
    if added:
        _say(progress, f"🎉 GTA 6 batch complete ({progress['completed']} video(s) added to SCHEDULED queue)!")
    else:
        _say(progress, "Nothing was added: no unused catalogue item or news script is left.")


def _run_pixar_batch(channel_id: str, progress: dict, count: int):
    ch_dir = BASE_DIR / "channels" / channel_id
    env_file = ch_dir / ".env" if (ch_dir / ".env").exists() else BASE_DIR / ".env"
    token_file = ch_dir / "token.json" if (ch_dir / "token.json").exists() else BASE_DIR / "token.json"
    cat_file = ch_dir / "topics_catalog.json" if (ch_dir / "topics_catalog.json").exists() else BASE_DIR / "topics_catalog.json"

    mgr = ReviewQueueManager(BASE_DIR)
    pipeline = KidsShortsPipeline(env_file=env_file, token_file=token_file)

    topics = []
    if cat_file.exists():
        topics = json.loads(cat_file.read_text(encoding="utf-8"))

    queue = mgr.load_queue(channel_id)
    queued_slugs = {item.get("slug") for item in queue}

    # Stop at the end of the catalogue. The old fallback ("candidates = topics")
    # re-rendered the same slugs forever and wrote duplicate ids into the queue,
    # which is the same reused-content problem the gta6 producer already stopped.
    candidates = [t for t in topics if t.get("slug") not in queued_slugs]
    if not candidates:
        _say(progress, f"Nothing was added: all {len(topics)} topics are already in the queue. "
                       f"Add new topics to topics_catalog.json instead of re-rendering old slugs.")
        return

    # Count from the queue length once: len(queue) grows as items are appended, so
    # reading it inside the loop skipped order numbers.
    base_order = len(queue)
    targets = candidates[:count]

    for idx, topic in enumerate(targets, 1):
        slug = topic.get("slug", f"topic_{idx}")
        progress["current_topic"] = topic.get("title", slug)
        _say(progress, f"[{idx}/{len(targets)}] Generating 3D Pixar video for: {topic.get('title')}")

        try:
            # Generate images
            scene_images = []
            for s_idx, sc in enumerate(topic.get("scenes", [])):
                img_path = BASE_DIR / "cache" / "topic_images" / f"{slug}_scene{s_idx+1}.jpg"
                pipeline.generate_scene_image(sc["prompt"], img_path)
                scene_images.append(img_path)

            # Generate song
            raw_song = BASE_DIR / "temp" / f"{slug}_sung_raw.mp3"
            pipeline.generate_ai_song(topic.get("song_lyrics", ""), raw_song)

            # Probe exact audio duration
            dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(raw_song)]
            dur_out = subprocess.run(dur_cmd, capture_output=True, text=True).stdout.strip()
            dur = float(dur_out) if dur_out else 28.0

            # Master audio
            mastered_aac = BASE_DIR / "temp" / f"{slug}_mastered.aac"
            pipeline.master_audio(raw_song, mastered_aac, dur)

            # Render parallax with verse beat alignment
            d1, d2, d3 = 5.5, 6.0, 6.0
            d4 = max(6.0, round(dur - (d1 + d2 + d3), 2))
            durations = [d1, d2, d3, d4]
            raw_vid = pipeline.render_parallax_video(scene_images, durations, slug)

            # Subtitles
            ass_path = BASE_DIR / "temp" / f"{slug}_safe_zone.ass"
            events = []
            t_cur = 0.5
            for s_idx, sc in enumerate(topic.get("scenes", [])):
                dur_s = durations[s_idx]
                words = sc["text"].split()
                events.append((t_cur, t_cur + dur_s - 0.5, sc["text"], len(words) - 1))
                t_cur += dur_s
            pipeline.generate_safe_zone_subtitles(topic.get("hook", "LEARN WITH US!"), events, ass_path)

            # Encode master
            out_master = BASE_DIR / "output" / f"{slug}_safe_zone_master.mp4"
            pipeline.encode_master(raw_vid, mastered_aac, ass_path, out_master, dur)

            # Extract thumb
            thumb_path = BASE_DIR / "output" / "thumbnails" / f"{slug}_thumb.jpg"
            mgr.extract_thumbnail(out_master, thumb_path)

            # Add to queue as SCHEDULED
            q_item = {
                "id": f"vid_{slug}",
                "slug": slug,
                "channel": channel_id,
                "title": topic.get("title", slug.replace("_", " ").title()),
                "hook": topic.get("hook", slug.upper()),
                "yt_title": topic.get("yt_title", f"{topic.get('title')} | Tiny Tunes World #Shorts"),
                "description": topic.get("description", ""),
                "tags": topic.get("tags", []),
                "video_file": out_master.name,
                "video_path": str(out_master),
                "thumbnail_file": thumb_path.name,
                "thumbnail_path": str(thumb_path),
                "status": "SCHEDULED",
                "order": base_order + idx,
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "published_at": None,
                "live_urls": {
                    "youtube": None,
                    "facebook": None,
                    "instagram": None,
                    "telegram": None
                }
            }

            # Same platform copy and one Ask as every other producer.
            try:
                from growth_optimizer import apply_growth_metadata
                apply_growth_metadata(q_item, channel_id)
            except Exception as ge:
                _say(progress, f"⚠️ growth metadata skipped for {slug}: {ge}")

            # Adopt the winning experiment variable (if a measured winner exists)
            # and tag the item before it can enter a slot.
            try:
                from growth_os import feedback as _feedback
                _feedback.tag_item(q_item, channel_id)
            except Exception as fe:
                _say(progress, f"⚠️ experiment tag skipped for {slug}: {fe}")

            queue.append(q_item)
            mgr.save_queue(queue, channel_id)

            progress["completed"] += 1
            _say(progress, f"✅ Finished & Added to Schedule Queue: {topic.get('title')}")

        except Exception as e:
            _say(progress, f"✗ Error generating {slug}: {e}")

    _say(progress, f"🎉 Batch finished: {progress['completed']} of {len(targets)} videos added.")


def queue_batch_generation(channel_id: str = "tinytunes", count: int = 10) -> bool:
    with _batch_lock:
        running = _active_batch_threads.get(channel_id)
        if running and running.is_alive():
            print(f"A batch production for {channel_id} is already running!")
            return False
        thread = threading.Thread(
            target=_run_batch_worker,
            args=(channel_id, count),
            daemon=True
        )
        _active_batch_threads[channel_id] = thread
        if channel_id in _batch_order:
            _batch_order.remove(channel_id)
        _batch_order.append(channel_id)
        thread.start()
        return True
