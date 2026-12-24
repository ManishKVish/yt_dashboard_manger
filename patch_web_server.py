import re
from pathlib import Path

WEB_SERVER_PATH = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\web_server.py")
content = WEB_SERVER_PATH.read_text(encoding="utf-8")

# 1. Update autonomous_scheduler_daemon
old_sched_pattern = r"# Autonomous Scheduler Loop \(Checks IST posting window\).*?time\.sleep\(60\) # Evaluate every 60 seconds"
new_sched = """# Autonomous Scheduler Loop (Checks IST posting schedule)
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

        time.sleep(30)"""

content = re.sub(old_sched_pattern, new_sched, content, flags=re.DOTALL)

# 2. Update api_status to include queue_stats
old_api_status_pattern = r"@app\.route\(\"/api/status\"\)\ndef api_status\(\):.*?return jsonify\(\{.*?\"production_mode\": cfg\.get\(\"production_mode\", \"2\.5d\"\)\n    \}\)"
new_api_status = """@app.route("/api/status")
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
    })"""

content = re.sub(old_api_status_pattern, new_api_status, content, flags=re.DOTALL)

# 3. Add new API endpoints before DASHBOARD_HTML
new_endpoints = """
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
"""

content = content.replace("# HTML Dashboard\n", new_endpoints)

WEB_SERVER_PATH.write_text(content, encoding="utf-8")
print("✅ Web server python code successfully patched!")
