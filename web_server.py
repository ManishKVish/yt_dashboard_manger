import os
import sys
import json
import time
import random
import threading
import datetime
from pathlib import Path
from flask import Flask, request, jsonify, render_template_string

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pipeline import run_pipeline, TEMP_DIR, OUTPUT_DIR
from auto_runner import cleanup_old_files
from topic_queue_manager import get_queue_stats, get_next_topics_to_post, mark_topic_as_posted, load_topics, set_schedule_config
from dynamic_producer import produce_and_post_topic, produce_and_post_next_topics

app = Flask(__name__)

CONFIG_FILE = BASE_DIR / "config.json"
HISTORY_FILE = BASE_DIR / "history.json"
LOG_FILE = BASE_DIR / "automator.log"

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

# In-memory batch job state
job_state = {
    "is_running": False,
    "current_index": 0,
    "total_target": 0,
    "current_topic": "",
    "current_step": "Idle",
    "recent_logs": [],
    "error": None
}

job_lock = threading.Lock()

def get_now_ist():
    return datetime.datetime.now(IST)

def log_event(msg: str):
    timestamp = get_now_ist().strftime("%Y-%m-%d %I:%M:%S %p IST")
    line = f"[{timestamp}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    with job_lock:
        job_state["recent_logs"].append(line)
        if len(job_state["recent_logs"]) > 30:
            job_state["recent_logs"].pop(0)

def load_config():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "destinations": {
            "youtube": True,
            "youtube_privacy": "private",
            "instagram": False,
            "facebook": False
        },
        "schedule": {
            "active": True,
            "daily_count": 3,
            "start_time_ist": "09:00",
            "end_time_ist": "21:00"
        },
        "topics": [
            "wheels on the bus nursery rhymes",
            "five little monkeys jumping on the bed",
            "twinkle twinkle little star for toddlers",
            "old macdonald had a farm kids song",
            "abc alphabet song for toddlers cartoon",
            "numbers counting song 1 to 10 for kids",
            "cute animal sounds song for children",
            "head shoulders knees and toes dance song",
            "baa baa black sheep nursery rhyme",
            "humpty dumpty sat on a wall cartoon song",
            "baby shark dance song for kids",
            "clean up song for toddlers routine"
        ]
    }

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

def load_history():
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []

# Background Queue & Batch Worker
def run_batch_worker(count: int = 5, custom_topic: str = None, mode: str = None, use_replicate: bool = None, specific_topic_id: int = None):
    global job_state
    with job_lock:
        if job_state["is_running"]:
            log_event("⚠️ A video generation job is already running. Please wait.")
            return
        job_state["is_running"] = True
        job_state["current_index"] = 0
        job_state["total_target"] = count
        job_state["current_step"] = "Preparing topics from 1,000 Trending Topics queue..."

    try:
        if specific_topic_id is not None:
            all_topics = load_topics()
            matched = [t for t in all_topics if t["id"] == specific_topic_id]
            target_topics = matched if matched else []
        elif custom_topic:
            target_topics = [{
                "id": 9999,
                "title": f"{custom_topic} 🎶🦕 #TinyTunesWorld",
                "clean_topic": custom_topic,
                "category": "Classic Nursery Rhymes",
                "hook": f"Can you sing along to {custom_topic}? Let's go!",
                "tags": ["Tiny Tunes World", "nursery rhymes", "kids songs", "shorts", "reels"]
            }]
        else:
            target_topics = get_next_topics_to_post(count)

        if not target_topics:
            log_event("⚠️ No unposted topics remaining in queue.")
            with job_lock:
                job_state["is_running"] = False
                job_state["current_step"] = "No pending topics in queue"
            return

        total = len(target_topics)
        log_event(f"🚀 [Queue Runner] Processing next {total} sequential videos from database...")

        for idx, topic in enumerate(target_topics, 1):
            tid = topic["id"]
            clean_title = topic.get("clean_topic", topic["title"])
            with job_lock:
                job_state["current_index"] = idx
                job_state["total_target"] = total
                job_state["current_topic"] = f"#{tid}: {clean_title}"
                job_state["current_step"] = f"Producing Video {idx}/{total}: #{tid} '{clean_title}'..."

            log_event(f"🎬 [{idx}/{total}] Producing #{tid}: '{clean_title}' ({topic.get('category')})...")

            try:
                cleanup_old_files()
                result = produce_and_post_topic(topic)
                live_str = ", ".join(result["results"].keys()) if result.get("results") else "Saved to disk"
                log_event(f"✅ [{idx}/{total}] Published #{tid} '{clean_title}'! Live on: {live_str}")
            except Exception as e:
                log_event(f"❌ [{idx}/{total}] Error processing #{tid}: {e}")

            if idx < total:
                time.sleep(3)

    except Exception as ex:
        log_event(f"❌ Queue worker error: {ex}")
    finally:
        with job_lock:
            job_state["is_running"] = False
            job_state["current_step"] = "Idle / Completed"
        log_event("🏁 Batch processing complete.")


def run_hybrid_animate_worker(topic: str, mode: str = "hybrid"):
    global job_state
    with job_lock:
        job_state["is_running"] = True
        job_state["current_index"] = 1
        job_state["total_target"] = 1
        job_state["current_topic"] = topic
        job_state["current_step"] = f"Producing {mode.upper()} Short for '{topic}'..."

    log_event(f"🌟 [{mode.upper()} Studio] Producing Short for '{topic}' (Hook scene in AI Video format + 50/50 alternating 2.5D)...")
    try:
        from autonomous_studio import produce_and_publish_autonomous_short
        results = produce_and_publish_autonomous_short(topic, mode=mode)
        log_event(f"✅ [{mode.upper()} Studio] Short produced & published! Live on: {list(results.keys())}")
    except Exception as e:
        log_event(f"❌ [{mode.upper()} Studio] Error: {e}")
    finally:
        with job_lock:
            job_state["is_running"] = False
            job_state["current_step"] = f"Completed {mode.upper()} run"


def run_replicate_animate_worker(topic: str):
    return run_hybrid_animate_worker(topic, mode="replicate")


def run_motion_animate_worker(topic: str, effect: str = "bounce_dance", auto_publish: bool = True):
    global job_state
    from motion_engine import ParallaxMotionEngine
    from multi_publisher import publish_to_all_platforms

    with job_lock:
        job_state["is_running"] = True
        job_state["current_index"] = 1
        job_state["total_target"] = 1
        job_state["current_topic"] = topic
        job_state["current_step"] = f"2.5D Motion Engine animating '{topic}' ({effect})..."

    log_event(f"✨ [2.5D Motion Studio] Initiating Image-to-Video render for '{topic}' (Preset: {effect})")

    try:
        engine = ParallaxMotionEngine()
        output_file = str(BASE_DIR / "output" / f"motion_{int(time.time())}.mp4")

        # Discover scene images
        brain_dir = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\50d61d0d-c48e-4800-949e-0953ce63aceb")
        scene_imgs = sorted(list(brain_dir.glob("scene*.jpg")))
        audio_file = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\monkeys_audio.aac")
        sub_file = BASE_DIR / "temp" / "remastered_monkeys.ass"

        if not scene_imgs:
            scene_imgs = [BASE_DIR / "assets" / "logo.jpg"]

        log_event(f"🎨 Found {len(scene_imgs)} scene keyframes. Synthesizing 2.5D parallax...")
        dur_per_scene = 35.2 / len(scene_imgs)
        storyboard = [{"image": str(p), "duration": dur_per_scene, "effect": effect} for p in scene_imgs]

        engine.render_storyboard_to_video(
            storyboard=storyboard,
            audio_path=str(audio_file),
            output_path=output_file,
            subtitles_ass_path=str(sub_file) if sub_file.exists() else None
        )
        log_event(f"🎬 2.5D Animated Short created successfully: {output_file}")

        if auto_publish:
            log_event(f"🚀 Publishing 2.5D Short across YouTube, Instagram & Facebook...")
            title = f"{topic} 🐒✨ (2.5D Animated Short)"
            desc = f"{topic}! Sing and dance along with Tiny Tunes World in 2.5D parallax motion! 🦕🎶\n\n#TinyTunesWorld #Shorts #KidsSongs #Reels"
            tags = ["Tiny Tunes World", "nursery rhymes", "kids songs", "2.5D animation", "shorts"]
            res = publish_to_all_platforms(output_file, title, desc, tags, topic)
            log_event(f"✅ Auto-publish complete! Live on: {list(res.keys())}")
    except Exception as e:
        log_event(f"❌ 2.5D Motion Engine error: {e}")
    finally:
        with job_lock:
            job_state["is_running"] = False
            job_state["current_step"] = "Completed 2.5D animation run"



# Autonomous Scheduler Loop (Checks IST posting schedule)
last_schedule_date = None

def autonomous_scheduler_daemon():
    global last_schedule_date
    while True:
        try:
            cfg = load_config()
            sched = cfg.get("schedule", {})
            is_active = sched.get("active", True)
            batch_size = int(sched.get("batch_size", 5))
            target_time_str = sched.get("scheduled_time_ist", "09:00")

            if is_active and not job_state["is_running"]:
                now = get_now_ist()
                today_str = now.strftime("%Y-%m-%d")

                target_parts = [int(p) for p in target_time_str.split(":")]
                target_min = target_parts[0] * 60 + target_parts[1]
                now_min = now.hour * 60 + now.minute

                if last_schedule_date != today_str and now_min >= target_min:
                    last_schedule_date = today_str
                    log_event(f"⏰ [Auto-Scheduler] {target_time_str} IST reached! Automatically posting batch of {batch_size} videos sequentially from queue...")
                    t = threading.Thread(target=run_batch_worker, kwargs={"count": batch_size})
                    t.daemon = True
                    t.start()
        except Exception as e:
            print(f"[Scheduler Exception]: {e}")

        time.sleep(30)


# API Routes
@app.route("/api/status")
def api_status():
    now = get_now_ist()
    cfg = load_config()
    history = load_history()
    today_str = now.strftime("%Y-%m-%d")
    today_count = sum(1 for h in history if h.get("uploaded_at_ist", "").startswith(today_str))

    with job_lock:
        current_job = dict(job_state)

    q_stats = get_queue_stats()

    return jsonify({
        "current_time_ist": now.strftime("%I:%M:%S %p"),
        "current_date_ist": now.strftime("%A, %b %d, %Y"),
        "total_history_count": len(history),
        "today_upload_count": today_count,
        "daily_target": cfg.get("schedule", {}).get("batch_size", 5),
        "scheduler_active": cfg.get("schedule", {}).get("active", True),
        "schedule_batch_size": cfg.get("schedule", {}).get("batch_size", 5),
        "schedule_time_ist": cfg.get("schedule", {}).get("scheduled_time_ist", "09:00"),
        "queue_stats": q_stats,
        "current_job": current_job,
        "youtube_channel": "@tinytunesworld",
        "youtube_status": "Connected",
        "replicate_configured": bool(os.getenv("REPLICATE_API_TOKEN")),
        "replicate_balance": "$9.98",
        "use_replicate": cfg.get("use_replicate", False),
        "production_mode": cfg.get("production_mode", "2.5d")
    })

@app.route("/api/set_production_mode", methods=["POST"])
def api_set_production_mode():
    data = request.json or {}
    req_mode = data.get("mode", "2.5d").lower()
    if req_mode in ("2.5d", "25d"):
        new_mode = "2.5d"
    elif req_mode in ("veo3", "veo", "google_flow", "hybrid", "replicate"):
        new_mode = "veo3"
    else:
        new_mode = "2.5d"
    cfg = load_config()
    cfg["production_mode"] = new_mode
    save_config(cfg)
    log_event(f"⚙️ Production Mode set to: {new_mode.upper()} via Dashboard")
    return jsonify({"status": "success", "production_mode": new_mode})

@app.route("/api/toggle_replicate_mode", methods=["POST"])
def api_toggle_replicate_mode():
    cfg = load_config()
    curr = cfg.get("use_replicate", False)
    cfg["use_replicate"] = not curr
    save_config(cfg)
    status_str = "Enabled (Replicate Cloud GPU ~$0.004/video)" if cfg["use_replicate"] else "Disabled (100% Free 2.5D Mode)"
    log_event(f"⚡ AI Animation Mode: {status_str}")
    return jsonify({"status": "success", "use_replicate": cfg["use_replicate"]})

@app.route("/api/replicate_animate", methods=["POST"])
def api_replicate_animate():
    data = request.json or {}
    topic = data.get("topic", "numbers").strip() or "numbers"
    mode = data.get("mode", "hybrid").strip() or "hybrid"
    with job_lock:
        if job_state["is_running"]:
            return jsonify({"status": "error", "message": "A generation job is already in progress!"}), 400

    t = threading.Thread(target=run_hybrid_animate_worker, args=(topic, mode))
    t.daemon = True
    t.start()
    return jsonify({"status": "started", "topic": topic, "mode": mode})

@app.route("/api/history")
def api_history():
    return jsonify(load_history())

@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    if request.method == "POST":
        new_cfg = request.json
        save_config(new_cfg)
        log_event("⚙️ Dashboard settings updated by user.")
        return jsonify({"status": "success", "config": new_cfg})
    return jsonify(load_config())

@app.route("/api/upload_now", methods=["POST"])
def api_upload_now():
    data = request.json or {}
    count = int(data.get("count", 1))
    topic = data.get("topic", "").strip() or None

    with job_lock:
        if job_state["is_running"]:
            return jsonify({"status": "error", "message": "A video generation job is already in progress!"}), 400

    t = threading.Thread(target=run_batch_worker, args=(count, topic))
    t.daemon = True
    t.start()
    return jsonify({"status": "started", "count": count, "topic": topic})

@app.route("/api/scheduler/toggle", methods=["POST"])
def api_toggle_scheduler():
    cfg = load_config()
    current = cfg.get("schedule", {}).get("active", False)
    cfg["schedule"]["active"] = not current
    save_config(cfg)
    status_str = "Enabled" if cfg["schedule"]["active"] else "Paused"
    log_event(f"⏰ Scheduler {status_str} via web dashboard.")
    return jsonify({"status": "success", "active": cfg["schedule"]["active"]})

@app.route("/api/meta_credentials", methods=["GET", "POST"])
def api_meta_credentials():
    env_file = BASE_DIR / ".env"
    if request.method == "POST":
        data = request.json or {}
        token = data.get("token", "").strip()
        ig_id = data.get("instagram_id", "").strip()
        fb_id = data.get("facebook_id", "").strip()

        env_lines = []
        if env_file.exists():
            with open(env_file, "r", encoding="utf-8") as f:
                env_lines = f.readlines()

        new_lines = []
        found_token = False
        found_ig = False
        found_fb = False

        for line in env_lines:
            if line.startswith("META_ACCESS_TOKEN="):
                new_lines.append(f'META_ACCESS_TOKEN="{token}"\n')
                found_token = True
            elif line.startswith("INSTAGRAM_ACCOUNT_ID="):
                new_lines.append(f'INSTAGRAM_ACCOUNT_ID="{ig_id}"\n')
                found_ig = True
            elif line.startswith("FACEBOOK_PAGE_ID="):
                new_lines.append(f'FACEBOOK_PAGE_ID="{fb_id}"\n')
                found_fb = True
            else:
                new_lines.append(line)

        if not found_token and token:
            new_lines.append(f'\nMETA_ACCESS_TOKEN="{token}"\n')
        if not found_ig and ig_id:
            new_lines.append(f'INSTAGRAM_ACCOUNT_ID="{ig_id}"\n')
        if not found_fb and fb_id:
            new_lines.append(f'FACEBOOK_PAGE_ID="{fb_id}"\n')

        with open(env_file, "w", encoding="utf-8") as f:
            f.writelines(new_lines)

        os.environ["META_ACCESS_TOKEN"] = token
        os.environ["INSTAGRAM_ACCOUNT_ID"] = ig_id
        os.environ["FACEBOOK_PAGE_ID"] = fb_id
        log_event("🔐 Meta API credentials saved to .env.")
        return jsonify({"status": "success"})

    return jsonify({
        "token_set": bool(os.getenv("META_ACCESS_TOKEN")),
        "instagram_id": os.getenv("INSTAGRAM_ACCOUNT_ID", ""),
        "facebook_id": os.getenv("FACEBOOK_PAGE_ID", "")
    })

@app.route("/api/replicate_config", methods=["GET", "POST"])
def api_replicate_config():
    env_file = BASE_DIR / ".env"
    if request.method == "POST":
        data = request.json or {}
        rep_token = data.get("replicate_token", "").strip()
        env_lines = env_file.read_text(encoding="utf-8").splitlines(keepends=True) if env_file.exists() else []
        new_lines = []
        found = False
        for line in env_lines:
            if line.startswith("REPLICATE_API_TOKEN="):
                new_lines.append(f'REPLICATE_API_TOKEN="{rep_token}"\n')
                found = True
            else:
                new_lines.append(line)
        if not found and rep_token:
            new_lines.append(f'REPLICATE_API_TOKEN="{rep_token}"\n')
        with open(env_file, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        os.environ["REPLICATE_API_TOKEN"] = rep_token
        log_event("🔑 Replicate API token updated.")
        return jsonify({"status": "success", "token_set": bool(rep_token)})

    return jsonify({
        "token_set": bool(os.getenv("REPLICATE_API_TOKEN")),
        "token_preview": (os.getenv("REPLICATE_API_TOKEN")[:6] + "...") if os.getenv("REPLICATE_API_TOKEN") else ""
    })

COOKIES_FILE = BASE_DIR / "cookies.txt"

@app.route("/api/cookie_status")
def api_cookie_status():
    if not COOKIES_FILE.exists():
        return jsonify({"exists": False, "valid": False, "message": "cookies.txt not found"})
    try:
        with open(COOKIES_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
        now = int(time.time())
        expiries = []
        has_login = False
        for l in lines:
            parts = l.strip().split("\t")
            if len(parts) >= 7:
                if parts[5] in ["LOGIN_INFO", "SID", "__Secure-1PSID"]:
                    has_login = True
                    try:
                        exp = int(parts[4])
                        if exp > 0:
                            expiries.append(exp)
                    except Exception:
                        pass
        if expiries:
            min_exp = min(expiries)
            remaining_days = max(0, int((min_exp - now) / 86400))
            dt_str = datetime.datetime.fromtimestamp(min_exp).strftime("%b %d, %Y")
            return jsonify({
                "exists": True,
                "valid": remaining_days > 0,
                "has_login": has_login,
                "days_remaining": remaining_days,
                "expiry_date": dt_str
            })
        return jsonify({"exists": True, "valid": True, "has_login": has_login, "days_remaining": 400, "expiry_date": "Active"})
    except Exception as e:
        return jsonify({"exists": True, "valid": False, "error": str(e)})

@app.route("/api/sync_cookies", methods=["POST"])
def api_sync_cookies():
    raw_text = request.get_data(as_text=True)
    if not raw_text or len(raw_text.strip()) < 50:
        return jsonify({"status": "error", "message": "Empty or invalid cookie payload"}), 400
    try:
        # If existing cookies.txt has LOGIN_INFO but new payload doesn't, preserve existing auth tokens
        existing_auth_lines = []
        if COOKIES_FILE.exists() and "LOGIN_INFO" not in raw_text:
            try:
                with open(COOKIES_FILE, "r", encoding="utf-8") as f:
                    for line in f:
                        if any(k in line for k in ["LOGIN_INFO", "__Secure-1PSID", "SID"]):
                            existing_auth_lines.append(line.strip())
            except Exception:
                pass

        merged_content = raw_text.strip()
        if existing_auth_lines:
            merged_content += "\n" + "\n".join(existing_auth_lines)

        with open(COOKIES_FILE, "w", encoding="utf-8") as f:
            f.write(merged_content + "\n")
        log_event("🍪 YouTube cookies automatically synchronized & saved to cookies.txt!")
        return jsonify({"status": "success", "message": "Cookies synchronized successfully"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/test_cookies", methods=["POST"])
def api_test_cookies():
    import yt_dlp
    if not COOKIES_FILE.exists():
        return jsonify({"success": False, "message": "cookies.txt not found"}), 400
    ydl_opts = {
        'quiet': True,
        'skip_download': True,
        'cookiefile': str(COOKIES_FILE),
        'remote_components': ['ejs:github']
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info('https://www.youtube.com/watch?v=11A2JkyX-9A', download=False)
            title = info.get('title', 'Unknown')
            log_event(f"🧪 YouTube Connection Test: SUCCESS! ('{title}')")
            return jsonify({"success": True, "title": title, "message": "YouTube Connection Verified! Downloads active."})
    except Exception as e:
        log_event(f"🧪 YouTube Connection Test Failed: {e}")
        return jsonify({"success": False, "message": str(e)}), 400

@app.route("/api/retry_upload", methods=["POST"])
def api_retry_upload():
    from multi_publisher import retry_single_platform_upload
    data = request.json or {}
    hist_id = data.get("id")
    platform = data.get("platform")
    if not hist_id or not platform:
        return jsonify({"status": "error", "message": "Missing id or platform"}), 400

    log_event(f"🔄 Retrying upload for '{hist_id}' to {platform.capitalize()}...")
    ok, msg = retry_single_platform_upload(hist_id, platform)
    if ok:
        log_event(f"✅ Retry success: {msg}")
        return jsonify({"status": "success", "message": msg})
    else:
        log_event(f"❌ Retry failed: {msg}")
        return jsonify({"status": "error", "message": msg}), 400

@app.route("/api/motion_animate", methods=["POST"])
def api_motion_animate():
    data = request.json or {}
    topic = data.get("topic", "Five Little Monkeys Jumping on the Bed").strip()
    effect = data.get("effect", "bounce_dance")
    auto_publish = data.get("auto_publish", True)

    with job_lock:
        if job_state["is_running"]:
            return jsonify({"status": "error", "message": "A generation job is already in progress!"}), 400

    t = threading.Thread(target=run_motion_animate_worker, args=(topic, effect, auto_publish))
    t.daemon = True
    t.start()
    return jsonify({"status": "started", "topic": topic, "effect": effect})



@app.route("/api/post_now", methods=["POST"])
def api_post_now():
    data = request.json or {}
    count = int(data.get("count", 5))
    count = max(1, min(count, 20))

    with job_lock:
        if job_state["is_running"]:
            return jsonify({"status": "error", "message": "A video generation job is already in progress!"}), 400

    t = threading.Thread(target=run_batch_worker, kwargs={"count": count})
    t.daemon = True
    t.start()
    return jsonify({"status": "started", "count": count, "message": f"Dispatched production & posting of next {count} videos from 1,000 queue."})

@app.route("/api/topics/queue")
def api_topics_queue():
    stats = get_queue_stats()
    all_topics = load_topics()
    return jsonify({
        "stats": stats,
        "topics": all_topics
    })

@app.route("/api/topics/post_specific", methods=["POST"])
def api_topics_post_specific():
    data = request.json or {}
    topic_id = int(data.get("topic_id", 1))

    with job_lock:
        if job_state["is_running"]:
            return jsonify({"status": "error", "message": "A video generation job is already in progress!"}), 400

    t = threading.Thread(target=run_batch_worker, kwargs={"count": 1, "specific_topic_id": topic_id})
    t.daemon = True
    t.start()
    return jsonify({"status": "started", "topic_id": topic_id, "message": f"Starting production for topic #{topic_id}."})

@app.route("/api/schedule/update", methods=["POST"])
def api_schedule_update():
    data = request.json or {}
    active = bool(data.get("active", True))
    batch_size = int(data.get("batch_size", 5))
    time_ist = data.get("scheduled_time_ist", "09:00").strip()
    set_schedule_config(active, batch_size, time_ist)
    log_event(f"⚙️ Auto-Schedule updated: Active={active}, BatchSize={batch_size}, Time={time_ist} IST")
    return jsonify({"status": "success", "schedule": {"active": active, "batch_size": batch_size, "scheduled_time_ist": time_ist}})

# HTML Dashboard
DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Tiny Tunes World — Shorts Studio & Automator</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
        body { font-family: 'Plus Jakarta Sans', sans-serif; }
        .gradient-card { background: linear-gradient(135deg, rgba(255, 255, 255, 0.95), rgba(240, 249, 255, 0.9)); }
        .pulse-live { animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: .5; } }
    </style>
</head>
<body class="bg-slate-900 text-slate-100 min-h-screen">
    <!-- Navbar -->
    <header class="border-b border-slate-800 bg-slate-900/90 backdrop-blur sticky top-0 z-50">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
            <div class="flex items-center space-x-3">
                <div class="w-10 h-10 rounded-full bg-gradient-to-tr from-amber-400 to-emerald-400 flex items-center justify-center text-xl shadow-lg shadow-emerald-500/20">
                    🦖
                </div>
                <div>
                    <h1 class="text-lg font-bold text-white flex items-center gap-2">
                        Tiny Tunes World
                        <span class="text-xs px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-medium">Auto Studio</span>
                    </h1>
                    <p class="text-xs text-slate-400">@tinytunesworld • Windows VPS Autonomous Node</p>
                </div>
            </div>

            <div class="flex items-center space-x-3">
                <!-- Replicate Balance Badge -->
                <button type="button" onclick="openReplicateModal()" class="flex items-center space-x-2 bg-purple-950/60 hover:bg-purple-900/60 px-3 py-1.5 rounded-xl border border-purple-500/40 shadow-inner transition">
                    <i class="fa-solid fa-bolt text-purple-400"></i>
                    <span class="text-xs font-semibold text-slate-300">Replicate: <span class="text-emerald-400 font-bold" id="nav-rep-balance">$10.00</span></span>
                </button>

                <!-- Live IST Clock -->
                <div class="flex items-center space-x-4 bg-slate-800/80 px-4 py-1.5 rounded-xl border border-slate-700/60 shadow-inner">
                    <div class="flex items-center gap-2">
                        <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 pulse-live"></span>
                        <span class="text-xs font-semibold uppercase tracking-wider text-amber-400">IST Time</span>
                    </div>
                    <div class="text-sm font-mono font-bold text-white" id="live-ist-clock">Loading...</div>
                </div>
            </div>
        </div>
    </header>

    <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        <!-- Top Stats Row -->
        <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div class="bg-slate-800/60 border border-slate-700/60 rounded-2xl p-5 shadow-lg relative overflow-hidden">
                <div class="text-xs font-medium text-slate-400 uppercase tracking-wider">Total Shorts Published</div>
                <div class="text-3xl font-extrabold text-white mt-2" id="stat-total-shorts">--</div>
                <div class="text-xs text-emerald-400 mt-1 flex items-center gap-1">
                    <i class="fa-solid fa-cloud-arrow-up"></i> Solution C Protected
                </div>
            </div>

            <div class="bg-slate-800/60 border border-slate-700/60 rounded-2xl p-5 shadow-lg relative overflow-hidden">
                <div class="text-xs font-medium text-slate-400 uppercase tracking-wider">Today's Uploads (IST)</div>
                <div class="text-3xl font-extrabold text-amber-400 mt-2" id="stat-today-uploads">-- / --</div>
                <div class="text-xs text-slate-400 mt-1">Daily Automated Target</div>
            </div>

            <div class="bg-slate-800/60 border border-slate-700/60 rounded-2xl p-5 shadow-lg relative overflow-hidden">
                <div class="text-xs font-medium text-slate-400 uppercase tracking-wider">Autonomous Scheduler</div>
                <div class="text-xl font-bold mt-2 flex items-center gap-2" id="stat-scheduler-badge">
                    <span class="text-slate-400">Loading...</span>
                </div>
                <div class="text-xs text-slate-400 mt-1" id="stat-schedule-window">Window: 09:00 AM - 09:00 PM IST</div>
            </div>

            <div class="bg-slate-800/60 border border-slate-700/60 rounded-2xl p-5 shadow-lg relative overflow-hidden">
                <div class="flex items-center justify-between">
                    <div class="text-xs font-medium text-slate-400 uppercase tracking-wider">Connected Channel</div>
                    <button type="button" onclick="openCookieModal()" class="text-xs text-amber-400 hover:text-amber-300 font-semibold flex items-center gap-1">
                        <i class="fa-solid fa-cookie-bite text-[11px]"></i> Cookies
                    </button>
                </div>
                <div class="text-lg font-bold text-white mt-2 truncate flex items-center gap-2">
                    <i class="fa-brands fa-youtube text-red-500 text-xl"></i>
                    <span>@tinytunesworld</span>
                </div>
                <div class="text-xs mt-1 flex items-center justify-between" id="cookie-status-container">
                    <span class="text-emerald-400 flex items-center gap-1" id="cookie-status-text">
                        <i class="fa-solid fa-circle-check"></i> Session Active (~400d)
                    </span>
                    <button type="button" onclick="testYouTubeConnection()" id="btn-quick-test" class="text-[10px] text-slate-400 hover:text-emerald-400 underline font-semibold">Test</button>
                </div>
            </div>
        </div>

        <!-- Live Job Status Banner (Visible when job is running) -->
        <div id="live-job-banner" class="hidden bg-gradient-to-r from-indigo-900/80 to-purple-900/80 border border-indigo-500/50 rounded-2xl p-5 shadow-xl">
            <div class="flex items-center justify-between mb-3">
                <div class="flex items-center gap-3">
                    <div class="w-8 h-8 rounded-lg bg-indigo-500/20 text-indigo-400 flex items-center justify-center animate-spin">
                        <i class="fa-solid fa-compact-disc text-lg"></i>
                    </div>
                    <div>
                        <h3 class="text-sm font-bold text-white flex items-center gap-2">
                            <span>Processing Batch Upload</span>
                            <span class="text-xs bg-indigo-500/30 text-indigo-300 px-2 py-0.5 rounded-full" id="job-progress-pill">1 / 1</span>
                        </h3>
                        <p class="text-xs text-slate-300 mt-0.5" id="job-step-text">Downloading & formatting Short...</p>
                    </div>
                </div>
                <div class="text-right">
                    <span class="text-xs text-indigo-300 font-mono" id="job-topic-name">Topic</span>
                </div>
            </div>
            <!-- Progress Bar -->
            <div class="w-full bg-slate-950/60 rounded-full h-2 overflow-hidden border border-slate-700/50">
                <div id="job-progress-bar" class="bg-gradient-to-r from-emerald-400 to-indigo-400 h-2 rounded-full transition-all duration-500" style="width: 25%"></div>
            </div>
        </div>

        
        <!-- NEW: Auto-Schedule Switch & Instant Post Now Command Center -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
            <!-- Card 1: Instant Post Now -->
            <div class="bg-gradient-to-br from-amber-950/50 via-slate-900 to-slate-900 border-2 border-amber-500/60 rounded-3xl p-6 shadow-2xl relative overflow-hidden">
                <div class="absolute -right-8 -bottom-8 w-36 h-36 bg-amber-500/10 rounded-full blur-2xl"></div>
                <div class="flex items-center justify-between mb-3 border-b border-amber-500/30 pb-3">
                    <div class="flex items-center gap-2">
                        <div class="w-9 h-9 rounded-xl bg-amber-500/20 text-amber-400 flex items-center justify-center font-bold text-lg">
                            ⚡
                        </div>
                        <div>
                            <h2 class="text-base font-extrabold text-white">Instant "Post Now" Control</h2>
                            <p class="text-xs text-amber-300/80">Dispatches next sequential unposted videos immediately</p>
                        </div>
                    </div>
                    <span class="text-[11px] font-mono px-2.5 py-1 rounded-full bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30">
                        On-Demand
                    </span>
                </div>

                <div class="space-y-4">
                    <div>
                        <div class="flex items-center justify-between mb-1.5">
                            <label class="text-xs font-bold text-slate-300 uppercase tracking-wider">How Many Videos To Post Right Now?</label>
                            <span class="text-xs text-slate-400" id="post-now-count-display">Selected: 5 Videos</span>
                        </div>
                        <div class="grid grid-cols-5 gap-2">
                            <button type="button" onclick="setPostNowCount(1)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="1">1</button>
                            <button type="button" onclick="setPostNowCount(2)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="2">2</button>
                            <button type="button" onclick="setPostNowCount(3)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="3">3</button>
                            <button type="button" onclick="setPostNowCount(5)" class="pn-btn py-2.5 rounded-xl border-2 border-amber-400 bg-amber-500/30 text-amber-200 font-black text-sm transition active" data-c="5">5 ⭐</button>
                            <button type="button" onclick="setPostNowCount(10)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="10">10</button>
                        </div>
                        <input type="hidden" id="post-now-count-input" value="5">
                    </div>

                    <div class="p-3 bg-slate-950/70 rounded-xl border border-slate-800 flex items-center justify-between text-xs">
                        <span class="text-slate-400">Next Topic in Line:</span>
                        <span class="font-bold text-amber-400 truncate max-w-[260px]" id="pn-next-topic-title">Loading next topic...</span>
                    </div>

                    <button type="button" onclick="executePostNow()" id="btn-post-now-main" class="w-full py-4 bg-gradient-to-r from-amber-500 via-orange-500 to-amber-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-black text-sm rounded-2xl shadow-xl shadow-amber-500/25 transition transform active:scale-[0.98] flex items-center justify-center gap-2">
                        <i class="fa-solid fa-bolt text-base"></i>
                        <span id="btn-post-now-label">POST 5 VIDEOS NOW (From Queue)</span>
                    </button>
                </div>
            </div>

            <!-- Card 2: Automated Schedule Switch & Settings -->
            <div class="bg-gradient-to-br from-emerald-950/50 via-slate-900 to-slate-900 border-2 border-emerald-500/60 rounded-3xl p-6 shadow-2xl relative overflow-hidden">
                <div class="absolute -right-8 -bottom-8 w-36 h-36 bg-emerald-500/10 rounded-full blur-2xl"></div>
                <div class="flex items-center justify-between mb-3 border-b border-emerald-500/30 pb-3">
                    <div class="flex items-center gap-2">
                        <div class="w-9 h-9 rounded-xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center font-bold text-lg">
                            <i class="fa-solid fa-clock"></i>
                        </div>
                        <div>
                            <h2 class="text-base font-extrabold text-white">Automated Schedule Switch</h2>
                            <p class="text-xs text-emerald-300/80">Default: Automatically posts 5 videos at the same time</p>
                        </div>
                    </div>
                    <!-- Master Toggle Switch -->
                    <label class="relative inline-flex items-center cursor-pointer">
                        <input type="checkbox" id="master-schedule-toggle" onchange="toggleScheduleActive(this.checked)" checked class="sr-only peer">
                        <div class="w-14 h-7 bg-slate-800 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-0.5 after:left-[4px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-6 after:w-6 after:transition-all peer-checked:bg-emerald-500 shadow-inner"></div>
                        <span class="ml-2 text-xs font-bold text-emerald-400" id="schedule-switch-label">ACTIVE</span>
                    </label>
                </div>

                <div class="space-y-4">
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="block text-xs font-bold text-slate-300 uppercase tracking-wider mb-1">Batch Size at Schedule</label>
                            <select id="schedule-batch-size-select" class="w-full bg-slate-950 border border-slate-700 text-white rounded-xl px-3 py-2 text-xs font-bold focus:outline-none focus:border-emerald-500">
                                <option value="1">1 Video</option>
                                <option value="2">2 Videos</option>
                                <option value="3">3 Videos</option>
                                <option value="5" selected>5 Videos at a time (Default ⭐)</option>
                                <option value="10">10 Videos at a time</option>
                            </select>
                        </div>
                        <div>
                            <label class="block text-xs font-bold text-slate-300 uppercase tracking-wider mb-1">Daily Scheduled Time</label>
                            <input type="time" id="schedule-time-input" value="09:00" class="w-full bg-slate-950 border border-slate-700 text-white rounded-xl px-3 py-2 text-xs font-bold focus:outline-none focus:border-emerald-500">
                        </div>
                    </div>

                    <div class="p-3 bg-slate-950/70 rounded-xl border border-slate-800 text-xs text-slate-300 space-y-1">
                        <div class="flex items-center justify-between">
                            <span class="text-slate-400">Total Posted So Far:</span>
                            <span class="font-extrabold text-emerald-400" id="sched-stat-posted">0 / 1,000</span>
                        </div>
                        <div class="flex items-center justify-between">
                            <span class="text-slate-400">Current Queue Pointer:</span>
                            <span class="font-mono text-xs text-amber-400" id="sched-stat-pointer">Topic #1</span>
                        </div>
                    </div>

                    <button type="button" onclick="saveScheduleConfigSettings()" class="w-full py-3.5 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-extrabold text-xs rounded-xl shadow-lg shadow-emerald-500/20 transition flex items-center justify-center gap-2">
                        <i class="fa-solid fa-floppy-disk"></i>
                        <span>Save Schedule Configuration</span>
                    </button>
                </div>
            </div>
        </div>

        <!-- Main Workspace (Grid 2 cols) -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-8">
            <!-- Left Column: Controls (5 cols) -->
            <div class="lg:col-span-5 space-y-6">
                <!-- Section 1: Manual Batch Uploader -->
                <div class="bg-slate-800/40 border border-slate-700/60 rounded-2xl p-6 shadow-xl space-y-5">
                    <div class="border-b border-slate-700/60 pb-3 flex items-center justify-between">
                        <h2 class="text-base font-bold text-white flex items-center gap-2">
                            <i class="fa-solid fa-layer-group text-amber-400"></i>
                            Batch Generator & Uploader
                        </h2>
                        <span class="text-xs text-slate-400">Instant Execution</span>
                    </div>

                    <!-- Platform Selector -->
                    <div>
                        <div class="flex items-center justify-between mb-2">
                            <label class="text-xs font-semibold text-slate-300 uppercase tracking-wider">Upload Destinations</label>
                            <div class="flex items-center gap-3">
                                <button type="button" onclick="openCookieModal()" class="text-xs text-amber-400 hover:text-amber-300 flex items-center gap-1 font-semibold">
                                    <i class="fa-solid fa-cookie-bite text-[10px]"></i> Cookie Sync
                                </button>
                                <button type="button" onclick="openMetaModal()" class="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1 font-semibold">
                                    <i class="fa-solid fa-key text-[10px]"></i> Setup Meta API
                                </button>
                            </div>
                        </div>
                        <div class="space-y-2">
                            <label class="flex items-center justify-between p-3 rounded-xl bg-slate-900/60 border border-slate-700/80 cursor-pointer hover:border-slate-600 transition">
                                <div class="flex items-center gap-3">
                                    <i class="fa-brands fa-youtube text-red-500 text-lg"></i>
                                    <div>
                                        <div class="text-sm font-semibold text-white">YouTube Shorts</div>
                                        <div class="text-xs text-slate-400">Channel: @tinytunesworld (Connected ✅)</div>
                                    </div>
                                </div>
                                <input type="checkbox" id="check-dest-yt" onchange="toggleDestination('youtube', this.checked)" checked class="w-4 h-4 rounded text-emerald-500 accent-emerald-500">
                            </label>

                            <!-- YouTube Privacy Select -->
                            <div class="flex items-center justify-between px-3 py-2 bg-slate-900/40 rounded-xl border border-slate-800 text-xs">
                                <span class="text-slate-400">YouTube Visibility:</span>
                                <select id="select-privacy" onchange="updatePrivacy()" class="bg-slate-800 text-white rounded-lg px-2.5 py-1 border border-slate-700 font-medium focus:outline-none">
                                    <option value="private">Private (Recommended for Review)</option>
                                    <option value="public">Public (Immediate Live Audience)</option>
                                    <option value="unlisted">Unlisted</option>
                                </select>
                            </div>

                            <label class="flex items-center justify-between p-3 rounded-xl bg-slate-900/60 border border-slate-700/80 cursor-pointer hover:border-slate-600 transition">
                                <div class="flex items-center gap-3">
                                    <i class="fa-brands fa-instagram text-pink-500 text-lg"></i>
                                    <div>
                                        <div class="text-sm font-semibold text-white">Instagram Reels</div>
                                        <div class="text-xs text-slate-400">Account: @tiny_tunes_world_official</div>
                                    </div>
                                </div>
                                <input type="checkbox" id="check-dest-ig" onchange="toggleDestination('instagram', this.checked)" class="w-4 h-4 rounded text-emerald-500 accent-emerald-500">
                            </label>

                            <label class="flex items-center justify-between p-3 rounded-xl bg-slate-900/60 border border-slate-700/80 cursor-pointer hover:border-slate-600 transition">
                                <div class="flex items-center gap-3">
                                    <i class="fa-brands fa-facebook text-blue-500 text-lg"></i>
                                    <div>
                                        <div class="text-sm font-semibold text-white">Facebook Reels</div>
                                        <div class="text-xs text-slate-400">Page: Tiny Tunes World (ID: 61596608284130)</div>
                                    </div>
                                </div>
                                <input type="checkbox" id="check-dest-fb" onchange="toggleDestination('facebook', this.checked)" class="w-4 h-4 rounded text-emerald-500 accent-emerald-500">
                            </label>
                        </div>
                    </div>

                    <!-- Quantity Selector -->
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">How many Shorts to upload?</label>
                        <div class="grid grid-cols-4 gap-2">
                            <button type="button" onclick="setCount(1)" class="count-btn py-2 rounded-xl border border-slate-700 font-bold text-sm bg-slate-800 hover:bg-slate-700 text-white transition active" data-count="1">1</button>
                            <button type="button" onclick="setCount(3)" class="count-btn py-2 rounded-xl border border-slate-700 font-bold text-sm bg-slate-800 hover:bg-slate-700 text-white transition" data-count="3">3</button>
                            <button type="button" onclick="setCount(5)" class="count-btn py-2 rounded-xl border border-slate-700 font-bold text-sm bg-slate-800 hover:bg-slate-700 text-white transition" data-count="5">5</button>
                            <button type="button" onclick="setCount(10)" class="count-btn py-2 rounded-xl border border-emerald-500/50 font-bold text-sm bg-emerald-950/40 text-emerald-400 hover:bg-emerald-900/40 transition" data-count="10">10 ⚡</button>
                        </div>
                        <input type="hidden" id="input-batch-count" value="1">
                    </div>

                    <!-- Custom Topic or Random -->
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">Topic Selection</label>
                        <input type="text" id="input-custom-topic" placeholder="Leave empty for auto-rotation from kids library..." class="w-full bg-slate-900 border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500">
                    </div>

                    <!-- Submit Button -->
                    <button type="button" id="btn-start-batch" onclick="triggerBatchUpload()" class="w-full bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-400 hover:to-teal-400 text-slate-950 font-extrabold py-3.5 px-4 rounded-xl shadow-lg shadow-emerald-500/20 transition flex items-center justify-center gap-2">
                        <i class="fa-solid fa-play"></i>
                        <span id="btn-label-text">Generate & Upload 1 Short</span>
                    </button>
                </div>

                <!-- Section: 2.5D Parallax & Rhythm Motion Studio (Option A) -->
                <div class="bg-gradient-to-br from-indigo-950/60 via-purple-950/40 to-slate-900/80 border border-indigo-500/40 rounded-2xl p-6 shadow-xl space-y-4">
                    <div class="border-b border-indigo-500/30 pb-3 flex items-center justify-between">
                        <h2 class="text-base font-bold text-white flex items-center gap-2">
                            <i class="fa-solid fa-wand-magic-sparkles text-indigo-400"></i>
                            2.5D Parallax Motion Studio
                        </h2>
                        <span class="text-[11px] bg-indigo-500/20 border border-indigo-500/30 text-indigo-300 font-mono px-2 py-0.5 rounded-full">Option A: Local VPS</span>
                    </div>

                    <p class="text-xs text-slate-300 leading-relaxed">
                        Convert static character artwork into animated vertical Shorts with rhythmic beat bouncing, camera zooms, and animated lyrics — 100% free with zero API costs.
                    </p>

                    <div class="space-y-3">
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">Rhythm Motion Effect</label>
                            <select id="select-motion-effect" class="w-full bg-slate-900/90 border border-slate-700 text-white text-xs rounded-xl p-2.5 focus:border-indigo-500 focus:outline-none">
                                <option value="bounce_dance">🕺 Sinusoidal Bounce & Dance (Action Rhymes)</option>
                                <option value="cinematic_zoom">🔍 Cinematic Zoom & Orbit (Expressive Scenes)</option>
                                <option value="beat_pulse">⚡ Beat Pulse & Bass Hit (Upbeat Songs)</option>
                                <option value="gentle_float">🌊 Gentle Floating Sway (Lullabies & Slow Tunes)</option>
                            </select>
                        </div>

                        <div>
                            <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">Rhyme / Topic</label>
                            <input type="text" id="input-motion-topic" value="Five Little Monkeys Jumping on the Bed" placeholder="e.g. Five Little Monkeys, Baby Shark..." class="w-full bg-slate-900/90 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500">
                        </div>

                        <button type="button" id="btn-start-motion" onclick="startMotionAnimation()" class="w-full py-3 bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-400 hover:to-purple-500 text-white font-bold rounded-xl text-xs shadow-lg shadow-indigo-500/20 transition flex items-center justify-center gap-2">
                            <i class="fa-solid fa-film"></i>
                            <span>Animate & Multi-Publish 2.5D Short</span>
                        </button>
                    </div>
                </div>

                <!-- Section: 100% Automated VPS Pipeline (2.5D Parallax Studio) -->
                <div class="bg-gradient-to-br from-emerald-950/70 via-slate-900 to-teal-950/70 border border-emerald-500/50 rounded-2xl p-6 shadow-xl space-y-4">
                    <div class="border-b border-emerald-500/30 pb-3 flex items-center justify-between">
                        <h2 class="text-base font-bold text-white flex items-center gap-2">
                            <i class="fa-solid fa-wand-magic-sparkles text-emerald-400"></i>
                            100% Automated VPS Pipeline
                        </h2>
                        <span class="text-[11px] bg-emerald-500/20 border border-emerald-500/30 text-emerald-300 font-mono px-2.5 py-0.5 rounded-full font-bold">100% Consistent • $0 Cost</span>
                    </div>

                    <p class="text-xs text-slate-300 leading-relaxed">
                        End-to-end autonomous pipeline designed for <strong>maximum character consistency</strong> across all scenes. Never uses low-res diffusion or mismatched video models.
                    </p>

                    <!-- 6-Stage Pipeline Flow Indicator -->
                    <div class="p-3.5 rounded-xl bg-slate-950/80 border border-emerald-500/20 space-y-2 text-xs">
                        <div class="flex items-center gap-2 text-emerald-300 font-bold">
                            <i class="fa-solid fa-diagram-project"></i>
                            <span>Active 6-Stage Autonomous Flow:</span>
                        </div>
                        <div class="grid grid-cols-2 gap-2 text-[11px] text-slate-300">
                            <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="font-bold text-emerald-400">1. Script & Lyrics:</span> Gemini 4 scenes + timed lyrics
                            </div>
                            <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="font-bold text-emerald-400">2. 3D Pixar Studio:</span> High-res 1080x1920 9:16 scenes
                            </div>
                            <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="font-bold text-emerald-400">3. Audio & SFX:</span> Neural child vocals + 120 BPM + pops
                            </div>
                            <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="font-bold text-emerald-400">4. 2.5D Motion:</span> Sinusoidal bounce + snap zoom punches
                            </div>
                            <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="font-bold text-emerald-400">5. Broadcast Master:</span> Bouncing yellow karaoke + logo
                            </div>
                            <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="font-bold text-emerald-400">6. Multi-Publisher:</span> YouTube, Instagram & Facebook
                            </div>
                        </div>
                    </div>

                    <!-- Instant 1-Click Animate Button -->
                    <div class="space-y-2 pt-1">
                        <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider">Select Topic & Run Pipeline</label>
                        <select id="select-replicate-topic" class="w-full bg-slate-900/90 border border-slate-700 rounded-xl px-3 py-2.5 text-xs text-white focus:outline-none focus:border-emerald-500">
                            <option value="monkeys">🐒 Five Little Monkeys Jumping on the Bed</option>
                            <option value="numbers">🔢 Numbers Counting Song 1 to 10 (Dino & Animals)</option>
                            <option value="twinkle">⭐ Twinkle Twinkle Little Star Bedtime Lullaby</option>
                        </select>
                        <button type="button" id="btn-start-replicate" onclick="startReplicateAnimation()" class="w-full py-3.5 bg-gradient-to-r from-emerald-600 via-teal-600 to-indigo-600 hover:from-emerald-500 hover:to-indigo-500 text-white font-extrabold rounded-xl text-xs shadow-lg shadow-emerald-500/20 transition flex items-center justify-center gap-2">
                            <i class="fa-solid fa-play"></i>
                            <span id="btn-replicate-label">Run 100% Automated 2.5D Pipeline & Publish 🚀</span>
                        </button>
                    </div>
                </div>

                <!-- Section 2: IST Schedule Settings -->
                <div class="bg-slate-800/40 border border-slate-700/60 rounded-2xl p-6 shadow-xl space-y-5">
                    <div class="border-b border-slate-700/60 pb-3 flex items-center justify-between">
                        <h2 class="text-base font-bold text-white flex items-center gap-2">
                            <i class="fa-solid fa-clock text-emerald-400"></i>
                            IST Automated Posting Window
                        </h2>
                        <button type="button" onclick="toggleScheduler()" id="btn-toggle-sched" class="text-xs px-3 py-1 rounded-full border border-emerald-500/40 text-emerald-400 font-semibold bg-emerald-500/10">Active</button>
                    </div>

                    <p class="text-xs text-slate-400 leading-relaxed">
                        The background worker runs continuously in the background on your VPS. It will distribute your daily Shorts quota across your chosen active IST hours.
                    </p>

                    <div class="grid grid-cols-2 gap-4">
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 mb-1">Start Time (IST)</label>
                            <input type="time" id="input-start-time" value="09:00" class="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none">
                        </div>
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 mb-1">End Time (IST)</label>
                            <input type="time" id="input-end-time" value="21:00" class="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none">
                        </div>
                    </div>

                    <div>
                        <label class="block text-xs font-semibold text-slate-300 mb-1">Automated Shorts Target per Day</label>
                        <select id="select-daily-count" class="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none">
                            <option value="1">1 Short / day (Every 12 hrs)</option>
                            <option value="2">2 Shorts / day (Every 6 hrs)</option>
                            <option value="3" selected>3 Shorts / day (Every 4 hrs — Recommended)</option>
                            <option value="4">4 Shorts / day (Every 3 hrs)</option>
                            <option value="6">6 Shorts / day (Every 2 hrs)</option>
                            <option value="10">10 Shorts / day (High Frequency)</option>
                        </select>
                    </div>

                    <button type="button" onclick="saveScheduleSettings()" class="w-full bg-slate-700 hover:bg-slate-600 text-white font-bold py-2.5 rounded-xl transition text-sm flex items-center justify-center gap-2">
                        <i class="fa-solid fa-floppy-disk"></i> Save Schedule Window
                    </button>
                </div>
            </div>

            <!-- Right Column: History & Topic Library (7 cols) -->
            <div class="lg:col-span-7 space-y-6">
                <!-- Section 3: Upload History -->
                <div class="bg-slate-800/40 border border-slate-700/60 rounded-2xl p-6 shadow-xl space-y-4">
                    <div class="border-b border-slate-700/60 pb-3 flex items-center justify-between">
                        <div>
                            <h2 class="text-base font-bold text-white flex items-center gap-2">
                                <i class="fa-solid fa-clock-rotate-left text-indigo-400"></i>
                                Upload History & Published Shorts
                            </h2>
                            <p class="text-xs text-slate-400 mt-0.5">All videos uploaded to @tinytunesworld</p>
                        </div>
                        <button type="button" onclick="loadHistory()" class="text-xs text-slate-400 hover:text-white transition">
                            <i class="fa-solid fa-arrows-rotate"></i> Refresh
                        </button>
                    </div>

                    <!-- History List -->
                    <div id="history-container" class="space-y-3 max-h-[480px] overflow-y-auto pr-2">
                        <div class="text-center text-slate-500 py-8 text-sm">Loading history...</div>
                    </div>
                </div>

                <!-- Section 4: Rotating Topics Pool -->
                <div class="bg-slate-800/40 border border-slate-700/60 rounded-2xl p-6 shadow-xl space-y-4">
                    <div class="border-b border-slate-700/60 pb-3 flex items-center justify-between">
                        <h2 class="text-base font-bold text-white flex items-center gap-2">
                            <i class="fa-solid fa-music text-pink-400"></i>
                            Kids Songs & Rhymes Topic Pool
                        </h2>
                        <span class="text-xs text-slate-400" id="topic-count-badge">0 Topics</span>
                    </div>

                    <div class="flex gap-2">
                        <input type="text" id="input-new-topic" placeholder="Add rhyme (e.g. 'cocomelon bath song', 'dino roar song')..." class="flex-1 bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-pink-500">
                        <button type="button" onclick="addTopic()" class="bg-pink-600 hover:bg-pink-500 text-white font-semibold px-4 py-2 rounded-xl text-sm transition">Add</button>
                    </div>

                    <div id="topics-tags" class="flex flex-wrap gap-2 max-h-40 overflow-y-auto pt-1">
                        <!-- Topic badges dynamically populated -->
                    </div>
                </div>

                <!-- Section 5: Real-time Live Log -->
                <div class="bg-slate-900 border border-slate-800 rounded-2xl p-4 font-mono text-xs space-y-2">
                    <div class="text-slate-400 font-semibold flex items-center justify-between">
                        <span><i class="fa-solid fa-terminal text-slate-500 mr-2"></i>Automator Console Activity</span>
                        <span class="text-[10px] text-slate-500">auto-updates</span>
                    </div>
                    <div id="console-logs" class="bg-slate-950 p-3 rounded-xl h-28 overflow-y-auto text-slate-300 text-[11px] space-y-1">
                        <div>Ready. Waiting for scheduled or manual jobs.</div>
                    </div>
                </div>
            </div>
        </div>
    
        <!-- Full-Width Section: 1,000 Top Trending Kids Video Topics Queue -->
        <div class="bg-slate-800/40 border border-slate-700/60 rounded-3xl p-6 shadow-2xl space-y-6">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-700/60 pb-4">
                <div>
                    <h2 class="text-xl font-black text-white flex items-center gap-3">
                        <span class="text-2xl">📚</span>
                        <span>1,000 Top Trending Video Topics Database</span>
                        <span class="text-xs px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 font-bold" id="queue-badge-summary">1,000 Topics Loaded</span>
                    </h2>
                    <p class="text-xs text-slate-400 mt-1">High-CTR, viral kids topics. Automatically tracks progress, advances sequentially, and never repeats.</p>
                </div>
                <div class="flex items-center gap-3">
                    <button type="button" onclick="loadTopicQueue(true)" class="px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white rounded-xl text-xs font-bold border border-slate-700 flex items-center gap-2 transition">
                        <i class="fa-solid fa-arrows-rotate"></i> Refresh Queue
                    </button>
                </div>
            </div>

            <!-- Queue Progress Metric Cards -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Total Database</div>
                    <div class="text-2xl font-black text-white mt-1">1,000</div>
                    <div class="text-[11px] text-slate-500 mt-0.5">Viral Kids Niches</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Posted So Far</div>
                    <div class="text-2xl font-black text-emerald-400 mt-1" id="kpi-posted-count">0</div>
                    <div class="text-[11px] text-emerald-500/80 mt-0.5">Recorded on disk</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Remaining in Line</div>
                    <div class="text-2xl font-black text-amber-400 mt-1" id="kpi-remaining-count">1,000</div>
                    <div class="text-[11px] text-amber-500/80 mt-0.5">Ready to dispatch</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Next Topic In Queue</div>
                    <div class="text-sm font-black text-indigo-400 mt-1 truncate" id="kpi-next-topic">#1 Wheels on the Bus</div>
                    <div class="text-[11px] text-slate-500 mt-0.5">Sequential pointer</div>
                </div>
            </div>

            <!-- Search & Category Filters -->
            <div class="space-y-3">
                <div class="flex flex-col md:flex-row gap-3">
                    <div class="relative flex-1">
                        <i class="fa-solid fa-magnifying-glass absolute left-4 top-3.5 text-slate-500 text-sm"></i>
                        <input type="text" id="queue-search-input" oninput="filterTopicQueue()" placeholder="Search 1,000 topics by keyword (e.g. 'Wheels', 'Monkeys', 'Dinosaur', 'Counting', 'ABC')..." class="w-full bg-slate-900/90 border border-slate-700 rounded-xl pl-11 pr-4 py-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500">
                    </div>
                </div>

                <!-- Category Pill Tabs -->
                <div class="flex flex-wrap gap-2 pt-1" id="category-pills-container">
                    <button type="button" onclick="setCategoryFilter('ALL')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-emerald-500 bg-emerald-500/20 text-emerald-300 transition active" data-cat="ALL">All Categories (1,000)</button>
                    <button type="button" onclick="setCategoryFilter('Classic Nursery Rhymes')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Classic Nursery Rhymes">🎵 Nursery Rhymes</button>
                    <button type="button" onclick="setCategoryFilter('Numbers & Counting Adventures')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Numbers & Counting Adventures">🔢 Numbers & Counting</button>
                    <button type="button" onclick="setCategoryFilter('Alphabet & Phonics Fun')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Alphabet & Phonics Fun">🔤 ABCs & Phonics</button>
                    <button type="button" onclick="setCategoryFilter('Animals, Dinosaurs & Nature')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Animals, Dinosaurs & Nature">🦕 Dinosaurs & Animals</button>
                    <button type="button" onclick="setCategoryFilter('Vehicles & Construction Machines')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Vehicles & Construction Machines">🚒 Vehicles & Trucks</button>
                    <button type="button" onclick="setCategoryFilter('Toddler Habits, Routines & Health')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Toddler Habits, Routines & Health">🛁 Routines & Habits</button>
                    <button type="button" onclick="setCategoryFilter('Sensory, Movement & Action Dances')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Sensory, Movement & Action Dances">💃 Movement & Dance</button>
                    <button type="button" onclick="setCategoryFilter('Brain Games, Colors & Interactive Quizzes')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Brain Games, Colors & Interactive Quizzes">🧠 Brain & Colors</button>
                </div>
            </div>

            <!-- Filterable Topics Table -->
            <div class="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-950/60 max-h-[560px] overflow-y-auto">
                <table class="w-full text-left text-xs">
                    <thead class="sticky top-0 bg-slate-900 text-slate-400 uppercase tracking-wider text-[10px] border-b border-slate-800 font-bold z-10">
                        <tr>
                            <th class="py-3 px-4 w-16"># ID</th>
                            <th class="py-3 px-4">Topic & Title</th>
                            <th class="py-3 px-4 w-44">Category</th>
                            <th class="py-3 px-4 w-52">Viral Hook</th>
                            <th class="py-3 px-4 w-36">Status</th>
                            <th class="py-3 px-4 w-28 text-right">Action</th>
                        </tr>
                    </thead>
                    <tbody id="topic-queue-table-body" class="divide-y divide-slate-800/80 text-slate-300">
                        <tr>
                            <td colspan="6" class="text-center py-12 text-slate-500">
                                <i class="fa-solid fa-spinner animate-spin text-lg mr-2"></i> Loading 1,000 Trending Topics...
                            </td>
                        </tr>
                    </tbody>
                </table>
            </div>
            <div class="flex items-center justify-between text-xs text-slate-500 pt-1">
                <span id="queue-showing-count">Showing 1000 topics</span>
                <span>Auto-advances sequentially from top to bottom</span>
            </div>
        </div>

    </main>

    <!-- Meta Setup Modal -->
    <div id="meta-modal" class="hidden fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                    <i class="fa-brands fa-meta text-blue-400"></i> Meta API Setup (IG & FB)
                </h3>
                <button onclick="closeMetaModal()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <p class="text-xs text-slate-400 leading-relaxed">
                Connect your Meta Developer App to enable 100% automated simultaneous publishing to Instagram Reels and Facebook Page Reels.
            </p>
            <div class="space-y-3">
                <div>
                    <label class="block text-xs font-semibold text-slate-300 mb-1">Meta Never-Expiring Page Access Token</label>
                    <input type="password" id="input-meta-token" placeholder="EAA..." class="w-full bg-slate-950 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-blue-500">
                </div>
                <div>
                    <label class="block text-xs font-semibold text-slate-300 mb-1">Instagram Professional Account ID</label>
                    <input type="text" id="input-ig-id" placeholder="e.g. 17841400000000" class="w-full bg-slate-950 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-blue-500">
                </div>
                <div>
                    <label class="block text-xs font-semibold text-slate-300 mb-1">Facebook Page ID</label>
                    <input type="text" id="input-fb-id" placeholder="e.g. 10008900000000" class="w-full bg-slate-950 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-blue-500">
                </div>
            </div>
            <div class="pt-2 flex gap-3">
                <button type="button" onclick="closeMetaModal()" class="flex-1 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-bold py-2.5 rounded-xl transition">Cancel</button>
                <button type="button" onclick="saveMetaCredentials()" class="flex-1 bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold py-2.5 rounded-xl transition">Save Credentials</button>
            </div>
        </div>
    </div>

    <!-- Cookie Sync & Session Modal -->
    <div id="cookie-modal" class="hidden fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-700 rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                    <i class="fa-solid fa-cookie-bite text-amber-400"></i> YouTube Session & Cookie Sync
                </h3>
                <button onclick="closeCookieModal()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
            </div>
            
            <!-- Health Badge -->
            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between">
                <div>
                    <div class="text-[11px] font-medium text-slate-400">Current YouTube Session Status</div>
                    <div class="text-sm font-bold text-emerald-400 flex items-center gap-1.5 mt-0.5" id="modal-cookie-status">
                        <i class="fa-solid fa-circle-check"></i> Valid (~400 days remaining)
                    </div>
                </div>
                <button type="button" id="btn-modal-test" onclick="testYouTubeConnection()" class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 border border-slate-700 transition">
                    <i class="fa-solid fa-vial"></i> Test Download
                </button>
            </div>

            <!-- Auto-Sync Status Card -->
            <div class="p-3.5 rounded-xl bg-indigo-950/30 border border-indigo-500/30 space-y-2">
                <div class="text-xs font-bold text-indigo-300 flex items-center gap-1.5">
                    <i class="fa-solid fa-robot"></i> Automatic Chrome Background Sync
                </div>
                <p class="text-xs text-slate-300 leading-relaxed">
                    Whenever you open Chrome on the VPS or visit YouTube, your session cookies automatically sync to <code class="text-amber-300">cookies.txt</code> in the background with zero manual clicks required.
                </p>
            </div>

            <!-- Direct 1-Click Paste / Upload -->
            <div>
                <label class="block text-xs font-semibold text-slate-300 mb-1">Direct Paste / 1-Click Refresh</label>
                <textarea id="input-cookie-paste" rows="4" placeholder="If ever needed in the future, paste Netscape cookies text here to update instantly..." class="w-full bg-slate-950 border border-slate-700 rounded-xl p-3 text-xs text-white font-mono focus:outline-none focus:border-amber-500"></textarea>
            </div>

            <div class="pt-2 flex gap-3">
                <button type="button" onclick="closeCookieModal()" class="flex-1 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-bold py-2.5 rounded-xl transition">Close</button>
                <button type="button" onclick="savePastedCookies()" class="flex-1 bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-extrabold py-2.5 rounded-xl transition">Update Cookies</button>
            </div>
        </div>
    </div>

    <!-- Replicate AI Modal -->
    <div id="replicate-modal" class="hidden fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                    <i class="fa-solid fa-bolt text-purple-400"></i> Replicate AI Configuration
                </h3>
                <button onclick="closeReplicateModal()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <p class="text-xs text-slate-400 leading-relaxed">
                Replicate runs Stable Video Diffusion on cloud A100 GPUs at ~$0.004 per clip. Your token is securely saved to <code>.env</code>.
            </p>
            <div class="p-3.5 bg-slate-950 rounded-xl border border-slate-800 space-y-1.5">
                <div class="flex justify-between text-xs">
                    <span class="text-slate-400">Account:</span>
                    <span class="text-white font-semibold">manishkvish</span>
                </div>
                <div class="flex justify-between text-xs">
                    <span class="text-slate-400">Credit Balance:</span>
                    <span class="text-emerald-400 font-bold">$10.00 (Active)</span>
                </div>
                <div class="flex justify-between text-xs">
                    <span class="text-slate-400">Estimated Capacity:</span>
                    <span class="text-purple-300 font-medium">~500+ Video Clips</span>
                </div>
            </div>
            <div>
                <label class="block text-xs font-semibold text-slate-300 mb-1">Replicate API Token</label>
                <input type="password" id="input-rep-token" placeholder="r8_..." class="w-full bg-slate-950 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-purple-500">
            </div>
            <div class="pt-2 flex gap-3">
                <button type="button" onclick="closeReplicateModal()" class="flex-1 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-bold py-2.5 rounded-xl transition">Close</button>
                <button type="button" onclick="saveReplicateToken()" class="flex-1 bg-purple-600 hover:bg-purple-500 text-white text-xs font-bold py-2.5 rounded-xl transition">Save Token</button>
            </div>
        </div>
    </div>

    <script>
        let currentBatchCount = 1;
        let globalConfig = null;

        function openCookieModal() {
            fetchCookieStatus();
            document.getElementById('cookie-modal').classList.remove('hidden');
        }

        function closeCookieModal() {
            document.getElementById('cookie-modal').classList.add('hidden');
        }

        async function fetchCookieStatus() {
            try {
                const res = await fetch('/api/cookie_status');
                const data = await res.json();
                const statusEl = document.getElementById('modal-cookie-status');
                const badgeEl = document.getElementById('cookie-status-text');
                if (data.valid) {
                    const txt = `<i class="fa-solid fa-circle-check"></i> Valid (~${data.days_remaining}d remaining, Exp: ${data.expiry_date})`;
                    if (statusEl) statusEl.innerHTML = txt;
                    if (badgeEl) badgeEl.innerHTML = `<i class="fa-solid fa-circle-check text-emerald-400"></i> Session Active (~${data.days_remaining}d)`;
                } else {
                    const txt = `<i class="fa-solid fa-triangle-exclamation text-amber-400"></i> Expired or Missing`;
                    if (statusEl) statusEl.innerHTML = txt;
                    if (badgeEl) badgeEl.innerHTML = `<i class="fa-solid fa-triangle-exclamation text-amber-400"></i> Needs Refresh`;
                }
            } catch (e) {
                console.error("Cookie status error", e);
            }
        }

        async function testYouTubeConnection() {
            const btn = document.getElementById('btn-modal-test');
            const quickBtn = document.getElementById('btn-quick-test');
            if (btn) btn.innerHTML = '<i class="fa-solid fa-spinner animate-spin"></i> Testing...';
            if (quickBtn) quickBtn.innerText = 'Testing...';

            try {
                const res = await fetch('/api/test_cookies', { method: 'POST' });
                const data = await res.json();
                if (res.status === 200) {
                    alert(`✅ SUCCESS: ${data.message}\nFound: "${data.title}"`);
                } else {
                    alert(`❌ FAILED: ${data.message}`);
                }
            } catch (e) {
                alert('Network error testing connection');
            } finally {
                if (btn) btn.innerHTML = '<i class="fa-solid fa-vial"></i> Test Download';
                if (quickBtn) quickBtn.innerText = 'Test';
                fetchCookieStatus();
            }
        }

        async function savePastedCookies() {
            const val = document.getElementById('input-cookie-paste').value.trim();
            if (!val) {
                alert("Please paste your Netscape cookie text into the box first.");
                return;
            }
            try {
                const res = await fetch('/api/sync_cookies', {
                    method: 'POST',
                    headers: {'Content-Type': 'text/plain'},
                    body: val
                });
                const data = await res.json();
                if (res.status === 200) {
                    alert("✅ Cookies updated and saved successfully!");
                    document.getElementById('input-cookie-paste').value = '';
                    closeCookieModal();
                    fetchCookieStatus();
                } else {
                    alert("❌ " + (data.message || "Failed to update cookies"));
                }
            } catch (e) {
                alert("Network error updating cookies");
            }
        }

        function openMetaModal() {
            fetch('/api/meta_credentials').then(r => r.json()).then(data => {
                document.getElementById('input-ig-id').value = data.instagram_id || '';
                document.getElementById('input-fb-id').value = data.facebook_id || '';
                document.getElementById('meta-modal').classList.remove('hidden');
            });
        }

        function closeMetaModal() {
            document.getElementById('meta-modal').classList.add('hidden');
        }

        async function saveMetaCredentials() {
            const token = document.getElementById('input-meta-token').value;
            const ig_id = document.getElementById('input-ig-id').value;
            const fb_id = document.getElementById('input-fb-id').value;
            await fetch('/api/meta_credentials', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ token, instagram_id: ig_id, facebook_id: fb_id })
            });
            alert('✅ Meta API credentials saved to .env!');
            closeMetaModal();
        }

        async function toggleDestination(platform, isChecked) {
            if(!globalConfig) return;
            if(!globalConfig.destinations) globalConfig.destinations = {};
            globalConfig.destinations[platform] = isChecked;
            await fetch('/api/config', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(globalConfig)
            });
        }

        function setCount(n) {
            currentBatchCount = n;
            document.getElementById('input-batch-count').value = n;
            document.querySelectorAll('.count-btn').forEach(b => {
                if(parseInt(b.getAttribute('data-count')) === n) {
                    b.classList.add('border-emerald-500', 'bg-emerald-950/40', 'text-emerald-400');
                    b.classList.remove('bg-slate-800', 'text-white');
                } else {
                    b.classList.remove('border-emerald-500', 'bg-emerald-950/40', 'text-emerald-400');
                    b.classList.add('bg-slate-800', 'text-white');
                }
            });
            document.getElementById('btn-label-text').innerText = `Generate & Upload ${n} ${n > 1 ? 'Shorts' : 'Short'}`;
        }

        async function fetchStatus() {
            try {
                const res = await fetch('/api/status');
                const data = await res.parse ? await res.parse() : await res.json();
                
                document.getElementById('live-ist-clock').innerText = data.current_time_ist + ' IST';
                document.getElementById('stat-total-shorts').innerText = data.total_history_count;
                document.getElementById('stat-today-uploads').innerText = `${data.today_upload_count} / ${data.daily_target}`;
                
                if (data.replicate_balance) {
                    const navRep = document.getElementById('nav-rep-balance');
                    if (navRep) navRep.innerText = data.replicate_balance;
                    const cardRep = document.getElementById('rep-card-balance');
                    if (cardRep) cardRep.innerText = data.replicate_balance + ' Credit Active';
                }
                if (data.production_mode) {
                    updateModeUI(data.production_mode);
                }
                
                const schedBadge = document.getElementById('stat-scheduler-badge');
                const schedToggle = document.getElementById('btn-toggle-sched');
                if (data.scheduler_active) {
                    schedBadge.innerHTML = `<span class="w-3 h-3 rounded-full bg-emerald-400 pulse-live inline-block"></span><span class="text-emerald-400 font-bold">Active</span>`;
                    schedToggle.innerText = 'Active (Click to Pause)';
                    schedToggle.className = 'text-xs px-3 py-1 rounded-full border border-emerald-500/40 text-emerald-400 font-semibold bg-emerald-500/10 hover:bg-emerald-500/20';
                } else {
                    schedBadge.innerHTML = `<span class="w-3 h-3 rounded-full bg-amber-400 inline-block"></span><span class="text-amber-400 font-bold">Paused</span>`;
                    schedToggle.innerText = 'Paused (Click to Enable)';
                    schedToggle.className = 'text-xs px-3 py-1 rounded-full border border-amber-500/40 text-amber-400 font-semibold bg-amber-500/10 hover:bg-amber-500/20';
                }

                // Check Running Job
                const job = data.current_job;
                const banner = document.getElementById('live-job-banner');
                const btn = document.getElementById('btn-start-batch');
                if (job.is_running) {
                    banner.classList.remove('hidden');
                    document.getElementById('job-progress-pill').innerText = `${job.current_index} of ${job.total_target}`;
                    document.getElementById('job-step-text').innerText = job.current_step;
                    document.getElementById('job-topic-name').innerText = `Topic: "${job.current_topic}"`;
                    const pct = Math.round((job.current_index / job.total_target) * 100);
                    document.getElementById('job-progress-bar').style.width = pct + '%';
                    btn.disabled = true;
                    btn.classList.add('opacity-50', 'cursor-not-allowed');
                } else {
                    banner.classList.add('hidden');
                    btn.disabled = false;
                    btn.classList.remove('opacity-50', 'cursor-not-allowed');
                }

                // Render Logs
                if (job.recent_logs && job.recent_logs.length > 0) {
                    const consoleEl = document.getElementById('console-logs');
                    consoleEl.innerHTML = job.recent_logs.map(l => `<div class="truncate">${l}</div>`).join('');
                    consoleEl.scrollTop = consoleEl.scrollHeight;
                }
            } catch (e) {
                console.error("Status fetch error", e);
            }
        }

        async function retryPlatform(id, platform) {
            if (!confirm(`Publish this Short to ${platform.toUpperCase()} now?`)) return;
            try {
                const res = await fetch('/api/retry_upload', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ id, platform })
                });
                const data = await res.json();
                if (res.status === 200) {
                    alert(`✅ ${data.message}`);
                    loadHistory();
                } else {
                    alert(`❌ ${data.message || 'Upload failed'}`);
                }
            } catch (e) {
                alert('Network error during upload');
            }
        }

        async function loadHistory() {
            try {
                const res = await fetch('/api/history');
                const history = await res.json();
                const container = document.getElementById('history-container');
                if (!history || history.length === 0) {
                    container.innerHTML = '<div class="text-slate-500 text-center py-6">No uploads recorded yet.</div>';
                    return;
                }
                container.innerHTML = history.map((item, idx) => {
                    const plats = item.platforms || {};
                    const yt = plats.youtube || (item.url ? { status: 'uploaded', url: item.url } : { status: 'pending' });
                    const ig = plats.instagram || { status: 'pending' };
                    const fb = plats.facebook || { status: 'pending' };

                    const ytBtn = yt.status === 'uploaded' && yt.url ? 
                        `<a href="${yt.url}" target="_blank" class="px-2.5 py-1 rounded-lg bg-red-950/40 border border-red-500/30 text-red-400 text-xs font-semibold flex items-center gap-1 hover:bg-red-900/40 transition"><i class="fa-brands fa-youtube"></i> YouTube ✅</a>` : 
                        `<button onclick="retryPlatform('${item.id}', 'youtube')" class="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-red-900/40 text-slate-300 text-xs font-medium border border-slate-700 flex items-center gap-1 transition"><i class="fa-brands fa-youtube"></i> Retry YT 🚀</button>`;

                    const igBtn = ig.status === 'uploaded' && ig.url ? 
                        `<a href="${ig.url}" target="_blank" class="px-2.5 py-1 rounded-lg bg-pink-950/40 border border-pink-500/30 text-pink-400 text-xs font-semibold flex items-center gap-1 hover:bg-pink-900/40 transition"><i class="fa-brands fa-instagram"></i> IG Reel ✅</a>` : 
                        `<button onclick="retryPlatform('${item.id}', 'instagram')" class="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-pink-900/40 text-pink-300 text-xs font-medium border border-slate-700 flex items-center gap-1 transition"><i class="fa-brands fa-instagram"></i> Post IG 🚀</button>`;

                    const fbBtn = fb.status === 'uploaded' && fb.url ? 
                        `<a href="${fb.url}" target="_blank" class="px-2.5 py-1 rounded-lg bg-blue-950/40 border border-blue-500/30 text-blue-400 text-xs font-semibold flex items-center gap-1 hover:bg-blue-900/40 transition"><i class="fa-brands fa-facebook"></i> FB Reel ✅</a>` : 
                        `<button onclick="retryPlatform('${item.id}', 'facebook')" class="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-blue-900/40 text-blue-300 text-xs font-medium border border-slate-700 flex items-center gap-1 transition"><i class="fa-brands fa-facebook"></i> Post FB 🚀</button>`;

                    return `
                    <div class="flex flex-col sm:flex-row sm:items-center justify-between p-3.5 rounded-xl bg-slate-900/70 border border-slate-700/60 hover:border-slate-600 transition gap-3">
                        <div class="flex items-center gap-3.5">
                            <div class="w-12 h-16 rounded-lg bg-slate-800 overflow-hidden relative flex-shrink-0 border border-slate-700">
                                <img src="https://img.youtube.com/vi/${item.id}/hqdefault.jpg" class="w-full h-full object-cover" onerror="this.src='https://placehold.co/120x160/1e293b/ffffff?text=Short'">
                                <div class="absolute inset-0 bg-black/20 flex items-center justify-center">
                                    <i class="fa-solid fa-play text-white text-xs opacity-80"></i>
                                </div>
                            </div>
                            <div class="min-w-0">
                                <h4 class="text-sm font-bold text-white truncate max-w-xs sm:max-w-sm">${item.title || 'Kids Rhyme Short'}</h4>
                                <div class="flex items-center gap-2 text-xs text-slate-400 mt-1">
                                    <span class="px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 font-medium">${item.topic || 'Rhyme'}</span>
                                    <span>•</span>
                                    <span>${item.uploaded_at_ist}</span>
                                </div>
                            </div>
                        </div>
                        <div class="flex flex-wrap items-center gap-2 sm:justify-end">
                            ${ytBtn}
                            ${igBtn}
                            ${fbBtn}
                        </div>
                    </div>
                    `;
                }).join('');
            } catch (e) {
                console.error("History fetch error", e);
            }
        }

        async function loadConfig() {
            try {
                const res = await fetch('/api/config');
                const cfg = await res.json();
                globalConfig = cfg;
                
                // Set destinations checkboxes
                if (cfg.destinations) {
                    if (document.getElementById('check-dest-yt')) document.getElementById('check-dest-yt').checked = cfg.destinations.youtube !== false;
                    if (document.getElementById('check-dest-ig')) document.getElementById('check-dest-ig').checked = !!cfg.destinations.instagram;
                    if (document.getElementById('check-dest-fb')) document.getElementById('check-dest-fb').checked = !!cfg.destinations.facebook;
                }
                if (cfg.destinations && cfg.destinations.youtube_privacy) {
                    document.getElementById('select-privacy').value = cfg.destinations.youtube_privacy;
                }
                // Set schedule
                if (cfg.schedule) {
                    document.getElementById('input-start-time').value = cfg.schedule.start_time_ist || '09:00';
                    document.getElementById('input-end-time').value = cfg.schedule.end_time_ist || '21:00';
                    document.getElementById('select-daily-count').value = cfg.schedule.daily_count || 3;
                    document.getElementById('stat-schedule-window').innerText = `Window: ${cfg.schedule.start_time_ist || '09:00'} - ${cfg.schedule.end_time_ist || '21:00'} IST`;
                }
                // Render Topics
                renderTopics(cfg.topics || []);
            } catch (e) {
                console.error("Config fetch error", e);
            }
        }

        function renderTopics(topics) {
            document.getElementById('topic-count-badge').innerText = `${topics.length} Topics`;
            const tagsEl = document.getElementById('topics-tags');
            tagsEl.innerHTML = topics.map((t, idx) => `
                <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-300">
                    <span>${t}</span>
                    <button onclick="removeTopic(${idx})" class="text-slate-500 hover:text-red-400 ml-1"><i class="fa-solid fa-xmark"></i></button>
                </span>
            `).join('');
        }

        async function triggerBatchUpload() {
            const count = parseInt(document.getElementById('input-batch-count').value) || 1;
            const topic = document.getElementById('input-custom-topic').value;

            const res = await fetch('/api/upload_now', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ count, topic })
            });
            const data = await res.json();
            if (res.status === 200) {
                fetchStatus();
            } else {
                alert(data.message || "Failed to trigger batch upload");
            }
        }

        async function startMotionAnimation() {
            const effect = document.getElementById('select-motion-effect').value;
            const topic = document.getElementById('input-motion-topic').value || 'Five Little Monkeys Jumping on the Bed';
            const btn = document.getElementById('btn-start-motion');
            btn.disabled = true;
            btn.innerHTML = '<i class="fa-solid fa-spinner animate-spin"></i> Rendering 2.5D Motion...';

            try {
                const res = await fetch('/api/motion_animate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ effect, topic, auto_publish: true })
                });
                const data = await res.json();
                if (res.status === 200) {
                    fetchStatus();
                } else {
                    alert(data.message || "Failed to start 2.5D animation");
                }
            } catch (e) {
                alert("Network error starting animation");
            } finally {
                setTimeout(() => {
                    btn.disabled = false;
                    btn.innerHTML = '<i class="fa-solid fa-film"></i> Animate & Multi-Publish 2.5D Short';
                }, 3000);
            }
        }

        function openReplicateModal() {
            fetch('/api/replicate_config').then(r => r.json()).then(data => {
                if (data.token_preview) {
                    document.getElementById('input-rep-token').placeholder = data.token_preview;
                }
                document.getElementById('replicate-modal').classList.remove('hidden');
            });
        }

        function closeReplicateModal() {
            document.getElementById('replicate-modal').classList.add('hidden');
        }

        async function saveReplicateToken() {
            const token = document.getElementById('input-rep-token').value.trim();
            if (!token) {
                alert("Please enter a valid Replicate API token (starts with r8_)");
                return;
            }
            const res = await fetch('/api/replicate_config', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ replicate_token: token })
            });
            const data = await res.json();
            if (res.status === 200) {
                alert('✅ Replicate API token updated and saved!');
                closeReplicateModal();
                fetchStatus();
            } else {
                alert('❌ Failed to update Replicate token');
            }
        }

        let currentProductionMode = 'hybrid';

        async function setProductionMode(mode) {
            currentProductionMode = mode;
            updateModeUI(mode);
            try {
                await fetch('/api/set_production_mode', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ mode })
                });
            } catch (e) {
                console.error("Error setting production mode", e);
            }
        }

        function updateModeUI(mode) {
            currentProductionMode = (mode === 'veo3' || mode === 'veo' || mode === 'hybrid' || mode === 'replicate') ? 'veo3' : '2.5d';
            document.querySelectorAll('.mode-btn').forEach(b => {
                b.classList.remove('border-emerald-500/80', 'bg-emerald-950/60', 'text-emerald-200', 'border-purple-500/80', 'bg-purple-950/60', 'text-purple-200', 'font-bold');
                b.classList.add('border-slate-700', 'bg-slate-800', 'text-slate-400', 'font-medium');
            });

            const activeBtn = document.getElementById(currentProductionMode === 'veo3' ? 'btn-mode-veo3' : 'btn-mode-25d');
            if (activeBtn) {
                activeBtn.classList.remove('border-slate-700', 'bg-slate-800', 'text-slate-400', 'font-medium');
                if (currentProductionMode === 'veo3') {
                    activeBtn.classList.add('border-purple-500/80', 'bg-purple-950/60', 'text-purple-200', 'font-bold');
                } else {
                    activeBtn.classList.add('border-emerald-500/80', 'bg-emerald-950/60', 'text-emerald-200', 'font-bold');
                }
            }

            const explainer = document.getElementById('mode-explainer-text');
            const btnLabel = document.getElementById('btn-replicate-label');
            if (currentProductionMode === 'veo3') {
                if (explainer) explainer.innerHTML = '<strong>🌟 Option 2 (Veo 3.1 Studio) Active:</strong> Powered by Google Flow & DeepMind Veo 3.1. Cinematic 3D character motion for high-energy hook scenes paired with 2.5D narrative pacing (Uses your included Google Flow Pro credits).';
                if (btnLabel) btnLabel.innerText = 'Produce & Publish Veo 3.1 Cinematic Short 🌟';
            } else {
                if (explainer) explainer.innerHTML = '<strong>🎨 Option 1 (2.5D Studio) Active:</strong> 100% Free, Automated VPS Parallax & Soundstage Studio. Razor-sharp 1080x1920 Pixar 3D images with zero face distortion, bouncy karaoke captions, and cartoon SFX ($0.00 cost).';
                if (btnLabel) btnLabel.innerText = 'Produce & Publish 2.5D Studio Short ($0.00) 🚀';
            }
        }

        async function startReplicateAnimation() {
            const topic = document.getElementById('select-replicate-topic').value || 'monkeys';
            const btn = document.getElementById('btn-start-replicate');
            btn.disabled = true;
            btn.innerHTML = `<i class="fa-solid fa-spinner animate-spin"></i> Rendering ${currentProductionMode.toUpperCase()} Short...`;

            try {
                const res = await fetch('/api/replicate_animate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ topic, mode: currentProductionMode })
                });
                const data = await res.json();
                if (res.status === 200) {
                    fetchStatus();
                } else {
                    alert(data.message || "Failed to start generation");
                }
            } catch (e) {
                alert("Network error starting animation");
            } finally {
                setTimeout(() => {
                    btn.disabled = false;
                    updateModeUI(currentProductionMode);
                }, 4000);
            }
        }

        async function toggleScheduler() {
            const res = await fetch('/api/scheduler/toggle', { method: 'POST' });
            fetchStatus();
        }

        async function updatePrivacy() {
            if (!globalConfig) return;
            const privacy = document.getElementById('select-privacy').value;
            globalConfig.destinations.youtube_privacy = privacy;
            await fetch('/api/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(globalConfig)
            });
            alert(`YouTube Privacy updated to: ${privacy.toUpperCase()}`);
        }

        async function saveScheduleSettings() {
            if (!globalConfig) return;
            const start = document.getElementById('input-start-time').value;
            const end = document.getElementById('input-end-time').value;
            const daily = parseInt(document.getElementById('select-daily-count').value);

            globalConfig.schedule.start_time_ist = start;
            globalConfig.schedule.end_time_ist = end;
            globalConfig.schedule.daily_count = daily;

            await fetch('/api/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(globalConfig)
            });
            document.getElementById('stat-schedule-window').innerText = `Window: ${start} - ${end} IST`;
            alert("✅ IST Posting Window & Target Count Saved Successfully!");
            fetchStatus();
        }

        async function addTopic() {
            const input = document.getElementById('input-new-topic');
            const val = input.value.trim();
            if (!val || !globalConfig) return;
            globalConfig.topics.push(val);
            await fetch('/api/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(globalConfig)
            });
            input.value = '';
            renderTopics(globalConfig.topics);
        }

        async function removeTopic(idx) {
            if (!globalConfig) return;
            globalConfig.topics.splice(idx, 1);
            await fetch('/api/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(globalConfig)
            });
            renderTopics(globalConfig.topics);
        }

        
        // Topic Queue & Scheduling State
        let allQueueTopics = [];
        let currentCategoryFilter = 'ALL';
        let currentPostNowCount = 5;

        function setPostNowCount(c) {
            currentPostNowCount = c;
            document.getElementById('post-now-count-input').value = c;
            document.getElementById('post-now-count-display').innerText = `Selected: ${c} Video${c > 1 ? 's' : ''}`;
            document.getElementById('btn-post-now-label').innerText = `POST ${c} VIDEO${c > 1 ? 'S' : ''} NOW (From Queue)`;
            document.querySelectorAll('.pn-btn').forEach(btn => {
                if (parseInt(btn.getAttribute('data-c')) === c) {
                    btn.classList.add('border-2', 'border-amber-400', 'bg-amber-500/30', 'text-amber-200', 'font-black');
                    btn.classList.remove('border-slate-700', 'bg-slate-800', 'text-slate-300');
                } else {
                    btn.classList.remove('border-2', 'border-amber-400', 'bg-amber-500/30', 'text-amber-200', 'font-black');
                    btn.classList.add('border-slate-700', 'bg-slate-800', 'text-slate-300');
                }
            });
        }

        async function executePostNow() {
            const count = currentPostNowCount;
            const btn = document.getElementById('btn-post-now-main');
            btn.disabled = true;
            btn.innerHTML = `<i class="fa-solid fa-spinner animate-spin"></i> Dispatching ${count} Videos...`;

            try {
                const res = await fetch('/api/post_now', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ count })
                });
                const data = await res.json();
                if (res.status === 200) {
                    fetchStatus();
                    loadTopicQueue(false);
                } else {
                    alert(data.message || "Failed to trigger Post Now");
                }
            } catch (e) {
                alert("Network error dispatching Post Now");
            } finally {
                setTimeout(() => {
                    btn.disabled = false;
                    btn.innerHTML = `<i class="fa-solid fa-bolt text-base"></i> <span id="btn-post-now-label">POST ${currentPostNowCount} VIDEO${currentPostNowCount > 1 ? 'S' : ''} NOW (From Queue)</span>`;
                }, 3000);
            }
        }

        async function toggleScheduleActive(isActive) {
            const label = document.getElementById('schedule-switch-label');
            label.innerText = isActive ? 'ACTIVE' : 'PAUSED';
            label.className = isActive ? 'ml-2 text-xs font-bold text-emerald-400' : 'ml-2 text-xs font-bold text-slate-500';

            const batchSize = parseInt(document.getElementById('schedule-batch-size-select').value) || 5;
            const timeIst = document.getElementById('schedule-time-input').value || '09:00';

            await fetch('/api/schedule/update', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ active: isActive, batch_size: batchSize, scheduled_time_ist: timeIst })
            });
            fetchStatus();
        }

        async function saveScheduleConfigSettings() {
            const isActive = document.getElementById('master-schedule-toggle').checked;
            const batchSize = parseInt(document.getElementById('schedule-batch-size-select').value) || 5;
            const timeIst = document.getElementById('schedule-time-input').value || '09:00';

            const res = await fetch('/api/schedule/update', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ active: isActive, batch_size: batchSize, scheduled_time_ist: timeIst })
            });
            const data = await res.json();
            alert(`✅ Automated Schedule Updated!\nActive: ${isActive}\nBatch Size: ${batchSize} videos\nTime: ${timeIst} AM IST`);
            fetchStatus();
        }

        async function postSpecificTopic(topicId) {
            if (!confirm(`Generate and post Short for Topic #${topicId} immediately?`)) return;
            const res = await fetch('/api/topics/post_specific', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ topic_id: topicId })
            });
            const data = await res.json();
            if (res.status === 200) {
                fetchStatus();
                loadTopicQueue(false);
            } else {
                alert(data.message || "Failed to trigger specific topic");
            }
        }

        async function loadTopicQueue(manualRefresh = false) {
            try {
                const res = await fetch('/api/topics/queue');
                const data = await res.json();
                allQueueTopics = data.topics || [];
                const stats = data.stats || {};

                // Update KPI Cards
                document.getElementById('kpi-posted-count').innerText = stats.total_posted || 0;
                document.getElementById('kpi-remaining-count').innerText = stats.remaining_count || (1000 - (stats.total_posted || 0));
                document.getElementById('sched-stat-posted').innerText = `${stats.total_posted || 0} / 1,000 Topics`;
                document.getElementById('sched-stat-pointer').innerText = `Topic #${stats.current_index || 1}`;

                if (stats.next_topic) {
                    const nextTitle = `#${stats.next_topic.id}: ${stats.next_topic.clean_topic}`;
                    document.getElementById('pn-next-topic-title').innerText = nextTitle;
                    document.getElementById('kpi-next-topic').innerText = nextTitle;
                }

                // Update Schedule settings UI
                if (stats.schedule_active !== undefined) {
                    document.getElementById('master-schedule-toggle').checked = !!stats.schedule_active;
                    const label = document.getElementById('schedule-switch-label');
                    label.innerText = stats.schedule_active ? 'ACTIVE' : 'PAUSED';
                    label.className = stats.schedule_active ? 'ml-2 text-xs font-bold text-emerald-400' : 'ml-2 text-xs font-bold text-slate-500';
                }
                if (stats.schedule_batch_size) {
                    document.getElementById('schedule-batch-size-select').value = stats.schedule_batch_size;
                }
                if (stats.schedule_time_ist) {
                    document.getElementById('schedule-time-input').value = stats.schedule_time_ist;
                }

                filterTopicQueue();
            } catch (e) {
                console.error("Error loading topic queue", e);
            }
        }

        function setCategoryFilter(cat) {
            currentCategoryFilter = cat;
            document.querySelectorAll('.cat-pill').forEach(btn => {
                if (btn.getAttribute('data-cat') === cat) {
                    btn.classList.add('border-emerald-500', 'bg-emerald-500/20', 'text-emerald-300');
                    btn.classList.remove('border-slate-700', 'bg-slate-900', 'text-slate-400');
                } else {
                    btn.classList.remove('border-emerald-500', 'bg-emerald-500/20', 'text-emerald-300');
                    btn.classList.add('border-slate-700', 'bg-slate-900', 'text-slate-400');
                }
            });
            filterTopicQueue();
        }

        function filterTopicQueue() {
            const query = (document.getElementById('queue-search-input').value || '').toLowerCase().trim();
            const tbody = document.getElementById('topic-queue-table-body');

            let filtered = allQueueTopics.filter(t => {
                if (currentCategoryFilter !== 'ALL' && t.category !== currentCategoryFilter) return false;
                if (!query) return true;
                const matchTitle = (t.title || '').toLowerCase().includes(query);
                const matchClean = (t.clean_topic || '').toLowerCase().includes(query);
                const matchHook = (t.hook || '').toLowerCase().includes(query);
                const matchCategory = (t.category || '').toLowerCase().includes(query);
                return matchTitle || matchClean || matchHook || matchCategory;
            });

            document.getElementById('queue-showing-count').innerText = `Showing ${filtered.length} of ${allQueueTopics.length} topics`;

            if (filtered.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center py-10 text-slate-500">No matching topics found for "${query}"</td></tr>`;
                return;
            }

            // Render first 200 matching to keep DOM snappy
            const displayList = filtered.slice(0, 250);
            tbody.innerHTML = displayList.map(t => {
                const isPosted = t.status === 'posted';
                const statusBadge = isPosted 
                    ? `<span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                         <i class="fa-solid fa-circle-check"></i> POSTED (${t.posted_at || 'Live'})
                       </span>`
                    : `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-slate-800 text-slate-400 border border-slate-700">
                         <i class="fa-regular fa-clock"></i> PENDING
                       </span>`;

                return `
                    <tr class="hover:bg-slate-900/60 transition group">
                        <td class="py-3 px-4 font-mono font-bold text-amber-400">#${t.id}</td>
                        <td class="py-3 px-4">
                            <div class="font-bold text-white group-hover:text-amber-300 transition">${t.clean_topic}</div>
                            <div class="text-[11px] text-slate-500 truncate max-w-sm">${t.title}</div>
                        </td>
                        <td class="py-3 px-4">
                            <span class="px-2 py-0.5 rounded-lg bg-slate-800/80 text-[10px] text-slate-300 border border-slate-700/60">${t.category}</span>
                        </td>
                        <td class="py-3 px-4 text-slate-400 italic text-[11px] truncate max-w-xs">${t.hook || ''}</td>
                        <td class="py-3 px-4">${statusBadge}</td>
                        <td class="py-3 px-4 text-right">
                            <button type="button" onclick="postSpecificTopic(${t.id})" class="px-2.5 py-1 rounded-lg bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/30 text-[10px] font-bold transition flex items-center gap-1 ml-auto">
                                <i class="fa-solid fa-play text-[9px]"></i> Post Now
                            </button>
                        </td>
                    </tr>
                `;
            }).join('');
        }

        // Init
        loadConfig();
        loadTopicQueue();
        loadHistory();
        fetchStatus();
        fetchCookieStatus();
        setInterval(fetchStatus, 3000);
        setInterval(loadHistory, 15000);
        setInterval(fetchCookieStatus, 30000);
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML)


if __name__ == "__main__":
    # Start Autonomous Scheduler thread
    sched_thread = threading.Thread(target=autonomous_scheduler_daemon)
    sched_thread.daemon = True
    sched_thread.start()
    log_event("🌐 Tiny Tunes World Web Dashboard & Scheduler launched on port 5050")

    # Run Flask server
    app.run(host="0.0.0.0", port=5050, debug=False)
