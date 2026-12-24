import os
import json
import datetime
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TOPICS_FILE = BASE_DIR / "topics_database.json"
CONFIG_FILE = BASE_DIR / "config.json"
HISTORY_FILE = BASE_DIR / "history.json"

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

def load_topics():
    if not TOPICS_FILE.exists():
        from generate_1000_topics import generate_1000_topics
        return generate_1000_topics()
    with open(TOPICS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_topics(topics):
    with open(TOPICS_FILE, "w", encoding="utf-8") as f:
        json.dump(topics, f, indent=2)

def load_config():
    if not CONFIG_FILE.exists():
        return {}
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

def get_queue_stats():
    topics = load_topics()
    cfg = load_config()
    
    q_state = cfg.get("topic_queue", {})
    current_idx = q_state.get("current_index", 1)
    
    posted_count = sum(1 for t in topics if t.get("status") == "posted")
    
    # Next topic in line
    next_topic = None
    for t in topics:
        if t["id"] >= current_idx and t.get("status") != "posted":
            next_topic = t
            break
    if not next_topic and topics:
        next_topic = topics[0]

    sched = cfg.get("schedule", {})
    return {
        "total_topics": len(topics),
        "total_posted": posted_count,
        "current_index": current_idx,
        "remaining_count": len(topics) - posted_count,
        "next_topic": next_topic,
        "schedule_active": sched.get("active", True),
        "schedule_batch_size": sched.get("batch_size", 5),
        "schedule_time_ist": sched.get("scheduled_time_ist", "09:00")
    }

def get_next_topics_to_post(count: int = 1):
    """Get the next sequential unposted topics from the database."""
    topics = load_topics()
    cfg = load_config()
    
    q_state = cfg.get("topic_queue", {})
    current_idx = q_state.get("current_index", 1)
    
    selected = []
    # Collect next unposted topics starting from current_idx
    for t in topics:
        if t["id"] >= current_idx and t.get("status") != "posted":
            selected.append(t)
            if len(selected) >= count:
                break
                
    # If wrapped around or exhausted
    if len(selected) < count:
        for t in topics:
            if t not in selected and t.get("status") != "posted":
                selected.append(t)
                if len(selected) >= count:
                    break

    return selected

def mark_topic_as_posted(topic_id: int, title: str, live_urls: dict = None, video_path: str = None):
    """Mark a topic as posted and advance the pointer permanently."""
    topics = load_topics()
    cfg = load_config()
    
    now_ist = datetime.datetime.now(IST).strftime("%Y-%m-%d %I:%M %p IST")
    
    for t in topics:
        if t["id"] == topic_id:
            t["status"] = "posted"
            t["posted_at"] = now_ist
            t["live_urls"] = live_urls or {}
            t["video_path"] = video_path
            break
            
    save_topics(topics)
    
    # Update config.json state
    if "topic_queue" not in cfg:
        cfg["topic_queue"] = {}
        
    cfg["topic_queue"]["current_index"] = topic_id + 1
    cfg["topic_queue"]["last_posted_topic_id"] = topic_id
    cfg["topic_queue"]["last_posted_title"] = title
    cfg["topic_queue"]["last_posted_time_ist"] = now_ist
    cfg["topic_queue"]["total_posted"] = sum(1 for t in topics if t.get("status") == "posted")
    
    save_config(cfg)
    print(f"✅ Marked topic #{topic_id} ('{title}') as POSTED. Next index: #{topic_id + 1}")

def set_schedule_config(active: bool, batch_size: int = 5, scheduled_time_ist: str = "09:00"):
    cfg = load_config()
    if "schedule" not in cfg:
        cfg["schedule"] = {}
    cfg["schedule"]["active"] = active
    cfg["schedule"]["batch_size"] = batch_size
    cfg["schedule"]["scheduled_time_ist"] = scheduled_time_ist
    save_config(cfg)
    print(f"✅ Updated schedule config: Active={active}, BatchSize={batch_size}, Time={scheduled_time_ist}")

if __name__ == '__main__':
    stats = get_queue_stats()
    print("Initial Queue Stats:", json.dumps(stats, indent=2))
