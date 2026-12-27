"""
AI Shorts Studio & Multi-Channel Autopilot — Web Dashboard Server
Runs on http://localhost:5050 and provides a visual web interface for:
1. Multi-Channel Management (select, switch, add channels)
2. Mode 1: AI 3D Batch Production (Flux 3D + Minimax AI singing + Motion + Safe-Zone subtitles)
3. Mode 2: YouTube Video Link to Viral Short / Post (Auto-download, 9:16 reformat, multi-post)
4. Mode 3: Direct Media Publisher (Upload or select any image/video, clean mode, multi-post)
5. Live Console & Real-time Progress Tracking
6. 4-Platform Auto-Post: YouTube, Facebook, Instagram, and Telegram with automatic fallback alerts
"""

import os
import re
import sys
import time
import json
import shutil
import collections
import warnings
import threading
import subprocess
import requests
from pathlib import Path
from flask import Flask, request, jsonify, render_template_string, send_file, send_from_directory, redirect

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pipeline_engine import KidsShortsPipeline
from publish_ledger import (blocked_platforms, channel_targets, finalize, missing_platforms,
                            review_note, targets_for)
from preflight import meta_readiness
from gta6_branding import apply_gta6_logo_to_image, apply_gta6_logo_to_video
from review_queue_manager import ReviewQueueManager
from background_batch_producer import queue_batch_generation, get_batch_progress
from cookie_jars import (
    COOKIE_JARS,
    advice as _cookie_advice,
    cookie_args as _cookie_args,
    login_cookies as _cookie_login_cookies,
    platform_for_url as _platform_for_url,
    save_jar as _save_cookie_jar,
)

import gzip as _gzip
app = Flask(__name__)

@app.after_request
def _compress_response(resp):
    try:
        if (
            resp.status_code == 200
            and not resp.direct_passthrough
            and "gzip" in (request.headers.get("Accept-Encoding") or "").lower()
            and resp.mimetype in ("application/json", "text/html", "text/css", "application/javascript")
            and "Content-Encoding" not in resp.headers
        ):
            raw = resp.get_data()
            if len(raw) > 1024:
                comp = _gzip.compress(raw, compresslevel=5)
                resp.set_data(comp)
                resp.headers["Content-Encoding"] = "gzip"
                resp.headers["Content-Length"] = str(len(comp))
    except Exception:
        pass
    return resp

CHANNELS_DIR = BASE_DIR / "channels"
# One scope list for every YouTube login path, so a re-login cannot drop a right.
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
# Who owns what, for the Logins tab. Source: CHANNEL_ACCOUNTS.md.
ACCOUNT_MAP = {
    "tinytunes":     {"yt_email": "garimasawaliya19@gmail.com", "meta_email": "manishkv9099@gmail.com"},
    "sharper_daily": {"yt_email": "garimasawaliya19@gmail.com", "meta_email": "manishkv9099@gmail.com"},
    "gta6_central":  {"yt_email": "garimasawaliya19@gmail.com", "meta_email": "manishkv9099@gmail.com"},
    "mansi_wanders": {"yt_email": "manishkv9099@gmail.com", "meta_email": "manishkv9099@gmail.com"},
}
# The Meta rights that this app has now. These cover posting to a Page and
# to Instagram. Facebook stops the whole login when the list holds one right
# that the app does not have, so these go first.
META_BASE_SCOPES = ("pages_show_list", "pages_read_engagement", "pages_manage_posts",
                    "instagram_basic", "instagram_content_publish",
                    "instagram_manage_comments")
# The extra rights for insights and engagement. The app must list each one in
# its Use cases first, or Facebook answers "Invalid Scopes".
META_EXTRA_SCOPES = ("pages_manage_engagement", "pages_read_user_content",
                     "instagram_manage_insights", "read_insights")
# A page token without these two cannot post. Check them before a post.
META_PUBLISH_SCOPES = ("pages_manage_posts", "instagram_content_publish")
# The extra rights that a saved page token should have for the reports.
META_NEED_SCOPES = META_EXTRA_SCOPES
# Facebook rejects an http redirect, so the Meta login runs on this https port.
META_LOGIN_PORT = 8443
LOGIN_HTTPS = "https://localhost:8443/"
META_REDIRECT = LOGIN_HTTPS + "meta/callback"
ACTIVE_CONFIG_FILE = BASE_DIR / "active_channel.json"
OUTPUT_DIR = BASE_DIR / "output"
UPLOADS_DIR = OUTPUT_DIR / "direct_uploads"
TEMP_DIR = BASE_DIR / "temp"
DB_FILE = BASE_DIR / "published_database.json"

for d in [CHANNELS_DIR, OUTPUT_DIR, UPLOADS_DIR, TEMP_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# In-memory job state
JOB_STATE = {
    "status": "idle",  # "idle" | "running"
    "current_action": "Ready",
    "progress_percent": 0,
    "logs": [],
    "scheduler_active": False,
    "last_run": None
}

# Last "Post 1 video per channel" child run, so the UI can show what really happened
AUTOPILOT_JOB = {
    "running": False,
    "started_at": None,
    "finished_at": None,
    "returncode": None,
    "ok": None,
    "error": None,
    "log_tail": [],
    "log_file": None,
    "log_name": None,
}

# Windows: a redirected stdout defaults to cp1252, and any emoji print would kill
# the whole server. Force UTF-8 once, at import.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ── Persistent activity log: every click, API call and server step ──────────
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "dashboard.log"

ACTIVITY = {"seq": 0, "items": collections.deque(maxlen=600)}
_ACTIVITY_LOCK = threading.Lock()


def activity(msg, level="info", source="server"):
    """Record one line in the dashboard activity log (memory + logs/dashboard.log)."""
    with _ACTIVITY_LOCK:
        ACTIVITY["seq"] += 1
        entry = {
            "seq": ACTIVITY["seq"],
            "ts": time.strftime("%H:%M:%S"),
            "level": level,
            "source": source,
            "msg": str(msg)[:600],
        }
        ACTIVITY["items"].append(entry)
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d')} {entry['ts']} [{level}] [{source}] {entry['msg']}\n")
        except Exception:
            pass
    return entry


def log(msg):
    ts = time.strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    print(entry)
    JOB_STATE["logs"].append(entry)
    if len(JOB_STATE["logs"]) > 250:
        JOB_STATE["logs"].pop(0)
    try:
        activity(msg, "info", "job")
    except Exception:
        pass

def get_available_channels():
    if not CHANNELS_DIR.exists():
        CHANNELS_DIR.mkdir(parents=True, exist_ok=True)
    channels = [d.name for d in CHANNELS_DIR.iterdir() if d.is_dir() and not d.name.startswith("_")]
    if not channels:
        (CHANNELS_DIR / "tinytunes").mkdir(parents=True, exist_ok=True)
        channels = ["tinytunes"]
    return sorted(channels)

def get_active_channel():
    if ACTIVE_CONFIG_FILE.exists():
        try:
            name = json.loads(ACTIVE_CONFIG_FILE.read_text(encoding="utf-8")).get("active_channel", "tinytunes")
            if (CHANNELS_DIR / name).exists():
                return name
        except Exception:
            pass
    chs = get_available_channels()
    return chs[0] if chs else "tinytunes"

def set_active_channel(name):
    with open(ACTIVE_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({"active_channel": name, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ")}, f, indent=2)

def get_channel_dir(name=None):
    if name is None:
        name = get_active_channel()
    ch_dir = CHANNELS_DIR / name
    return ch_dir if ch_dir.exists() else BASE_DIR

def get_channel_pipeline(ch_name=None):
    if ch_name is None:
        ch_name = get_active_channel()
    ch_dir = get_channel_dir(ch_name)
    env_file = ch_dir / ".env"
    if not env_file.exists():
        env_file = BASE_DIR / ".env"
    token_file = ch_dir / "token.json"
    if not token_file.exists() and ch_name == "tinytunes":
        token_file = BASE_DIR / "token.json"
    return KidsShortsPipeline(env_file=env_file, token_file=token_file)

# =========================================================================
# CHANNEL STUDIO — per-channel options, queue auto top-up & Drive delivery
# =========================================================================
CHANNEL_DISPLAY = {
    "tinytunes": ("🎵 Tiny Tunes World", "#10b981"),
    "sharper_daily": ("🧠 1% Sharper Every Day", "#ffd300"),
    "gta6_central": ("🎮 GTA 6 Central", "#8b5cf6"),
    "mansi_wanders": ("👗 Mansi Wanders", "#f472b6"),
}

PUZZLE_TYPES_FILE = CHANNELS_DIR / "sharper_daily" / "puzzle_types.json"
DEFAULT_PUZZLE_TYPES = [
    {"id": "car", "label": "🚗 Car Tracking Puzzle", "match": ["car"]},
    {"id": "card", "label": "🃏 Find The Card", "match": ["card"]},
    {"id": "mot", "label": "🎯 Object Tracking (MOT)", "match": ["mot", "track"]},
    {"id": "matrix", "label": "🔢 Matrix / Find The Odd One", "match": ["matrix"]},
    {"id": "laser", "label": "🔫 Laser Dodge Puzzle", "match": ["laser", "doom", "avenger"]},
    {"id": "rocket", "label": "🚀 Rocket Stop Puzzle", "match": ["rocket"]},
    {"id": "sketch", "label": "✏️ Spot The Difference", "match": ["sketch", "spot"]},
    {"id": "math", "label": "➗ Math Brain Teaser", "match": ["math", "puz20", "teaser"]},
]

GDRIVE_MAP_FILE = BASE_DIR / "gdrive_sync_map.json"
GDRIVE_ROOT_FOLDER_ID = "13qK0SDfjbO2iZ05ou_FV_wyvG-z016k4"
GDRIVE_ACCOUNT = "manishkv9099@gmail.com"
GDRIVE_BIN = r"C:\Users\cloudbase-admin\.gemini\antigravity\bin\gdrive.cmd"
_DRIVE_STATUS_CACHE = {"at": 0.0, "value": None}


def get_puzzle_types():
    if PUZZLE_TYPES_FILE.exists():
        try:
            data = json.loads(PUZZLE_TYPES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
        except Exception:
            pass
    return [dict(t) for t in DEFAULT_PUZZLE_TYPES]


def save_puzzle_types(types_list):
    PUZZLE_TYPES_FILE.parent.mkdir(parents=True, exist_ok=True)
    PUZZLE_TYPES_FILE.write_text(json.dumps(types_list, indent=2, ensure_ascii=False), encoding="utf-8")


def get_channel_profile(ch_name=None):
    """Return the per-channel option set the dashboard renders."""
    ch = ch_name or get_active_channel()
    label, accent = CHANNEL_DISPLAY.get(ch, (ch.replace("_", " ").title(), "#00d4ff"))
    if ch == "mansi_wanders":
        mode = "faceswap"
    elif ch == "gta6_central":
        mode = "clip"
    elif ch == "sharper_daily":
        mode = "puzzle"
    else:
        mode = "generate"

    actions = {
        "clip": [
            {"id": "clip_queue", "label": "🎬 Make Clip → Add to Queue", "style": "secondary"},
            {"id": "clip_publish", "label": "🚀 Make Clip & Publish Now", "style": "accent"},
        ],
        "generate": [
            {"id": "generate_queue", "label": "🎬 Generate → Add to Queue", "style": "secondary"},
            {"id": "generate_publish", "label": "🚀 Generate & Publish Now", "style": "accent"},
        ],
        "puzzle": [
            {"id": "puzzle_queue", "label": "🧩 Generate Selected Puzzle → Queue", "style": "secondary"},
            {"id": "puzzle_publish", "label": "🚀 Generate Selected Puzzle & Publish", "style": "accent"},
        ],
        "faceswap": [
            {"id": "face_queue", "label": "🎭 Swap Face → Queue", "style": "secondary"},
            {"id": "face_publish", "label": "🚀 Swap Face & Publish Now", "style": "accent"},
            {"id": "facebg_queue", "label": "✨ Swap Face + BG → Queue", "style": "secondary"},
            {"id": "facebg_publish", "label": "🚀 Swap Face + BG & Publish Now", "style": "accent"},
            {"id": "direct_queue", "label": "📥 Ready-made Video → Queue", "style": "secondary"},
            {"id": "direct_publish", "label": "🚀 Ready-made Video & Publish Now", "style": "accent"},
        ],
    }[mode]

    # Option 3 (GTA 6 only): let the hub find a trending source video itself.
    auto_actions = []
    extra_actions = []
    if ch == "gta6_central" and mode == "clip":
        extra_actions = [
            {"id": "own_generate_queue", "label": "🎬 Own GTA 6 Meme Edit → Queue", "style": "secondary"},
        ]
        auto_actions = [
            {"id": "trend_queue", "label": "\U0001F525 Trending GTA 6 \u2192 Queue", "style": "secondary"},
            {"id": "trend_publish", "label": "\U0001F525 Trending GTA 6 & Publish Now", "style": "accent"},
        ]

    return {
        "channel": ch,
        "label": label,
        "accent": accent,
        "mode": mode,
        "actions": actions,
        "auto_actions": auto_actions,
        "extra_actions": extra_actions,
        "trend_days": 3,
        "third_party_allowed": allow_third_party_clips(),
        "puzzle_types": get_puzzle_types() if mode == "puzzle" else [],
        "min_queue": 0 if ch == "mansi_wanders" else 3,
        "auto_topup": ch != "mansi_wanders",
        "drive_account": GDRIVE_ACCOUNT,
    }


# ---------------------------- Google Drive --------------------------------
def _gdrive_exe():
    for cand in [GDRIVE_BIN, "gdrive.cmd", "gdrive.exe", "gdrive"]:
        if len(cand) > 2 and cand[1] == ":":
            if Path(cand).exists():
                return cand
        else:
            found = shutil.which(cand)
            if found:
                return found
    return None


def _gdrive_call(args, with_json=True, timeout=900):
    exe = _gdrive_exe()
    if not exe:
        raise RuntimeError("Google Drive CLI not installed (gdrive)")
    cmd = [exe] + list(args) + (["--json"] if with_json else [])
    res = subprocess.run(
        subprocess.list2cmdline(cmd), shell=True, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout or "gdrive failed").strip()[:300])
    out = (res.stdout or "").strip()
    if not out and not with_json:
        out = (res.stderr or "").strip()
    if not out:
        return {}
    if not with_json:
        return {"raw": out}
    try:
        return json.loads(out)
    except Exception:
        return {"raw": out}


def gdrive_status(force=False):
    now = time.time()
    if not force and _DRIVE_STATUS_CACHE["value"] is not None and now - _DRIVE_STATUS_CACHE["at"] < 120:
        return _DRIVE_STATUS_CACHE["value"]
    info = {"connected": False, "account": GDRIVE_ACCOUNT, "detail": "gdrive CLI not installed"}
    try:
        res = _gdrive_call(["auth", "status"], with_json=False, timeout=60)
        raw = (res.get("raw") or "").strip()
        connected = "not logged in" not in raw.lower() and bool(raw)
        info = {
            "connected": connected,
            "account": GDRIVE_ACCOUNT,
            "detail": raw[:200] or ("connected" if connected else "not logged in"),
        }
    except Exception as e:
        info["detail"] = str(e)[:200]
    _DRIVE_STATUS_CACHE.update({"at": now, "value": info})
    return info


def _gdrive_id(res):
    if isinstance(res, dict):
        if res.get("id"):
            return res["id"]
        raw = res.get("raw", "") or ""
        m = re.search(r"\(ID:\s*([A-Za-z0-9_-]+)\)", raw) or re.search(r"ID:\s*([A-Za-z0-9_-]+)", raw)
        if m:
            return m.group(1)
    return ""


def _drive_filename(title, ext):
    s = re.sub(r"#\w+", "", title or "")
    s = s.replace("%", " percent")
    s = re.sub(r"[^\x20-\x7E]", "", s)
    s = re.sub(r'[<>:"/\\|?*]+', "", s)
    s = re.sub(r"\s+", " ", s).strip(" .-_")
    return f"{(s or 'Video')[:95]}{ext}"


def _drive_channel_folder(ch):
    mapping = {}
    if GDRIVE_MAP_FILE.exists():
        try:
            mapping = json.loads(GDRIVE_MAP_FILE.read_text(encoding="utf-8"))
        except Exception:
            mapping = {}
    root = mapping.get("root_folder_id") or GDRIVE_ROOT_FOLDER_ID
    entry = (mapping.get("channels") or {}).get(ch) or {}
    folder_id = entry.get("folder_id")
    if not folder_id:
        label = CHANNEL_DISPLAY.get(ch, (ch, ""))[0]
        safe_label = re.sub(r"[^\x20-\x7E]", "", label).strip()
        name = f"{ch} - {safe_label}"
        created = _gdrive_call(["mutate", "mkdir", name, "--parent", root])
        folder_id = _gdrive_id(created)
        if not folder_id:
            raise RuntimeError("Could not create Drive folder")
        mapping.setdefault("root_folder_id", root)
        mapping.setdefault("channels", {})[ch] = {
            "folder_id": folder_id,
            "folder_url": f"https://drive.google.com/drive/folders/{folder_id}",
        }
        GDRIVE_MAP_FILE.write_text(json.dumps(mapping, indent=2, ensure_ascii=False), encoding="utf-8")
    return folder_id


def upload_to_gdrive(video_path, ch, title):
    """Upload a published video into manishkv9099@gmail.com Drive under its channel folder."""
    p = Path(video_path or "")
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": f"File missing: {p.name}"}
    for attempt in range(3):
        try:
            folder_id = _drive_channel_folder(ch)
            now_ls = time.time()
            cached = globals().get("_DRIVE_LS_CACHE", {}).get(folder_id)
            if cached and (now_ls - cached["at"]) < 120:
                existing = cached["map"]
            else:
                items = _gdrive_call(["readonly", "ls", folder_id, "--max", "1000"])
                existing = {it["name"]: it["id"] for it in items if isinstance(it, dict) and it.get("name")} if isinstance(items, list) else {}
                globals().setdefault("_DRIVE_LS_CACHE", {})[folder_id] = {"at": now_ls, "map": existing}
            name = _drive_filename(title, p.suffix.lower())
            if name in existing:
                fid = existing[name]
                return {"ok": True, "id": fid, "url": f"https://drive.google.com/file/d/{fid}/view", "skipped": True}

            stage_dir = TEMP_DIR / "gdrive_stage"
            stage_dir.mkdir(parents=True, exist_ok=True)
            staged = stage_dir / f"{int(time.time())}_{name}"
            shutil.copy2(p, staged)
            try:
                res = _gdrive_call(["mutate", "upload", str(staged), "--parent", folder_id])
            finally:
                try:
                    staged.unlink()
                except Exception:
                    pass
            fid = _gdrive_id(res)
            if not fid:
                return {"ok": False, "error": "Drive upload returned no file id"}
            globals().setdefault("_DRIVE_LS_CACHE", {}).pop(folder_id, None)
            return {"ok": True, "id": fid, "url": f"https://drive.google.com/file/d/{fid}/view"}
        except Exception as e:
            err = str(e)
            if ("403" in err or "Quota exceeded" in err) and attempt < 2:
                time.sleep((20, 65)[attempt])
                continue
            return {"ok": False, "error": err[:300]}


def drive_after_publish(ch, item):
    """Background: copy a just-published item to Drive and store the link in its queue entry."""
    if not item or not item.get("video_path"):
        return

    def _job():
        res = upload_to_gdrive(item.get("video_path"), ch, item.get("yt_title") or item.get("title") or "")
        log(f"☁️ Drive [{ch}] {res.get('url') or res.get('error')}")
        if not item.get("id"):
            return
        try:
            q = _load_queue_for(ch)
            for it in q:
                if it.get("id") == item.get("id"):
                    it["drive"] = res
                    break
            _save_queue_for(ch, q)
        except Exception as e:
            log(f"⚠️ Could not save Drive link: {e}")

    threading.Thread(target=_job, daemon=True).start()


# ------------------------- YouTube upload lookup --------------------------
def _yt_access_token(ch):
    token_file = get_channel_dir(ch) / "token.json"
    if not token_file.exists():
        token_file = BASE_DIR / "token.json"
    if not token_file.exists():
        return None
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
    except Exception:
        return None

    from datetime import datetime, timezone
    token = data.get("token")
    fresh = False
    try:
        exp = (data.get("expiry") or "").replace("Z", "+00:00")
        if exp and token:
            fresh = datetime.fromisoformat(exp) > datetime.now(timezone.utc)
    except Exception:
        fresh = False
    if fresh:
        return token

    refresh = data.get("refresh_token")
    if not refresh:
        return token
    try:
        r = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": data.get("client_id"),
                "client_secret": data.get("client_secret"),
                "refresh_token": refresh,
                "grant_type": "refresh_token",
            },
            timeout=30,
        )
        j = r.json()
        if j.get("access_token"):
            data["token"] = j["access_token"]
            token_file.write_text(json.dumps(data), encoding="utf-8")
            return j["access_token"]
        log(f"⚠️ YouTube token refresh failed for {ch}: {j.get('error')}")
    except Exception as e:
        log(f"⚠️ YouTube token refresh error for {ch}: {e}")
    return None


def latest_channel_upload(ch, days=2):
    """Newest video published on this channel's own YouTube within the last N days."""
    token = _yt_access_token(ch)
    if not token:
        return None, "No YouTube token for this channel — connect YouTube first."
    headers = {"Authorization": f"Bearer {token}"}
    try:
        r = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "contentDetails,snippet", "mine": "true"},
            headers=headers, timeout=30,
        )
        payload = r.json()
        items = payload.get("items") or []
        if not items:
            return None, "YouTube returned no channel for this token."
        uploads = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        r2 = requests.get(
            "https://www.googleapis.com/youtube/v3/playlistItems",
            params={"part": "snippet,contentDetails", "playlistId": uploads, "maxResults": 10},
            headers=headers, timeout=30,
        )
        from datetime import datetime, timedelta, timezone
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        for it in (r2.json().get("items") or []):
            vid = (it.get("contentDetails") or {}).get("videoId") or (it.get("snippet") or {}).get("resourceId", {}).get("videoId")
            published = (it.get("contentDetails") or {}).get("videoPublishedAt") or (it.get("snippet") or {}).get("publishedAt") or ""
            if not vid or not published:
                continue
            try:
                dt = datetime.fromisoformat(published.replace("Z", "+00:00"))
            except Exception:
                continue
            if dt >= cutoff:
                return {
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "video_id": vid,
                    "title": (it.get("snippet") or {}).get("title", ""),
                    "published_at": published,
                }, None
        return None, f"No upload in the last {days} days."
    except Exception as e:
        return None, str(e)[:200]


# ---------------------- Trending GTA 6 discovery --------------------------
GTA_TREND_QUERY = "GTA 6"
_TREND_CACHE = {}


def _ytdlp_cookie_args(url=""):
    """Extra yt-dlp args for cookies, from the jar that matches the platform."""
    return _cookie_args(url, raw_dir=BASE_DIR)


def _ytdlp_error(res, url=""):
    """The ERROR: line yt-dlp printed, plus what to do about it."""
    text = (res.stderr or res.stdout or "").strip()
    line = next((ln.strip() for ln in reversed(text.splitlines()) if "ERROR:" in ln), "")
    if not line:
        line = (text.splitlines()[-1].strip() if text else "yt-dlp failed")
    hint = _cookie_advice(url, raw_dir=BASE_DIR)
    return f"yt-dlp failed: {line[:300]}" + (f" — {hint}" if hint else "")


def _yt_api_key(ch):
    """Optional YouTube Data API key (channel .env or environment)."""
    try:
        env = _load_channel_env_dict(ch)
    except Exception:
        env = {}
    return (env.get("YOUTUBE_API_KEY") or os.getenv("YOUTUBE_API_KEY") or "").strip()


def _days_ago_iso(days):
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _video_id_from_url(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", str(url or ""))
    return m.group(1) if m else ""


def _already_used_ids(ch):
    used = set()
    try:
        for it in _load_queue_for(ch):
            vid = _video_id_from_url(it.get("source_url"))
            if vid:
                used.add(vid)
    except Exception:
        pass
    return used


def _iso_duration_secs(iso):
    try:
        m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso or "")
        if not m:
            return 0
        d, h, mi, s = (int(x or 0) for x in m.groups())
        return d * 86400 + h * 3600 + mi * 60 + s
    except Exception:
        return 0


def _clean_trend_title(title):
    s = re.sub(r"#\w+", "", str(title or ""))
    s = re.sub(r"\s*[\[(](?:official|video|4k|hd|60fps|new)[\])]\s*", " ", s, flags=re.I)
    s = re.sub(r"[^\x20-\x7E]", "", s)
    s = re.sub(r"\s+", " ", s).strip(" .-|")
    return (s or "GTA 6 Moment")[:70]


def _trend_candidates_api(ch, query, days, limit=15):
    """Most-viewed videos for a query published in the last N days (YouTube Data API)."""
    token = _yt_access_token(ch)
    key = "" if token else _yt_api_key(ch)
    if not token and not key:
        return None, "YouTube is not connected (channel token expired) and YOUTUBE_API_KEY is not set"
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    params = {
        "part": "snippet", "q": query, "type": "video", "order": "viewCount",
        "publishedAfter": _days_ago_iso(days), "maxResults": max(5, min(25, limit)),
        "relevanceLanguage": "en",
    }
    if key:
        params["key"] = key
    try:
        r = requests.get("https://www.googleapis.com/youtube/v3/search",
                         params=params, headers=headers, timeout=25)
        if r.status_code != 200:
            detail = ""
            try:
                detail = ((r.json().get("error") or {}).get("message") or "")
            except Exception:
                detail = (r.text or "")[:160]
            return None, f"YouTube search failed ({r.status_code}): {detail[:160]}"
        ids = [(it.get("id") or {}).get("videoId") for it in (r.json().get("items") or [])]
        ids = [i for i in ids if i]
        if not ids:
            return [], None
        vparams = {"part": "snippet,statistics,contentDetails", "id": ",".join(ids)}
        if key:
            vparams["key"] = key
        r2 = requests.get("https://www.googleapis.com/youtube/v3/videos",
                          params=vparams, headers=headers, timeout=25)
        if r2.status_code != 200:
            return None, f"YouTube video details failed ({r2.status_code})"
        out = []
        for v in (r2.json().get("items") or []):
            sn = v.get("snippet") or {}
            st = v.get("statistics") or {}
            cd = v.get("contentDetails") or {}
            if (sn.get("liveBroadcastContent") or "none") != "none":
                continue
            if cd.get("embeddable") is False:
                continue
            dur = _iso_duration_secs(cd.get("duration"))
            if dur and dur < 20:
                continue
            out.append({
                "video_id": v.get("id"),
                "url": f"https://www.youtube.com/watch?v={v.get('id')}",
                "title": sn.get("title", ""),
                "channel": sn.get("channelTitle", ""),
                "views": int(st.get("viewCount") or 0),
                "published_at": sn.get("publishedAt", ""),
                "duration": dur,
                "source": "youtube-api",
            })
        out.sort(key=lambda c: c["views"], reverse=True)
        return out, None
    except Exception as e:
        return None, f"YouTube search error: {e}"


def _ytdlp_meta(url, timeout=45):
    try:
        res = subprocess.run(
            ["yt-dlp", "--no-warnings", "--skip-download", "--no-playlist",
             *_ytdlp_cookie_args(url),
             "--print",
             "%(id)s\t%(upload_date)s\t%(view_count)s\t%(duration)s\t%(live_status)s\t%(title)s",
             url],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
    except Exception as e:
        return None, str(e)[:200]
    lines = [ln for ln in (res.stdout or "").strip().splitlines() if ln.strip()]
    if res.returncode != 0 or not lines:
        err = (res.stderr or res.stdout or "yt-dlp failed").strip().splitlines()
        return None, (err[-1] if err else "yt-dlp failed")[:200]
    parts = lines[-1].split("\t")
    if len(parts) < 6:
        return None, "yt-dlp returned no metadata"
    vid, up, views, dur, live, title = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]

    def _num(x):
        try:
            return int(float(x))
        except Exception:
            return 0

    return {
        "video_id": vid,
        "url": f"https://www.youtube.com/watch?v={vid}",
        "title": title,
        "views": _num(views),
        "upload_date": "" if up in ("NA", "None", "") else up,
        "duration": _num(dur),
        "live": live,
    }, None


def _trend_candidates_ytdlp(query, days, probe=5):
    """Credential-free fallback: search via yt-dlp, keep videos from the last N days."""
    try:
        res = subprocess.run(
            ["yt-dlp", "--flat-playlist", "--dump-single-json", *_ytdlp_cookie_args(),
             f"ytsearch12:{query}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        if res.returncode != 0:
            err = (res.stderr or "yt-dlp search failed").strip().splitlines()
            return None, (err[-1] if err else "yt-dlp search failed")[:200]
        entries = (json.loads(res.stdout or "{}").get("entries") or [])
    except Exception as e:
        return None, f"yt-dlp search error: {e}"
    ids = []
    chan_by_id = {}
    for e in entries:
        vid = (e or {}).get("id")
        if vid and vid not in ids:
            ids.append(vid)
        if vid and (e or {}).get("channel"):
            chan_by_id[vid] = e.get("channel")
    if not ids:
        return None, "yt-dlp search returned nothing"
    from datetime import datetime, timedelta, timezone
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    out, last_err = [], ""
    for vid in ids[:probe]:
        meta, err = _ytdlp_meta(f"https://www.youtube.com/watch?v={vid}")
        if not meta:
            last_err = err or last_err
            continue
        if meta.get("live") in ("is_live", "is_upcoming"):
            continue
        if not meta.get("upload_date"):
            continue
        try:
            dt = datetime.strptime(meta["upload_date"], "%Y%m%d").replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if dt < cutoff:
            continue
        out.append({
            "video_id": meta["video_id"],
            "url": meta["url"],
            "title": meta["title"],
            "channel": chan_by_id.get(meta["video_id"], ""),
            "views": meta.get("views") or 0,
            "published_at": meta["upload_date"],
            "duration": meta.get("duration") or 0,
            "source": "yt-dlp",
        })
    if not out:
        tail = f" ({last_err})" if last_err else ""
        return None, f"No GTA 6 video from the last {days} days could be verified{tail}"
    out.sort(key=lambda c: c["views"], reverse=True)
    return out, None


TRUSTED_CHANNEL_NAMES = ("rockstar games", "grand theft auto", "gta vi")


def allow_third_party_clips():
    """Republishing other creators' clips is a demonetisation risk, so it is opt-in."""
    return (os.getenv("ALLOW_THIRD_PARTY_CLIPS") or "").strip().lower() in ("1", "true", "yes", "on")


def _trusted_channel_ids():
    raw_ids = (os.getenv("GTA_TRUSTED_CHANNEL_IDS") or "").strip()
    return {p.strip() for p in raw_ids.split(",") if p.strip()}


def _is_trusted_source(cand):
    name = str(cand.get("channel") or "").strip().lower()
    if name and any(k in name for k in TRUSTED_CHANNEL_NAMES):
        return True
    cid = str(cand.get("channel_id") or "").strip()
    return bool(cid) and cid in _trusted_channel_ids()


def find_trending_gta(ch="gta6_central", days=3, max_candidates=6):
    """Most-watched GTA 6 upload from the last N days that is not already in the queue."""
    cache_key = (ch, int(days))
    hit = _TREND_CACHE.get(cache_key)
    if hit and time.time() - hit["at"] < 600:
        return hit["data"], None
    cands, err = _trend_candidates_api(ch, GTA_TREND_QUERY, days)
    if cands is None:
        cands2, err2 = _trend_candidates_ytdlp(GTA_TREND_QUERY, days)
        if cands2 is None:
            return None, f"{err} | {err2}"
        cands = cands2
    used = _already_used_ids(ch)
    cands = [c for c in (cands or []) if c.get("video_id") not in used]
    if cands and not allow_third_party_clips():
        trusted = [c for c in cands if _is_trusted_source(c)]
        if not trusted:
            return None, (
                "Nothing from a trusted GTA 6 source in the last %d days. Other creators' clips are "
                "excluded because YouTube's reused-content policy demonetises them, so this is off by "
                "default. Use 'Own GTA 6 Meme Edit' instead, or set ALLOW_THIRD_PARTY_CLIPS=1 to override."
                % days
            )
        cands = trusted
    cands = cands[:max_candidates]
    if not cands:
        return None, "No unused trending GTA 6 video found in that window."
    _TREND_CACHE[cache_key] = {"at": time.time(), "data": cands}
    return cands, None


def clip_trending(ch, cands, start_sec=0, end_sec=15, platforms=None, publish=False, max_tries=3, auto_window=12):
    """Clip the first working candidate from a trending list."""
    if not cands:
        return {"ok": False, "error": "No trending candidates."}
    tried = []
    for cand in cands[:max_tries]:
        title = _clean_trend_title(cand.get("title"))
        log(f"\U0001F525 Trending candidate for [{ch}]: {cand.get('video_id')} "
            f"{cand.get('views', 0):,} views - {title[:50]}")
        res = clip_to_queue(ch, cand["url"], start_sec, end_sec, title=title,
                            platforms=platforms, publish=publish, auto_window=auto_window)
        if res.get("ok"):
            res["source"] = cand
            log(f"\U0001F525 Trending clip {'published' if publish else 'queued'} for [{ch}] "
                f"from {cand['url']}")
            return res
        tried.append(f"{cand.get('video_id')}: {res.get('error')}")
    return {"ok": False, "error": " | ".join(tried)[:400]}


# ------------------------- Clip / queue helpers ---------------------------

def _slugify(text):
    s = re.sub(r"#\w+", "", str(text or "clip"))
    s = re.sub(r"[^\x20-\x7E]", "", s)
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()
    return (s[:48] or f"clip_{int(time.time())}")


def _append_queue_item(ch, item):
    queue = _load_queue_for(ch)
    item["order"] = len(queue) + 1
    queue.append(item)
    _save_queue_for(ch, queue)
    return item


def _media_duration(path):
    try:
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=60,
        )
        return float((res.stdout or "").strip())
    except Exception:
        return 0.0


def _audio_profile(path, timeout=300):
    """Per-frame RMS loudness (dBFS). Louder sections hold attention better in a Short."""
    try:
        res = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-af",
             "astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-",
             "-f", "null", "-"],
            capture_output=True, text=True, errors="replace", timeout=timeout,
        )
    except Exception:
        return []
    vals = []
    for line in (res.stdout or "").splitlines():
        if "RMS_level" in line and "=" in line:
            try:
                vals.append(float(line.rsplit("=", 1)[1]))
            except Exception:
                pass
    return vals


def _auto_clip_window(path, window_sec=12.0):
    """(start, end) of the loudest window, so clips open on action instead of a quiet intro."""
    dur = _media_duration(path)
    if not dur or dur < window_sec + 2:
        return None
    vals = _audio_profile(path)
    if len(vals) < 20:
        return None
    per_sec = len(vals) / dur
    wlen = max(8, int(window_sec * per_sec))
    if wlen >= len(vals):
        return None
    score = sum(vals[:wlen])
    best_score, best_i = score, 0
    for i in range(1, len(vals) - wlen):
        score += vals[i + wlen - 1] - vals[i - 1]
        if score > best_score:
            best_score, best_i = score, i
    start = max(0.0, best_i / per_sec - 0.4)
    end = min(dur, start + window_sec)
    if end - start < window_sec * 0.6:
        start = max(0.0, end - window_sec)
    return round(start, 2), round(end, 2)


def render_vertical_clip(url, start_sec, end_sec, reformat_mode="blur_bg", brand_gta=False, tag="", auto_window=0):
    """Download a YouTube segment and reformat it to a 1080x1920 Short."""
    ts = int(time.time())
    raw_video = TEMP_DIR / f"clip_raw_{ts}{tag}.mp4"
    trimmed = TEMP_DIR / f"clip_trim_{ts}{tag}.mp4"
    vertical = OUTPUT_DIR / f"yt_short_{ts}{tag}.mp4"
    try:
        dl = subprocess.run([
            "yt-dlp",
            "-f", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "--merge-output-format", "mp4",
            "-o", str(raw_video), "--no-playlist", *_ytdlp_cookie_args(url), url,
        ], capture_output=True, text=True)
        if not raw_video.exists() or raw_video.stat().st_size < 1000:
            raise RuntimeError(_ytdlp_error(dl, url))

        start_sec = max(0.0, float(start_sec or 0))
        end_sec = float(end_sec or 0)
        if auto_window:
            win = _auto_clip_window(raw_video, float(auto_window))
            if win:
                start_sec, end_sec = win
                log(f"🎯 Auto clip window: {start_sec:.1f}s-{end_sec:.1f}s (loudest {int(auto_window)}s)")
        # One pass: seek, reformat and encode in a single ffmpeg call.
        # The old route encoded the same clip twice (232 s for 15 s of 1080p60).
        # One pass with the same filter is 137 s.  The background blur now runs on
        # a 270x480 copy and is scaled back up: 84 s, and the frame looks the same.
        # Set CLIP_TWO_PASS=1 to get the old route back.
        seek = ["-ss", str(start_sec)]
        seek += (["-to", str(end_sec)] if end_sec > start_sec else ["-t", "59"])
        if os.environ.get("CLIP_TWO_PASS") == "1":
            trim = ["ffmpeg", "-y", *seek, "-i", str(raw_video),
                    "-c:v", "libx264", "-c:a", "aac", str(trimmed)]
            subprocess.run(trim, capture_output=True, check=True)
            source, seek = trimmed, []
        else:
            source = raw_video

        if reformat_mode == "crop":
            vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
            conv = ["ffmpeg", "-y", *seek, "-i", str(source), "-vf", vf, "-c:v", "libx264",
                    "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical)]
        else:
            fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                  "scale=270:480,boxblur=12:2,scale=1080:1920:flags=bilinear[bg];"
                  "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
            conv = ["ffmpeg", "-y", *seek, "-i", str(source), "-filter_complex", fc, "-c:v", "libx264",
                    "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical)]
        subprocess.run(conv, capture_output=True, check=True)

        if brand_gta:
            try:
                branded = OUTPUT_DIR / f"yt_short_{ts}{tag}_gta6.mp4"
                apply_gta6_logo_to_video(vertical, branded, is_vertical=True)
                if branded.exists() and branded.stat().st_size > 1000:
                    vertical = branded
            except Exception as e:
                log(f"⚠️ GTA logo overlay skipped: {e}")
        return vertical
    finally:
        for f in (raw_video, trimmed):
            try:
                f.unlink()
            except Exception:
                pass


def clip_to_queue(ch, url, start_sec=0, end_sec=15, title="", caption="", platforms=None, publish=False, context="", auto_window=0):
    """Render a YouTube clip and either queue it or publish it straight away."""
    mode = "clip"
    start_sec = float(start_sec or 0)
    end_sec = float(end_sec or 0)
    if end_sec <= start_sec:
        end_sec = start_sec + 15

    JOB_STATE["status"] = "running"
    JOB_STATE["progress_percent"] = 20
    JOB_STATE["current_action"] = f"Downloading clip for [{ch}]..."
    log(f"🎬 Clip job [{ch}] {url} ({start_sec}s–{end_sec}s)")
    try:
        rendered = render_vertical_clip(
            url, start_sec, end_sec, "blur_bg",
            brand_gta=(ch == "gta6_central"), tag=f"_{int(time.time())}",
            auto_window=auto_window,
        )
    except Exception as e:
        JOB_STATE["status"] = "idle"
        JOB_STATE["current_action"] = f"Clip failed: {e}"
        log(f"✗ Clip failed [{ch}]: {e}")
        return {"ok": False, "error": str(e)[:300]}

    slug = _slugify(title or f"clip_{int(time.time())}")
    thumb_dir = OUTPUT_DIR / "thumbnails"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    thumb = thumb_dir / f"{slug}_thumb.jpg"
    try:
        subprocess.run(["ffmpeg", "-y", "-ss", "1", "-i", str(rendered), "-frames:v", "1",
                        "-q:v", "2", str(thumb)], capture_output=True)
    except Exception:
        pass

    item = {
        "id": f"{ch}_{slug}",
        "slug": slug,
        "channel": ch,
        "title": title or "New Clip",
        "hook": (title or "NEW CLIP")[:40],
        "yt_title": title or "New Clip #Shorts",
        "description": caption or f"{title}\n\n#Shorts",
        "tags": ["Shorts", "Viral", "Trending"],
        "video_file": rendered.name,
        "video_path": str(rendered),
        "thumbnail_file": thumb.name if thumb.exists() else "",
        "thumbnail_path": str(thumb) if thumb.exists() else "",
        "status": "SCHEDULED" if not publish else "PUBLISHED",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "published_at": None,
        "live_urls": {"youtube": None, "facebook": None, "instagram": None, "telegram": None},
        "source_url": url,
    }
    item = _append_queue_item(ch, item)

    if publish:
        res = _publish_queue_item(ch, item["id"], platforms)
        JOB_STATE["status"] = "idle"
        JOB_STATE["progress_percent"] = 100
        JOB_STATE["current_action"] = f"Clip published for [{ch}]"
        return {"ok": True, "published": True, "item": item, "results": res}
    JOB_STATE["status"] = "idle"
    JOB_STATE["progress_percent"] = 100
    JOB_STATE["current_action"] = f"Clip added to queue for [{ch}]"
    log(f"✅ Clip queued for [{ch}]: {item['title']}")
    return {"ok": True, "queued": True, "item": item}


def _puzzle_items_for_type(ptype):
    try:
        from puzzle_injector import _collect_all_puzzles
        puzzles = _collect_all_puzzles()
    except Exception as e:
        log(f"⚠️ Puzzle catalog unavailable: {e}")
        return []
    spec = next((t for t in get_puzzle_types() if t.get("id") == ptype), {"match": [ptype]})
    keys = [k.lower() for k in (spec.get("match") or [ptype])]
    out = []
    for p in puzzles:
        blob = f"{p.get('id','')} {p.get('type','')} {p.get('title','')} {Path(str(p.get('file'))).name}".lower()
        if any(k in blob for k in keys):
            out.append(p)
    return out


def add_puzzles_to_queue(ch, ptype, count=1, publish=False, platforms=None):
    puzzles = _puzzle_items_for_type(ptype)
    if not puzzles:
        return {"ok": False, "error": f"No rendered puzzles available for type '{ptype}' yet."}
    queue = _load_queue_for(ch)
    existing = {it.get("id") for it in queue}
    added = []
    for p in puzzles:
        if len(added) >= count:
            break
        if p["id"] in existing:
            continue
        fp = Path(p["file"])
        if not fp.exists():
            continue
        title = p.get("title") or f"{ptype} puzzle"
        thumb_name = f"{p['id']}_clickbait.jpg"
        thumb_path = OUTPUT_DIR / "thumbnails" / thumb_name
        if not thumb_path.exists():
            try:
                from puzzle_injector import make_clickbait_thumbnail, CLICKBAIT_HOOKS, _pick_hook
                top_txt, bot_txt = _pick_hook(p["id"], p.get("type", ptype))
                make_clickbait_thumbnail(fp, thumb_path, top_txt, bot_txt)
            except Exception:
                pass
        item = {
            "id": p["id"],
            "slug": p["id"],
            "channel": ch,
            "title": title[:60],
            "hook": "99% FAIL THIS!",
            "yt_title": title,
            "description": f"{title}\n\nComment your answer below! 🧠🔥\n#Shorts #Puzzle #BrainTeaser",
            "tags": ["shorts", "puzzle", "brainteaser", "iqtest"],
            "video_file": fp.name,
            "video_path": str(fp),
            "thumbnail_file": thumb_name if thumb_path.exists() else "",
            "thumbnail_path": str(thumb_path) if thumb_path.exists() else "",
            "type": p.get("type", ptype),
            "is_image_only": fp.suffix.lower() in (".png", ".jpg", ".jpeg"),
            "status": "SCHEDULED",
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "published_at": None,
            "live_urls": {},
        }
        added.append(_append_queue_item(ch, item))
        existing.add(p["id"])
    if not added:
        return {"ok": False, "error": "Every puzzle of this type is already in the queue."}
    if publish:
        for it in added:
            _publish_queue_item(ch, it["id"], platforms)
    return {"ok": True, "added": len(added), "puzzle_type": ptype, "publish": bool(publish)}


def auto_topup(ch, force=False):
    """Keep at least 3 queued videos for every channel except mansi_wanders."""
    if ch == "mansi_wanders":
        return {"ok": True, "skipped": True, "reason": "Mansi Wanders is face-swap only"}
    queue = _load_queue_for(ch)
    pending = [it for it in queue if _is_unuploaded_item(it)]
    if len(pending) >= 3 and not force:
        return {"ok": True, "skipped": True, "queued": len(pending)}
    need = max(1, 3 - len(pending))
    profile = get_channel_profile(ch)
    if profile["mode"] == "clip":
        # Prefer a trending source video from the last 3 days, then fall back to own upload.
        trending, trend_err = find_trending_gta(ch, days=3)
        if trending:
            res = clip_trending(ch, trending, 0, 12, publish=False, max_tries=2)
            if res.get("ok"):
                return res
            log(f"\u26A0\uFE0F Trending top-up failed for [{ch}]: {res.get('error')}")
        else:
            log(f"\u26A0\uFE0F Trending top-up unavailable for [{ch}]: {trend_err}")
        latest, err = latest_channel_upload(ch, days=2)
        if not latest:
            return {"ok": False, "error": err or "No recent upload found"}
        res = clip_to_queue(
            ch, latest["url"], 0, 12,
            title=latest.get("title") or "Latest Highlights #Shorts",
            publish=False,
        )
        return res
    if profile["mode"] == "puzzle":
        ptype = (get_puzzle_types() or [{}])[0].get("id", "math")
        return add_puzzles_to_queue(ch, ptype, count=need, publish=False)
    ok = queue_batch_generation(ch, count=need)
    return {"ok": bool(ok), "generating": need, "channel": ch}


def _topup_loop():
    time.sleep(90)
    while True:
        try:
            for ch in get_available_channels():
                try:
                    auto_topup(ch)
                except Exception as e:
                    log(f"⚠️ Auto top-up [{ch}]: {e}")
        except Exception as e:
            log(f"⚠️ Auto top-up loop: {e}")
        time.sleep(1800)


# --------------------------- Studio API routes ----------------------------
@app.route("/api/channel/profile")
def api_channel_profile():
    ch = request.args.get("channel") or get_active_channel()
    return jsonify({"ok": True, "profile": get_channel_profile(ch)})


@app.route("/api/overview")
def api_overview():
    out = {}
    for ch in get_available_channels():
        queue = _load_queue_for(ch)
        pending = [it for it in queue if _is_unuploaded_item(it)]
        published = [it for it in queue if not _is_unuploaded_item(it)]
        unsynced = []
        for it in published:
            urls = it.get("live_urls") or {}
            if not (urls.get("youtube") and urls.get("facebook") and urls.get("instagram")):
                unsynced.append((it.get("yt_title") or it.get("title") or it.get("id") or "")[:70])
        label, accent = CHANNEL_DISPLAY.get(ch, (ch, "#9ca3af"))
        out[ch] = {
            "label": label,
            "accent": accent,
            "queued": len(pending),
            "published": len(published),
            "not_synced": len(unsynced),
            "queue_titles": [(it.get("yt_title") or it.get("title") or "")[:60] for it in pending[:3]],
            "unsynced_titles": unsynced[:5],
        }
    return jsonify({"ok": True, "channels": out, "drive": gdrive_status(), "drive_account": GDRIVE_ACCOUNT})


@app.route("/api/drive/status")
def api_drive_status():
    return jsonify({"ok": True, "drive": gdrive_status(force=True), "account": GDRIVE_ACCOUNT})


@app.route("/api/puzzle/types", methods=["GET", "POST"])
def api_puzzle_types():
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        label = (body.get("label") or "").strip()
        if not label:
            return jsonify({"ok": False, "error": "label required"}), 400
        types_list = get_puzzle_types()
        tid = _slugify(label)[:24] or f"type_{len(types_list)+1}"
        if any(t.get("id") == tid for t in types_list):
            return jsonify({"ok": False, "error": "That puzzle type already exists"}), 400
        match = body.get("match") or [tid]
        types_list.append({"id": tid, "label": label, "match": match})
        save_puzzle_types(types_list)
        return jsonify({"ok": True, "types": types_list})
    return jsonify({"ok": True, "types": get_puzzle_types()})


@app.route("/api/channel/action", methods=["POST"])
def api_channel_action():
    body = request.get_json(silent=True) or {}
    ch = body.get("channel") or get_active_channel()
    action = (body.get("action") or "").strip()
    platforms = body.get("platforms") or {"youtube": True, "facebook": True, "instagram": True, "telegram": True}

    if action == "topup":
        def _job():
            r = auto_topup(ch, force=bool(body.get("force")))
            log(f"[Top-up] {ch}: {r}")
        threading.Thread(target=_job, daemon=True).start()
        return jsonify({"ok": True, "message": f"Queue top-up started for {ch}."})

    if action == "own_generate_queue":
        ok = queue_batch_generation(ch, count=1)
        if not ok:
            return jsonify({"ok": False, "error": "A generation batch is already running."}), 409
        return jsonify({"ok": True, "message": f"🎬 Building one own-footage edit for {ch} - it will appear in the queue."})

    if action in ("trend_queue", "trend_publish"):
        if ch != "gta6_central":
            return jsonify({"ok": False, "error": "Auto trending is only available for GTA 6 Central."}), 400
        days = max(1, min(14, int(body.get("days") or 3)))
        cands, err = find_trending_gta(ch, days=days)
        if not cands:
            return jsonify({"ok": False, "error": err or "No trending GTA 6 video found."}), 400
        best = cands[0]
        start_sec = body.get("start_sec", 0)
        end_sec = body.get("end_sec", 15)

        def _trend_job():
            res = clip_trending(ch, cands, start_sec, end_sec, platforms=platforms,
                                publish=(action == "trend_publish"))
            if res.get("ok"):
                log(f"\u2705 Trending job done for [{ch}]")
            else:
                log(f"\u2717 Trending job failed for [{ch}]: {res.get('error')}")

        threading.Thread(target=_trend_job, daemon=True).start()
        try:
            views_txt = f"{int(best.get('views') or 0):,} views"
        except Exception:
            views_txt = "trending"
        return jsonify({
            "ok": True,
            "message": f"\U0001F525 Found {best.get('title', '')[:55]} ({views_txt}) - cutting clip now.",
            "source": best,
            "candidates": len(cands),
        })

    if action in ("trend_preview",):
        if ch != "gta6_central":
            return jsonify({"ok": False, "error": "Auto trending is only available for GTA 6 Central."}), 400
        days = max(1, min(14, int(body.get("days") or 3)))
        cands, err = find_trending_gta(ch, days=days)
        if not cands:
            return jsonify({"ok": False, "error": err or "No trending GTA 6 video found."}), 400
        return jsonify({"ok": True, "candidates": cands})

    if action in ("clip_queue", "clip_publish"):
        url = (body.get("url") or "").strip()
        if not url:
            return jsonify({"ok": False, "error": "Paste a YouTube link first."}), 400

        def _job():
            clip_to_queue(
                ch, url,
                body.get("start_sec", 0), body.get("end_sec", 15),
                title=(body.get("title") or "").strip(),
                caption=(body.get("caption") or "").strip(),
                platforms=platforms,
                publish=(action == "clip_publish"),
            )
        threading.Thread(target=_job, daemon=True).start()
        return jsonify({"ok": True, "message": "Clip job started — check the console."})

    if action in ("generate_queue", "generate_publish"):
        count = max(1, min(10, int(body.get("count") or 1)))
        set_active_channel(ch)
        if action == "generate_queue":
            ok = queue_batch_generation(ch, count=count)
            msg = f"Generating {count} videos into the queue for {ch}."
        else:
            if JOB_STATE["status"] == "running":
                return jsonify({"ok": False, "error": "A production job is already running."}), 409
            threading.Thread(target=run_batch_job, args=(count,), daemon=True).start()
            msg = f"Generating and publishing {count} videos for {ch}."
        return jsonify({"ok": bool(ok if action == "generate_queue" else True), "message": msg})

    if action in ("puzzle_queue", "puzzle_publish"):
        ptype = (body.get("puzzle_type") or "").strip()
        if not ptype:
            return jsonify({"ok": False, "error": "Select a puzzle type."}), 400
        count = max(1, min(10, int(body.get("count") or 1)))
        res = add_puzzles_to_queue(ch, ptype, count=count, publish=(action == "puzzle_publish"), platforms=platforms)
        return jsonify(res)

    return jsonify({"ok": False, "error": f"Unknown action: {action}"}), 400

# =========================================================================
# BACKGROUND WORKERS
# =========================================================================

# --- 1. Batch AI Video Generation ---
def run_batch_job(num_videos=3):
    JOB_STATE["status"] = "running"
    JOB_STATE["progress_percent"] = 5
    ch_name = get_active_channel()
    ch_dir = get_channel_dir(ch_name)
    
    log(f"🚀 Starting batch production of {num_videos} videos for Channel: [{ch_name}]")
    
    catalog_path = ch_dir / "topics_catalog.json"
    if not catalog_path.exists():
        catalog_path = BASE_DIR / "topics_catalog.json"
    
    if not catalog_path.exists():
        log("✗ topics_catalog.json not found!")
        JOB_STATE["status"] = "idle"
        JOB_STATE["current_action"] = "Error: topics catalog missing"
        return
    
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"✗ Failed to read catalog: {e}")
        JOB_STATE["status"] = "idle"
        return

    cursor_file = ch_dir / "queue_cursor.json"
    idx = 0
    if cursor_file.exists():
        try:
            idx = json.loads(cursor_file.read_text(encoding="utf-8")).get("current_index", 0)
        except Exception:
            idx = 0

    pipeline = get_channel_pipeline(ch_name)

    for i in range(1, num_videos + 1):
        topic = catalog[idx % len(catalog)]
        step_base = int(((i - 1) / num_videos) * 90) + 5
        JOB_STATE["progress_percent"] = step_base
        JOB_STATE["current_action"] = f"Producing Video {i}/{num_videos}: {topic['title']}"
        log(f"--- [Video {i}/{num_videos}] Topic: {topic['title']} ---")

        try:
            master = pipeline.produce_and_publish_topic(topic)
            idx += 1
            with open(cursor_file, "w", encoding="utf-8") as f:
                json.dump({"current_index": idx, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ")}, f, indent=2)
            log(f"✅ Video {i} Published to YouTube, FB, IG & Telegram! ({master.name})")
        except Exception as e:
            log(f"⚠️ Error on video {i}: {e}")

        if i < num_videos:
            log("⏳ Cooling down 30s before next video...")
            time.sleep(30)

    JOB_STATE["status"] = "idle"
    JOB_STATE["progress_percent"] = 100
    JOB_STATE["current_action"] = f"Finished publishing {num_videos} videos!"
    JOB_STATE["last_run"] = time.strftime("%Y-%m-%d %H:%M:%S")
    log("🎉 Batch production complete!")


# --- 2. YouTube Video Link to Viral Short / Post ---
def _meta_publish_blocked(platforms: dict, channel: str = "") -> str:
    """'' when this publish may use Facebook/Instagram now, else one short line.

    Same rule as the autopilot run (preflight.meta_readiness), so a dead token
    cannot write failure records from a hub publish route either. It only speaks
    up when the publish would actually touch Facebook or Instagram.
    """
    if not any((platforms or {}).get(p) for p in ("facebook", "instagram")):
        return ""
    ok, line = meta_readiness([channel] if channel else None)
    if ok:
        return ""
    log(f"⛔ Meta preflight: {line}")
    return line


def _job_stop(blocked: str, with_last_run: bool = False) -> None:
    """Put a background job back to idle, with the reason on screen."""
    JOB_STATE["status"] = "idle"
    JOB_STATE["current_action"] = f"Stopped: {blocked}"
    if with_last_run:
        JOB_STATE["last_run"] = time.strftime("%Y-%m-%d %H:%M:%S")


def run_youtube_post_job(url, start_sec, end_sec, title, caption, tags, reformat_mode, platforms):
    JOB_STATE["status"] = "running"
    JOB_STATE["progress_percent"] = 10
    ch_name = get_active_channel()
    pipeline = get_channel_pipeline(ch_name)

    # Stop before the download when Meta cannot take this post.
    blocked = _meta_publish_blocked(platforms, ch_name)
    if blocked:
        _job_stop(blocked)
        return
    
    log(f"🔗 Processing YouTube Link for [{ch_name}]: {url}")
    JOB_STATE["current_action"] = "Downloading YouTube video..."

    ts = int(time.time())
    raw_video = TEMP_DIR / f"yt_raw_{ts}.mp4"
    trimmed_video = TEMP_DIR / f"yt_trimmed_{ts}.mp4"
    vertical_video = OUTPUT_DIR / f"yt_short_{ts}.mp4"

    try:
        # Step 1: Download video via yt-dlp
        log("📥 Downloading video stream via yt-dlp...")
        JOB_STATE["progress_percent"] = 25
        dl_cmd = [
            "yt-dlp",
            "-f", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "--merge-output-format", "mp4",
            "-o", str(raw_video),
            "--no-playlist",
            *_ytdlp_cookie_args(url),
            url
        ]
        res = subprocess.run(dl_cmd, capture_output=True, text=True)
        if not raw_video.exists() or raw_video.stat().st_size < 1000:
            log(f"✗ {_ytdlp_error(res, url)}")
            JOB_STATE["status"] = "idle"
            JOB_STATE["current_action"] = "Download failed"
            return

        log("✅ Video downloaded successfully.")
        JOB_STATE["progress_percent"] = 50

        # Step 2: Trim segment
        JOB_STATE["current_action"] = "Trimming video segment..."
        start_sec = max(0, float(start_sec or 0))
        end_sec = float(end_sec or 0)
        
        trim_args = ["ffmpeg", "-y", "-ss", str(start_sec)]
        if end_sec > start_sec:
            trim_args.extend(["-to", str(end_sec)])
        else:
            trim_args.extend(["-t", "59"])  # Default max 59s for Shorts
        trim_args.extend(["-i", str(raw_video), "-c:v", "libx264", "-c:a", "aac", str(trimmed_video)])
        
        subprocess.run(trim_args, capture_output=True, check=True)
        log("✅ Video segment trimmed.")
        JOB_STATE["progress_percent"] = 65

        # Step 3: Reformat to 9:16 vertical (1080x1920)
        JOB_STATE["current_action"] = "Reformatting to 9:16 Vertical Short..."
        if reformat_mode == "crop":
            # Smart center-crop to 9:16
            vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
            conv_cmd = ["ffmpeg", "-y", "-i", str(trimmed_video), "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical_video)]
        else:
            # Blurred background + sharp centered video (viral Shorts standard)
            fc = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg];[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
            conv_cmd = ["ffmpeg", "-y", "-i", str(trimmed_video), "-filter_complex", fc, "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-c:a", "aac", str(vertical_video)]

        subprocess.run(conv_cmd, capture_output=True, check=True)
        log(f"✅ Vertical 9:16 video rendered: {vertical_video.name}")
        JOB_STATE["progress_percent"] = 80

        # Step 3.5: Auto-brand with official GTA 6 logo in lower-left corner
        should_brand_gta = (ch_name == "gta6_central") or ("gta" in ch_name.lower()) or ("gta" in title.lower())
        if should_brand_gta:
            try:
                log("🎮 Auto-branding: Stamping official GTA 6 logo in lower-left corner...")
                branded_video = OUTPUT_DIR / f"yt_short_{ts}_gta6_branded.mp4"
                apply_gta6_logo_to_video(vertical_video, branded_video, is_vertical=True)
                if branded_video.exists() and branded_video.stat().st_size > 1000:
                    vertical_video = branded_video
                    log("✅ GTA 6 logo watermark applied in lower-left corner!")
            except Exception as e:
                log(f"⚠️ GTA logo overlay skipped: {e}")

        # Step 4: Multi-platform Publishing
        JOB_STATE["current_action"] = "Publishing to enabled platforms..."
        log(f"🚀 Publishing to selected platforms: {platforms}")
        res = pipeline.publish_video(vertical_video, title, caption, tags, platforms=platforms)
        
        log(f"🎉 Complete! Published results: {res}")
        JOB_STATE["progress_percent"] = 100
        JOB_STATE["current_action"] = "YouTube Short Published successfully!"
    except Exception as e:
        log(f"⚠️ Error processing YouTube video: {e}")
        JOB_STATE["current_action"] = f"Error: {e}"
    finally:
        # Clean temp files
        for f in [raw_video, trimmed_video]:
            if f.exists():
                try: f.unlink()
                except: pass
        JOB_STATE["status"] = "idle"
        JOB_STATE["last_run"] = time.strftime("%Y-%m-%d %H:%M:%S")


def _load_channel_env_dict(ch_name):
    env_data = {}
    for p in [BASE_DIR / ".env", get_channel_dir(ch_name) / ".env"]:
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    env_data[k.strip()] = v.strip().strip('"').strip("'")
    return env_data

def generate_ai_post_metadata(context_text, ch_name=None, is_video=True):
    if ch_name is None:
        ch_name = get_active_channel()
    env_data = _load_channel_env_dict(ch_name)
    ch_dir = get_channel_dir(ch_name)
    branding = {}
    if (ch_dir / "branding.json").exists():
        try:
            branding = json.loads((ch_dir / "branding.json").read_text(encoding="utf-8"))
        except Exception:
            pass

    channel_display = branding.get("full_title") or env_data.get("CHANNEL_NAME") or ch_name
    handle = branding.get("handle") or env_data.get("CHANNEL_HANDLE") or ""
    tagline = branding.get("tagline", "")
    base_hashtags = " ".join(branding.get("hashtags", []))
    target_kw = env_data.get("TARGET_KEYWORDS", "")
    api_key = env_data.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY", "")

    media_kind = "short vertical video (YouTube Shorts / Reels)" if is_video else "travel/lifestyle photo post (Instagram / Facebook / YouTube Short)"
    prompt = f"""You are a viral social media strategist using the social-captions v2.0.0 playbook for "{channel_display}" ({handle}).
Brand tagline: {tagline}
Core keywords: {target_kw}
Brand hashtags: {base_hashtags}

The creator uploaded a {media_kind} with this context:
\"\"\"{context_text}\"\"\"

Follow these STRICT platform rules:
- YouTube Shorts `title`: <= 70 chars, search keyword first + curiosity gap.
- YouTube `caption` (description): 150-300 chars, front-load hook in first 100 chars, value/story + Subscribe CTA + 3-5 niche hashtags.
- Instagram Reels `ig_caption`: 80-200 chars, scroll-stopping hook in first 125 chars, DM-share or Save CTA ("Save this..." / "Send to a friend..."), 3-5 niche hashtags (NEVER #fyp, #viral, #Shorts, #instagood).
- Facebook Reels `fb_caption`: conversational hook + micro-decision/question CTA, ZERO engagement bait ("Like if you agree" / "Tag 3 friends"), NEVER #Shorts.
- `subtitle`: short punchy 1-2 line on-screen hook <= 85 chars.
- `tags`: 12-15 SEO keywords without #.

Return STRICT JSON ONLY (no markdown fences):
{{
  "title": "...",
  "subtitle": "...",
  "caption": "...",
  "ig_caption": "...",
  "fb_caption": "...",
  "tags": ["kw1", "kw2"]
}}"""

    if api_key:
        for model in ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash-lite", "gemini-3.8-flash"]:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                r = requests.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"}
                    },
                    timeout=15
                )
                if r.status_code == 200:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    txt = txt.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                    parsed = json.loads(txt)
                    cap = str(parsed.get("caption", "")).strip()
                    return {
                        "title": str(parsed.get("title", "")).strip()[:100],
                        "subtitle": str(parsed.get("subtitle", "")).strip()[:120],
                        "caption": cap,
                        "ig_caption": str(parsed.get("ig_caption", cap)).strip(),
                        "fb_caption": str(parsed.get("fb_caption", cap)).strip(),
                        "tags": [str(t).strip().lstrip("#") for t in parsed.get("tags", []) if str(t).strip()]
                    }
            except Exception as e:
                log(f"⚠️ Gemini ({model}) metadata error: {e}")

    # Clean fallback if API key missing/unavailable
    clean_ctx = (context_text or "New Post").strip()
    title = clean_ctx[:60] + (" #Shorts" if is_video else "")
    subtitle = clean_ctx[:80]
    caption = f"{clean_ctx}\n\nWhich look or moment is your favorite? Comment below!\n\n{base_hashtags}".strip()
    tags = [t.strip() for t in target_kw.split(",") if t.strip()] or ["MansiWanders", "Travel", "Reels", "Shorts"]
    return {"title": title, "subtitle": subtitle, "caption": caption, "ig_caption": caption, "fb_caption": caption, "tags": tags}

def _escape_drawtext(text):
    import re as _re
    ascii_only = _re.sub(r"[^\x20-\x7E]+", " ", text).strip()
    return (
        ascii_only.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "")
        .replace("%", "\\%")
        .replace("\n", " ")
    )

def burn_subtitle_on_video(src_path: Path, dst_path: Path, subtitle_text: str):
    esc = _escape_drawtext(subtitle_text.strip())
    if not esc:
        return src_path
    vf = (
        f"drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='{esc}':fontsize=42:fontcolor=white:borderw=4:bordercolor=black:"
        f"box=1:boxcolor=black@0.55:boxborderw=14:x=(w-text_w)/2:y=h-260"
    )
    cmd = [
        "ffmpeg", "-y", "-i", str(src_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-c:a", "copy",
        str(dst_path)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst_path

def photo_to_short_video(photo_path: Path, dst_path: Path, subtitle_text: str = "", duration: int = 6):
    fps = 30
    frames = duration * fps
    vf_parts = [
        f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        f"zoompan=z='min(zoom+0.0012,1.15)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps}"
    ]
    if subtitle_text.strip():
        esc = _escape_drawtext(subtitle_text.strip())
        if esc:
            vf_parts.append(
                f"drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='{esc}':fontsize=42:fontcolor=white:borderw=4:bordercolor=black:"
                f"box=1:boxcolor=black@0.55:boxborderw=14:x=(w-text_w)/2:y=h-260"
            )
    vf = ",".join(vf_parts)
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(photo_path),
        "-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t", str(duration),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        str(dst_path)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst_path

FACE_SWAPPER_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\face-swapper")

def render_3d_neon_backdrop(word: str, out_png: Path):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    W, H = 1080, 1920
    clean_word = (word or "MANSI").strip().upper()[:14] or "MANSI"
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    font_path = r"C:\Windows\Fonts\impact.ttf"
    if not Path(font_path).exists():
        font_path = r"C:\Windows\Fonts\arialbd.ttf"

    font_size = 240
    font = ImageFont.truetype(font_path, font_size)
    tmp_d = ImageDraw.Draw(img)
    while font_size > 80:
        font = ImageFont.truetype(font_path, font_size)
        bb = tmp_d.textbbox((0, 0), clean_word, font=font)
        if (bb[2] - bb[0]) <= 940:
            break
        font_size -= 14

    cx, cy = W // 2, int(H * 0.44)
    # 3D extrusion depth shadow
    ext_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ed = ImageDraw.Draw(ext_layer)
    for step in range(18, 0, -1):
        col = (110, 12, 75, 220) if step > 4 else (210, 25, 130, 240)
        ed.text((cx + step, cy + step), clean_word, font=font, fill=col, anchor="mm")
    img = Image.alpha_composite(img, ext_layer)

    # Outer & inner neon pink/magenta glow
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    gd.text((cx, cy), clean_word, font=font, fill=(255, 35, 155, 255), stroke_width=14, stroke_fill=(255, 20, 140, 255), anchor="mm")
    glow_big = glow_layer.filter(ImageFilter.GaussianBlur(36))
    glow_mid = glow_layer.filter(ImageFilter.GaussianBlur(12))
    img = Image.alpha_composite(img, glow_big)
    img = Image.alpha_composite(img, glow_mid)

    # Crisp bright white-pink neon tube core
    core = ImageDraw.Draw(img)
    core.text((cx, cy), clean_word, font=font, fill=(255, 235, 248, 255), stroke_width=3, stroke_fill=(255, 95, 190, 255), anchor="mm")
    img.convert("RGB").save(str(out_png))
    return out_png


def run_mansi_faceswap_job(video_path, video_url, mode, neon_word, context, title, caption, tags, platforms, destination="publish"):
    JOB_STATE["status"] = "running"
    JOB_STATE["progress_percent"] = 5
    JOB_STATE["current_action"] = "Preparing Mansi Wanders Face-Swap pipeline..."
    work_dir = UPLOADS_DIR / f"mansi_{int(time.time())}"
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Acquire video (uploaded file OR yt-dlp URL download)
        src_video = Path(video_path) if video_path else None
        if (not src_video or not src_video.exists()) and video_url:
            log(f"📥 Downloading video from URL via yt-dlp: {video_url}")
            JOB_STATE["current_action"] = "Downloading video from link..."
            dl_out = work_dir / "source_dl.mp4"
            dl_cmd = [
                "yt-dlp",
                *_ytdlp_cookie_args(video_url),
                "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "--merge-output-format", "mp4",
                "-o", str(dl_out),
                video_url
            ]
            dl_res = subprocess.run(dl_cmd, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace")
            if dl_res.returncode != 0:
                raise RuntimeError(_ytdlp_error(dl_res, video_url))
            if not dl_out.exists():
                found = sorted(work_dir.glob("source_dl*"))
                if not found:
                    raise RuntimeError("Download finished but no MP4 was written.")
                dl_out = found[0]
            src_video = dl_out
            JOB_STATE["progress_percent"] = 20
            log(f"Downloaded source clip: {dl_out.name}")

        if not src_video or not src_video.exists():
            raise FileNotFoundError("No input video file or downloadable URL found.")

        # 2. Generate AI metadata for mansi_wanders if title/caption missing
        ig_caption = None
        fb_caption = None
        if not title or not caption:
            log("✨ Generating platform-native AI title, IG/FB/YT captions & keywords (social-captions)...")
            meta = generate_ai_post_metadata(context or neon_word or "Mansi Wanders new look", ch_name="mansi_wanders", is_video=True)
            title = title or meta["title"]
            caption = caption or meta["caption"]
            ig_caption = meta.get("ig_caption") or caption
            fb_caption = meta.get("fb_caption") or caption
            if not tags or tags == ["Viral", "Trending"]:
                tags = meta["tags"]
            if not neon_word:
                words = [w for w in (meta.get("subtitle") or title).replace("#Shorts", "").split() if w.isalpha() and len(w) >= 4]
                neon_word = words[0].upper() if words else "MANSI"

        final_mp4 = src_video
        if mode != "direct_post":
            # 3. Run Face Swap (swap_face.py) for face_only or neon_black
            source_face = FACE_SWAPPER_DIR / "mansi_source_face.jpg"
            inswapper_model = FACE_SWAPPER_DIR / "inswapper_128.onnx"
            swapped_mp4 = work_dir / "01_swapped.mp4"
            log(f"🎭 Running Face Swap ({mode}) on {src_video.name}...")
            JOB_STATE["current_action"] = "Swapping Mansi's face onto video..."
            JOB_STATE["progress_percent"] = 35
            subprocess.run([
                sys.executable, str(FACE_SWAPPER_DIR / "swap_face.py"),
                "--source", str(source_face),
                "--target", str(src_video),
                "--model", str(inswapper_model),
                "--output", str(swapped_mp4)
            ], check=True)
            final_mp4 = swapped_mp4

            if mode == "neon_black":
                # 4a. Pure #000000 black background via RVM
                black_mp4 = work_dir / "02_black_bg.mp4"
                rvm_model = FACE_SWAPPER_DIR / "rvm_mobilenetv3_fp32.onnx"
                log("🖤 Removing background -> pure #000000 black...")
                JOB_STATE["current_action"] = "Creating pure black background..."
                JOB_STATE["progress_percent"] = 60
                subprocess.run([
                    sys.executable, str(FACE_SWAPPER_DIR / "render_option2_final.py"),
                    "--input", str(swapped_mp4),
                    "--model", str(rvm_model),
                    "--bg-dim", "0.0",
                    "--downsample", "0.5",
                    "--output", str(black_mp4)
                ], check=True)

                # 4b. 3D Neon title behind Mansi
                neon_png = work_dir / "neon_bg.png"
                render_3d_neon_backdrop(neon_word or "MANSI", neon_png)
                neon_mp4 = work_dir / "03_neon_final.mp4"
                log(f"💡 Compositing 3D neon '{neon_word}' behind Mansi...")
                JOB_STATE["current_action"] = f"Compositing 3D neon '{neon_word}' behind person..."
                JOB_STATE["progress_percent"] = 78
                subprocess.run([
                    sys.executable, str(FACE_SWAPPER_DIR / "neon_behind.py"),
                    "--input", str(black_mp4),
                    "--neon", str(neon_png),
                    "--output", str(neon_mp4)
                ], check=True)
                final_mp4 = neon_mp4
        else:
            log(f"📤 Direct Post mode (no face swap): {src_video.name}")

        if destination == "queue":
            slug = _slugify(title or f"mansi_{int(time.time())}")
            queued_mp4 = OUTPUT_DIR / f"mansi_{slug}.mp4"
            try:
                if Path(final_mp4).resolve() != queued_mp4.resolve():
                    shutil.copy2(final_mp4, queued_mp4)
            except Exception:
                shutil.copy2(final_mp4, queued_mp4)
            thumb_dir = OUTPUT_DIR / "thumbnails"
            thumb_dir.mkdir(parents=True, exist_ok=True)
            thumb = thumb_dir / f"mansi_{slug}_thumb.jpg"
            if not thumb.exists():
                subprocess.run(["ffmpeg", "-y", "-ss", "1", "-i", str(queued_mp4),
                                "-frames:v", "1", "-q:v", "2", str(thumb)], capture_output=True)
            mode_label = "direct" if mode == "direct_post" else ("face+bg" if mode == "neon_black" else "face")
            _append_queue_item("mansi_wanders", {
                "id": f"mansi_{slug}",
                "slug": slug,
                "channel": "mansi_wanders",
                "title": title or "Mansi Wanders",
                "hook": (neon_word or title or "MANSI")[:40],
                "yt_title": title or "Mansi Wanders #Shorts",
                "description": caption or "",
                "tags": tags or [],
                "ig_caption": ig_caption or caption,
                "fb_caption": fb_caption or caption,
                "video_file": queued_mp4.name,
                "video_path": str(queued_mp4),
                "thumbnail_file": thumb.name if thumb.exists() else "",
                "thumbnail_path": str(thumb) if thumb.exists() else "",
                "status": "SCHEDULED",
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "published_at": None,
                "live_urls": {},
                "face_mode": mode_label,
            })
            log(f"✅ Mansi {mode_label} video added to queue: {queued_mp4.name}")
            JOB_STATE["status"] = "idle"
            JOB_STATE["progress_percent"] = 100
            JOB_STATE["current_action"] = "Mansi video added to queue"
            return

        # 5. Publish to ALL 3 Mansi Wanders platforms (+ Telegram) with unified thumbnail!
        JOB_STATE["current_action"] = "Publishing to Mansi Wanders (YT, FB, IG, TG)..."
        JOB_STATE["progress_percent"] = 90
        pipeline = get_channel_pipeline("mansi_wanders")
        res = pipeline.publish_video(
            final_mp4, title, caption, tags,
            platforms=platforms, made_for_kids=False,
            ig_caption=ig_caption, fb_caption=fb_caption
        )
        log(f"🎉 Mansi Wanders Face-Swap published! Results: {res}")
        drive_after_publish("mansi_wanders", {"id": None, "title": title, "video_path": str(final_mp4)})
        JOB_STATE["progress_percent"] = 100
        JOB_STATE["current_action"] = "Mansi Wanders Video Published!"
    except Exception as e:
        log(f"⚠️ Mansi Face-Swap error: {e}")
        JOB_STATE["current_action"] = f"Error: {e}"
    finally:
        JOB_STATE["status"] = "idle"
        JOB_STATE["last_run"] = time.strftime("%Y-%m-%d %H:%M:%S")


# --- 3. Direct Media Publisher (Image or Video) ---
def run_direct_media_job(media_path, title, caption, tags, platforms, is_video, subtitle="", burn_subtitle=False, context=""):
    JOB_STATE["status"] = "running"
    JOB_STATE["progress_percent"] = 20
    ch_name = get_active_channel()
    pipeline = get_channel_pipeline(ch_name)

    # Stop before branding and transcoding when Meta cannot take this post.
    blocked = _meta_publish_blocked(platforms, ch_name)
    if blocked:
        _job_stop(blocked, with_last_run=True)
        return
    media_path = Path(media_path)
    
    log(f"📤 Direct Media Publish for [{ch_name}]: {media_path.name}")
    JOB_STATE["current_action"] = f"Publishing {'Video' if is_video else 'Image'} to selected platforms..."

    try:
        if context and (not title or not caption):
            log("✨ Auto-generating AI title, subtitle, caption & keywords from context...")
            meta = generate_ai_post_metadata(context, ch_name=ch_name, is_video=is_video)
            title = title or meta["title"]
            subtitle = subtitle or meta["subtitle"]
            caption = caption or meta["caption"]
            if not tags or tags == ["Viral", "Trending"]:
                tags = meta["tags"]

        # Auto-brand with official GTA 6 logo in lower-left corner
        should_brand_gta = (ch_name == "gta6_central") or ("gta" in ch_name.lower()) or ("gta" in title.lower()) or ("gta" in media_path.name.lower())
        if should_brand_gta:
            try:
                log("🎮 Auto-branding: Stamping official GTA 6 logo in lower-left corner...")
                if is_video:
                    branded_media = UPLOADS_DIR / f"{media_path.stem}_gta6_branded.mp4"
                    apply_gta6_logo_to_video(media_path, branded_media)
                    if branded_media.exists() and branded_media.stat().st_size > 1000:
                        media_path = branded_media
                        log("✅ GTA 6 logo watermark applied in lower-left corner!")
                else:
                    branded_media = UPLOADS_DIR / f"{media_path.stem}_gta6_branded{media_path.suffix}"
                    apply_gta6_logo_to_image(media_path, branded_media)
                    if branded_media.exists():
                        media_path = branded_media
                        log("✅ GTA 6 logo watermark applied in lower-left corner!")
            except Exception as e:
                log(f"⚠️ GTA logo overlay skipped: {e}")

        if is_video:
            if burn_subtitle and subtitle.strip():
                try:
                    sub_out = UPLOADS_DIR / f"{media_path.stem}_sub.mp4"
                    burn_subtitle_on_video(media_path, sub_out, subtitle)
                    if sub_out.exists() and sub_out.stat().st_size > 1000:
                        media_path = sub_out
                        log(f"📝 Burned subtitle onto video: {subtitle}")
                except Exception as e:
                    log(f"⚠️ Subtitle burn skipped: {e}")
            res = pipeline.publish_video(media_path, title, caption, tags, platforms=platforms)
        else:
            photo_plats = {k: v for k, v in platforms.items() if k != "youtube"}
            res = pipeline.publish_photo(media_path, caption, tags, platforms=photo_plats)
            if platforms.get("youtube", False):
                try:
                    log("🎬 Converting photo into 6s 9:16 YouTube Short with Ken Burns zoom...")
                    yt_short = UPLOADS_DIR / f"{media_path.stem}_yt_short.mp4"
                    photo_to_short_video(media_path, yt_short, subtitle_text=subtitle if burn_subtitle else "")
                    if yt_short.exists() and yt_short.stat().st_size > 1000:
                        yt_res = pipeline.publish_video(
                            yt_short, title, caption, tags,
                            platforms={"youtube": True, "facebook": False, "instagram": False, "telegram": False}
                        )
                        res["youtube"] = yt_res.get("youtube")
                except Exception as e:
                    log(f"⚠️ Photo-to-YouTube-Short error: {e}")
        
        log(f"🎉 Direct publish complete! Results: {res}")
        drive_after_publish(ch_name, {"id": None, "title": title, "video_path": str(media_path)})
        JOB_STATE["progress_percent"] = 100
        JOB_STATE["current_action"] = "Direct Post Published Successfully!"
    except Exception as e:
        log(f"⚠️ Error during direct publish: {e}")
        JOB_STATE["current_action"] = f"Error: {e}"
    finally:
        JOB_STATE["status"] = "idle"
        JOB_STATE["last_run"] = time.strftime("%Y-%m-%d %H:%M:%S")


# =========================================================================
# FLASK API ROUTES
# =========================================================================
@app.route("/api/activity", methods=["GET", "POST"])
def api_activity():
    """Activity log: POST records a client event, GET returns lines after ?after=seq."""
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        msg = (data.get("msg") or "").strip()
        if not msg:
            return jsonify({"ok": False, "error": "msg required"}), 400
        level = (data.get("level") or "info").strip()[:12]
        entry = activity(msg[:400], level, "ui")
        return jsonify({"ok": True, "seq": entry["seq"]})

    after = request.args.get("after", type=int) or 0
    items = [e for e in list(ACTIVITY["items"]) if e["seq"] > after]
    return jsonify({"ok": True, "seq": ACTIVITY["seq"], "items": items[-250:]})


@app.route("/api/status")
def api_status():
    ch_name = get_active_channel()
    ch_dir = get_channel_dir(ch_name)
    
    # Read catalog
    catalog_path = ch_dir / "topics_catalog.json"
    if not catalog_path.exists():
        catalog_path = BASE_DIR / "topics_catalog.json"
    cat_len = 0
    if catalog_path.exists():
        try:
            cat_len = len(json.loads(catalog_path.read_text(encoding="utf-8")))
        except Exception:
            pass

    # Read cursor
    cursor_file = ch_dir / "queue_cursor.json"
    curr_idx = 0
    if cursor_file.exists():
        try:
            curr_idx = json.loads(cursor_file.read_text(encoding="utf-8")).get("current_index", 0)
        except Exception:
            pass

    # Read published db
    db = []
    if DB_FILE.exists():
        try:
            db = json.loads(DB_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    # Credential checks
    pipeline = get_channel_pipeline(ch_name)
    token_file = (ch_dir / "token.json") if (ch_dir / "token.json").exists() else (BASE_DIR / "token.json")

    creds = {
        "replicate": bool(pipeline.replicate_token),
        "youtube": token_file.exists(),
        "facebook": bool(pipeline.fb_page_id and pipeline.meta_token),
        "meta": bool(pipeline.meta_token),
        "telegram": bool(pipeline.telegram_bot_token and pipeline.telegram_chat_id)
    }

    return jsonify({
        "channel": ch_name,
        "channel_name": pipeline.channel_name,
        "available_channels": get_available_channels(),
        "queue_index": curr_idx,
        "queue_total": cat_len,
        "job": JOB_STATE,
        "creds": creds,
        "published_recent": db[-12:] if db else []
    })

@app.route("/api/channels/select", methods=["POST"])
def api_select_channel():
    data = request.json or {}
    ch = data.get("channel")
    if ch and (CHANNELS_DIR / ch).exists():
        set_active_channel(ch)
        log(f"Switched active channel to: [{ch}]")
        return jsonify({"ok": True, "active": ch})
    return jsonify({"ok": False, "error": "Invalid channel"}), 400

@app.route("/api/channels/create", methods=["POST"])
def api_create_channel():
    data = request.json or {}
    raw_name = data.get("name", "").strip().lower().replace(" ", "_")
    if not raw_name:
        return jsonify({"ok": False, "error": "Name required"}), 400
    
    new_dir = CHANNELS_DIR / raw_name
    if new_dir.exists():
        return jsonify({"ok": False, "error": "Channel already exists"}), 400
    
    template_dir = CHANNELS_DIR / "_template"
    if template_dir.exists():
        shutil.copytree(template_dir, new_dir)
    else:
        new_dir.mkdir(parents=True, exist_ok=True)
    
    # Copy base configs if missing
    for f in [".env", "topics_catalog.json", "token.json"]:
        src = BASE_DIR / f
        dst = new_dir / f
        if src.exists() and not dst.exists():
            shutil.copy(src, dst)
    if (BASE_DIR / "assets" / "logo.jpg").exists() and not (new_dir / "logo.jpg").exists():
        shutil.copy(BASE_DIR / "assets" / "logo.jpg", new_dir / "logo.jpg")

    set_active_channel(raw_name)
    log(f"Created and selected new channel: [{raw_name}]")
    return jsonify({"ok": True, "created": raw_name})

@app.route("/api/produce", methods=["POST"])
def api_produce():
    if JOB_STATE["status"] == "running":
        return jsonify({"ok": False, "error": "A production job is already running!"}), 409
    data = request.json or {}
    count = int(data.get("count", 3))
    t = threading.Thread(target=run_batch_job, args=(count,), daemon=True)
    t.start()
    return jsonify({"ok": True, "started_count": count})

# --- Option 1: YouTube Fetch & Post Routes ---
@app.route("/api/youtube/fetch_info", methods=["POST"])
def api_youtube_fetch_info():
    data = request.json or {}
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"ok": False, "error": "YouTube URL required"}), 400
    
    try:
        cmd = ["yt-dlp", "--dump-json", "--no-playlist", url]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        info = json.loads(res.stdout)
        
        duration = info.get("duration", 0)
        mins = int(duration // 60)
        secs = int(duration % 60)
        duration_str = f"{mins}:{secs:02d}"
        
        title = info.get("title", "")
        desc = info.get("description", "")
        thumb = info.get("thumbnail", "")
        tags = info.get("tags", [])
        
        return jsonify({
            "ok": True,
            "info": {
                "title": title,
                "description": desc[:300] if desc else "",
                "duration": duration,
                "duration_str": duration_str,
                "thumbnail": thumb,
                "tags": tags[:8] if tags else ["Shorts", "Trending", "Viral"]
            }
        })
    except Exception as e:
        return jsonify({"ok": False, "error": f"Failed to fetch video: {str(e)}"}), 500

@app.route("/api/youtube/publish", methods=["POST"])
def api_youtube_publish():
    if JOB_STATE["status"] == "running":
        return jsonify({"ok": False, "error": "Another job is already running!"}), 409
    
    data = request.json or {}
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"ok": False, "error": "URL required"}), 400
    
    start_sec = data.get("start_sec", 0)
    end_sec = data.get("end_sec", 59)
    title = data.get("title", "").strip() or "Viral Moment"
    caption = data.get("caption", "").strip()
    tags = data.get("tags") or ["Shorts", "Viral", "Trending"]
    reformat_mode = data.get("reformat_mode", "blur_bg")
    platforms = data.get("platforms") or {"youtube": True, "facebook": True, "instagram": True, "telegram": True}
    
    t = threading.Thread(
        target=run_youtube_post_job,
        args=(url, start_sec, end_sec, title, caption, tags, reformat_mode, platforms),
        daemon=True
    )
    t.start()
    return jsonify({"ok": True, "message": "YouTube Short processing job started!"})

# --- Night Batch Links Queue (03:00 AM - 09:00 AM IST Overnight Processor) ---
NIGHT_LINKS_FILE = BASE_DIR / "night_links_queue.json"
NIGHT_LINKS_LOCK = threading.Lock()

def _load_night_links():
    with NIGHT_LINKS_LOCK:
        if NIGHT_LINKS_FILE.exists():
            try:
                return json.loads(NIGHT_LINKS_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
    return []

def _save_night_links(items):
    with NIGHT_LINKS_LOCK:
        NIGHT_LINKS_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")

def _process_night_links_batch():
    items = _load_night_links()
    queued = [x for x in items if x.get("status") == "QUEUED"]
    if not queued:
        return
    blocked = _meta_publish_blocked({"facebook": True, "instagram": True})
    if blocked:
        log(f"[Night Batch] Stopped before processing: {blocked}")
        return
    for it in queued:
        if JOB_STATE["status"] == "running":
            time.sleep(5)
        ch = it.get("channel") or "mansi_wanders"
        mode = it.get("mode") or ("neon_black" if ch == "mansi_wanders" else "direct_post")
        url = it.get("url", "")
        neon_word = it.get("neon_word", "MANSI")
        context = it.get("context", "")
        log(f"🌙 [Night Batch] Processing ({ch} / {mode}): {url}")
        it["status"] = "PROCESSING"
        _save_night_links(items)
        try:
            if ch == "mansi_wanders":
                run_mansi_faceswap_job(None, url, mode, neon_word, context, "", "", [], {"youtube": True, "facebook": True, "instagram": True, "telegram": True})
            else:
                set_active_channel(ch)
                work_dir = UPLOADS_DIR / f"night_{int(time.time())}"
                work_dir.mkdir(parents=True, exist_ok=True)
                dl_out = work_dir / "night_dl.mp4"
                subprocess.run([
                    "yt-dlp", "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                    "--merge-output-format", "mp4", "-o", str(dl_out), url
                ], check=True)
                meta = generate_ai_post_metadata(context or f"{ch} viral clip", ch_name=ch, is_video=True)
                pl = get_channel_pipeline(ch)
                pl.publish_video(dl_out, meta["title"], meta["caption"], meta["tags"], ig_caption=meta.get("ig_caption"), fb_caption=meta.get("fb_caption"))
            it["status"] = "DONE"
            it["processed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as e:
            it["status"] = "ERROR"
            it["error"] = str(e)[:200]
            log(f"⚠️ [Night Batch] Error on {url}: {e}")
        _save_night_links(items)

def _night_batch_scheduler_loop():
    from datetime import datetime, timedelta, timezone
    IST = timezone(timedelta(hours=5, minutes=30))
    while True:
        try:
            now_ist = datetime.now(IST)
            if 3 <= now_ist.hour < 9:
                items = _load_night_links()
                if any(x.get("status") == "QUEUED" for x in items) and JOB_STATE["status"] != "running":
                    log(f"🌙 IST {now_ist.strftime('%H:%M')} in 3 AM–9 AM window — starting Night Batch Links!")
                    _process_night_links_batch()
        except Exception as e:
            log(f"⚠️ Night scheduler note: {e}")
        time.sleep(60)

threading.Thread(target=_night_batch_scheduler_loop, daemon=True).start()

@app.route("/api/night_links", methods=["GET"])
def api_night_links_list():
    from datetime import datetime, timedelta, timezone
    IST = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(IST)
    return jsonify({
        "ok": True,
        "ist_time": now_ist.strftime("%Y-%m-%d %I:%M %p IST"),
        "in_window": 3 <= now_ist.hour < 9,
        "items": _load_night_links()
    })

@app.route("/api/night_links/add", methods=["POST"])
def api_night_links_add():
    data = request.json or {}
    raw_links = (data.get("links") or "").strip()
    channel = (data.get("channel") or get_active_channel()).strip()
    mode = (data.get("mode") or ("neon_black" if channel == "mansi_wanders" else "direct_post")).strip()
    neon_word = (data.get("neon_word") or "MANSI").strip()
    context = (data.get("context") or "").strip()
    urls = [ln.strip() for ln in raw_links.splitlines() if ln.strip().startswith("http")]
    if not urls:
        return jsonify({"ok": False, "error": "Paste at least one valid http/https video link (1 per line)."}), 400
    items = _load_night_links()
    for u in urls:
        items.append({
            "id": f"nl_{int(time.time()*1000)}_{len(items)}",
            "url": u,
            "channel": channel,
            "mode": mode,
            "neon_word": neon_word,
            "context": context,
            "status": "QUEUED",
            "added_at": time.strftime("%Y-%m-%d %H:%M:%S")
        })
    _save_night_links(items)
    return jsonify({"ok": True, "added": len(urls), "total": len(items)})

@app.route("/api/night_links/delete", methods=["POST"])
def api_night_links_delete():
    data = request.json or {}
    lid = data.get("id")
    items = [x for x in _load_night_links() if x.get("id") != lid]
    _save_night_links(items)
    return jsonify({"ok": True})

@app.route("/api/night_links/run_now", methods=["POST"])
def api_night_links_run_now():
    if JOB_STATE["status"] == "running":
        return jsonify({"ok": False, "error": "Another job is currently running!"}), 409
    threading.Thread(target=_process_night_links_batch, daemon=True).start()
    return jsonify({"ok": True, "message": "Night Batch Links processing started now!"})


@app.route("/api/youtube/oauth_start")
def api_youtube_oauth_start():
    """Start Google OAuth flow to save channels/<active_channel>/token.json."""
    ch_name = request.args.get("channel") or get_active_channel()
    ch_dir = get_channel_dir(ch_name)
    sec_file = ch_dir / "client_secret.json"
    if not sec_file.exists():
        sec_file = BASE_DIR / "client_secret.json"
    if not sec_file.exists():
        return jsonify({"ok": False, "error": "client_secret.json not found"}), 404
    log(f"[Login board] YouTube login start -> {ch_name}")
    sec = json.loads(sec_file.read_text(encoding="utf-8"))
    cfg = sec.get("installed") or sec.get("web") or {}
    client_id = cfg.get("client_id", "")
    # Use current origin callback
    prefix = "/yt-hub" if request.headers.get("X-Forwarded-Prefix") else ""
    redirect_uri = request.host_url.rstrip("/") + prefix + "/youtube/callback"
    from urllib.parse import urlencode
    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        # The full list this studio needs. youtube.force-ssl is required by
        # commentThreads.insert, so a narrower grant would break the first comment.
        "scope": " ".join(YOUTUBE_SCOPES),
        "access_type": "offline",
        "prompt": "consent select_account",
        "state": ch_name
    })
    return jsonify({"ok": True, "auth_url": auth_url, "redirect_uri": redirect_uri})


@app.route("/youtube/callback")
def youtube_oauth_callback():
    code = request.args.get("code", "")
    ch_name = request.args.get("state") or get_active_channel()
    if not code:
        return "<h3>❌ Missing authorization code.</h3>", 400
    ch_dir = get_channel_dir(ch_name)
    sec_file = ch_dir / "client_secret.json"
    if not sec_file.exists():
        sec_file = BASE_DIR / "client_secret.json"
    sec = json.loads(sec_file.read_text(encoding="utf-8"))
    cfg = sec.get("installed") or sec.get("web") or {}
    redirect_uri = request.base_url
    tok_r = requests.post("https://oauth2.googleapis.com/token", data={
        "code": code,
        "client_id": cfg.get("client_id"),
        "client_secret": cfg.get("client_secret"),
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code"
    }, timeout=15).json()
    if "access_token" not in tok_r:
        return f"<h3>❌ OAuth Exchange Error:</h3><pre>{json.dumps(tok_r, indent=2)}</pre>", 400
    token_data = {
        "token": tok_r["access_token"],
        "refresh_token": tok_r.get("refresh_token", ""),
        "token_uri": "https://oauth2.googleapis.com/token",
        "client_id": cfg.get("client_id"),
        "client_secret": cfg.get("client_secret"),
        "scopes": (tok_r.get("scope") or " ".join(YOUTUBE_SCOPES)).split()
    }
    (ch_dir / "token.json").write_text(json.dumps(token_data, indent=2), encoding="utf-8")
    log(f"✅ Saved YouTube OAuth token.json for [{ch_name}]!")
    return f"<html><body style='background:#0b0f16;color:#10b981;font-family:sans-serif;padding:40px;text-align:center'><h2>✅ YouTube Connected for {ch_name}!</h2><p>You can close this window and refresh the dashboard.</p><script>if(window.opener)window.opener.loadStatus();</script></body></html>"


@app.route("/api/mansi/process_and_post", methods=["POST"])
def api_mansi_process_and_post():
    if JOB_STATE["status"] == "running":
        return jsonify({"ok": False, "error": "Another job is already running!"}), 409

    file_path = None
    video_url = ""
    mode = "neon_black"
    neon_word = "MANSI"
    context = ""
    title = ""
    caption = ""
    tags = []
    destination = "publish"
    platforms = {"youtube": True, "facebook": True, "instagram": True, "telegram": True}

    if "file" in request.files and request.files["file"].filename:
        f = request.files["file"]
        save_name = f"{int(time.time())}_{f.filename.replace(' ', '_')}"
        dest = UPLOADS_DIR / save_name
        f.save(str(dest))
        file_path = dest
        video_url = request.form.get("video_url", "").strip()
        mode = request.form.get("mode", "neon_black").strip()
        destination = request.form.get("destination", "publish").strip() or "publish"
        neon_word = request.form.get("neon_word", "MANSI").strip()
        context = request.form.get("context", "").strip()
        title = request.form.get("title", "").strip()
        caption = request.form.get("caption", "").strip()
        tags_raw = request.form.get("tags", "")
        if tags_raw:
            tags = [t.strip().lstrip("#") for t in tags_raw.split(",") if t.strip()]
        plat_raw = request.form.get("platforms")
        if plat_raw:
            try: platforms = json.loads(plat_raw)
            except: pass
    else:
        # The studio form always sends multipart, even when only a link is pasted
        # (no file chosen). request.json is None for multipart, so reading only it
        # wiped every field and rejected the job with "paste a video URL" although
        # one was there. Read the form first, then fall back to JSON.
        data = request.get_json(silent=True) or {}

        def _field(key, default=""):
            if key in request.form:
                return (request.form.get(key) or default).strip()
            val = data.get(key, default)
            if isinstance(val, str):
                return val.strip()
            return default if val is None else val

        raw_path = _field("file_path")
        if raw_path and Path(raw_path).exists():
            file_path = Path(raw_path)
        video_url = _field("video_url")
        mode = _field("mode", "neon_black") or "neon_black"
        destination = _field("destination", "publish") or "publish"
        neon_word = _field("neon_word", "MANSI")
        context = _field("context")
        title = _field("title")
        caption = _field("caption")
        tags_raw = _field("tags")
        if tags_raw:
            if isinstance(tags_raw, str):
                try:
                    parsed_tags = json.loads(tags_raw)
                    tags = parsed_tags if isinstance(parsed_tags, list) else [t.strip() for t in tags_raw.split(",") if t.strip()]
                except Exception:
                    tags = [t.strip().lstrip("#") for t in tags_raw.split(",") if t.strip()]
            else:
                tags = tags_raw
        plat_raw = _field("platforms")
        if plat_raw:
            try:
                platforms = json.loads(plat_raw) if isinstance(plat_raw, str) else plat_raw
            except Exception:
                pass

    if not file_path and not video_url:
        return jsonify({"ok": False, "error": "Please upload a video file OR paste a video URL (YouTube / IG / FB)."}), 400

    threading.Thread(
        target=run_mansi_faceswap_job,
        args=(file_path, video_url, mode, neon_word, context, title, caption, tags, platforms, destination),
        daemon=True
    ).start()
    verb = "queued" if destination == "queue" else "publishing now"
    return jsonify({"ok": True, "message": f"Mansi Face-Swap ({mode}) started — {verb}. Check Live Console for progress."})


# --- Option 2: Direct Media Upload & Post Routes ---
@app.route("/api/media/generate_metadata", methods=["POST"])
def api_media_generate_metadata():
    data = request.json or {}
    context = data.get("context", "").strip()
    is_video = bool(data.get("is_video", True))
    if not context:
        return jsonify({"ok": False, "error": "Please enter a short context/story first!"}), 400
    meta = generate_ai_post_metadata(context, ch_name=get_active_channel(), is_video=is_video)
    return jsonify({"ok": True, **meta})

@app.route("/api/media/direct_post", methods=["POST"])
def api_media_direct_post():
    if JOB_STATE["status"] == "running":
        return jsonify({"ok": False, "error": "Another job is already running!"}), 409

    file_path = None
    title = ""
    caption = ""
    subtitle = ""
    context = ""
    burn_subtitle = False
    tags = ["Viral", "Trending"]
    platforms = {"youtube": True, "facebook": True, "instagram": True, "telegram": True}

    # Handle file upload multipart form
    if "file" in request.files:
        f = request.files["file"]
        if f.filename:
            save_name = f"{int(time.time())}_{f.filename.replace(' ', '_')}"
            dest = UPLOADS_DIR / save_name
            f.save(str(dest))
            file_path = dest
        title = request.form.get("title", "").strip()
        caption = request.form.get("caption", "").strip()
        subtitle = request.form.get("subtitle", "").strip()
        context = request.form.get("context", "").strip()
        burn_subtitle = request.form.get("burn_subtitle", "false").lower() in ("true", "1", "yes")
        tags_raw = request.form.get("tags", "")
        if tags_raw:
            tags = [t.strip().lstrip("#") for t in tags_raw.split(",") if t.strip()]
        plat_raw = request.form.get("platforms")
        if plat_raw:
            try: platforms = json.loads(plat_raw)
            except: pass
    else:
        # JSON body with local file path
        data = request.json or {}
        raw_path = data.get("file_path", "").strip()
        if raw_path and Path(raw_path).exists():
            file_path = Path(raw_path)
        title = data.get("title", "").strip()
        caption = data.get("caption", "").strip()
        subtitle = data.get("subtitle", "").strip()
        context = data.get("context", "").strip()
        burn_subtitle = bool(data.get("burn_subtitle", False))
        tags = data.get("tags") or ["Viral", "Trending"]
        platforms = data.get("platforms") or platforms

    if not file_path or not file_path.exists():
        return jsonify({"ok": False, "error": "File or valid local file_path required"}), 400

    ext = file_path.suffix.lower()
    is_video = ext in [".mp4", ".mov", ".mkv", ".webm"]
    is_image = ext in [".jpg", ".jpeg", ".png", ".webp"]

    if not is_video and not is_image:
        return jsonify({"ok": False, "error": f"Unsupported media type: {ext}"}), 400

    if not title and not context:
        title = file_path.stem.replace("_", " ").title()
    if not caption and not context:
        caption = f"{title}\n\nFollow for more daily content!"

    t = threading.Thread(
        target=run_direct_media_job,
        args=(file_path, title, caption, tags, platforms, is_video, subtitle, burn_subtitle, context),
        daemon=True
    )
    t.start()
    return jsonify({"ok": True, "message": f"Direct {'video' if is_video else 'image'} publish started!"})


# =========================================================================
# VIDEO REVIEW & SCHEDULE QUEUE ROUTES
# =========================================================================
@app.route("/stream_video/<path:filename>")
def stream_video(filename):
    vid_file = OUTPUT_DIR / filename
    if not vid_file.exists():
        for alt in [
            OUTPUT_DIR / "direct_uploads" / filename,
            BASE_DIR / "temp" / filename,
            Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\batch_car_01") / filename,
            Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\v3_final_30s") / filename,
            Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\batch_20") / filename,
            Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\batch_15") / filename,
            Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\batch_10") / filename,
            Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\20-second-puzzle\output") / filename,
            Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\20-second-puzzle\output\clever_videos") / filename,
        ]:
            if alt.exists():
                vid_file = alt
                break
    if not vid_file.exists():
        return "Video not found", 404
    return send_file(str(vid_file), mimetype="video/mp4", conditional=True)


@app.route("/stream_thumb/<path:filename>")
def stream_thumb(filename):
    for cand in [
        OUTPUT_DIR / "thumbnails" / filename,
        OUTPUT_DIR / "tinytunes" / "numbers" / filename,
        OUTPUT_DIR / "tinytunes" / filename,
        OUTPUT_DIR / filename,
        Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\v3_final_30s") / filename,
        Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\batch_car_01") / filename,
    ]:
        if cand.exists():
            return send_file(str(cand), mimetype="image/jpeg", max_age=3600)
    return "Thumbnail not found", 404


def _is_unuploaded_item(item: dict) -> bool:
    if item.get("status") in ("PUBLISHED", "WONT_POST", "BLOCKED"):
        return False
    # A PARTIAL item still has a gap to fill, so the queue shows it as work left.
    if item.get("status") == "PARTIAL":
        return True
    live = item.get("live_urls") or {}
    if isinstance(live, dict):
        for v in live.values():
            if v:
                return False
    return True


@app.route("/api/queue")
def api_get_queue():
    ch_name = get_active_channel()
    mgr = ReviewQueueManager(BASE_DIR)
    items = mgr.load_queue(ch_name)
    if not items and ch_name != "mansi_wanders":
        items = mgr.populate_initial_queue(ch_name)
    items = sorted(items, key=lambda x: (x.get("order", 9999), x.get("generated_at", "")))
    counts = {
        "total": len(items),
        "unuploaded": len([i for i in items if _is_unuploaded_item(i)]),
        "scheduled": len([i for i in items if i.get("status") == "SCHEDULED" and _is_unuploaded_item(i)]),
        "partial": len([i for i in items if i.get("status") == "PARTIAL"]),
        "blocked": len([i for i in items if i.get("status") == "BLOCKED"]),
        "published": len([i for i in items if i.get("status") == "PUBLISHED"]),
    }
    return jsonify({"ok": True, "channel": ch_name, "counts": counts, "queue": items})


@app.route("/api/queue/update_status", methods=["POST"])
def api_update_queue_status():
    data = request.json or {}
    video_id = data.get("video_id")
    new_status = data.get("status")
    if not video_id or not new_status:
        return jsonify({"ok": False, "error": "video_id and status required"}), 400
    ch_name = get_active_channel()
    mgr = ReviewQueueManager(BASE_DIR)
    ok = mgr.update_status(video_id, new_status, ch_name)
    return jsonify({"ok": ok})


@app.route("/api/queue/post_now", methods=["POST"])
def api_queue_post_now():
    data = request.json or {}
    video_id = data.get("video_id")
    if not video_id:
        return jsonify({"ok": False, "error": "video_id required"}), 400
    ch_name = get_active_channel()

    def _post_job():
        r = _publish_queue_item(ch_name, video_id)
        log(f"[Queue] Post now [{ch_name}/{video_id}]: {r}")

    threading.Thread(target=_post_job, daemon=True).start()
    return jsonify({"ok": True, "message": "Publishing now across all platforms (Drive copy included)!"})


@app.route("/api/queue/reorder", methods=["POST"])
def api_queue_reorder():
    data = request.json or {}
    video_id = data.get("video_id")
    direction = data.get("direction", "up")  # up | down | top
    ch_name = data.get("channel") or get_active_channel()
    items = sorted(_load_queue_for(ch_name), key=lambda x: (x.get("order", 9999), x.get("generated_at", "")))
    idx = next((i for i, it in enumerate(items) if it.get("id") == video_id), None)
    if idx is None:
        return jsonify({"ok": False, "error": "Video not found in queue"}), 404

    if data.get("position") is not None:
        try:
            pos = max(1, int(data.get("position")))
        except Exception:
            pos = idx + 1
        item = items.pop(idx)
        pos = max(1, min(pos, len(items) + 1))
        items.insert(pos - 1, item)
        for i, it in enumerate(items):
            it["order"] = i + 1
        _save_queue_for(ch_name, items)
        return jsonify({"ok": True, "position": pos})

    if direction == "top":
        # Move right before the first unuploaded item
        first_unup = next((i for i, it in enumerate(items) if _is_unuploaded_item(it)), 0)
        if idx > first_unup:
            item = items.pop(idx)
            items.insert(first_unup, item)
    elif direction == "up":
        # Swap with previous unuploaded item
        prev_idx = next((i for i in range(idx - 1, -1, -1) if _is_unuploaded_item(items[i])), None)
        if prev_idx is not None:
            items[idx], items[prev_idx] = items[prev_idx], items[idx]
    elif direction == "down":
        # Swap with next unuploaded item
        next_idx = next((i for i in range(idx + 1, len(items)) if _is_unuploaded_item(items[i])), None)
        if next_idx is not None:
            items[idx], items[next_idx] = items[next_idx], items[idx]

    for i, it in enumerate(items):
        it["order"] = i + 1
    _save_queue_for(ch_name, items)
    return jsonify({"ok": True})


@app.route("/api/queue/schedule", methods=["POST"])
def api_queue_schedule():
    data = request.json or {}
    video_id = data.get("video_id")
    scheduled_at = (data.get("scheduled_at") or "").strip()
    ch_name = data.get("channel") or get_active_channel()
    if not video_id:
        return jsonify({"ok": False, "error": "video_id required"}), 400
    items = _load_queue_for(ch_name)
    found = False
    for it in items:
        if it.get("id") == video_id:
            it["scheduled_at"] = scheduled_at or None
            if scheduled_at and it.get("status") == "BLOCKED":
                it["status"] = "SCHEDULED"
            found = True
            break
    if not found:
        return jsonify({"ok": False, "error": "Video not found"}), 404
    _save_queue_for(ch_name, items)
    return jsonify({"ok": True, "scheduled_at": scheduled_at})


@app.route("/api/queue/delete", methods=["POST"])
def api_queue_delete():
    data = request.json or {}
    video_id = data.get("video_id")
    if not video_id:
        return jsonify({"ok": False, "error": "video_id required"}), 400
    ch_name = get_active_channel()
    mgr = ReviewQueueManager(BASE_DIR)
    ok = mgr.delete_video(video_id, ch_name)
    return jsonify({"ok": ok})


@app.route("/api/queue/generate_next_10", methods=["POST"])
def api_queue_generate_next_10():
    ch_name = get_active_channel()
    ok = queue_batch_generation(ch_name, count=10)
    return jsonify({"ok": ok, "message": "Generation of next 10 3D Pixar videos started in background!"})


@app.route("/api/queue/batch_progress")
def api_queue_batch_progress():
    return jsonify(get_batch_progress(request.args.get("channel")))


# =========================================================================
# 3-CHANNEL AUTOPILOT ENDPOINTS
# =========================================================================

def _load_queue_for(ch: str) -> list:
    q = CHANNELS_DIR / ch / "queue_database.json"
    if q.exists():
        try:
            return json.loads(q.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []

def _save_queue_for(ch: str, queue: list):
    q = CHANNELS_DIR / ch / "queue_database.json"
    q.parent.mkdir(parents=True, exist_ok=True)
    q.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")


def _publish_queue_item(ch: str, video_id: str, platforms=None) -> dict:
    """Publish one queued item for this channel (gap-only, under the publish lock)."""
    from publish_ledger import (PublishLocked, finalize, merge_first_comments,
                                merge_results, platform_flags, publish_lock,
                                record_attempt)
    items = _load_queue_for(ch)
    target = next((it for it in items if it.get("id") == video_id), None)
    if not target:
        return {"ok": False, "error": "Video not found in queue"}
    vp = Path(target.get("video_path", ""))
    if not vp.exists():
        return {"ok": False, "error": f"Video file not found at {vp.name}"}

    wanted = platforms or platform_flags(target)
    if not any(wanted.values()):
        return {"ok": True, "skipped": "all target platforms are already live"}
    blocked = _meta_publish_blocked(wanted, ch)
    if blocked:
        return {"ok": False, "error": blocked}

    ch_dir = get_channel_dir(ch)
    env_file = ch_dir / ".env" if (ch_dir / ".env").exists() else BASE_DIR / ".env"
    token_file = ch_dir / "token.json" if (ch_dir / "token.json").exists() else BASE_DIR / "token.json"
    pipeline = KidsShortsPipeline(env_file=env_file, token_file=token_file)
    thumb_p = Path(target["thumbnail_path"]) if target.get("thumbnail_path") else None
    try:
        with publish_lock("publish_run", wait=0.0):
            res = pipeline.publish_video(
                vp,
                target.get("yt_title") or target.get("title", ""),
                target.get("description", ""),
                target.get("tags", []),
                platforms=wanted,
                ig_caption=target.get("ig_caption"),
                fb_caption=target.get("fb_caption"),
                fb_title=target.get("fb_title"),
                thumbnail_path=thumb_p if thumb_p and thumb_p.exists() else None,
                thumb_offset_ms=target.get("thumb_offset_ms", 0),
                pinned_comment=target.get("pinned_comment"),
                first_comment=target.get("first_comment"),
                channel_id=ch,
            )
            # Re-read the queue under the lock, then merge the ledger result.
            fresh = _load_queue_for(ch)
            item = next((it for it in fresh if it.get("id") == video_id), None)
            if item is not None:
                merge_results(item, res or {})
                merge_first_comments(item, getattr(pipeline, "last_comment_state", None) or {})
                record_attempt(item, res or {}, wanted, getattr(pipeline, "last_errors", None))
                finalize(item)
                _save_queue_for(ch, fresh)
            drive_after_publish(ch, target)
            return {"ok": True, "results": res, "status": (item or {}).get("status")}
    except PublishLocked as e:
        return {"ok": False, "error": f"Another publish run is active: {e}"}
    except Exception as e:
        log(f"⚠️ Publish failed [{ch}/{video_id}]: {e}")
        return {"ok": False, "error": str(e)[:300]}

def _sched_in_order(ch: str) -> list:
    """The scheduled items of a channel, in the same order the dashboard shows."""
    sched = [it for it in _load_queue_for(ch)
             if it.get("status") == "SCHEDULED" and _is_unuploaded_item(it)]
    sched.sort(key=lambda x: (x.get("order", 9999), x.get("generated_at", "")))
    return sched


@app.route("/api/queue/move", methods=["POST"])
def api_queue_move():
    """Move one scheduled video up or down by one place, then save the queue."""
    body = request.get_json(silent=True) or {}
    ch = (body.get("channel") or "").strip()
    vid = (body.get("id") or "").strip()
    try:
        step = int(body.get("step") or 0)
    except (TypeError, ValueError):
        step = 0
    if ch not in get_available_channels():
        return jsonify({"ok": False, "error": "unknown channel: " + ch}), 400
    if step not in (-1, 1):
        return jsonify({"ok": False, "error": "step must be -1 or 1"}), 400
    queue = _load_queue_for(ch)
    # Build the list from this same loaded queue. Reading the file again would
    # give different dicts, and the new order values would never reach the file.
    sched = [it for it in queue
             if it.get("status") == "SCHEDULED" and _is_unuploaded_item(it)]
    sched.sort(key=lambda x: (x.get("order", 9999), x.get("generated_at", "")))
    ids = [it.get("id") for it in sched]
    if vid not in ids:
        log(f"[Queue] move: {vid} is not a scheduled video of {ch}")
        return jsonify({"ok": False, "error": "not a scheduled video of " + ch}), 404
    i = ids.index(vid)
    j = i + step
    if j < 0 or j >= len(sched):
        return jsonify({"ok": False, "error": "already at the edge of the queue"}), 400
    new_seq = list(sched)
    new_seq[i], new_seq[j] = new_seq[j], new_seq[i]
    values = sorted([it.get("order", 9999) for it in sched])
    if len(set(values)) != len(values):
        # Two items shared one order number, so a swap would do nothing. Use
        # fresh numbers from the lowest one that is already in the queue.
        values = [values[0] + k for k in range(len(sched))]
    for it, val in zip(new_seq, values):
        it["order"] = val
    _save_queue_for(ch, queue)
    # Read the file back. A wrong object here once looked like a success.
    after = [it.get("id") for it in _sched_in_order(ch)]
    if after != [it.get("id") for it in new_seq]:
        log(f"[Queue] move check FAILED for {ch}/{vid}: the file holds {after}")
        return jsonify({"ok": False, "error": "the saved order does not match; press Refresh"}), 500
    log(f"[Queue] {ch}: moved {vid} {'up' if step < 0 else 'down'} to place {j + 1} "
        f"of {len(sched)}")
    return jsonify({"ok": True, "id": vid, "position": j + 1, "scheduled": len(sched)})


@app.route("/api/queue/drop", methods=["POST"])
def api_queue_drop():
    """Take one video out of the channel queue. The video file stays on disk.

    /api/queue/delete belongs to the Review tab and removes the mp4 too. This
    route is the careful one, because a dashboard click is easy to repeat.
    """
    body = request.get_json(silent=True) or {}
    ch = (body.get("channel") or "").strip()
    vid = (body.get("id") or "").strip()
    if ch not in get_available_channels():
        return jsonify({"ok": False, "error": "unknown channel: " + ch}), 400
    queue = _load_queue_for(ch)
    item = next((it for it in queue if it.get("id") == vid), None)
    if not item:
        log(f"[Queue] delete: {vid} is not in the {ch} queue")
        return jsonify({"ok": False, "error": "not in the queue of " + ch}), 404
    if item.get("status") == "PUBLISHED":
        return jsonify({"ok": False, "error": "this one is already published, so it stays"}), 400
    trash = CHANNELS_DIR / ch / "queue_deleted.json"
    try:
        old = json.loads(trash.read_text(encoding="utf-8")) if trash.exists() else []
        if not isinstance(old, list):
            old = []
    except Exception:
        old = []
    old.append({"deleted_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "item": item})
    trash.write_text(json.dumps(old, indent=2, ensure_ascii=False), encoding="utf-8")
    queue.remove(item)
    _save_queue_for(ch, queue)
    left = len(_sched_in_order(ch))
    log(f"[Queue] {ch}: deleted {vid} from the queue; {left} still scheduled. "
        f"Copy kept in {trash.name}")
    return jsonify({"ok": True, "id": vid, "scheduled": left, "trash": trash.name,
                    "note": "the video file stays on disk"})


def _error_budget_state() -> dict:
    """Read channel_error_budget.json for the hub panel (never raises)."""
    p = BASE_DIR / "channel_error_budget.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        return {}


@app.route("/api/autopilot/status")
def api_autopilot_status():
    """Return queue counts and next 3 scheduled videos for all channels."""
    result = {}
    now_str = time.strftime("%Y-%m-%dT%H:%M")
    for ch in get_available_channels():
        q = _load_queue_for(ch)
        sched_items = sorted(
            [it for it in q if it.get("status") == "SCHEDULED" and _is_unuploaded_item(it)],
            key=lambda x: (x.get("order", 9999), x.get("generated_at", ""))
        )
        due_items = [it for it in sched_items if not (it.get("scheduled_at") or "").strip() or (it.get("scheduled_at") or "")[:16] <= now_str]
        next_3 = []
        for it in (due_items or sched_items)[:3]:
            is_img = bool(it.get("is_image_only"))
            platforms = ["FB Photo", "Telegram"] if is_img else ["YT Shorts", "FB Reels", "IG Reels", "Telegram"]
            next_3.append({
                "id": it.get("id", ""),
                "title": it.get("yt_title") or it.get("title") or it.get("video_file", "Untitled"),
                "file": it.get("video_file", ""),
                "thumbnail_file": it.get("thumbnail_file", ""),
                "scheduled_at": it.get("scheduled_at") or "",
                "platforms": platforms,
                "is_image_only": is_img,
            })
        result[ch] = {
            "scheduled": len(sched_items),
            "published": sum(1 for it in q if it.get("status") == "PUBLISHED"),
            "total": len(q),
            "next_title": next_3[0]["title"][:60] if next_3 else "— queue empty —",
            "next_3": next_3,
        }
    # Read autopilot state
    state_file = BASE_DIR / "autopilot_state.json"
    state = {}
    if state_file.exists():
        try:
            state = json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    job_snap = dict(AUTOPILOT_JOB)
    if job_snap.get("running") and job_snap.get("log_file"):
        try:
            p_log = Path(job_snap["log_file"])
            if p_log.exists():
                lines = [ln.rstrip() for ln in p_log.read_text(encoding="utf-8", errors="replace").splitlines()
                         if ln.strip() and not ln.startswith("# ")]
                job_snap["log_tail"] = lines[-40:]
        except Exception:
            pass
    runway_alerts = [ch for ch in ("tinytunes", "sharper_daily", "gta6_central")
                     if result.get(ch, {}).get("scheduled", 0) < 5]
    return jsonify({"channels": result, "last_run": state.get("last_run_date"),
                    "analytics": state.get("analytics_refresh") or {},
                    "error_budget": _error_budget_state(),
                    "runway_alerts": runway_alerts,
                    "runs": state.get("runs", [])[-5:], "job": job_snap})


@app.route("/api/autopilot/resume_channel", methods=["POST"])
def api_autopilot_resume_channel():
    """One-click reset of a paused channel's error budget."""
    body = request.get_json(silent=True) or {}
    ch = (body.get("channel") or "").strip()
    if ch not in get_available_channels():
        return jsonify({"ok": False, "error": "unknown channel: " + ch}), 400
    p = BASE_DIR / "channel_error_budget.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        data = {}
    entry = data.setdefault(ch, {"consecutive_failures": 0, "paused": False})
    entry["paused"] = False
    entry["consecutive_failures"] = 0
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"[Autopilot] error budget reset for {ch}")
    return jsonify({"ok": True, "channel": ch, "error_budget": data})


def _read_env_dict(env_path: Path) -> dict:
    data = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


@app.route("/api/sync_cookies", methods=["POST"])
def api_sync_cookies():
    """Accept cookies pushed by the browser extension (text/plain or JSON body)."""
    target = (request.args.get("target") or "youtube").lower()
    body = request.get_json(silent=True)
    cookies = body.get("cookies") if isinstance(body, dict) else None
    res = _save_cookie_jar(cookies or request.get_data(as_text=True) or "", target, raw_dir=BASE_DIR)
    if res.get("ok"):
        log(f"[Cookies] {res['file']}: {res['rows']} rows, login cookies: "
            f"{', '.join(res['login_cookies']) or 'none'}")
        return jsonify(res)
    return jsonify(res), 400


@app.route("/api/meta/check_tokens")
def api_meta_check_tokens():
    """Verify Meta access tokens for all channels via Graph API /me."""
    statuses = {}
    for ch in get_available_channels():
        env = _read_env_dict(CHANNELS_DIR / ch / ".env")
        tok = env.get("META_PAGE_ACCESS_TOKEN") or env.get("META_ACCESS_TOKEN", "")
        if not tok:
            statuses[ch] = {"valid": False, "detail": "No token"}
            continue
        try:
            r = requests.get("https://graph.facebook.com/v21.0/me", params={"access_token": tok}, timeout=6).json()
            if "id" in r:
                statuses[ch] = {"valid": True, "detail": r.get("name", "Valid")}
            else:
                statuses[ch] = {"valid": False, "detail": r.get("error", {}).get("message", "Expired")[:60]}
        except Exception as e:
            statuses[ch] = {"valid": False, "detail": str(e)[:60]}
    return jsonify({"tokens": statuses})


LOGIN_BOARD_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>All logins in one place</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { --accent:#f472b6; --text-muted:#94a3b8; --card-border:#1f2937; }
  * { box-sizing: border-box; }
  body { margin:0; padding:24px; background:#0b0f14; color:#e5e7eb;
         font-family: 'Segoe UI', system-ui, sans-serif; }
  .wrap { max-width: 980px; margin: 0 auto; }
  h1 { font-size:22px; margin:0 0 6px; }
  h2 { font-size:15px; margin:0 0 4px; }
  .sub { color:var(--text-muted); font-size:13px; margin:0 0 18px; }
  .card { background:#111827; border:1px solid var(--card-border); border-radius:14px;
          padding:18px 20px; margin-bottom:18px; }
  .row { display:flex; align-items:center; justify-content:space-between; gap:12px;
         flex-wrap:wrap; padding:10px 0; border-bottom:1px solid #16202e; }
  .row:last-child { border-bottom:0; }
  .name { font-weight:700; }
  .who { color:var(--text-muted); font-size:12px; }
  .ok { color:#6ee7b7; font-size:12px; }
  .bad { color:#fca5a5; font-size:12px; }
  .btn { border:0; border-radius:10px; padding:9px 16px; font-size:13px; font-weight:700;
         cursor:pointer; color:#0b0f14; background:var(--accent); }
  .btn.ghost { background:#1f2937; color:#e5e7eb; font-weight:600; }
  .btn.fb { background:#1877f2; color:#fff; }
  .btn:disabled { opacity:.5; cursor:default; }
  a { color:#60a5fa; }
  code { background:#0b0f14; border:1px solid #1f2937; border-radius:6px;
         padding:1px 5px; font-size:12px; }
  #logBox { background:#070a0e; border:1px solid var(--card-border); border-radius:10px;
            padding:10px 12px; font-family: Consolas, monospace; font-size:12px;
            height:170px; overflow:auto; }
  #logBox div { padding:1px 0; }
</style></head><body><div class="wrap">

<h1>&#128273; All logins in one place</h1>
<p class="sub">One page for YouTube, Facebook and Instagram. YouTube uses Google, and
Facebook and Instagram use Meta. These are two companies, so you do two logins here, not one.
Status below comes from the tokens on this computer.</p>

<div class="card">
  <h2>&#128992; YouTube (Google)</h2>
  <p class="sub" style="margin-bottom:8px;">Press the button on each channel. Google asks for the
  account, then sends you back here.</p>
  <div id="ytRows"><div class="who">Reading the tokens...</div></div>
</div>

<div class="card">
  <h2>&#128309; Facebook + Instagram (Meta)</h2>
  <p class="sub" style="margin-bottom:10px;">One Meta login saves the token for all four Pages.
  The login opens on the secure local page <code>https://localhost:8443</code>.
  If the browser shows a certificate warning, click <b>Advanced</b>, then
  <b>Proceed to localhost (unsafe)</b>.</p>
  <div class="row" style="border-bottom:0;">
    <div>
      <div class="name">Meta account: manishkv9099@gmail.com</div>
      <div class="who" id="metaScope">Rights in the next login: reading...</div>
      <div class="bad" id="metaMissing"></div>
      <div class="who" id="metaPage">Secure page: checking...</div>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <button class="btn fb" onclick="metaLogin()">Login Facebook + Instagram</button>
      <a class="btn ghost" style="text-decoration:none;padding:9px 14px;"
         href="https://localhost:8443/meta/start" target="_blank">Open direct link</a>
    </div>
  </div>
</div>

<div class="card">
  <div class="row" style="border-bottom:0;padding-top:0;">
    <h2 style="margin:0;">What happened (log)</h2>
    <div style="display:flex;gap:8px;">
      <button class="btn ghost" onclick="boardStatus()">Refresh status</button>
      <button class="btn ghost" onclick="clearLog()">Clear log</button>
    </div>
  </div>
  <div id="logBox"><div class="who">[Page] ready.</div></div>
</div>

</div><script>
  const hub = 'http://localhost:5050';
  const box = () => document.getElementById('logBox');

  function say(text, color) {
    const d = document.createElement('div');
    const t = new Date().toLocaleTimeString();
    d.textContent = '[' + t + '] ' + text;
    if (color) d.style.color = color;
    box().insertBefore(d, box().firstChild);
  }
  function clearLog() { box().innerHTML = ''; say('Log cleared.'); }

  function ytRow(c) {
    const yt = c.yt || {};
    const a = c.accounts || {};
    const ok = !!yt.ok;
    return '<div class="row">' +
      '<div><div class="name">' + c.channel + '</div>' +
      '<div class="who">' + (a.yt_email || 'unknown account') + '</div>' +
      '<div class="' + (ok ? 'ok' : 'bad') + '">' +
        (ok ? '\\u2705 YouTube token has posting rights'
            : '\\u274c no posting token: ' + (yt.error || 'login needed')) + '</div></div>' +
      '<button class="btn" onclick="ytLogin(\\'' + c.channel + '\\')">Login YouTube</button>' +
      '</div>';
  }

  async function boardStatus() {
    const el = document.getElementById('ytRows');
    say('Reading the saved tokens...');
    try {
      const r = await fetch(hub + '/api/logins/status');
      const d = await r.json();
      const rows = (d.channels || []);
      el.innerHTML = rows.map(ytRow).join('') || '<div class="who">No channels found.</div>';
      const bad = rows.filter(c => !((c.yt || {}).ok)).map(c => c.channel);
      const badMeta = rows.filter(c => !(((c.meta || {}).publish_ok))).map(c => c.channel);
      say('YouTube: ' + (rows.length - bad.length) + ' of ' + rows.length + ' can post' +
          (bad.length ? ' (login: ' + bad.join(', ') + ')' : ''), bad.length ? '#fcd34d' : '#6ee7b7');
      say('Meta: ' + (rows.length - badMeta.length) + ' of ' + rows.length + ' can post' +
          (badMeta.length ? ' (login: ' + badMeta.join(', ') + ')' : ''), badMeta.length ? '#fcd34d' : '#6ee7b7');
      const gaps = rows.filter(c => (((c.meta || {}).missing) || []).length);
      const allGaps = [];
      gaps.forEach(c => c.meta.missing.forEach(m => { if (allGaps.indexOf(m) < 0) allGaps.push(m); }));
      const gapEl = document.getElementById('metaMissing');
      if (gaps.length) {
        const text = 'Missing rights on ' + gaps.map(c => c.channel).join(', ') + ': ' +
                     allGaps.join(', ') + '. Add each one in the Meta app (Use cases -> Customize -> Add),' +
                     ' then log in again.';
        say('Meta: ' + text, '#fca5a5');
        if (gapEl) { gapEl.textContent = '⚠️ ' + text; }
      } else {
        if (gapEl) { gapEl.textContent = ''; }
      }
    } catch (e) {
      el.innerHTML = '<div class="bad">Could not read the tokens: ' + e + '</div>';
      say('Could not read the tokens: ' + e, '#fca5a5');
    }
  }

  async function ytLogin(ch) {
    say('YouTube login: starting for ' + ch + ' ...', '#ffd300');
    try {
      const r = await fetch(hub + '/api/youtube/oauth_start?channel=' + encodeURIComponent(ch));
      const d = await r.json();
      if (d.ok && d.auth_url) {
        say('YouTube login: Google page opens now for ' + ch + '. Return URL: ' + d.redirect_uri);
        window.location.href = d.auth_url;
      } else {
        say('YouTube login: did not start. ' + (d.error || 'no auth url'), '#fca5a5');
      }
    } catch (e) { say('YouTube login: error ' + e, '#fca5a5'); }
  }

  async function metaLogin() {
    const tab = window.open('', '_blank');
    say('Meta login: checking the secure page on port 8443 ...', '#ffd300');
    try {
      const r = await fetch(hub + '/api/logins/meta_page');
      const d = await r.json();
      setMeta(d);
      if (d.ok) {
        say('Meta login: secure page is up (' + d.detail + '). The tab opens now.', '#6ee7b7');
        if (tab) tab.location = 'https://localhost:8443/meta/start';
        else say('Meta login: the browser blocked the tab. Use the direct link.', '#fca5a5');
      } else {
        if (tab) tab.close();
        say('Meta login: the secure page did not start. ' + (d.detail || 'no answer'), '#fca5a5');
      }
    } catch (e) {
      if (tab) tab.close();
      say('Meta login: error ' + e, '#fca5a5');
    }
  }

  function setMeta(d) {
    const sc = document.getElementById('metaScope');
    const pg = document.getElementById('metaPage');
    const list = (d && d.scopes) || [];
    sc.textContent = 'Rights in the next login (' + list.length + '): ' + (list.join(', ') || 'none');
    if (d && d.ok) {
      pg.style.color = '#6ee7b7';
      pg.textContent = 'Secure page: up on port ' + (d.port || 8443) + '.';
    } else {
      pg.style.color = '#fca5a5';
      pg.textContent = 'Secure page: down. ' + ((d && d.detail) || 'no answer');
    }
  }

  async function metaCheck() {
    try {
      const r = await fetch(hub + '/api/logins/meta_page');
      setMeta(await r.json());
    } catch (e) {
      setMeta({ ok: false, detail: String(e) });
    }
  }

  say('Page loaded at ' + location.href);
  boardStatus();
  metaCheck();
</script></body></html>"""


@app.route("/login")
def login_board_page():
    """One page that starts every login for YouTube, Facebook and Instagram."""
    log("[Login board] page opened")
    return LOGIN_BOARD_HTML


_LOGINS_CACHE = {"ts": 0.0, "data": None}


@app.route("/api/logins/status")
def api_logins_status():
    """State of every saved login, for the Logins tab. No token value is returned."""
    import time as _t
    if not request.args.get("refresh") and _LOGINS_CACHE["data"] is not None and (_t.time() - _LOGINS_CACHE["ts"]) < 60:
        return jsonify(_LOGINS_CACHE["data"])
    root_env = _read_env_dict(BASE_DIR / ".env")
    app_id = (root_env.get("META_APP_ID") or "").strip()
    app_secret = (root_env.get("META_APP_SECRET") or "").strip()
    app_token = f"{app_id}|{app_secret}" if app_id and app_secret else ""
    rows = []
    for ch in get_available_channels():
        row = {"channel": ch, "accounts": ACCOUNT_MAP.get(ch, {})}
        tok_file = CHANNELS_DIR / ch / "token.json"
        if tok_file.is_file():
            try:
                tok = json.loads(tok_file.read_text(encoding="utf-8"))
                scopes = [s.rsplit("/", 1)[-1] for s in (tok.get("scopes") or [])]
                refresh = bool(tok.get("refresh_token"))
                yt_ok = ("youtube.force-ssl" in scopes or "youtube.upload" in scopes) and refresh
                yt_err = None
                if yt_ok:
                    try:
                        from google.oauth2.credentials import Credentials as _GCreds
                        from google.auth.transport.requests import Request as _GReq
                        _c = _GCreds.from_authorized_user_info(tok)
                        _c.refresh(_GReq())
                    except Exception as _ge:
                        yt_ok = False
                        yt_err = str(_ge)[:120]
                row["yt"] = {"ok": yt_ok, "scopes": scopes, "refresh_token": refresh,
                             **({"error": yt_err} if yt_err else {})}
            except Exception as e:
                row["yt"] = {"ok": False, "scopes": [], "error": str(e)[:80]}
        else:
            row["yt"] = {"ok": False, "scopes": [], "error": "token.json missing"}
        ch_env = _read_env_dict(CHANNELS_DIR / ch / ".env")
        # The save writes both keys, but an older file may hold only one.
        tok = (ch_env.get("META_ACCESS_TOKEN")
               or ch_env.get("META_PAGE_ACCESS_TOKEN") or "").strip()
        if not tok:
            row["meta"] = {"ok": False, "publish_ok": False, "no_post": list(META_PUBLISH_SCOPES),
                           "missing": list(META_NEED_SCOPES),
                           "note": "no Meta token in the channel .env"}
        elif not app_token:
            row["meta"] = {"ok": False, "publish_ok": False, "no_post": list(META_PUBLISH_SCOPES),
                           "missing": list(META_NEED_SCOPES),
                           "note": "META_APP_SECRET is missing in the root .env"}
        else:
            try:
                dbg = requests.get("https://graph.facebook.com/v21.0/debug_token",
                                   params={"input_token": tok, "access_token": app_token},
                                   timeout=10).json().get("data") or {}
                scopes = dbg.get("scopes") or []
                missing = [s for s in META_NEED_SCOPES if s not in scopes]
                no_post = [s for s in META_PUBLISH_SCOPES if s not in scopes]
                row["meta"] = {"ok": not missing and not no_post,
                               "publish_ok": not no_post, "no_post": no_post,
                               "valid": bool(dbg.get("is_valid")),
                               "scopes": scopes, "missing": missing}
            except Exception as e:
                row["meta"] = {"ok": False, "missing": [], "error": str(e)[:80]}
        rows.append(row)
    payload = {"ok": True, "channels": rows}
    _LOGINS_CACHE["ts"] = _t.time()
    _LOGINS_CACHE["data"] = payload
    return jsonify(payload)


def _meta_page_probe():
    """True if this hub answers on its https port with our own ping."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # the local certificate is self-signed
            r = requests.get(LOGIN_HTTPS + "api/logins/ping", verify=False, timeout=2.5)
        return r.status_code == 200 and (r.json() or {}).get("hub") is True
    except Exception:
        return False


def meta_page_state():
    """Report the secure Meta page, and start it here when it is down.

    Returns (up, detail). The detail is a short reason the user can read.
    """
    if _meta_page_probe():
        return True, "answered on port %d" % META_LOGIN_PORT
    try:
        start_meta_https_server()
    except Exception as e:
        return False, str(e)[:200]
    for _ in range(10):
        time.sleep(0.3)
        if _meta_page_probe():
            return True, "started on port %d" % META_LOGIN_PORT
    return False, "the page did not answer after start on port %d" % META_LOGIN_PORT


@app.route("/api/logins/ping")
def api_logins_ping():
    return jsonify({"ok": True, "hub": True})


@app.route("/api/logins/meta_page")
def api_logins_meta_page():
    up, detail = meta_page_state()
    scopes, want_extra = meta_scopes_for_login()
    log(f"[Logins] secure Meta page: {'up' if up else 'DOWN'} ({detail}); "
        f"next login asks {len(scopes)} rights")
    return jsonify({"ok": up, "url": LOGIN_HTTPS + "meta/start", "page": LOGIN_HTTPS,
                    "port": META_LOGIN_PORT, "detail": detail,
                    "scopes": list(scopes), "extra": want_extra})


_CERT_LOCK = threading.Lock()


def _cert_pair_ok(cert, key):
    """True if these two files load together as a certificate and key."""
    import ssl
    try:
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(str(cert), str(key))
        return True
    except Exception:
        return False


def ensure_cert():
    """Make a self-signed certificate for localhost, once.

    A pair that does not load is replaced, so a half-written file cannot
    block the https page for good.
    """
    d = BASE_DIR / "_state"
    d.mkdir(parents=True, exist_ok=True)
    cert, key = d / "localhost_cert.pem", d / "localhost_key.pem"
    with _CERT_LOCK:
        if cert.is_file() and key.is_file() and _cert_pair_ok(cert, key):
            return cert, key
        return _make_cert(cert, key)


def _make_cert(cert, key):
    """Write a new self-signed pair. The caller holds _CERT_LOCK."""
    import ipaddress
    from datetime import datetime, timezone, timedelta
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    san = x509.SubjectAlternativeName([
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
    ])
    c = (x509.CertificateBuilder()
         .subject_name(name).issuer_name(name)
         .public_key(k.public_key())
         .serial_number(x509.random_serial_number())
         .not_valid_before(now - timedelta(days=1))
         .not_valid_after(now + timedelta(days=3650))
         .add_extension(san, critical=False)
         .sign(k, hashes.SHA256()))
    # Write both files through temp names, so a crash cannot leave half a pair.
    for path, data in (
        (key, k.private_bytes(serialization.Encoding.PEM,
                              serialization.PrivateFormat.TraditionalOpenSSL,
                              serialization.NoEncryption())),
        (cert, c.public_bytes(serialization.Encoding.PEM)),
    ):
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    if not _cert_pair_ok(cert, key):
        raise RuntimeError(f"the new certificate pair does not load: {cert}")
    log(f"[Logins] made a local certificate: {cert}")
    return cert, key


_META_HTTPS_SRV = None


def start_meta_https_server(port=None):
    """Serve this same app over https, because Facebook needs an https redirect."""
    global _META_HTTPS_SRV
    if _META_HTTPS_SRV is not None and port in (None, META_LOGIN_PORT):
        return _META_HTTPS_SRV
    import socket
    from werkzeug.serving import make_server
    port = port or META_LOGIN_PORT
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.settimeout(0.5)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(
                f"port {port} is already used by another program. Stop that program first.")
    finally:
        probe.close()
    cert, key = ensure_cert()
    srv = make_server("127.0.0.1", port, app, threaded=True,
                      ssl_context=(str(cert), str(key)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _META_HTTPS_SRV = srv
    return srv


def meta_scopes_for_login(want_extra=None):
    """The scope list for the next login, and whether the extra rights are in it.

    The extra rights are ON by default, because a token without
    pages_manage_engagement cannot write the first Facebook comment.
    Set META_EXTRA_SCOPES=0 in .env to turn them off, or use ?extra=0 on this
    page for one try. ?extra=1 forces them on for one try.

    Facebook answers "Invalid Scopes" and stops the whole login when the list
    holds one right that the app does not have. So the app must list each extra
    right in its Use cases first.
    """
    if want_extra is None:
        root_env = _read_env_dict(BASE_DIR / ".env")
        raw = (os.getenv("META_EXTRA_SCOPES")
               or root_env.get("META_EXTRA_SCOPES") or "1").strip().strip('"').lower()
        want_extra = raw not in ("0", "false", "no", "off")
    extra = META_EXTRA_SCOPES if want_extra else ()
    return META_BASE_SCOPES + extra, bool(want_extra)


@app.route("/meta/start")
def meta_oauth_start():
    """Send the browser to Facebook. This is the only Meta consent path."""
    root_env = _read_env_dict(BASE_DIR / ".env")
    app_id = (root_env.get("META_APP_ID") or os.getenv("META_APP_ID") or "").strip()
    if not app_id:
        return ("META_APP_ID is not in .env. Add it, then open this page again.", 400)
    arg = (request.args.get("extra") or "").strip()
    want_extra = True if arg == "1" else (False if arg == "0" else None)
    scopes, got_extra = meta_scopes_for_login(want_extra)
    from urllib.parse import urlencode
    log("[Meta] start consent -> Facebook, redirect_uri=" + META_REDIRECT)
    log("[Meta] scope asked (%d%s): %s" % (
        len(scopes), ", with the extra rights" if got_extra else ", base rights only",
        ",".join(scopes)))
    url = "https://www.facebook.com/v21.0/dialog/oauth?" + urlencode({
        "client_id": app_id,
        "redirect_uri": META_REDIRECT,
        "response_type": "token",
        "auth_type": "rerequest",
        "scope": ",".join(scopes),
    })
    return redirect(url, code=302)


@app.route("/meta/callback")
def meta_oauth_callback():
    """OAuth callback page: extracts #access_token from URL hash and saves to all 3 channels."""
    return """<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>Meta Token Auto-Refresh</title>
  <style>
    body { font-family: 'Segoe UI', sans-serif; background: #0b0f16; color: #f3f4f6; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
    .box { background: #131a24; border: 2px solid #ffd300; border-radius: 14px; padding: 32px; max-width: 540px; text-align: center; }
    h2 { color: #ffd300; margin-bottom: 12px; }
    .status { margin-top: 16px; font-size: 14px; line-height: 1.6; color: #d1d5db; }
    button { margin-top: 20px; background: #ffd300; color: #000; border: none; padding: 10px 22px; border-radius: 8px; font-weight: 700; cursor: pointer; }
  </style>
</head>
<body>
  <div class="box">
    <h2>🔑 Meta Token Auto-Refresh</h2>
    <div id="status" class="status">Reading token from Facebook login...</div>
    <button onclick="window.location.href='/'">← Back to Studio</button>
    <button onclick="window.close()" style="margin-left:8px;background:#1f2937;color:#fff;">Close Window</button>
  </div>
  <script>
    (async function() {
      const st = document.getElementById('status');
      const hash = window.location.hash.substring(1);
      const params = new URLSearchParams(hash);
      const query = new URLSearchParams(window.location.search);
      const token = params.get('access_token') || query.get('access_token');
      const err = query.get('error_description') || params.get('error_description');
      if (err) {
        st.innerHTML = '<span style="color:#ef4444">❌ Facebook Login Error: ' + err + '</span>';
        return;
      }
      if (!token) {
        st.innerHTML = '<span style="color:#ef4444">❌ No access_token found in redirect URL.</span>';
        return;
      }
      st.textContent = '⏳ Exchanging for permanent Page tokens across all 3 channels...';
      try {
        const apiUrl = window.location.pathname.startsWith('/yt-hub') ? '/yt-hub/api/meta/save_token' : '/api/meta/save_token';
        const res = await fetch(apiUrl, {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ access_token: token })
        });
        const data = await res.json();
        if (data.ok) {
          st.innerHTML = '<span style="color:#10b981">✅ ' + data.message + '</span>' +
            (data.warning ? '<br><br><span style="color:#ef4444">⚠️ ' + data.warning + '</span>' : '');
          if (window.opener && typeof window.opener.apCheckTokens === 'function') {
            window.opener.apCheckTokens();
          }
        } else {
          st.innerHTML = '<span style="color:#ef4444">❌ ' + (data.error || 'Failed to save token') + '</span>';
        }
      } catch (e) {
        st.innerHTML = '<span style="color:#ef4444">❌ Network error: ' + e + '</span>';
      }
    })();
  </script>
</body>
</html>"""


META_REQUIRED_SCOPES = META_BASE_SCOPES + META_EXTRA_SCOPES


def _meta_missing_rights(tokens, app_token):
    """Rights that each saved Page token does not have. The token is never shown.

    A token that misses one right fails that one action later, with a short
    error in the run log. So the login reports the gap here at once.
    """
    missing = {}
    for ch, tok in (tokens or {}).items():
        if not tok:
            missing[ch] = list(META_REQUIRED_SCOPES)
            continue
        if not app_token:
            missing[ch] = ["scope check needs META_APP_ID and META_APP_SECRET"]
            continue
        try:
            dbg = requests.get("https://graph.facebook.com/v21.0/debug_token",
                               params={"input_token": tok, "access_token": app_token},
                               timeout=10).json().get("data") or {}
            got = dbg.get("scopes") or []
            miss = [s for s in META_REQUIRED_SCOPES if s not in got]
            if miss:
                missing[ch] = miss
        except Exception as e:
            missing[ch] = ["scope check failed: " + str(e)[:80]]
    return missing


@app.route("/api/meta/save_token", methods=["POST"])
def api_meta_save_token():
    """Distribute a fresh Meta token across all 3 channels' .env files (permanent page tokens)."""
    body = request.get_json(silent=True) or {}
    tok = (body.get("access_token") or "").strip().strip('"').strip("'")
    if not tok:
        return jsonify({"ok": False, "error": "Missing access_token"})
    try:
        # Exchange short-lived user token for 60-day long-lived token when App ID + Secret are configured
        root_env = _read_env_dict(BASE_DIR / ".env")
        app_id = (root_env.get("META_APP_ID") or os.getenv("META_APP_ID") or "").strip()
        app_secret = (root_env.get("META_APP_SECRET") or os.getenv("META_APP_SECRET") or "").strip()
        app_token = f"{app_id}|{app_secret}" if app_id and app_secret else ""
        if app_id and app_secret:
            try:
                ex = requests.get(
                    "https://graph.facebook.com/v21.0/oauth/access_token",
                    params={
                        "grant_type": "fb_exchange_token",
                        "client_id": app_id,
                        "client_secret": app_secret,
                        "fb_exchange_token": tok,
                    },
                    timeout=10,
                ).json()
                if ex.get("access_token"):
                    tok = ex["access_token"]
                    log("[Meta] Exchanged short-lived token for long-lived token via fb_exchange_token")
            except Exception as ex_err:
                log(f"[Meta] fb_exchange_token failed (continuing with provided token): {ex_err}")

        r = requests.get(
            "https://graph.facebook.com/v21.0/me/accounts",
            params={"fields": "name,id,access_token,instagram_business_account", "access_token": tok},
            timeout=10
        ).json()
        if "data" not in r:
            err_msg = r.get("error", {}).get("message", str(r))
            return jsonify({"ok": False, "error": f"Graph API error: {err_msg}"})

        pages_by_id = {p.get("id"): p for p in r.get("data", []) if p.get("id")}

        # Fallback: if /me/accounts returned 0 or missed a page, query each channel's known FACEBOOK_PAGE_ID directly
        for ch in get_available_channels():
            env = _read_env_dict(CHANNELS_DIR / ch / ".env")
            pid = env.get("FACEBOOK_PAGE_ID", "").strip()
            if pid and pid not in pages_by_id:
                try:
                    pr = requests.get(
                        f"https://graph.facebook.com/v21.0/{pid}",
                        params={"fields": "name,id,access_token,instagram_business_account", "access_token": tok},
                        timeout=8
                    ).json()
                    if pr.get("id") and pr.get("access_token"):
                        pages_by_id[pr["id"]] = pr
                except Exception:
                    pass

        updated = []
        saved_tokens = {}
        for p in pages_by_id.values():
            p_name = p.get("name", "")
            p_id = p.get("id", "")
            p_token = p.get("access_token", "")
            ig_id = (p.get("instagram_business_account") or {}).get("id", "")
            target = None
            if p_id == "1441643909035205" or "Tiny Tunes" in p_name:
                target = "tinytunes"
            elif p_id == "1496710183518189" or "GTA" in p_name:
                target = "gta6_central"
            elif p_id == "1436885516178307" or "1%" in p_name or "Sharper" in p_name:
                target = "sharper_daily"
            elif "mansi" in p_name.lower():
                target = "mansi_wanders"
            if not target or not p_token:
                continue
            ch_env = CHANNELS_DIR / target / ".env"
            if not ch_env.exists():
                continue
            lines = ch_env.read_text(encoding="utf-8").splitlines()
            new_lines = []
            seen_page_tok = False
            for line in lines:
                if line.startswith("META_ACCESS_TOKEN="):
                    new_lines.append(f'META_ACCESS_TOKEN="{p_token}"')
                elif line.startswith("META_PAGE_ACCESS_TOKEN="):
                    new_lines.append(f'META_PAGE_ACCESS_TOKEN="{p_token}"')
                    seen_page_tok = True
                elif line.startswith("FACEBOOK_PAGE_ID="):
                    new_lines.append(f'FACEBOOK_PAGE_ID="{p_id}"')
                elif ig_id and line.startswith("INSTAGRAM_ACCOUNT_ID="):
                    new_lines.append(f'INSTAGRAM_ACCOUNT_ID="{ig_id}"')
                else:
                    new_lines.append(line)
            if not seen_page_tok:
                new_lines.append(f'META_PAGE_ACCESS_TOKEN="{p_token}"')
            bak = ch_env.with_name(ch_env.name + ".bak_logins_" + time.strftime("%Y%m%d_%H%M%S"))
            shutil.copy2(ch_env, bak)
            ch_env.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
            log(f"[Meta] {target}: wrote the page token (backup {bak.name})")
            updated.append(f"{target} ({p_name})")
            saved_tokens[target] = p_token

        if not updated:
            return jsonify({
                "ok": False,
                "error": "Facebook returned 0 pages for this token. Click 'Refresh Meta Token' again, click 'Edit settings' on Facebook's popup, and make sure all 3 Pages are checked (or paste a Page/User token from Graph API Explorer)."
            })
        log(f"[Meta Token] Updated permanent page tokens for: {', '.join(updated)}")
        message = f"Updated {len(updated)} channels: {', '.join(updated)}"
        warning = ""
        missing_now = _meta_missing_rights(saved_tokens, app_token)
        if missing_now:
            parts = [f"{ch}: {', '.join(m)}" for ch, m in missing_now.items()]
            warning = ("These new tokens miss rights, so some actions will fail -> "
                       + "; ".join(parts)
                       + ". Add each missing right in the Meta app "
                         "(Use cases -> Customize -> Add), then open this login again.")
            log("[Meta] MISSING RIGHTS after login: " + "; ".join(parts))
        else:
            log("[Meta] all asked rights came back on the new Page tokens")
        return jsonify({"ok": True, "updated": updated, "missing": missing_now,
                        "warning": warning, "message": message})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})

@app.route("/api/autopilot/inject_car_puzzles", methods=["POST"])
def api_inject_car_puzzles():
    """Inject batch_car_01 MP4s into sharper_daily queue."""
    batch_dir = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\batch_car_01")
    mf = batch_dir / "batch_car_01_manifest.json"
    if not mf.exists():
        return jsonify({"ok": False, "error": "batch_car_01_manifest.json not found"})
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    queue = _load_queue_for("sharper_daily")
    existing = {it.get("id") for it in queue}
    added = 0
    for entry in manifest:
        vid_id = f"car_batch01_{entry['index']:02d}"
        if vid_id in existing:
            continue
        fp = Path(entry["file"])
        if not fp.exists():
            continue
        import datetime as _dt
        queue.append({
            "id": vid_id,
            "slug": f"car_puzzle_{entry['index']:02d}",
            "channel": "sharper_daily",
            "title": entry.get("yt_title", "")[:60],
            "hook": "CAN YOU TRACK IT?",
            "yt_title": entry.get("yt_title", ""),
            "description": entry.get("yt_description", ""),
            "tags": entry.get("yt_tags", []),
            "ig_caption": entry.get("ig_caption", ""),
            "fb_caption": entry.get("fb_caption", ""),
            "pinned_comment": entry.get("pinned_comment_bait", ""),
            "answer": entry.get("answer", ""),
            "answer_at_6h": entry.get("answer_at_6h", ""),
            "video_file": fp.name,
            "video_path": str(fp),
            "thumbnail_path": "",
            "type": entry.get("type", "taxi_highway"),
            "is_image_only": fp.suffix.lower() == ".png",
            "status": "SCHEDULED",
            "order": 100 + entry["index"],
            "generated_at": _dt.datetime.utcnow().isoformat() + "Z",
            "published_at": None,
            "live_urls": {}
        })
        added += 1
    _save_queue_for("sharper_daily", queue)
    log(f"[Autopilot] Injected {added} car puzzles into sharper_daily")
    return jsonify({"ok": True, "added": added, "total_scheduled": sum(1 for it in queue if it.get("status") == "SCHEDULED")})

@app.route("/api/autopilot/inject_all_puzzles", methods=["POST"])
def api_inject_all_puzzles():
    """Inject all puzzle batches, generate clickbait thumbnails, and put last 3 generated videos next."""
    try:
        from puzzle_injector import inject_all_puzzles_and_thumbs
        res = inject_all_puzzles_and_thumbs(regenerate_thumbs=False)
        log(f"[Autopilot] Injected {res['added']} puzzles | {res['thumbs_created']} clickbait thumbs | Next 3: {res['next_3']}")
        return jsonify(res)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})

@app.route("/api/autopilot/post_now", methods=["POST"])
def api_autopilot_post_now():
    """Post 1 video per channel right now (background thread, real exit status kept)."""
    if AUTOPILOT_JOB.get("running"):
        return jsonify({
            "ok": False,
            "error": f"A run is already in progress (started {AUTOPILOT_JOB.get('started_at')}). Wait for it to finish.",
        }), 409

    def _run():
        # Every line the autopilot prints goes straight to a dated file, so a
        # per-platform upload error is still readable after the run. The UI keeps
        # its 40-line tail, but that tail is now derived from this file instead of
        # being the only surviving copy of the output.
        run_log_path = LOG_DIR / f"autopilot_{time.strftime('%Y-%m-%d_%H%M%S')}.log"
        AUTOPILOT_JOB.update(running=True, started_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                             finished_at=None, returncode=None, ok=None, error=None, log_tail=[],
                             log_file=str(run_log_path), log_name=run_log_path.name)
        env = os.environ.copy()
        # stdout is a file here; Windows Python then still defaults to cp1252 and the
        # autopilot's emoji prints would kill it instantly. Force UTF-8.
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        # stdout is a file, so Python block-buffers by default and the run's "live"
        # log stayed empty for 14 minutes on 2026-12-08 until the process exited.
        env["PYTHONUNBUFFERED"] = "1"
        try:
            with open(run_log_path, "w", encoding="utf-8", errors="replace") as fh:
                fh.write(f"# three_channel_autopilot.py --now --force | started {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                fh.flush()
                proc = subprocess.Popen(
                    [sys.executable, str(BASE_DIR / "three_channel_autopilot.py"), "--now", "--force"],
                    stdout=fh, stderr=subprocess.STDOUT,
                    cwd=str(BASE_DIR), env=env,
                )
                try:
                    returncode = proc.wait(timeout=1800)
                    timed_out = False
                except subprocess.TimeoutExpired:
                    # Killing the child keeps whatever it already printed on disk.
                    proc.kill()
                    proc.wait()
                    returncode = proc.returncode
                    timed_out = True
                fh.write(f"\n# finished {time.strftime('%Y-%m-%d %H:%M:%S')} (exit {returncode})\n")

            lines = [ln.rstrip() for ln in run_log_path.read_text(encoding="utf-8", errors="replace").splitlines()
                     if ln.strip() and not ln.startswith("# ")]
            tail = lines[-40:]
            ok = (returncode == 0) and not timed_out
            err_msg = None
            if timed_out:
                err_msg = "Timed out after 30 minutes"
                if not tail:
                    tail = [err_msg]
            elif not ok:
                err_msg = tail[-1] if tail else f"exit code {returncode}"
            elif not tail:
                tail = [f"no output (exit {returncode}) — see {run_log_path.name}"]
            AUTOPILOT_JOB.update(
                running=False, finished_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                returncode=returncode, ok=ok, log_tail=tail, error=err_msg,
            )
            log(f"[Autopilot] Run finished (exit {returncode}) — log: {run_log_path.name} — {tail[-1] if tail else 'no output'}")
        except Exception as e:
            AUTOPILOT_JOB.update(running=False, finished_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                                 ok=False, error=str(e), log_tail=[str(e)])
            log(f"[Autopilot] Error: {e}")

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"ok": True, "message": "Posting 1 video per channel now — live log appears below (takes a few minutes)."})


# =========================================================================
# PLATFORM SYNC & RETRY MISSING PLATFORMS ONLY
# =========================================================================

@app.route("/api/sync/status")
def api_sync_status():
    """List published videos that are missing a platform this channel uses."""
    out = {}
    for ch in get_available_channels():
        q = _load_queue_for(ch)
        # Only the platforms this channel publishes to (platform_targets.json);
        # otherwise a switched-off account keeps showing as a manual fix.
        sync_targets = [p for p in ("youtube", "facebook", "instagram")
                        if p in channel_targets(ch)]
        in_sync_count = 0
        missing_items = []
        review_items = []
        for it in q:
            title = (it.get("yt_title") or it.get("title") or it.get("video_file", ""))[:65]
            # One pass: a failed upload on a switched-off platform is listed for
            # review even when the item has nothing missing any more.
            note = review_note(it)
            if note:
                review_items.append({"id": it.get("id"), "title": title, "note": note})
            # PARTIAL items (some platforms live, some missing) belong here too, so
            # they are visible and can be marked or posted instead of staying hidden.
            if it.get("status") not in ("PUBLISHED", "PARTIAL"):
                continue
            urls = it.get("live_urls") or {}
            missing = [p for p in sync_targets if not urls.get(p)]
            if not missing:
                in_sync_count += 1
                continue
            vp = Path(it.get("video_path", ""))
            pf = it.get("publish_failures") or it.get("platform_failures") or {}
            parked_dates = sorted(
                str(v.get("retry_after") or "")[:10]
                for v in pf.values()
                if isinstance(v, dict) and v.get("retry_after")
            )
            missing_items.append({
                "id": it.get("id"),
                "status": it.get("status"),
                "dead_letter": bool(it.get("dead_letter")),
                "parked_until": parked_dates[-1] if parked_dates else "",
                "title": title,
                "file": it.get("video_file", ""),
                "thumbnail_file": it.get("thumbnail_file", ""),
                "file_exists": vp.exists() and vp.is_file(),
                "youtube": bool(urls.get("youtube")),
                "facebook": bool(urls.get("facebook")),
                "instagram": bool(urls.get("instagram")),
                "missing": missing,
            })
        out[ch] = {"in_sync": in_sync_count, "missing_items": missing_items,
                   "review_items": review_items}
    return jsonify({"channels": out})


SYNC_PLATFORMS = ("youtube", "facebook", "instagram")


def _sync_gaps(ch: str, item: dict) -> list:
    """Platforms this channel uses that the item still misses and sync can retry.

    Parked gaps (failed MAX_PLATFORM_FAILURES times, still cooling off) are left
    out, so a sync click cannot burn a cool-off. Telegram has no retry path here.
    """
    if item.get("status") == "WONT_POST":
        # Closed by hand: the video file is gone, so no click or batch may
        # retry this item and re-open its gaps.
        return []
    urls = item.get("live_urls") or {}
    parked = set(blocked_platforms(item))
    # targets_for(), not channel_targets(): an image-only item has no video for
    # YouTube, so a PNG must not be queued for a video upload.
    targets = targets_for({**item, "channel": ch})
    return [p for p in SYNC_PLATFORMS
            if p in targets and p not in parked and not urls.get(p)]


def _retry_item_missing(ch: str, video_id: str) -> dict:
    """Publish ONLY the missing platforms for a single video and merge live_urls."""
    q = _load_queue_for(ch)
    target = next((it for it in q if it.get("id") == video_id), None)
    if not target:
        return {"ok": False, "error": "Video not found"}
    if target.get("status") == "WONT_POST":
        return {"ok": False, "closed": True,
                "error": target.get("closed_reason") or "Item closed"}

    urls = dict(target.get("live_urls") or {})
    gaps = _sync_gaps(ch, target)
    if not gaps:
        parked = blocked_platforms(target)
        if parked:
            failures = target.get("publish_failures") or {}
            until = ", ".join(str((failures.get(p) or {}).get("retry_after") or "")[:10] for p in parked)
            return {"ok": True, "parked": parked,
                    "message": f"{', '.join(parked)} parked after repeated failures (next try {until}); nothing else to retry"}
        return {"ok": True, "message": "Already in sync (every platform this channel uses is posted)"}

    need_yt = "youtube" in gaps
    need_fb = "facebook" in gaps
    need_ig = "instagram" in gaps

    # Stop before the upload when a Meta platform is missing and its token is dead.
    # Otherwise this retry is exactly what writes a failure record for a token the
    # operator has not pasted yet. The helper ignores flags that are False.
    blocked = _meta_publish_blocked({"facebook": need_fb, "instagram": need_ig}, ch)
    if blocked:
        return {"ok": False, "blocked": True, "error": blocked}

    vp = Path(target.get("video_path", ""))
    if not vp.exists():
        return {"ok": False, "error": f"File missing: {vp.name}"}

    ch_dir = get_channel_dir(ch)
    env_file = ch_dir / ".env" if (ch_dir / ".env").exists() else BASE_DIR / ".env"
    token_file = ch_dir / "token.json" if (ch_dir / "token.json").exists() else BASE_DIR / "token.json"
    pipeline = KidsShortsPipeline(env_file=env_file, token_file=token_file)

    thumb_p = Path(target["thumbnail_path"]) if target.get("thumbnail_path") else None
    platforms = {"youtube": need_yt, "facebook": need_fb, "instagram": need_ig, "telegram": False}
    log(f"[Sync] Retrying {ch}/{video_id} for missing platforms: {[k for k, v in platforms.items() if v]}")

    res = pipeline.publish_video(
        vp,
        target.get("yt_title") or target.get("title", "Video"),
        target.get("description", ""),
        target.get("tags", []),
        platforms=platforms,
        ig_caption=target.get("ig_caption"),
        fb_caption=target.get("fb_caption"),
        fb_title=target.get("fb_title"),
        thumbnail_path=thumb_p,
        thumb_offset_ms=target.get("thumb_offset_ms", 2500),
        pinned_comment=target.get("pinned_comment"),
        first_comment=target.get("first_comment"),
    )

    # Merge newly succeeded URLs without overwriting already-posted ones
    for plat in ("youtube", "facebook", "instagram", "telegram"):
        if res.get(plat):
            urls[plat] = res[plat]

    # Route through the autopilot failure/parking ledger so missing-platform retries count toward parking
    try:
        import three_channel_autopilot as _ap
        _ap.mark_published(ch, video_id, res, platforms,
                           getattr(pipeline, "last_errors", None),
                           getattr(pipeline, "last_comment_state", None))
    except Exception as le:
        log(f"[Sync] Ledger update fallback ({le}); saving merged live_urls")
        q2 = _load_queue_for(ch)
        for it in q2:
            if it.get("id") == video_id:
                it["live_urls"] = urls
                break
        _save_queue_for(ch, q2)
    merged = dict(target)
    merged["live_urls"] = urls
    drive_after_publish(ch, merged)
    return {"ok": True, "live_urls": urls}


@app.route("/api/sync/retry_one", methods=["POST"])
def api_sync_retry_one():
    body = request.get_json(silent=True) or {}
    ch = body.get("channel")
    vid = body.get("video_id")
    if not ch or not vid:
        return jsonify({"ok": False, "error": "channel and video_id required"}), 400

    # Answer in the page, not only in the log, when Meta cannot take this item.
    item = next((x for x in _load_queue_for(ch) if x.get("id") == vid), None)
    if item:
        needs_meta = {p: True for p in missing_platforms(item) if p in ("facebook", "instagram")}
        blocked = _meta_publish_blocked(needs_meta, ch)
        if blocked:
            return jsonify({"ok": False, "error": blocked}), 409

    def _job():
        try:
            r = _retry_item_missing(ch, vid)
            log(f"[Sync] Done {ch}/{vid}: {r}")
        except Exception as e:
            log(f"[Sync] Error {ch}/{vid}: {e}")

    threading.Thread(target=_job, daemon=True).start()
    return jsonify({"ok": True, "message": f"Retrying missing platforms for {vid} in background!"})


@app.route("/api/sync/mark_posted", methods=["POST"])
def api_sync_mark_posted():
    """Record a platform as posted by hand (URL/ID optional) so the sync tab reflects reality."""
    body = request.get_json(silent=True) or {}
    ch = body.get("channel")
    vid = body.get("video_id")
    platform = (body.get("platform") or "").strip().lower()
    url = (body.get("url") or "").strip()
    if not ch or not vid or platform not in ("youtube", "facebook", "instagram"):
        return jsonify({"ok": False, "error": "channel, video_id, platform required"}), 400
    q = _load_queue_for(ch)
    target = next((it for it in q if it.get("id") == vid), None)
    if not target:
        return jsonify({"ok": False, "error": "Video not found"}), 404
    urls = dict(target.get("live_urls") or {})
    urls[platform] = {"url": url if url else "manual", "manual": True}
    target["live_urls"] = urls
    # The ledger decides: every platform this channel uses must have a result.
    # Hardcoding youtube+facebook+instagram marked tinytunes items PARTIAL forever.
    finalize(target)
    _save_queue_for(ch, q)
    log(f"[Sync] Marked {ch}/{vid} {platform} as posted (manual): {url or 'manual'}")
    return jsonify({"ok": True, "live_urls": urls, "status": target["status"],
                    "missing": target.get("platform_gaps") or []})


@app.route("/api/sync/retry_batch", methods=["POST"])
def api_sync_retry_batch():
    body = request.get_json(silent=True) or {}
    ch = body.get("channel", "tinytunes")
    limit = int(body.get("limit", 3))

    def _job():
        q = _load_queue_for(ch)
        # Ledger truth, not hardcoded youtube+facebook+instagram: a channel that
        # does not use Instagram was retrying the same three items on every click
        # and logging "Finished" without uploading anything.
        candidates = [
            (it["id"], gaps) for it in q
            if it.get("status") in ("PUBLISHED", "PARTIAL")
            and Path(it.get("video_path", "")).is_file()
            and (gaps := _sync_gaps(ch, it))
        ]
        if not candidates:
            log(f"[Sync Batch] Nothing to sync for {ch}: every live item has all of its platforms")
            return
        total = min(limit, len(candidates))
        for idx, (vid, gaps) in enumerate(candidates[:limit], 1):
            try:
                log(f"[Sync Batch {idx}/{total}] Retrying {ch}/{vid} for {', '.join(gaps)}...")
                r = _retry_item_missing(ch, vid)
                if isinstance(r, dict) and r.get("blocked"):
                    log(f"[Sync Batch] Stopped: {r.get('error')}")
                    return
            except Exception as e:
                log(f"[Sync Batch] Error {vid}: {e}")
            if idx < total:
                time.sleep(30)
        log(f"[Sync Batch] Finished {ch}")

    threading.Thread(target=_job, daemon=True).start()
    return jsonify({"ok": True, "message": f"Retrying next {limit} out-of-sync videos for {ch} in background!"})


# =========================================================================
# WEB DASHBOARD HTML TEMPLATE
# =========================================================================
HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>AI Shorts Studio — Multi-Channel Autopilot</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&family=Bebas+Neue&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #0b0f16;
      --card: #131a24;
      --card-border: #1f2937;
      --accent: #ffd300;
      --accent-hover: #ffc400;
      --text: #f3f4f6;
      --text-muted: #9ca3af;
      --success: #10b981;
      --danger: #ef4444;
      --primary: #3b82f6;
      --purple: #8b5cf6;
      --teal: #14b8a6;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Poppins', sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 24px;
      min-height: 100vh;
    }
    
    /* Header */
    .header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--card-border);
      margin-bottom: 24px;
      flex-wrap: wrap;
      gap: 16px;
    }
    .logo-area { display: flex; align-items: center; gap: 14px; }
    .logo-badge {
      background: var(--accent);
      color: #000;
      font-weight: 800;
      padding: 8px 14px;
      border-radius: 12px;
      font-size: 20px;
      box-shadow: 0 0 15px rgba(255, 211, 0, 0.3);
    }
    .title h1 { font-size: 22px; font-weight: 700; letter-spacing: -0.5px; }
    .title p { font-size: 13px; color: var(--text-muted); }
    
    .header-actions {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .channel-selector {
      display: flex;
      align-items: center;
      gap: 10px;
      background: var(--card);
      padding: 6px 14px;
      border-radius: 12px;
      border: 1px solid var(--card-border);
    }
    select, input[type="text"], input[type="number"], textarea {
      background: #090d13;
      color: var(--text);
      border: 1px solid var(--card-border);
      padding: 10px 14px;
      border-radius: 8px;
      font-family: inherit;
      font-size: 13px;
    }
    select:focus, input:focus, textarea:focus {
      outline: none;
      border-color: var(--accent);
    }
    
    .btn {
      padding: 10px 18px;
      border-radius: 10px;
      font-weight: 700;
      cursor: pointer;
      border: none;
      font-family: inherit;
      transition: all 0.2s;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
    }
    .btn-accent { background: var(--accent); color: #000; }
    .btn-accent:hover { background: var(--accent-hover); transform: translateY(-1px); }
    .btn-secondary { background: #1f2937; color: var(--text); }
    .btn-secondary:hover { background: #374151; }
    .btn-outline { background: transparent; border: 1px solid var(--card-border); color: var(--text-muted); }
    .btn-outline:hover { border-color: var(--text); color: var(--text); }
    
    /* Layout */
    .grid { display: grid; grid-template-columns: 2.2fr 1fr; gap: 24px; }
    @media (max-width: 1024px) { .grid { grid-template-columns: 1fr; } }
    
    .card {
      background: var(--card);
      border: 1px solid var(--card-border);
      border-radius: 16px;
      padding: 24px;
      margin-bottom: 24px;
    }
    .card-title {
      font-size: 16px;
      font-weight: 700;
      margin-bottom: 16px;
      display: flex;
      align-items: center;
      gap: 10px;
    }

    /* Tabs */
    .tabs-nav {
      display: flex;
      gap: 8px;
      background: #090d13;
      padding: 6px;
      border-radius: 12px;
      margin-bottom: 20px;
      border: 1px solid var(--card-border);
      overflow-x: auto;
    }
    .tab-btn {
      flex: 1;
      padding: 12px 16px;
      background: transparent;
      color: var(--text-muted);
      border: none;
      border-radius: 8px;
      cursor: pointer;
      font-weight: 600;
      font-family: inherit;
      font-size: 13px;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      transition: all 0.2s;
      white-space: nowrap;
    }
    .tab-btn.active {
      background: var(--card);
      color: var(--accent);
      box-shadow: 0 2px 8px rgba(0,0,0,0.3);
      border: 1px solid var(--card-border);
    }
    .tab-pane { display: none; }
    .tab-pane.active { display: block; }

    .filter-pill {
      background: #101622;
      color: var(--text-muted);
      border: 1px solid var(--card-border);
      border-radius: 20px;
      padding: 6px 14px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s;
    }
    .filter-pill:hover, .filter-pill.active {
      background: var(--card-border);
      color: #fff;
      border-color: var(--accent);
    }
    
    /* Form groups */
    .form-group { margin-bottom: 16px; }
    .form-label { display: block; font-size: 12px; font-weight: 600; color: var(--text-muted); margin-bottom: 6px; }
    .form-control { width: 100%; }
    .form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
    
    /* Platform checkboxes */
    .platform-selector {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      margin: 14px 0;
      background: #090d13;
      padding: 12px 16px;
      border-radius: 10px;
      border: 1px solid var(--card-border);
    }
    .platform-item {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      cursor: pointer;
    }
    .platform-item input[type="checkbox"] {
      accent-color: var(--accent);
      cursor: pointer;
      width: 16px;
      height: 16px;
    }

    /* Badges */
    .badges { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 18px; }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 12px;
      border-radius: 20px;
      font-size: 12px;
      font-weight: 600;
    }
    .badge-ok { background: rgba(16, 185, 129, 0.15); color: var(--success); border: 1px solid var(--success); }
    .badge-err { background: rgba(239, 68, 68, 0.15); color: var(--danger); border: 1px solid var(--danger); }
    
    /* Progress & Console */
    .progress-bar {
      height: 10px;
      background: #090d13;
      border-radius: 6px;
      overflow: hidden;
      margin: 14px 0;
      border: 1px solid var(--card-border);
    }
    .progress-fill {
      height: 100%;
      background: linear-gradient(90deg, #ffd300, #ff8400);
      width: 0%;
      transition: width 0.3s;
    }
    .console-logs {
      background: #070a0f;
      border: 1px solid var(--card-border);
      border-radius: 10px;
      padding: 14px;
      height: 220px;
      overflow-y: auto;
      font-family: 'Consolas', monospace;
      font-size: 12px;
      color: #9ca3af;
      line-height: 1.6;
    }
    .console-logs p { margin-bottom: 2px; }
    
    /* Table */
    table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 13px; }
    th, td { padding: 12px; text-align: left; border-bottom: 1px solid var(--card-border); }
    th { color: var(--text-muted); font-size: 11px; text-transform: uppercase; font-weight: 600; }
    a { color: var(--accent); text-decoration: none; font-weight: 600; }
    a:hover { text-decoration: underline; }

    /* Drop zone */
    .drop-zone {
      border: 2px dashed var(--card-border);
      border-radius: 12px;
      padding: 30px;
      text-align: center;
      background: #090d13;
      cursor: pointer;
      transition: all 0.2s;
    }
    .drop-zone:hover { border-color: var(--accent); background: #0e141e; }
    .drop-zone p { color: var(--text-muted); font-size: 13px; margin-top: 8px; }

    /* Modal */
    .modal {
      display: none;
      position: fixed;
      top: 0; left: 0; width: 100%; height: 100%;
      background: rgba(0,0,0,0.8);
      z-index: 1000;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }
    .modal.active { display: flex; }
    .modal-content {
      background: var(--card);
      border: 1px solid var(--card-border);
      border-radius: 16px;
      max-width: 800px;
      width: 100%;
      max-height: 85vh;
      overflow-y: auto;
      padding: 28px;
    }
    .modal-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      border-bottom: 1px solid var(--card-border);
      padding-bottom: 12px;
    }
  </style>
</head>
<body>

  <!-- Top Navigation Header -->
  <div class="header">
    <div class="logo-area">
      <div class="logo-badge">⚡ STUDIO</div>
      <div class="title">
        <h1>Multi-Channel AI Shorts Studio</h1>
        <p>Autonomous Production, YouTube Link Repurposing & Direct Multi-Platform Posting</p>
      </div>
    </div>
    <div class="header-actions">
      <button class="btn btn-outline" onclick="openManual()">📖 Guide & Manual</button>
      <div class="channel-selector">
        <span style="font-size: 12px; color: var(--text-muted); font-weight: 600;">Channel:</span>
        <select id="channelSelect" onchange="switchChannel(this.value)">
          <!-- Populated dynamically via JS -->
        </select>
        <button class="btn btn-secondary" onclick="promptNewChannel()">➕ New Channel</button>
      </div>
    </div>
  </div>

  <!-- Active Channel Clarity Banner -->
  <div id="activeChannelBanner" style="background: linear-gradient(90deg, rgba(244,114,182,0.14), rgba(59,130,246,0.10)); border: 2px solid var(--accent); border-radius: 14px; padding: 14px 20px; margin-bottom: 18px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
    <div>
      <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: var(--text-muted); font-weight: 700;">🎯 Currently Uploading &amp; Automating For</div>
      <div id="bannerChannelTitle" style="font-size: 20px; font-weight: 800; color: #fff; margin-top: 2px;">Loading...</div>
    </div>
    <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
      <div id="bannerCreds" style="display: flex; gap: 6px; flex-wrap: wrap;"></div>
      <button class="btn btn-secondary" onclick="connectActiveYouTube()" style="padding: 7px 12px; font-size: 12px;">🔗 Connect YouTube</button>
      <button class="btn btn-secondary" onclick="apOpenMetaLogin()" style="padding: 7px 12px; font-size: 12px;">🔑 Connect Meta (FB/IG)</button>
      <a href="/login" target="_blank" title="One page for YouTube, Facebook and Instagram logins."
         style="font-size: 12px; color: #f9a8d4; text-decoration: none; border: 1px solid #f472b6; border-radius: 8px; padding: 7px 12px; font-weight: 700;">🔑 All logins ↗</a>
      <a href="https://localhost:8443/meta/start" target="_blank" title="Secure page on port 8443. Click the Meta button first if it does not open."
         style="font-size: 12px; color: #60a5fa; text-decoration: none; border: 1px dashed #374151; border-radius: 8px; padding: 7px 12px;">🔗 Meta login page ↗</a>
    </div>
  </div>

  <div class="grid">
    <!-- Left Column: Master Publishing Center -->
    <div>
      <div class="card">
        <!-- Channel tabs: options live inside the dynamic Channel Studio -->
        <div class="tabs-nav">
          <button class="tab-btn active" data-tab="tab-studio" onclick="switchTab('tab-studio')">
            🎬 Channel Studio
          </button>
          <button class="tab-btn" data-tab="tab-direct" onclick="switchTab('tab-direct')">
            📤 Direct Media Publisher
          </button>
          <button class="tab-btn" data-tab="tab-review" onclick="switchTab('tab-review')">
            📺 Review &amp; Schedule Queue <span id="queueNavBadge" style="background: var(--accent); color: #000; font-weight: 800; border-radius: 8px; padding: 2px 7px; font-size: 11px; margin-left: 4px;">0</span>
          </button>
          <button class="tab-btn" data-tab="tab-night" onclick="switchTab('tab-night')">
            🌙 Night Batch (3–9 AM IST)
          </button>
          <button class="tab-btn" data-tab="tab-intel" onclick="switchTab('tab-intel')">
            📊 All-Channel Tape
          </button>
          <button class="tab-btn" data-tab="tab-logins" onclick="switchTab('tab-logins')">
            🔑 Logins &amp; Accounts
          </button>
        </div>

        <!-- TAB: VIDEO INTELLIGENCE (read-only, no AI, no cost) -->
        <div id="tab-intel" class="tab-pane">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div>
              <h3 style="color:#38bdf8; font-size:16px; font-weight:700; margin:0;">📊 Video Intelligence</h3>
              <p style="font-size:12px; color:var(--text-muted); margin:4px 0 0;">
                One tape for every channel. Reads the files on disk only: no upload, no queue change, no paid service.<br>
                Loop: generate → post → measure → change the next video. The measure step covers YouTube until the Meta rights and the Reporting API are on.
              </p>
            </div>
            <button class="btn btn-secondary" style="padding:7px 12px; font-size:12px;" onclick="loadVideoIntel()">🔄 Refresh</button>
          </div>
          <div id="viSummary" style="display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:16px;"></div>
          <div id="viMatrix" style="margin-bottom:16px;"></div>
          <div id="viBody"><div style="color:var(--text-muted); font-size:13px;">Loading analysis...</div></div>
        </div>

        <!-- TAB: CHANNEL STUDIO — options change with the selected channel -->
        <div id="tab-studio" class="tab-pane active">
          <p style="color: var(--text-muted); font-size: 13px; margin-bottom: 14px;">
            Options below change automatically for the selected channel. Everything you generate can go straight into the queue or publish immediately.
          </p>
          <div id="channelStudio">
            <div style="color: var(--text-muted); font-size: 13px;">Loading channel options...</div>
          </div>
        </div>

        <!-- TAB: DIRECT MEDIA PUBLISHER -->
        <div id="tab-direct" class="tab-pane">
          <h3 style="color:#38bdf8; font-size:16px; font-weight:700; margin:0 0 6px;">📤 Direct Media Publisher</h3>
          <p style="font-size:12px; color:var(--text-muted); margin:0 0 12px;">Upload or point to a local video/image and publish directly to the active channel's enabled platforms.</p>
          <div class="drop-zone" id="dropZone" onclick="document.getElementById('directFileInput').click()" style="border:2px dashed var(--card-border); border-radius:12px; padding:18px; text-align:center; cursor:pointer; margin-bottom:12px;">
            <input type="file" id="directFileInput" style="display:none;" accept="video/*,image/*" onchange="if(this.files && this.files[0]){selectedDirectFile=this.files[0]; document.getElementById('dropFileName').innerText='Selected: '+selectedDirectFile.name;}" />
            <div id="dropFileName" style="font-size:13px; color:var(--text-muted);">Click to choose a video or image file, or enter a local path below</div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Local File Path (optional)</label>
              <input type="text" id="directLocalPath" placeholder="C:\path\to\video.mp4" />
            </div>
            <div class="form-group">
              <label>Context / Prompt for AI Metadata</label>
              <input type="text" id="directContext" placeholder="e.g. 40s F1 NYC puzzle..." />
            </div>
          </div>
          <div style="margin-bottom:10px;">
            <button class="btn btn-secondary" type="button" onclick="generateDirectMeta()">✨ Generate AI Metadata</button>
          </div>
          <div class="form-row">
            <div class="form-group"><label>Title</label><input type="text" id="directTitle" placeholder="Video title" /></div>
            <div class="form-group"><label>Subtitle / Hook</label><input type="text" id="directSubtitle" placeholder="On-screen hook" /></div>
          </div>
          <div class="form-group"><label>Caption / Description</label><textarea id="directCaption" rows="3" placeholder="Caption..."></textarea></div>
          <div class="form-group"><label>Tags (comma-separated)</label><input type="text" id="directTags" placeholder="Shorts, BrainTeaser" /></div>
          <div style="display:flex; gap:18px; align-items:center; margin:10px 0 14px; font-size:13px;">
            <label><input type="checkbox" id="directCleanMode" checked /> Clean Mode (no extra overlays)</label>
            <label><input type="checkbox" id="directBurnSub" /> Burn Subtitle</label>
          </div>
          <button class="btn btn-primary" id="runDirectBtn" type="button" onclick="runDirectPublish()">🚀 Publish Now</button>
        </div>

        <!-- TAB: REVIEW & SCHEDULE QUEUE -->
        <div id="tab-review" class="tab-pane">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
            <h3 style="color:#38bdf8; font-size:16px; font-weight:700; margin:0;">📺 Review &amp; Schedule Queue</h3>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <button class="btn btn-secondary" onclick="setQueueFilter('unuploaded')">Unuploaded (<span id="countUnuploaded">0</span>)</button>
              <button class="btn btn-secondary" onclick="setQueueFilter('scheduled')">Scheduled (<span id="countScheduled">0</span>)</button>
              <button class="btn btn-secondary" onclick="setQueueFilter('blocked')">Blocked (<span id="countBlocked">0</span>)</button>
              <button class="btn btn-secondary" onclick="setQueueFilter('published')">Published (<span id="countPublished">0</span>)</button>
              <button class="btn btn-secondary" onclick="setQueueFilter('all')">All (<span id="countAll">0</span>)</button>
              <button class="btn btn-secondary" onclick="loadQueue()">🔄</button>
            </div>
          </div>
          <div id="queueCardsGrid" style="display:flex; flex-direction:column; gap:10px;">
            <div style="color:var(--text-muted); font-size:13px;">Loading queue...</div>
          </div>
        </div>

               <!-- TAB 6: NIGHT BATCH LINKS (3 AM - 9 AM IST) -->
        <div id="tab-night" class="tab-pane">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div>
              <h3 style="color:#38bdf8; font-size:16px; font-weight:700;">🌙 Overnight Batch Link Processor (3:00 AM – 9:00 AM IST)</h3>
              <p style="font-size:12px; color:var(--text-muted);">Paste video links anytime (YouTube, Instagram, Facebook). All queued links auto-process between <b>3:00 AM and 9:00 AM IST</b> (or click Process Now).</p>
            </div>
            <div id="nightIstBadge" style="background:#0f172a; border:1px solid #38bdf8; color:#38bdf8; padding:6px 12px; border-radius:8px; font-size:12px; font-weight:700;">IST: --</div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="form-label">Target Channel:</label>
              <select id="nightChannel" class="form-control">
                <option value="mansi_wanders">👗 Mansi Wanders (@mansiwanders)</option>
                <option value="gta6_central">🎮 GTA 6 Central</option>
                <option value="sharper_daily">🧠 1% Sharper Daily</option>
                <option value="tinytunes">🎵 TinyTunes</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Processing Mode (for Mansi):</label>
              <select id="nightMode" class="form-control">
                <option value="neon_black" selected>3. ✨ Face Swap + Pure Black + 3D Neon</option>
                <option value="face_only">2. 🎭 Only Face Swap</option>
                <option value="direct_post">1. 🚀 Directly Post (No Face Swap)</option>
              </select>
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label class="form-label">3D Neon Word (for Neon Mode):</label>
              <input type="text" id="nightNeonWord" class="form-control" value="DILRUBA" placeholder="e.g. DILRUBA, JAIPUR, MANSI" />
            </div>
            <div class="form-group">
              <label class="form-label">Shared Context / Story (Optional):</label>
              <input type="text" id="nightContext" class="form-control" placeholder="e.g. Indian saree dance & travel look" />
            </div>
          </div>

          <div class="form-group">
            <label class="form-label">Paste Video Links (1 URL per line — YT / IG / FB):</label>
            <textarea id="nightLinksInput" class="form-control" rows="4" placeholder="https://www.instagram.com/reel/...&#10;https://youtube.com/shorts/..."></textarea>
          </div>

          <div style="display:flex; gap:10px; flex-wrap:wrap; margin-bottom:18px;">
            <button class="btn btn-accent" onclick="addNightLinks()" style="flex:1; justify-content:center;">➕ Queue Links for 3–9 AM IST</button>
            <button class="btn btn-secondary" onclick="runNightLinksNow()">⚡ Process All Queued Now</button>
          </div>

          <div id="nightLinksList" style="display:flex; flex-direction:column; gap:8px;"></div>
        </div>

        <!-- TAB: LOGINS & ACCOUNTS -->
        <div id="tab-logins" class="tab-pane">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
            <div>
              <h3 style="color:var(--accent);font-size:16px;font-weight:700;">🔑 Logins &amp; Accounts</h3>
              <p style="font-size:12px;color:var(--text-muted);">Who owns each channel, and which right each saved token has. Click Refresh after a login.</p>
            </div>
            <button class="btn btn-secondary" onclick="loadLogins()">🔄 Refresh logins</button>
          </div>
          <div id="loginsBody" style="font-size:13px;color:var(--text-muted);">Loading...</div>

          <h3 style="color:#1877f2;font-size:15px;font-weight:700;margin:24px 0 8px;">🔑 Meta login (Facebook + Instagram)</h3>
          <p style="font-size:12px;color:var(--text-muted);margin-bottom:10px;">
            Facebook blocks a plain http login from <code>127.0.0.1</code>. The blue button opens the secure local page.
            If the browser shows a certificate warning, click <b>Advanced</b>, then <b>Proceed to localhost (unsafe)</b>.
          </p>
          <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
            <button class="btn" style="background:#1877f2;color:#fff;" onclick="loginsMetaSecure()">🔒 Facebook login (secure page 8443)</button>
            <button class="btn btn-secondary" style="font-size:12px;" onclick="loginsMetaSecureBase()" title="Use this only when Facebook says Invalid Scopes. The first comment will then fail.">Try base rights only</button>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px;">
            <span style="font-size:11px;color:var(--text-muted);">Direct link (one Meta login saves the tokens for all 4 Pages):</span>
            <a id="loginsMetaDirect" href="https://localhost:8443/meta/start" target="_blank"
               style="color:#60a5fa;font-size:12px;word-break:break-all;">https://localhost:8443/meta/start</a>
            <button class="btn btn-secondary" style="padding:4px 10px;font-size:11px;" onclick="loginsCopyMetaLink()">Copy</button>
            <span id="loginsMetaCopyMsg" style="font-size:11px;color:#6ee7b7;"></span>
          </div>
          <div id="loginsMetaScopeState" style="font-size:12px;color:var(--text-muted);margin-bottom:8px;">Rights in the next login: reading...</div>
          <div id="loginsMetaGap" style="font-size:12px;color:#fca5a5;margin-bottom:8px;"></div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;background:#090d13;padding:10px 12px;border-radius:8px;border:1px solid var(--card-border);">
            <span style="font-size:11px;color:var(--text-muted);">Or paste a user token from <a href="https://developers.facebook.com/tools/explorer/" target="_blank" style="color:#60a5fa;">Graph Explorer</a>:</span>
            <input id="loginsManualTok" type="text" placeholder="EAAG..." autocomplete="off" style="flex:1;min-width:220px;background:#111827;color:#fff;border:1px solid #374151;border-radius:6px;padding:6px 10px;font-size:12px;">
            <button class="btn btn-accent" onclick="loginsMetaPaste()" style="padding:7px 14px;font-size:12px;">Save all pages</button>
          </div>
          <div id="loginsMetaPageState" style="font-size:12px;color:var(--text-muted);margin-top:4px;">Checking the secure page...</div>
          <div id="loginsMetaMsg" style="margin-top:10px;font-size:13px;min-height:20px;"></div>
          <p style="font-size:11px;color:#6b7280;margin-top:10px;">
            Facebook app <code>TinyTunesAuto</code> (ID 1738663900564643). Allow this redirect URI in
            Facebook Login → Settings → Valid OAuth Redirect URIs:
            <code>https://localhost:8443/meta/callback</code>
            <br>            The login asks for 10 rights, so a token can write the first comment and read the reports.
            Facebook refuses the whole login when the app does not have one of these rights.
            Add each one in Use cases, then log in again. Use "base rights only" only as a last resort.
          </p>
        </div>

        <!-- Live Progress Status -->
        <div style="margin-top: 24px; padding-top: 20px; border-top: 1px solid var(--card-border);">
          <div style="display: flex; justify-content: space-between; font-size: 13px;">
            <span id="jobAction" style="font-weight: 600; color: var(--accent);">Status: Ready</span>
            <span id="jobPercent" style="font-weight: 700;">0%</span>
          </div>
          <div class="progress-bar">
            <div class="progress-fill" id="progressFill"></div>
          </div>
        </div>

        <!-- Live Console Logs -->
        <div style="margin-top: 14px;">
          <div style="font-size: 12px; color: var(--text-muted); margin-bottom: 6px; font-weight: 600;">Live Production & Distribution Console:</div>
          <div class="console-logs" id="logsBox">
            <p>[Console] Studio ready.</p>
          </div>
        </div>
      </div>

      <!-- ═══ 4-CHANNEL AUTOPILOT PANEL ═══ -->
      <div class="card" style="border:2px solid #ffd300; margin-bottom:28px;">
        <div class="card-title" style="color:#ffd300; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <span>⚡ 4-Channel Daily Autopilot (All 4 Channels &amp; Next 3 Videos)</span>
          <a href="javascript:void(0)" onclick="apOpenMetaLogin()" style="background:#1877f2;color:#fff;text-decoration:none;padding:7px 14px;border-radius:8px;font-size:12px;font-weight:700;">
            🔑 Refresh Meta Token (Auto Login)
          </a>
        </div>
        <p style="color:#9ca3af;font-size:13px;margin-bottom:14px;">
          Posts <strong style="color:#fff">1 video per channel</strong> at 12:00 noon across <strong style="color:#fff">YouTube, Facebook &amp; Instagram</strong> (+ Telegram fallback).
        </p>

        <!-- Queue status + Next 3 videos cards -->
        <div id="autopilot-cards" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin-bottom:16px;">
          <div class="stat-card" style="background:#0f172a;border:1px solid #1f2937;border-radius:10px;padding:14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <span style="font-size:12px;font-weight:700;color:#10b981;">TINYTUNES</span>
              <span id="ap-tt-tok" style="font-size:10px;padding:2px 7px;border-radius:999px;background:#1f2937;color:#9ca3af;">Token: ...</span>
            </div>
            <div style="display:flex;align-items:baseline;gap:8px;margin-bottom:8px;">
              <span id="ap-tt-sched" style="font-size:26px;font-weight:700;color:#10b981;">—</span>
              <span style="font-size:11px;color:#6b7280;">scheduled</span>
            </div>
            <div style="font-size:11px;font-weight:600;color:#9ca3af;margin-bottom:6px;">NEXT 3 VIDEOS:</div>
            <div id="ap-tt-list" style="display:flex;flex-direction:column;gap:6px;font-size:11px;color:#d1d5db;">Loading...</div>
          </div>

          <div class="stat-card" style="background:#0f172a;border:1px solid #1f2937;border-radius:10px;padding:14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <span style="font-size:12px;font-weight:700;color:#ffd300;">SHARPER DAILY</span>
              <span id="ap-sd-tok" style="font-size:10px;padding:2px 7px;border-radius:999px;background:#1f2937;color:#9ca3af;">Token: ...</span>
            </div>
            <div style="display:flex;align-items:baseline;gap:8px;margin-bottom:8px;">
              <span id="ap-sd-sched" style="font-size:26px;font-weight:700;color:#ffd300;">—</span>
              <span style="font-size:11px;color:#6b7280;">scheduled</span>
            </div>
            <div style="font-size:11px;font-weight:600;color:#9ca3af;margin-bottom:6px;">NEXT 3 VIDEOS:</div>
            <div id="ap-sd-list" style="display:flex;flex-direction:column;gap:6px;font-size:11px;color:#d1d5db;">Loading...</div>
          </div>

          <div class="stat-card" style="background:#0f172a;border:1px solid #1f2937;border-radius:10px;padding:14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <span style="font-size:12px;font-weight:700;color:#8b5cf6;">GTA6 CENTRAL</span>
              <span id="ap-g6-tok" style="font-size:10px;padding:2px 7px;border-radius:999px;background:#1f2937;color:#9ca3af;">Token: ...</span>
            </div>
            <div style="display:flex;align-items:baseline;gap:8px;margin-bottom:8px;">
              <span id="ap-g6-sched" style="font-size:26px;font-weight:700;color:#8b5cf6;">—</span>
              <span style="font-size:11px;color:#6b7280;">scheduled</span>
            </div>
            <div style="font-size:11px;font-weight:600;color:#9ca3af;margin-bottom:6px;">NEXT 3 VIDEOS:</div>
            <div id="ap-g6-list" style="display:flex;flex-direction:column;gap:6px;font-size:11px;color:#d1d5db;">Loading...</div>
          </div>

          <div class="stat-card" style="background:#0f172a;border:1px solid #1f2937;border-radius:10px;padding:14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <span style="font-size:12px;font-weight:700;color:#f472b6;">MANSI WANDERS</span>
              <span id="ap-mw-tok" style="font-size:10px;padding:2px 7px;border-radius:999px;background:#1f2937;color:#9ca3af;">Token: ...</span>
            </div>
            <div style="display:flex;align-items:baseline;gap:8px;margin-bottom:8px;">
              <span id="ap-mw-sched" style="font-size:26px;font-weight:700;color:#f472b6;">—</span>
              <span style="font-size:11px;color:#6b7280;">scheduled</span>
            </div>
            <div style="font-size:11px;font-weight:600;color:#9ca3af;margin-bottom:6px;">NEXT 3 VIDEOS:</div>
            <div id="ap-mw-list" style="display:flex;flex-direction:column;gap:6px;font-size:11px;color:#d1d5db;">Loading...</div>
          </div>
        </div>

        <div id="ap-last-run" style="font-size:12px;color:#6b7280;margin-bottom:6px;">Last run: —</div>
        <div id="ap-analytics" style="font-size:12px;color:#6b7280;margin-bottom:6px;">Analytics refresh: —</div>
        <div id="ap-error-budget" style="display:none;font-size:12px;color:#fca5a5;margin-bottom:12px;"></div>

        <!-- Action buttons -->
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
          <button onclick="apPostNow()" style="background:#ffd300;color:#000;border:none;padding:10px 20px;border-radius:8px;font-weight:700;cursor:pointer;font-size:13px;">
            🚀 Post 1 Video per Channel NOW
          </button>
          <button onclick="apOpenMetaLogin()" style="background:#1877f2;color:#fff;border:none;padding:10px 16px;border-radius:8px;font-weight:600;cursor:pointer;font-size:13px;">
            🔑 Login &amp; Auto-Refresh Meta Token
          </button>
          <button onclick="apCheckTokens()" style="background:#1f2937;color:#e5e7eb;border:1px solid #374151;padding:10px 14px;border-radius:8px;cursor:pointer;font-size:13px;">
            🔍 Check Tokens
          </button>
          <button onclick="apInjectCars()" style="background:#1f2937;color:#ffd300;border:1px solid #ffd300;padding:10px 14px;border-radius:8px;font-weight:600;cursor:pointer;font-size:13px;">
            🚗 Inject Car Puzzles
          </button>
          <button onclick="apInjectAllPuzzles()" style="background:#1f2937;color:#34d399;border:1px solid #34d399;padding:10px 14px;border-radius:8px;font-weight:600;cursor:pointer;font-size:13px;">
            🧩 Inject All Puzzles + Clickbait Thumbs
          </button>
          <button onclick="apRefresh()" style="background:#1f2937;color:#9ca3af;border:1px solid #374151;padding:10px 14px;border-radius:8px;cursor:pointer;font-size:13px;">
            🔄 Refresh
          </button>
        </div>

        <!-- Quick manual token fallback -->
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;background:#090d13;padding:10px 12px;border-radius:8px;border:1px solid #1f2937;">
          <span style="font-size:11px;color:#9ca3af;">Fallback (<a href="https://developers.facebook.com/tools/explorer/" target="_blank" style="color:#60a5fa;">Graph Explorer</a>):</span>
          <input id="ap-manual-tok" type="text" placeholder="Paste EAA... token here if needed" style="flex:1;min-width:200px;background:#111827;color:#fff;border:1px solid #374151;border-radius:6px;padding:6px 10px;font-size:12px;">
          <button onclick="apSaveManualToken()" style="background:#10b981;color:#000;border:none;padding:6px 14px;border-radius:6px;font-weight:700;cursor:pointer;font-size:12px;">Save All 3 Channels</button>
        </div>

        <div id="ap-msg" style="margin-top:10px;font-size:13px;color:#10b981;min-height:20px;"></div>
        <pre id="ap-job-log" style="display:none;margin-top:8px;max-height:260px;overflow:auto;background:#090d13;border:1px solid #1f2937;border-radius:8px;padding:10px;font-size:11px;line-height:1.5;white-space:pre-wrap;font-family:Consolas,monospace;"></pre>
      </div>

      <script>
      function renderNext3(elId, items, channel, total) {
        const el = document.getElementById(elId);
        if (!el) return;
        if (!items || items.length === 0) {
          el.innerHTML = '<div style="color:#6b7280;font-style:italic;">No videos scheduled in queue</div>';
          return;
        }
        el.innerHTML = items.map((it, i) => {
          const badges = (it.platforms || []).map(p =>
            `<span style="background:#1e293b;color:#93c5fd;padding:1px 5px;border-radius:4px;font-size:9px;">${p}</span>`
          ).join(' ');
          const title = (it.title || '').replace(/</g,'&lt;').slice(0, 48);
          const thumb = it.thumbnail_file
            ? `<img src="stream_thumb/${encodeURIComponent(it.thumbnail_file)}?t=${Date.now()}" style="width:42px;height:74px;object-fit:cover;border-radius:5px;border:1px solid #374151;flex-shrink:0;" onerror="this.style.display='none'">`
            : '';
          const n = total || items.length;
          const bStyle = 'background:#1f2937;color:#e5e7eb;border:1px solid #374151;border-radius:5px;padding:0 5px;font-size:10px;line-height:1.7;';
          const upStyle = bStyle + (i === 0 ? 'opacity:.30;cursor:default;' : 'cursor:pointer;');
          const dnStyle = bStyle + ((i + 1) >= n ? 'opacity:.30;cursor:default;' : 'cursor:pointer;');
          return `<div style="display:flex;gap:8px;align-items:center;background:#111827;border:1px solid #1f2937;border-radius:6px;padding:6px 8px;">
            ${thumb}
            <div style="min-width:0;flex:1;">
              <div style="font-weight:600;color:#f3f4f6;margin-bottom:3px;font-size:11px;line-height:1.25;">${i+1}. ${title}</div>
              <div style="display:flex;gap:4px;flex-wrap:wrap;">${badges}</div>
            </div>
            <div style="display:flex;flex-direction:column;gap:2px;flex-shrink:0;">
              <button title="Move this video up" style="${upStyle}" onclick="apMove('${channel}','${it.id}',-1)">\u25b2</button>
              <button title="Move this video down" style="${dnStyle}" onclick="apMove('${channel}','${it.id}',1)">\u25bc</button>
              <button title="Delete this video from the queue" style="${bStyle}color:#fca5a5;border-color:#7f1d1d;cursor:pointer;" onclick="apDelete('${channel}','${it.id}')">\u2715</button>
            </div>
          </div>`;
        }).join('');
      }

      function apPanelMsg(text, color) {
        const m = document.getElementById('ap-msg');
        if (m) { m.style.color = color || '#10b981'; m.textContent = text; }
      }

      // See the click and its result in the panel line and in the hub log.
      async function apMove(channel, id, step) {
        apPanelMsg('Moving "' + id + '" ' + (step < 0 ? 'up' : 'down') + ' in ' + channel + ' ...', '#ffd300');
        try {
          const r = await fetch('api/queue/move', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({channel: channel, id: id, step: step})
          });
          const d = await r.json();
          if (d.ok) {
            apPanelMsg('\u2705 ' + id + ' is now number ' + d.position + ' of ' + d.scheduled +
                       ' in ' + channel + '.', '#10b981');
            await apRefresh();
          } else {
            apPanelMsg('\u274c Move failed: ' + (d.error || 'unknown reason'), '#fca5a5');
          }
        } catch (e) { apPanelMsg('\u274c Move failed: ' + e, '#fca5a5'); }
      }

      async function apDelete(channel, id) {
        if (!confirm('Delete "' + id + '" from the ' + channel + ' queue?\n\n' +
                     'The video file stays on disk. A copy of the entry goes to queue_deleted.json.')) return;
        apPanelMsg('Deleting "' + id + '" from ' + channel + ' ...', '#ffd300');
        try {
          const r = await fetch('api/queue/drop', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({channel: channel, id: id})
          });
          const d = await r.json();
          if (d.ok) {
            apPanelMsg('\u2705 Deleted "' + id + '". ' + d.scheduled + ' videos still scheduled in ' +
                       channel + '. File kept on disk. Log copy: ' + d.trash, '#10b981');
            await apRefresh();
          } else {
            apPanelMsg('\u274c Delete failed: ' + (d.error || 'unknown reason'), '#fca5a5');
          }
        } catch (e) { apPanelMsg('\u274c Delete failed: ' + e, '#fca5a5'); }
      }

      // Last daily analytics refresh: views and retention, then impressions and
      // CTR, both on the same 28-day window. A stopped step shows as a red line.
      function apRenderAnalytics(refresh) {
        const el = document.getElementById('ap-analytics');
        if (!el) return;
        const a = refresh || {};
        if (!a.date) {
          el.textContent = '📈 Analytics refresh: never run — it runs after the next slot';
          el.style.color = '#6b7280';
          el.title = '';
          return;
        }
        const line = (a.line || 'no detail');
        el.textContent = (a.ok ? '✅ ' : '⚠️ ') + 'Analytics ' + a.date + ': ' + line;
        el.style.color = a.ok ? '#6ee7b7' : '#fca5a5';
        el.title = line;
      }

      function apRenderErrorBudget(budget) {
        const el = document.getElementById('ap-error-budget');
        if (!el) return;
        const paused = Object.entries(budget || {}).filter(([ch, v]) => v && v.paused);
        if (!paused.length) { el.style.display = 'none'; el.innerHTML = ''; return; }
        el.style.display = 'block';
        el.innerHTML = paused.map(([ch, v]) =>
          '<span style="display:inline-flex;align-items:center;gap:8px;background:#3b0d0d;border:1px solid #ef4444;border-radius:8px;padding:5px 10px;margin:0 8px 6px 0;">' +
          '⏸️ <b>' + ch + '</b> paused (' + (v.consecutive_failures || 0) + ' failed runs) ' +
          '<button onclick="apResumeChannel(\'' + ch + '\')" style="background:#10b981;color:#000;border:none;border-radius:6px;padding:3px 9px;font-weight:700;cursor:pointer;font-size:11px;">Reset &amp; resume</button>' +
          '</span>').join('');
      }

      async function apResumeChannel(channel) {
        apPanelMsg('Resetting the error budget for ' + channel + ' ...', '#ffd300');
        try {
          const r = await fetch('api/autopilot/resume_channel', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({channel: channel})
          });
          const d = await r.json();
          if (d.ok) { apPanelMsg('✅ ' + channel + ' is resumed.', '#10b981'); apRefresh(); }
          else { apPanelMsg('❌ Reset failed: ' + (d.error || 'unknown'), '#fca5a5'); }
        } catch (e) { apPanelMsg('❌ Reset failed: ' + e, '#fca5a5'); }
      }

      async function apRefresh() {
        try {
          const r = await fetch('api/autopilot/status');
          const d = await r.json();
          const ch = d.channels || {};
          const set = (id, val) => { const el=document.getElementById(id); if(el) el.textContent=val; };
          set('ap-tt-sched', ch.tinytunes?.scheduled ?? '—');
          set('ap-sd-sched', ch.sharper_daily?.scheduled ?? '—');
          set('ap-g6-sched', ch.gta6_central?.scheduled ?? '—');
          set('ap-mw-sched', ch.mansi_wanders?.scheduled ?? '—');
          renderNext3('ap-tt-list', ch.tinytunes?.next_3, 'tinytunes', ch.tinytunes?.scheduled);
          renderNext3('ap-sd-list', ch.sharper_daily?.next_3, 'sharper_daily', ch.sharper_daily?.scheduled);
          renderNext3('ap-g6-list', ch.gta6_central?.next_3, 'gta6_central', ch.gta6_central?.scheduled);
          renderNext3('ap-mw-list', ch.mansi_wanders?.next_3, 'mansi_wanders', ch.mansi_wanders?.scheduled);
          set('ap-last-run', d.last_run ? '✅ Last run: ' + d.last_run : '⏰ No run yet today');
          apRenderAnalytics(d.analytics);
          apRenderErrorBudget(d.error_budget);
          apRenderJob(d.job);
        } catch(e) { console.error(e); }
      }

      async function apCheckTokens() {
        const map = { tinytunes: 'ap-tt-tok', sharper_daily: 'ap-sd-tok', gta6_central: 'ap-g6-tok', mansi_wanders: 'ap-mw-tok' };
        try {
          const r = await fetch('api/meta/check_tokens');
          const d = await r.json();
          const toks = d.tokens || {};
          for (const [ch, id] of Object.entries(map)) {
            const el = document.getElementById(id);
            if (!el) continue;
            const info = toks[ch];
            if (info && info.valid) {
              el.textContent = '✅ Valid';
              el.style.background = '#064e3b';
              el.style.color = '#6ee7b7';
            } else {
              el.textContent = '❌ Expired';
              el.style.background = '#7f1d1d';
              el.style.color = '#fca5a5';
              el.title = info ? info.detail : 'Expired';
            }
          }
        } catch(e) { console.error(e); }
      }

      // Facebook refuses an http redirect from 127.0.0.1 ("isn't using a secure
      // connection"), so the login opens on the hub's own https port.
      function apOpenMetaLogin() { openMetaPage('ap-msg'); }

      async function apSaveManualToken() {
        const tok = document.getElementById('ap-manual-tok').value.trim();
        const msg = document.getElementById('ap-msg');
        if (!tok) { msg.style.color='#ef4444'; msg.textContent='❌ Paste a Meta token first.'; return; }
        msg.style.color='#ffd300'; msg.textContent='⏳ Updating all 3 channels...';
        try {
          const r = await fetch('api/meta/save_token', {
            method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({access_token: tok})
          });
          const d = await r.json();
          if (d.ok) {
            msg.style.color='#10b981'; msg.textContent='✅ ' + d.message;
            document.getElementById('ap-manual-tok').value = '';
            apCheckTokens();
          } else {
            msg.style.color='#ef4444'; msg.textContent='❌ ' + d.error;
          }
        } catch(e) { msg.style.color='#ef4444'; msg.textContent='❌ ' + e; }
      }

      let apJobTimer = null;

      function apRenderJob(job) {
        const box = document.getElementById('ap-job-log');
        if (!box) return;
        const tail = (job && job.log_tail) || [];
        if (!job || (!job.running && !job.finished_at && !tail.length)) { box.style.display='none'; return; }
        const lines = tail.slice(-16).join('\n');
        let head = '';
        if (job.running) {
          head = '⏳ Running since ' + (job.started_at || '—') + ' — this takes a few minutes (60s pause between channels).';
        } else if (job.ok) {
          head = '✅ Run finished ' + (job.finished_at || '');
        } else {
          head = '❌ Run failed ' + (job.finished_at || '') + '\n' + (job.error || '');
        }
        if (job.log_name) head += '\n📄 logs/' + job.log_name;
        box.textContent = head + (lines ? '\n──────────────\n' + lines : '');
        box.style.display = 'block';
        box.style.color = job.running ? '#ffd300' : (job.ok ? '#10b981' : '#ef4444');
      }

      async function apPollJob() {
        const msg = document.getElementById('ap-msg');
        try {
          const r = await fetch('api/autopilot/status');
          const d = await r.json();
          apRenderJob(d.job);
          if (!d.job) return;
          if (d.job.running) {
            msg.style.color='#ffd300';
            msg.textContent='⏳ Posting 1 video per channel… live log below.';
          } else if (d.job.finished_at) {
            msg.style.color = d.job.ok ? '#10b981' : '#ef4444';
            msg.textContent = d.job.ok
              ? '✅ Run finished — full output below.'
              : '❌ Run failed: ' + (d.job.error || 'see log below');
            if (apJobTimer) { clearInterval(apJobTimer); apJobTimer = null; }
            apRefresh();
          }
        } catch(e) { console.error(e); }
      }

      async function apPostNow() {
        const msg = document.getElementById('ap-msg');
        msg.style.color='#ffd300'; msg.textContent='⏳ Starting 1 video per channel...';
        try {
          const r = await fetch('api/autopilot/post_now', {method:'POST'});
          const d = await r.json();
          if (!d.ok) { msg.style.color='#ef4444'; msg.textContent='❌ ' + (d.error || 'Could not start'); return; }
          msg.style.color='#ffd300'; msg.textContent='⏳ ' + (d.message || 'Started');
          if (apJobTimer) clearInterval(apJobTimer);
          apJobTimer = setInterval(apPollJob, 2000);
          setTimeout(apPollJob, 1500);
        } catch(e) { msg.style.color='#ef4444'; msg.textContent='❌ Error: ' + e; }
      }
      async function apInjectCars() {
        const msg = document.getElementById('ap-msg');
        msg.style.color='#ffd300'; msg.textContent='⏳ Injecting car puzzles...';
        try {
          const r = await fetch('api/autopilot/inject_car_puzzles', {method:'POST'});
          const d = await r.json();
          if(d.ok) { msg.style.color='#10b981'; msg.textContent='✅ Added ' + d.added + ' car puzzles! Total scheduled: ' + d.total_scheduled; apRefresh(); }
          else { msg.style.color='#ef4444'; msg.textContent='❌ ' + d.error; }
        } catch(e) { msg.style.color='#ef4444'; msg.textContent='❌ Error: ' + e; }
      }
      async function apInjectAllPuzzles() {
        const msg = document.getElementById('ap-msg');
        msg.style.color='#ffd300'; msg.textContent='⏳ Loading all puzzles + generating clickbait thumbnails...';
        try {
          const r = await fetch('api/autopilot/inject_all_puzzles', {method:'POST'});
          const d = await r.json();
          if(d.ok) { msg.style.color='#10b981'; msg.textContent='✅ Added ' + d.added + ' puzzles, ' + d.thumbs_created + ' clickbait thumbs! Total scheduled: ' + d.total_scheduled; apRefresh(); }
          else { msg.style.color='#ef4444'; msg.textContent='❌ ' + d.error; }
        } catch(e) { msg.style.color='#ef4444'; msg.textContent='❌ Error: ' + e; }
      }
      window.addEventListener('DOMContentLoaded', () => { apRefresh(); apCheckTokens(); syncRefresh(); });
      setInterval(() => { apRefresh(); syncRefresh(); }, 30000);
      </script>

      <!-- ═══ PLATFORM SYNC PANEL (RETRY MISSED PLATFORMS ONLY) ═══ -->
      <div class="card" style="border:1px solid #374151; margin-bottom:28px;">
        <div class="card-title" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <span>🔄 Platform Sync — Post Missing Platforms Only</span>
          <button onclick="syncRefresh()" style="background:#1f2937;color:#9ca3af;border:1px solid #374151;padding:5px 12px;border-radius:6px;cursor:pointer;font-size:12px;">🔄 Refresh Sync</button>
        </div>
        <p style="color:#9ca3af;font-size:12px;margin-bottom:12px;">
          Shows published and partial videos that missed a platform (YT / FB / IG). Use “✓ Mark … posted” if you posted by hand.
        </p>
        <div id="sync-container" style="display:flex;flex-direction:column;gap:14px;">Loading sync status...</div>
        <div id="sync-msg" style="margin-top:10px;font-size:12px;color:#10b981;"></div>
      </div>

      <script>
      async function syncRefresh() {
        const box = document.getElementById('sync-container');
        if (!box) return;
        try {
          const r = await fetch('api/sync/status');
          const d = await r.json();
          const chs = d.channels || {};
          const labels = { tinytunes: '🎵 Tiny Tunes World', sharper_daily: '🧠 1% Sharper Every Day', gta6_central: '🎮 GTA 6 Central', mansi_wanders: '👗 Mansi Wanders' };
          let html = '';
          for (const [ch, info] of Object.entries(chs)) {
            const miss = info.missing_items || [];
            if (miss.length === 0 && (info.in_sync || 0) === 0 && !labels[ch]) continue;
            html += `<div style="background:#0f172a;border:1px solid #1f2937;border-radius:10px;padding:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
                <div>
                  <strong style="color:#f3f4f6;font-size:13px;">${labels[ch] || ch}</strong>
                  <span style="font-size:11px;color:#10b981;margin-left:8px;">✅ ${info.in_sync} in sync</span>
                  <span style="font-size:11px;color:${miss.length ? '#f59e0b' : '#6b7280'};margin-left:8px;">⚠️ ${miss.length} missing platforms</span>
                </div>
                ${miss.length ? `<button onclick="syncBatch('${ch}')" style="background:#f59e0b;color:#000;border:none;padding:5px 12px;border-radius:6px;font-weight:700;cursor:pointer;font-size:11px;">🔁 Sync Next 3 Missing</button>` : ''}
              </div>`;
            if (miss.length === 0) {
              html += `<div style="font-size:12px;color:#10b981;">All published videos are 100% synced across YT, FB & IG!</div>`;
            } else {
              html += `<div style="display:flex;flex-direction:column;gap:6px;max-height:240px;overflow-y:auto;">`;
              for (const it of miss) {
                const pill = (name, ok) => `<span style="padding:2px 6px;border-radius:4px;font-size:10px;font-weight:600;background:${ok ? '#064e3b' : '#7f1d1d'};color:${ok ? '#6ee7b7' : '#fca5a5'};">${name} ${ok ? '✅' : '❌'}</span>`;
                const markBtns = (it.missing || []).map(p =>
                  `<button onclick="markPosted('${ch}','${it.id}','${p}')" style="background:#065f46;color:#6ee7b7;border:1px solid #10b981;padding:3px 8px;border-radius:6px;font-size:10px;font-weight:600;cursor:pointer;white-space:nowrap;">✓ Mark ${p.toUpperCase()} posted</button>`
                ).join(' ');
                const btn = it.file_exists
                  ? `<button onclick="syncOne('${ch}','${it.id}')" style="background:#2563eb;color:#fff;border:none;padding:4px 10px;border-radius:6px;font-size:11px;font-weight:600;cursor:pointer;white-space:nowrap;">🔁 Post Missing (${it.missing.join(', ')})</button>`
                  : `<span style="font-size:10px;color:#6b7280;">File missing on disk</span>`;
                const thumb = it.thumbnail_file
                  ? `<img src="/stream_thumb/${encodeURIComponent(it.thumbnail_file)}" style="width:36px;height:64px;object-fit:cover;border-radius:4px;border:1px solid #374151;flex-shrink:0;" onerror="this.style.display='none'">`
                  : '';
                html += `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;background:#111827;border:1px solid #1f2937;border-radius:6px;padding:6px 10px;flex-wrap:wrap;">
                  ${thumb}
                  <div style="min-width:200px;flex:1;">
                    <div style="font-size:12px;color:#f3f4f6;font-weight:600;">${(it.title || '').replace(/</g,'&lt;')} ${it.status === 'PARTIAL' ? '<span style="font-size:9px;color:#f59e0b;margin-left:4px;">(PARTIAL)</span>' : ''} ${it.dead_letter ? '<span style="font-size:9px;background:#7f1d1d;color:#fecaca;padding:1px 5px;border-radius:4px;margin-left:4px;">DEAD-LETTER</span>' : (it.parked_until ? `<span style="font-size:9px;background:#3b2f0b;color:#fde68a;padding:1px 5px;border-radius:4px;margin-left:4px;">⏸️ Parked until ${it.parked_until}</span>` : '')}</div>
                    <div style="display:flex;gap:4px;margin-top:3px;">${pill('YT', it.youtube)} ${pill('FB', it.facebook)} ${pill('IG', it.instagram)}</div>
                  </div>
                  <div style="display:flex;flex-direction:column;gap:4px;align-items:flex-end;">
                    ${btn}
                    ${markBtns}
                  </div>
                </div>`;
              }
              html += `</div>`;
            }
            const review = info.review_items || [];
            if (review.length) {
              html += `<div style="margin-top:8px;background:#1c1917;border:1px solid #78350f;border-radius:6px;padding:8px 10px;">
                <div style="font-size:11px;color:#fbbf24;font-weight:700;margin-bottom:4px;">📝 ${review.length} item(s) need review — a failed upload is on a platform this channel switched off</div>
                ${review.slice(0, 5).map(r => `<div style="font-size:11px;color:#d1d5db;">• ${(r.title || r.id || '').replace(/</g,'&lt;')} — ${(r.note || '').replace(/</g,'&lt;')}</div>`).join('')}
                ${review.length > 5 ? `<div style="font-size:11px;color:#6b7280;">...and ${review.length - 5} more</div>` : ''}
              </div>`;
            }
            html += `</div>`;
          }
          box.innerHTML = html || '<div style="color:#6b7280;font-size:12px;">No published items yet.</div>';
        } catch(e) { console.error(e); }
      }

      async function syncOne(ch, vid) {
        const msg = document.getElementById('sync-msg');
        msg.style.color = '#ffd300';
        msg.textContent = `⏳ Retrying missing platforms for ${vid}...`;
        try {
          const r = await fetch('api/sync/retry_one', {
            method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({channel: ch, video_id: vid})
          });
          const d = await r.json();
          msg.style.color = d.ok ? '#10b981' : '#ef4444';
          msg.textContent = (d.ok ? '✅ ' : '❌ ') + (d.message || d.error);
          setTimeout(syncRefresh, 10000);
        } catch(e) { msg.style.color = '#ef4444'; msg.textContent = '❌ ' + e; }
      }

      async function markPosted(ch, vid, platform) {
        const msg = document.getElementById('sync-msg');
        const url = prompt('Paste the post URL or ID for ' + platform.toUpperCase() + ' (leave blank to just mark as posted):');
        if (url === null) return;
        msg.style.color = '#ffd300';
        msg.textContent = '⏳ Marking ' + platform + ' as posted...';
        try {
          const r = await fetch('api/sync/mark_posted', {
            method: 'POST', headers: {'Content-Type':'application/json'},
            body: JSON.stringify({channel: ch, video_id: vid, platform: platform, url: url || ''})
          });
          const d = await r.json();
          msg.style.color = d.ok ? '#10b981' : '#ef4444';
          msg.textContent = (d.ok ? '✅ ' : '❌ ') + (d.ok ? (platform.toUpperCase() + ' marked as posted. Status: ' + d.status) : (d.error || 'Failed'));
          setTimeout(syncRefresh, 2000);
        } catch(e) { msg.style.color = '#ef4444'; msg.textContent = '❌ ' + e; }
      }

      async function syncBatch(ch) {
        const msg = document.getElementById('sync-msg');
        msg.style.color = '#ffd300';
        msg.textContent = `⏳ Syncing next 3 out-of-sync videos for ${ch}...`;
        try {
          const r = await fetch('api/sync/retry_batch', {
            method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({channel: ch, limit: 3})
          });
          const d = await r.json();
          msg.style.color = d.ok ? '#10b981' : '#ef4444';
          msg.textContent = (d.ok ? '✅ ' : '❌ ') + (d.message || d.error);
        } catch(e) { msg.style.color = '#ef4444'; msg.textContent = '❌ ' + e; }
      }
      </script>

      <!-- Published Table -->
      <div class="card">
        <div class="card-title">📺 Recently Published Content</div>
        <table>
          <thead>
            <tr>
              <th>Title / File</th>
              <th>YouTube</th>
              <th>Facebook</th>
              <th>Instagram</th>
              <th>Telegram</th>
            </tr>
          </thead>
          <tbody id="publishedTable">
            <tr><td colspan="5" style="text-align:center; color:var(--text-muted);">Loading published history...</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Right Column: Channel Queue & Info -->
    <div>
      <div class="card">
        <div class="card-title">📁 Channel Overview</div>
        <div style="margin-bottom: 12px;">
          <div style="font-size: 12px; color: var(--text-muted);">Active Channel</div>
          <div style="font-weight: 700; font-size: 18px;" id="dispChannel">tinytunes</div>
          <div style="font-size: 12px; color: var(--text-muted);" id="dispChannelName">Tiny Tunes World</div>
        </div>
        <div style="margin-bottom: 16px;">
          <div style="font-size: 12px; color: var(--text-muted);">Topics in Catalog Queue</div>
          <div style="font-weight: 700; font-size: 22px; color: var(--accent);" id="queueStatus">0 / 0</div>
        </div>
        <div style="background: #090d13; padding: 14px; border-radius: 10px; font-size: 12px; border: 1px solid var(--card-border);">
          <b>⏰ 24/7 Autopilot Scheduler:</b>
          <p style="color: var(--text-muted); margin-top: 4px;">
            To run daily automated batch publishing at 12:00 PM, double-click <code>RUN_DAILY_12PM_AUTOPILOT.bat</code>.
          </p>
        </div>
      </div>

      <div class="card">
        <div class="card-title">🛡️ Telegram Fallback & Direct Alerts</div>
        <p style="font-size: 13px; color: var(--text-muted);">
          Every processed video or image is delivered directly to your Telegram chat. If any platform requires manual action (e.g. expired token), the full copy-paste title, description, and hashtags are sent instantly:
        </p>
        <div style="margin-top: 12px; font-size: 12px; background: #090d13; padding: 12px; border-radius: 8px; border: 1px solid var(--card-border);">
          <b>Bot:</b> <code>@Manish_stock_bot</code><br>
          <b>Chat ID:</b> <code>658903233</code> (Active ✅)
        </div>
      </div>
    </div>
  </div>

  <!-- ═══ ALL CHANNELS: QUEUE + MISSING SYNC OVERVIEW ═══ -->
  <div class="card" style="margin-top:22px;">
    <div class="card-title" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
      <span>🌐 All Channels — Queue &amp; Missing Sync</span>
      <button onclick="loadOverview()" style="background:#1f2937;color:#9ca3af;border:1px solid #374151;padding:5px 12px;border-radius:6px;cursor:pointer;font-size:12px;">🔄 Refresh</button>
    </div>
    <p style="color:#9ca3af;font-size:12px;margin-bottom:12px;">One place to see every channel's queued videos and which published videos still miss a platform.</p>
    <div id="allChannelsTile">Loading...</div>
  </div>
  <!-- Manual & Guide Modal -->
  <div class="modal" id="manualModal">
    <div class="modal-content">
      <div class="modal-header">
        <h2 style="font-size: 18px; font-weight: 700;">Multi-Channel AI Shorts Studio: Complete Guide & Dashboard Manual</h2>
        <button class="btn btn-secondary" onclick="closeManual()">✕ Close</button>
      </div>
      <div style="font-size: 13px; line-height: 1.7; color: var(--text);">
        <p>When you double-click <b>START.bat</b>, it opens this interactive HTML dashboard in your web browser (<code>http://localhost:5050</code>) where all your channels live in one unified place.</p>
        <br>
        <h3 style="color: var(--accent); margin-bottom: 6px;">🖥️ What Happens When You Click START.bat</h3>
        <ul style="margin-left: 20px; margin-bottom: 14px;">
          <li>Your web browser automatically opens to <code>http://localhost:5050</code>.</li>
          <li><b>Channel Dropdown:</b> At the top right, select any channel (e.g., <code>tinytunes</code>, <code>gta6_central</code>, <code>bedtime_stories</code>).</li>
          <li><b>Option 1 (AI 3D Batch):</b> Default batch of 3 videos with Flux 3D scenes, Minimax singing, 2.5D motion, and subtitles.</li>
          <li><b>Option 2 (YouTube Link):</b> Paste any YouTube URL, trim desired seconds, reformat to 9:16 vertical Short, and push to all platforms!</li>
          <li><b>Option 3 (Direct Media):</b> Upload or select an image/video to post directly with Clean Mode (no duplicate text overlays).</li>
          <li><b>4-Platform Auto-Post:</b> Simultaneously pushes to YouTube Shorts, Instagram Reels, Facebook Reels, and Telegram.</li>
          <li><b>Fallback Alert:</b> If any social platform requires manual login, all details (video file, title, description, tags) are delivered to your Telegram immediately.</li>
        </ul>
        <h3 style="color: var(--accent); margin-bottom: 6px;">📁 How Other Channels Follow the Exact Same Structure</h3>
        <p>Every channel has its own folder inside the <code>channels/</code> directory:</p>
        <pre style="background: #070a0f; padding: 12px; border-radius: 8px; font-size: 12px; margin: 10px 0; overflow-x: auto;">
kids-shorts-automator/
├── START.bat                  <-- Double-click to open Web Dashboard
├── channels/
│   ├── tinytunes/             <-- Channel 1 (Kids Songs & Rhymes)
│   │   ├── .env               (Channel keys & IDs)
│   │   ├── logo.jpg           (Channel circular watermark)
│   │   ├── topics_catalog.json (Queue of video ideas)
│   │   ├── token.json         (YouTube account token)
│   │   └── queue_cursor.json  (Tracks next video index)
│   │
│   ├── gta6_central/          <-- Channel 2 (GTA 6 Central)
│   │   ├── .env
│   │   ├── logo.jpg
│   │   ├── token.json
│   │   └── topics_catalog.json
│   │
│   └── _template/             <-- Clean template for new channels
        </pre>
        <h3 style="color: var(--accent); margin-bottom: 6px;">🚀 How to Add a New Channel (3 Simple Steps)</h3>
        <ol style="margin-left: 20px;">
          <li><b>Click "➕ New Channel"</b> at the top right, enter the channel slug (e.g. <code>bedtime_stories</code>).</li>
          <li><b>Edit <code>channels/your_channel/.env</code></b> with your Page ID, Instagram ID, and Meta token.</li>
          <li><b>Select it from the dropdown</b> and start publishing!</li>
        </ol>
      </div>
    </div>
  </div>

  <script>
    let selectedDirectFile = null;

    function switchTab(tabId) {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tabId));
      document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
      const targetPane = document.getElementById(tabId);
      if (targetPane) targetPane.classList.add('active');
      if (tabId === 'tab-review') loadQueue();
      if (tabId === 'tab-night') loadNightLinks();
      if (tabId === 'tab-studio') loadChannelStudio();
      if (tabId === 'tab-logins') loadLogins();
      if (tabId === 'tab-intel') loadVideoIntel();
    }

    function viEsc(s) {
      return String(s == null ? '' : s)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
    function viNum(n, suffix) {
      if (n === null || n === undefined) return '<span style="color:#6b7280;">not measured</span>';
      return viEsc(n) + (suffix || '');
    }
    async function loadVideoIntel() {
      const body = document.getElementById('viBody');
      const sum = document.getElementById('viSummary');
      if (!body) return;
      body.innerHTML = '<div style="color:var(--text-muted); font-size:13px;">Reading the files...</div>';
      let d;
      try {
        const r = await fetch('api/video_intelligence');
        d = await r.json();
      } catch (e) {
        body.innerHTML = '<div style="color:#ef4444; font-size:13px;">Could not read the report: ' + viEsc(e) + '</div>';
        return;
      }
      if (!d || !d.ok) {
        body.innerHTML = '<div style="color:#ef4444; font-size:13px;">Report failed: ' + viEsc((d && d.error) || 'unknown') + '</div>';
        return;
      }
      const box = (label, value, hint) => '<div style="background:#0f172a;border:1px solid var(--card-border);border-radius:12px;padding:12px 14px;">'
        + '<div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.5px;font-weight:700;">' + label + '</div>'
        + '<div style="font-size:22px;font-weight:800;color:#fff;margin-top:4px;">' + value + '</div>'
        + (hint ? '<div style="font-size:11px;color:var(--text-muted);margin-top:2px;">' + hint + '</div>' : '')
        + '</div>';
      const tracked = (d.platforms_tracked || []);
      sum.innerHTML = box('Videos read', viEsc(d.videos), 'posts in the archive')
        + box('With numbers', viEsc(d.measured_videos), 'YouTube only')
        + box('Platforms with data', String(tracked.length), tracked.join(', ') || 'none')
        + box('Findings', String((d.findings || []).length), 'fixed rules, no AI');

      const levelColor = { action: '#10b981', warn: '#f59e0b', info: '#60a5fa' };

      const mx = document.getElementById('viMatrix');
      if (mx) {
        const na = '<span style="color:#6b7280;">no data</span>';
        let t = '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:14px;">'
          + '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:baseline;">'
          + '<div style="font-size:14px;font-weight:800;color:#fff;">All channels on one tape</div>'
          + '<div style="font-size:11px;color:var(--text-muted);">One row per channel. A dash means no number, not zero.</div></div>'
          + '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:8px;">'
          + '<tr style="color:var(--text-muted);text-align:left;">'
          + ['Channel','Videos','Median views','Best video','Shares · subs · comm','Biggest gap']
              .map(h => '<th style="padding:5px 6px;white-space:nowrap;">' + h + '</th>').join('')
          + '</tr>';
        (d.matrix || []).forEach(r => {
          const b = r.best || null;
          const best = b
            ? (b.id ? '<a href="https://youtube.com/shorts/' + viEsc(b.id) + '" target="_blank" style="color:#93c5fd;text-decoration:none;">' : '')
              + viEsc(b.views) + (b.id ? '</a>' : '')
              + ' <span style="color:#6b7280;">' + viEsc((b.title || '').slice(0, 30)) + '</span>'
            : na;
          const blind = (r.blind || []).length
            ? ' · <span style="color:#f59e0b;">blind: ' + viEsc(r.blind.join(', ')) + '</span>'
            : '';
          t += '<tr style="border-top:1px solid #1f2937;">'
            + '<td style="padding:6px;color:#fff;font-weight:700;white-space:nowrap;">' + viEsc(r.name)
            + '<div style="font-size:10px;color:#6b7280;font-weight:400;">' + viEsc(r.channel) + blind + '</div></td>'
            + '<td style="padding:6px;color:#e5e7eb;white-space:nowrap;">' + viEsc(r.videos)
            + '<div style="font-size:10px;color:#6b7280;">' + viEsc(r.measured) + ' with numbers</div></td>'
            + '<td style="padding:6px;color:#e5e7eb;">' + viNum(r.median_views) + '</td>'
            + '<td style="padding:6px;color:#e5e7eb;white-space:nowrap;">' + best + '</td>'
            + '<td style="padding:6px;color:#e5e7eb;white-space:nowrap;">' + viNum(r.shares) + ' · '
            + viNum(r.subs) + ' · ' + viNum(r.comments) + '</td>'
            + '<td style="padding:6px;color:#d1d5db;min-width:220px;">' + viEsc(r.gap) + '</td></tr>';
        });
        t += '</table></div>'
          + '<div style="font-size:11px;color:#6b7280;margin-top:6px;">Median views use YouTube analytics, or the post snapshot when analytics has no row. Comments are counts: the comment text is not stored.</div>'
          + '</div>';
        mx.innerHTML = t;
      }
      let out = '';
      (d.channels || []).forEach(ch => {
        out += '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:16px;margin-bottom:14px;">';
        out += '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:baseline;">'
          + '<div style="font-size:15px;font-weight:800;color:#fff;">' + viEsc(ch.name) + '</div>'
          + '<div style="font-size:12px;color:var(--text-muted);">' + viEsc(ch.channel) + ' · videos ' + viEsc(ch.video_count)
          + ' · measured ' + viEsc(ch.measured_count) + ' · median views ' + viNum(ch.median_views) + '</div></div>';

        out += '<table style="width:100%;border-collapse:collapse;font-size:12px;margin:10px 0 4px;">'
          + '<tr style="color:var(--text-muted);text-align:left;"><th style="padding:4px 6px;">Platform</th><th style="padding:4px 6px;">On</th><th style="padding:4px 6px;">Posted</th><th style="padding:4px 6px;">With numbers</th><th style="padding:4px 6px;">State</th></tr>';
        ['youtube', 'instagram', 'facebook', 'telegram'].forEach(name => {
          const p = (ch.platforms || {})[name];
          if (!p) return;
          const color = p.measured ? '#10b981' : (p.posted ? '#f59e0b' : '#6b7280');
          out += '<tr style="border-top:1px solid #1f2937;">'
            + '<td style="padding:4px 6px;color:#e5e7eb;font-weight:600;">' + name + '</td>'
            + '<td style="padding:4px 6px;color:var(--text-muted);">' + (p.target ? 'yes' : 'no') + '</td>'
            + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(p.posted) + '</td>'
            + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(p.measured) + '</td>'
            + '<td style="padding:4px 6px;color:' + color + ';">' + viEsc(p.state) + '</td></tr>';
        });
        out += '</table>';
        const notes = Object.keys(ch.platforms || {}).filter(n => ch.platforms[n].note)
          .map(n => '<div style="font-size:11px;color:#9ca3af;">· ' + viEsc(ch.platforms[n].note) + '</div>').join('');
        out += notes;

        if ((ch.next_actions || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">Next video: change this</div>';
          ch.next_actions.forEach(a => {
            out += '<div style="border-left:3px solid ' + (levelColor[a.level] || '#6b7280') + ';padding:6px 10px;margin-top:6px;background:#0f172a;border-radius:0 8px 8px 0;">'
              + '<div style="font-size:12px;color:#f3f4f6;">' + viEsc(a.do) + '</div>'
              + '<div style="font-size:11px;color:#9ca3af;margin-top:2px;">Why: ' + viEsc(a.why) + '</div></div>';
          });
        }
        if ((ch.findings || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">What the rules say</div>';
          ch.findings.forEach(f => {
            out += '<div style="border-left:3px solid ' + (levelColor[f.level] || '#6b7280') + ';padding:6px 10px;margin-top:6px;background:#0f172a;border-radius:0 8px 8px 0;">'
              + '<div style="font-size:12px;font-weight:700;color:#f3f4f6;">' + viEsc(f.title)
              + ' <span style="font-weight:400;color:#6b7280;font-size:11px;">(' + viEsc(f.confidence) + ' confidence)</span></div>'
              + '<div style="font-size:11px;color:#9ca3af;margin-top:2px;">' + viEsc(f.detail) + '</div>'
              + '<div style="font-size:11px;color:#64748b;margin-top:2px;font-family:monospace;">' + viEsc(JSON.stringify(f.evidence)) + '</div>'
              + '</div>';
          });
        }

        if ((ch.formats || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">Formats (from the post id)</div>'
            + '<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:4px;">'
            + '<tr style="color:var(--text-muted);text-align:left;"><th style="padding:4px 6px;">Format</th><th style="padding:4px 6px;">Videos</th><th style="padding:4px 6px;">Median views</th><th style="padding:4px 6px;">Median viewed</th><th style="padding:4px 6px;">Sample</th></tr>';
          ch.formats.slice(0, 8).forEach(f => {
            out += '<tr style="border-top:1px solid #1f2937;">'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(f.format) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(f.videos) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(f.median_views) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(f.median_view_percent, '%') + '</td>'
              + '<td style="padding:4px 6px;color:' + (f.small_sample ? '#f59e0b' : '#10b981') + ';">' + (f.small_sample ? 'too small' : 'ok') + '</td></tr>';
          });
          out += '</table>';
        }

        if ((ch.videos || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">Latest videos</div>'
            + '<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:4px;">'
            + '<tr style="color:var(--text-muted);text-align:left;"><th style="padding:4px 6px;">Date</th><th style="padding:4px 6px;">Views</th><th style="padding:4px 6px;">Viewed</th><th style="padding:4px 6px;">Shares</th><th style="padding:4px 6px;">Title</th></tr>';
          ch.videos.slice(0, 8).forEach(v => {
            const title = v.youtube_id
              ? '<a href="https://youtube.com/shorts/' + viEsc(v.youtube_id) + '" target="_blank" style="color:#93c5fd;text-decoration:none;">' + viEsc(v.title || v.id) + '</a>'
              : viEsc(v.title || v.id);
            out += '<tr style="border-top:1px solid #1f2937;">'
              + '<td style="padding:4px 6px;color:#9ca3af;">' + viEsc(v.date || '-') + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(v.views) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(v.avg_view_percent, '%') + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(v.shares) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + title + '</td></tr>';
          });
          out += '</table>';
        }
        out += '</div>';
      });

      out += '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:16px;margin-bottom:14px;">'
        + '<div style="font-size:14px;font-weight:800;color:#fff;">What each platform needs</div>'
        + '<div style="font-size:11px;color:var(--text-muted);margin:4px 0 10px;">Add a right in the Meta app Use cases and in the Google consent screen. Then log in again, so the new token carries it.</div>';
      Object.keys(d.rights || {}).forEach(key => {
        const p = d.rights[key];
        out += '<div style="margin-top:10px;">'
          + '<div style="font-size:13px;font-weight:700;color:#f3f4f6;">' + viEsc(p.label) + '</div>'
          + '<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:4px;">';
        (p.rights || []).forEach(pair => {
          out += '<tr style="border-top:1px solid #1f2937;">'
            + '<td style="padding:4px 6px;color:#93c5fd;font-family:monospace;white-space:nowrap;">' + viEsc(pair[0]) + '</td>'
            + '<td style="padding:4px 6px;color:#d1d5db;">' + viEsc(pair[1]) + '</td></tr>';
        });
        out += '</table>'
          + '<div style="font-size:11px;color:#f59e0b;margin-top:3px;">' + viEsc(p.also) + '</div>';
        if (key === 'youtube' && d.rights_state) {
          const per = Object.keys(d.rights_state).map(c => {
            const scopes = (d.rights_state[c] || {}).youtube || [];
            const has = (p.rights || []).filter(pr => scopes.indexOf(pr[0]) >= 0).length;
            return viEsc(c) + ' ' + has + '/' + (p.rights || []).length;
          }).join(' · ');
          out += '<div style="font-size:11px;color:#9ca3af;margin-top:3px;">Logged-in token: ' + per + '</div>';
        }
        out += '</div>';
      });
      out += '</div>';

      out += '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:16px;">'
        + '<div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:6px;">What this tab cannot show yet</div>'
        + (d.limits || []).map(l => '<div style="font-size:12px;color:#9ca3af;margin-top:3px;">· ' + viEsc(l) + '</div>').join('')
        + '<div style="font-size:11px;color:#6b7280;margin-top:8px;">Read at ' + viEsc(d.as_of) + '. No setting was changed.</div>'
        + '</div>';
      body.innerHTML = out;
    }

    let currentQueueData = [];
    let currentQueueFilter = 'UNUPLOADED';

    function setQueueFilter(filter) {
      currentQueueFilter = String(filter || 'ALL').toUpperCase();
      document.querySelectorAll('.filter-pill').forEach(p => p.classList.remove('active'));
      const map = { UNUPLOADED: 'filterUnuploaded', ALL: 'filterAll', SCHEDULED: 'filterScheduled',
                    BLOCKED: 'filterBlocked', PUBLISHED: 'filterPublished' };
      const pill = document.getElementById(map[currentQueueFilter]);
      if (pill) pill.classList.add('active');
      renderQueueCards();
    }

    async function loadQueue() {
      try {
        const res = await fetch('api/queue');
        const data = await res.json();
        if (!data.ok) return;

        currentQueueData = data.queue || [];
        if (document.getElementById('countUnuploaded')) document.getElementById('countUnuploaded').innerText = data.counts.unuploaded ?? data.counts.scheduled;
        if (document.getElementById('countAll')) document.getElementById('countAll').innerText = data.counts.total;
        if (document.getElementById('countScheduled')) document.getElementById('countScheduled').innerText = data.counts.scheduled;
        if (document.getElementById('countBlocked')) document.getElementById('countBlocked').innerText = data.counts.blocked;
        if (document.getElementById('countPublished')) document.getElementById('countPublished').innerText = data.counts.published;
        if (document.getElementById('queueNavBadge')) document.getElementById('queueNavBadge').innerText = data.counts.unuploaded ?? data.counts.scheduled;

        renderQueueCards();
      } catch (err) {
        console.error('Failed to load queue:', err);
      }
    }

    function isUnuploadedItem(item) {
      if (item.status === 'PUBLISHED' || item.status === 'WONT_POST') return false;
      if (item.status === 'PARTIAL') return true;   // still has a gap to fill
      const live = item.live_urls || {};
      return !Object.values(live).some(Boolean);
    }

    function parkedNote(item) {
      const fails = item.publish_failures || {};
      const rows = [];
      for (const [p, r] of Object.entries(fails)) {
        if (!r || typeof r !== 'object') continue;
        const parked = (r.count || 0) >= 2 && r.retry_after;
        rows.push(String(p).toUpperCase() + ': failed ' + (r.count || 0) + 'x' +
          (parked ? ' — parked until ' + String(r.retry_after).slice(0, 16).replace('T', ' ')
                  : (r.reason ? ' — ' + r.reason : '')));
      }
      return rows;
    }

    function renderQueueCards() {
      const container = document.getElementById('queueCardsGrid');
      if (!container) return;

      const filtered = currentQueueData.filter(item => {
        if (currentQueueFilter === 'UNUPLOADED') return isUnuploadedItem(item);
        if (currentQueueFilter === 'ALL') return true;
        if (currentQueueFilter === 'PUBLISHED') return !isUnuploadedItem(item);
        return item.status === currentQueueFilter;
      });

      if (filtered.length === 0) {
        container.innerHTML = `<div style="grid-column: 1/-1; text-align: center; padding: 40px; color: var(--text-muted); background: #090d13; border-radius: 12px; border: 1px dashed var(--card-border);">
          No videos found for filter "${currentQueueFilter}".
        </div>`;
        return;
      }

      container.innerHTML = filtered.map((item, idx) => {
        const isBlocked = item.status === 'BLOCKED';
        const isPartial = item.status === 'PARTIAL';
        const isClosed = item.status === 'WONT_POST';
        const isPublished = item.status === 'PUBLISHED';
        const isScheduled = item.status === 'SCHEDULED' && !isPublished;
        const parked = parkedNote(item);

        let statusPill = '';
        if (isScheduled) statusPill = `<span style="background: rgba(16, 185, 129, 0.15); color: #10b981; border: 1px solid #10b981; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🟢 #${idx + 1} SCHEDULED</span>`;
        else if (isPartial) statusPill = `<span style="background: rgba(245, 158, 11, 0.15); color: #f59e0b; border: 1px solid #f59e0b; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🟠 PARTIAL${(item.platform_gaps && item.platform_gaps.length) ? ' — missing ' + item.platform_gaps.join(', ') : ''}</span>`;
        else if (isBlocked) statusPill = `<span style="background: rgba(239, 68, 68, 0.15); color: #ef4444; border: 1px solid #ef4444; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🔴 BLOCKED</span>`;
        else if (isClosed) statusPill = `<span style="background: rgba(107, 114, 128, 0.15); color: #9ca3af; border: 1px solid #6b7280; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">⚪ WONT_POST</span>`;
        else statusPill = `<span style="background: rgba(139, 92, 246, 0.15); color: #8b5cf6; border: 1px solid #8b5cf6; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🟣 PUBLISHED</span>`;

        const schedVal = item.scheduled_at ? item.scheduled_at.slice(0, 16) : '';

        return `
          <div style="background: #101622; border: 1px solid ${isBlocked ? '#ef4444' : 'var(--card-border)'}; border-radius: 12px; overflow: hidden; display: flex; flex-direction: column;">
            <div style="position: relative; width: 100%; aspect-ratio: 9/16; max-height: 360px; background: #000;">
              <video controls preload="metadata" poster="stream_thumb/${item.thumbnail_file}" src="stream_video/${item.video_file}" style="width: 100%; height: 100%; object-fit: cover;"></video>
              <div style="position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.7); backdrop-filter: blur(4px); padding: 4px 8px; border-radius: 6px; font-size: 11px; font-weight: 700; color: #ffd300;">
                ${item.hook || item.title}
              </div>
            </div>
            <div style="padding: 14px; display: flex; flex-direction: column; flex-grow: 1; gap: 8px;">
              <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 6px;">
                <h4 style="font-size: 13px; font-weight: 700; line-height: 1.3;">${item.title}</h4>
                ${statusPill}
              </div>
              <p style="font-size: 11px; color: var(--text-muted); line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;">
                ${item.description || ''}
              </p>
              ${parked.length ? `<div style="font-size: 10px; color: #fbbf24; line-height: 1.45;">${parked.map(x => '⏸️ ' + x).join('<br>')}</div>` : ''}
              ${!isPublished && !isClosed ? `
                <div style="background: rgba(255,255,255,0.03); border: 1px solid var(--card-border); border-radius: 8px; padding: 8px; display: flex; flex-direction: column; gap: 6px;">
                  <div style="display: flex; gap: 4px; align-items: center;">
                    <span style="font-size: 11px; color: var(--text-muted);">Order</span>
                    <input type="number" min="1" value="${item.order || idx + 1}" onchange="queueSetOrder('${item.id}', this.value)" title="Type a number to move this video" style="width: 54px; background: #090d13; color: #ffd300; border: 1px solid var(--card-border); border-radius: 6px; padding: 3px 4px; font-size: 11px; font-weight: 700; text-align: center;" />
                    <span style="flex: 1;"></span>
                    <button class="btn btn-secondary" onclick="queueReorder('${item.id}', 'top')" style="padding: 3px 7px; font-size: 11px;" title="Move to Top">⬆️ Top</button>
                    <button class="btn btn-secondary" onclick="queueReorder('${item.id}', 'up')" style="padding: 3px 7px; font-size: 11px;" title="Move Up">▲</button>
                    <button class="btn btn-secondary" onclick="queueReorder('${item.id}', 'down')" style="padding: 3px 7px; font-size: 11px;" title="Move Down">▼</button>
                  </div>
                  <div style="display: flex; gap: 4px; align-items: center;">
                    <input type="datetime-local" id="sched_${item.id}" value="${schedVal}" style="flex: 1; background: #090d13; color: #fff; border: 1px solid var(--card-border); border-radius: 6px; padding: 4px 6px; font-size: 11px;" />
                    <button class="btn btn-primary" onclick="queueSaveSchedule('${item.id}')" style="padding: 4px 8px; font-size: 11px;" title="Save Schedule for All Platforms">📅</button>
                    ${schedVal ? `<button class="btn btn-secondary" onclick="queueSaveSchedule('${item.id}', true)" style="padding: 4px 6px; font-size: 11px;" title="Clear Schedule">✖</button>` : ''}
                  </div>
                </div>
              ` : ''}
              <div style="margin-top: auto; padding-top: 10px; border-top: 1px solid var(--card-border); display: flex; gap: 6px; flex-wrap: wrap;">
                ${!isPublished ? `
                  <button class="btn btn-accent" onclick="queuePostNow('${item.id}')" style="flex: 1; padding: 6px 10px; font-size: 11px; justify-content: center;">
                    🚀 Post Now (All)
                  </button>
                ` : ''}
                ${isScheduled ? `
                  <button class="btn btn-danger" onclick="queueUpdateStatus('${item.id}', 'BLOCKED')" style="padding: 6px 10px; font-size: 11px;">
                    🛑 Block
                  </button>
                ` : ''}
                ${isBlocked ? `
                  <button class="btn btn-primary" onclick="queueUpdateStatus('${item.id}', 'SCHEDULED')" style="flex: 1; padding: 6px 10px; font-size: 11px; justify-content: center;">
                    ✅ Unblock
                  </button>
                ` : ''}
                <button class="btn btn-secondary" onclick="queueDelete('${item.id}')" style="padding: 6px 8px; font-size: 11px; color: #ef4444;" title="Delete Video">
                  🗑️
                </button>
              </div>
            </div>
          </div>
        `;
      }).join('');
    }

    async function queueReorder(videoId, direction) {
      try {
        const res = await fetch('api/queue/reorder', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ video_id: videoId, direction: direction })
        });
        const d = await res.json();
        if (d.ok) { loadQueue(); loadAutopilotStatus(); }
      } catch (err) {
        alert('Error reordering: ' + err);
      }
    }

    async function queueSaveSchedule(videoId, clear = false) {
      const inp = document.getElementById('sched_' + videoId);
      const val = clear ? '' : (inp ? inp.value : '');
      try {
        const res = await fetch('api/queue/schedule', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ video_id: videoId, scheduled_at: val })
        });
        const d = await res.json();
        if (d.ok) { loadQueue(); loadAutopilotStatus(); }
      } catch (err) {
        alert('Error saving schedule: ' + err);
      }
    }

    async function queueUpdateStatus(videoId, status) {
      try {
        const res = await fetch('api/queue/update_status', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ video_id: videoId, status: status })
        });
        const d = await res.json();
        if (d.ok) loadQueue();
      } catch (err) {
        alert('Error updating status: ' + err);
      }
    }

    async function queuePostNow(videoId) {
      if (!confirm('Post this video across YouTube, Facebook, Instagram & Telegram immediately?')) return;
      try {
        const res = await fetch('api/queue/post_now', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ video_id: videoId })
        });
        const d = await res.json();
        alert(d.message || 'Publishing started in background!');
        setTimeout(loadQueue, 2000);
      } catch (err) {
        alert('Error posting video: ' + err);
      }
    }

    async function queueDelete(videoId) {
      if (!confirm('Delete this video from disk and remove from queue?')) return;
      try {
        const res = await fetch('api/queue/delete', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ video_id: videoId })
        });
        const d = await res.json();
        if (d.ok) loadQueue();
      } catch (err) {
        alert('Error deleting video: ' + err);
      }
    }

    async function generateNext10Videos() {
      const btn = document.getElementById('gen10Btn');
      if (btn) {
        btn.disabled = true;
        btn.innerText = '⏳ Starting Batch of 10...';
      }
      try {
        const res = await fetch('api/queue/generate_next_10', { method: 'POST' });
        const d = await res.json();
        alert(d.message || 'Generation started in background!');
        if (btn) btn.innerText = '⚡ Batch Running in Background';
        setInterval(loadQueue, 15000);
      } catch (err) {
        alert('Failed to start generation: ' + err);
        if (btn) {
          btn.disabled = false;
          btn.innerText = '⚡ Generate Next 10 Videos';
        }
      }
    }

    function openManual() { document.getElementById('manualModal').classList.add('active'); }
    function closeManual() { document.getElementById('manualModal').classList.remove('active'); }

    function handleFileSelect(files) {
      if (files && files.length > 0) {
        selectedDirectFile = files[0];
        document.getElementById('dropFileName').innerText = `Selected: ${selectedDirectFile.name} (${Math.round(selectedDirectFile.size/1024)} KB)`;
        if (!document.getElementById('directTitle').value) {
          document.getElementById('directTitle').value = selectedDirectFile.name.replace(/\.[^/.]+$/, "").replace(/_/g, " ");
        }
      }
    }

    async function loadStatus() {
      try {
        const res = await fetch('api/status');
        const data = await res.json();
        
        // Channels dropdown
        const select = document.getElementById('channelSelect');
        const currVal = select.value;
        select.innerHTML = '';
        data.available_channels.forEach(ch => {
          const opt = document.createElement('option');
          opt.value = ch;
          opt.text = ch;
          if (ch === data.channel) opt.selected = true;
          select.appendChild(opt);
        });

        document.getElementById('dispChannel').innerText = data.channel;
        document.getElementById('dispChannelName').innerText = data.channel_name || data.channel;
        document.getElementById('queueStatus').innerText = `${data.queue_index} / ${data.queue_total}`;

        // Active Channel Banner + hide GTA branding when not on gta6_central
        const chLabels = {
          mansi_wanders: '👗 MANSI WANDERS (@mansiwanders)',
          gta6_central: '🎮 GTA 6 CENTRAL',
          sharper_daily: '🧠 1% SHARPER DAILY',
          tinytunes: '🎵 TINYTUNES KIDS'
        };
        const bannerTitle = document.getElementById('bannerChannelTitle');
        if (bannerTitle) bannerTitle.innerText = chLabels[data.channel] || (data.channel_name || data.channel).toUpperCase();
        const gtaWrap = document.getElementById('gtaBrandingWrap');
        if (gtaWrap) gtaWrap.style.display = (data.channel === 'gta6_central') ? 'flex' : 'none';

        // Creds badges
        const b = data.creds;
        const badgesHtml = `
          <span class="badge ${b.youtube ? 'badge-ok' : 'badge-err'}">YouTube ${b.youtube ? '✓' : '✗'}</span>
          <span class="badge ${b.facebook ? 'badge-ok' : 'badge-err'}">Facebook ${b.facebook ? '✓' : '✗'}</span>
          <span class="badge ${b.meta ? 'badge-ok' : 'badge-err'}">Instagram ${b.meta ? '✓' : '✗'}</span>
          <span class="badge ${b.telegram ? 'badge-ok' : 'badge-err'}">Telegram ${b.telegram ? '✓' : '✗'}</span>
        `;
        const cb = document.getElementById('credsBadges');
        if (cb) cb.innerHTML = badgesHtml + `<span class="badge ${b.replicate ? 'badge-ok' : 'badge-err'}">Flux & Minimax ${b.replicate ? '✓' : '✗'}</span>`;
        const bCreds = document.getElementById('bannerCreds');
        if (bCreds) bCreds.innerHTML = badgesHtml;

        // Job
        const j = data.job;
        document.getElementById('jobAction').innerText = `Status: ${j.current_action}`;
        const actNow = document.getElementById('actNow');
        if (actNow) actNow.innerText = (j.status === 'running' ? '⏳ Job running: ' : '💤 Idle: ')
          + (j.current_action || 'Ready') + ' — ' + (j.progress_percent || 0) + '%';
        document.getElementById('jobPercent').innerText = `${j.progress_percent}%`;
        document.getElementById('progressFill').style.width = `${j.progress_percent}%`;

        const isRunning = j.status === 'running';
        ['runBatchBtn', 'runYtBtn', 'runDirectBtn'].forEach(id => {
          const el = document.getElementById(id);
          if (el) el.disabled = isRunning;
        });

        // Logs
        const logsBox = document.getElementById('logsBox');
        if (j.logs && j.logs.length > 0) {
          logsBox.innerHTML = j.logs.map(l => `<p>${l}</p>`).join('');
          logsBox.scrollTop = logsBox.scrollHeight;
        }

        // Published table
        const tbody = document.getElementById('publishedTable');
        if (data.published_recent && data.published_recent.length > 0) {
          tbody.innerHTML = data.published_recent.slice().reverse().map(item => {
            const r = item.results || {};
            const yt = r.youtube ? `<a href="${r.youtube.url}" target="_blank">Watch</a>` : '—';
            const fb = r.facebook ? `<a href="${r.facebook.url}" target="_blank">Watch</a>` : '—';
            const ig = r.instagram ? `<span style="color:var(--success);">Live</span>` : '—';
            const tg = r.telegram ? `<span style="color:var(--success);">Delivered</span>` : '—';
            return `
              <tr>
                <td><b>${item.title || item.file}</b></td>
                <td>${yt}</td>
                <td>${fb}</td>
                <td>${ig}</td>
                <td>${tg}</td>
              </tr>
            `;
          }).join('');
        }
        loadQueue();
      } catch (e) {
        console.error('Status poll error:', e);
      }
    }

    async function switchChannel(ch) {
      await fetch('api/channels/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ channel: ch })
      });
      await loadStatus();
      loadChannelStudio();
      loadOverview();
      loadQueue();
    }

    async function promptNewChannel() {
      const name = prompt("Enter new channel name (e.g. bedtime_stories, animal_facts):");
      if (!name) return;
      const res = await fetch('api/channels/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name })
      });
      const data = await res.json();
      if (data.ok) {
        alert(`Channel '${data.created}' created! You can now configure its topics and logo.`);
        loadStatus();
      } else {
        alert(`Error: ${data.error}`);
      }
    }

    // ═══════════ CHANNEL STUDIO (per-channel options) ═══════════
    let CHANNEL_PROFILE = null;

    function studioPlatforms(prefix) {
      return {
        youtube: !!document.getElementById(prefix + 'Yt')?.checked,
        facebook: !!document.getElementById(prefix + 'Fb')?.checked,
        instagram: !!document.getElementById(prefix + 'Ig')?.checked,
        telegram: !!document.getElementById(prefix + 'Tg')?.checked
      };
    }

    function studioPlatformRow(prefix) {
      return `<div class="platform-selector" style="margin-top:4px;">
        <label class="platform-item"><input type="checkbox" id="${prefix}Yt" checked> YouTube</label>
        <label class="platform-item"><input type="checkbox" id="${prefix}Fb" checked> Facebook</label>
        <label class="platform-item"><input type="checkbox" id="${prefix}Ig" checked> Instagram</label>
        <label class="platform-item"><input type="checkbox" id="${prefix}Tg" checked> Telegram</label>
      </div>`;
    }

    function studioButtons(actions) {
      return actions.map(a => {
        const cls = a.style === 'accent' ? 'btn btn-accent' : 'btn btn-secondary';
        return `<button class="${cls}" onclick="runStudioAction('${a.id}')" style="padding:11px 14px;font-size:13px;justify-content:center;flex:1;min-width:200px;">${a.label}</button>`;
      }).join('');
    }

    async function loadChannelStudio() {
      const box = document.getElementById('channelStudio');
      if (!box) return;
      try {
        const r = await fetch('api/channel/profile');
        const d = await r.json();
        if (!d.ok) return;
        const p = d.profile;
        CHANNEL_PROFILE = p;

        const head = `<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;background:#090d13;border:1px solid var(--card-border);border-left:4px solid ${p.accent};border-radius:10px;padding:12px 14px;margin-bottom:14px;">
          <div>
            <div style="font-size:11px;text-transform:uppercase;letter-spacing:.8px;color:var(--text-muted);font-weight:700;">Options available for</div>
            <div style="font-size:17px;font-weight:800;color:${p.accent};">${p.label}</div>
          </div>
          ${p.auto_topup ? `<button class="btn btn-secondary" onclick="studioTopup()" style="padding:8px 12px;font-size:12px;">♻️ Keep queue at ${p.min_queue}+</button>` : ''}
        </div>`;

        let body = '';
        if (p.mode === 'clip') {
          body = `<div class="form-group">
              <label class="form-label">YouTube Video Link (or leave blank and use the auto top-up):</label>
              <input type="text" id="csUrl" class="form-control" placeholder="https://www.youtube.com/watch?v=... or https://youtu.be/..." />
            </div>
            <div class="form-row">
              <div class="form-group"><label class="form-label">Start (sec)</label><input type="number" id="csStart" class="form-control" value="0" min="0" /></div>
              <div class="form-group"><label class="form-label">End (sec)</label><input type="number" id="csEnd" class="form-control" value="15" min="1" max="60" /></div>
            </div>
            <div class="form-group"><label class="form-label">Clip Title / Hook (optional — AI fills it)</label><input type="text" id="csTitle" class="form-control" placeholder="e.g. GTA 6 Florida Man Moment" /></div>
            <div class="form-group"><label class="form-label">Publish To Platforms</label>${studioPlatformRow('cs')}</div>
            <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px;">${studioButtons(p.actions)}</div>
            ${(p.auto_actions && p.auto_actions.length) ? `<div style="margin-top:16px;padding-top:12px;border-top:1px dashed var(--card-border);">
              <div style="font-size:12px;font-weight:800;letter-spacing:.4px;color:${p.accent};margin-bottom:4px;">🔥 Option 3 \u2014 Auto trending GTA 6 (last ${p.trend_days || 3} days)</div>
              <p style="font-size:11px;color:var(--text-muted);margin:0 0 10px;">No link needed. Finds the most-watched GTA 6 video from the last ${p.trend_days || 3} days${p.third_party_allowed ? "" : " (trusted sources only: Rockstar / official GTA)"}, cuts the liveliest ~12s window, then queues or publishes it. Videos already used are skipped.</p><p style="font-size:11px;margin:0 0 10px;color:#fbbf24;">Careful: re-uploading other creators clips gets channels demonetised under YouTube reused-content policy, so it is off by default${p.third_party_allowed ? " and you have switched it ON" : ""}. The own-footage edit button below is the safe option that always works.</p>
              <div style="display:flex;gap:10px;flex-wrap:wrap;">${studioButtons(p.auto_actions)}</div>
            </div>` : ''}
            <p style="font-size:11px;color:var(--text-muted);margin-top:10px;">🤖 Auto: when the queue drops below ${p.min_queue} videos, a trending GTA 6 video from the last 3 days is clipped and queued (falls back to the channel's own newest upload).</p>${(p.extra_actions && p.extra_actions.length) ? `<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:10px;">${studioButtons(p.extra_actions)}</div>` : ""}`;
        } else if (p.mode === 'generate') {
          body = `<div class="form-row">
              <div class="form-group"><label class="form-label">How many videos?</label>
                <select id="csCount" class="form-control"><option value="1">1 Video</option><option value="2">2 Videos</option><option value="3" selected>3 Videos</option><option value="5">5 Videos</option></select>
              </div>
              <div class="form-group"><label class="form-label">Publish To Platforms</label>${studioPlatformRow('cs')}</div>
            </div>
            <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px;">${studioButtons(p.actions)}</div>
            <p style="font-size:11px;color:var(--text-muted);margin-top:10px;">🎵 Flux 3D scenes + AI singing + karaoke subtitles, generated from this channel's topic catalog.</p>`;
        } else if (p.mode === 'puzzle') {
          const opts = (p.puzzle_types || []).map(t => `<option value="${t.id}">${t.label}</option>`).join('');
          body = `<div class="form-row">
              <div class="form-group"><label class="form-label">Puzzle Type</label><select id="csPuzzleType" class="form-control">${opts}</select></div>
              <div class="form-group"><label class="form-label">How many?</label>
                <select id="csCount" class="form-control"><option value="1" selected>1 Puzzle</option><option value="2">2 Puzzles</option><option value="3">3 Puzzles</option><option value="5">5 Puzzles</option></select>
              </div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
              <button class="btn btn-secondary" onclick="studioAddPuzzleType()" style="padding:7px 12px;font-size:12px;">➕ Add Puzzle Type</button>
            </div>
            <div class="form-group"><label class="form-label">Publish To Platforms</label>${studioPlatformRow('cs')}</div>
            <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px;">${studioButtons(p.actions)}</div>
            <p style="font-size:11px;color:var(--text-muted);margin-top:10px;">🧩 Puzzle types come from <code>channels/sharper_daily/puzzle_types.json</code> — add as many as you like.</p>`;
        } else {
          body = `<div class="form-row">
              <div class="form-group"><label class="form-label">Upload Video (MP4 / MOV)</label><input type="file" id="csFile" accept="video/*" class="form-control" /></div>
              <div class="form-group"><label class="form-label">Or paste a video link (YT / IG / FB)</label><input type="text" id="csUrl" class="form-control" placeholder="https://www.instagram.com/reel/..." /></div>
            </div>
            <div class="form-row">
              <div class="form-group"><label class="form-label">3D Neon Word (for Face + BG)</label><input type="text" id="csNeon" class="form-control" value="DILRUBA" /></div>
              <div class="form-group"><label class="form-label">Context / Story (AI metadata)</label><input type="text" id="csContext" class="form-control" placeholder="e.g. royal blue saree in Jaipur" /></div>
            </div>
            <div class="form-group"><label class="form-label">Publish To Mansi Wanders Platforms</label>${studioPlatformRow('cs')}</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px;">${studioButtons(p.actions)}</div>
            <p style="font-size:11px;color:var(--text-muted);margin-top:10px;">🎭 Each button asks nothing else: queue it for later or publish it right now.</p>`;
        }

        box.innerHTML = head + body + `<div id="studioMsg" style="margin-top:10px;font-size:13px;min-height:18px;"></div>
          <div style="margin-top:16px;border-top:1px solid var(--card-border);padding-top:12px;">
            <div style="font-size:12px;font-weight:700;color:var(--text-muted);margin-bottom:8px;">📋 ${p.label} — videos in this channel's queue (type a number to reorder)</div>
            <div id="studioQueueList" style="display:flex;flex-direction:column;gap:6px;"><span style="font-size:12px;color:var(--text-muted);">Loading...</span></div>
          </div>`;
        renderStudioQueue(p);
      } catch (e) { console.error('Studio load failed', e); }
    }

    async function renderStudioQueue(p) {
      const box = document.getElementById('studioQueueList');
      if (!box) return;
      try {
        const r = await fetch('api/queue');
        const d = await r.json();
        if (!d.ok || d.channel !== p.channel) return;
        const items = (d.queue || []).filter(isUnuploadedItem).slice(0, 10);
        if (!items.length) {
          box.innerHTML = '<span style="font-size:12px;color:var(--text-muted);">Queue is empty for this channel.</span>';
          return;
        }
        box.innerHTML = items.map((it, i) => `
          <div style="display:flex;align-items:center;gap:8px;background:#0f172a;border:1px solid #1f2937;border-radius:8px;padding:7px 10px;">
            <input type="number" min="1" value="${it.order || i + 1}" onchange="queueSetOrder('${it.id}', this.value)"
              style="width:56px;background:#090d13;color:#ffd300;border:1px solid #374151;border-radius:6px;padding:4px;font-size:12px;text-align:center;font-weight:700;" />
            <span style="font-size:12px;color:#f3f4f6;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${(it.title || it.video_file || '').replace(/</g, '&lt;')}</span>
            <span style="font-size:10px;color:#9ca3af;">${it.status || ''}</span>
          </div>`).join('');
      } catch (e) { console.error(e); }
    }

    function studioMsg(text, ok) {
      const el = document.getElementById('studioMsg');
      if (!el) return;
      el.style.color = ok ? '#10b981' : '#ef4444';
      el.textContent = text;
    }

    async function runStudioAction(action) {
      const p = CHANNEL_PROFILE;
      if (!p) return;
      if (action.startsWith('face') || action.startsWith('direct')) {
        const fileInp = document.getElementById('csFile');
        const file = fileInp && fileInp.files && fileInp.files[0];
        const url = (document.getElementById('csUrl')?.value || '').trim();
        if (!file && !url) { studioMsg('Upload a video or paste a link first.', false); return; }
        const fd = new FormData();
        if (file) fd.append('file', file);
        fd.append('video_url', url);
        fd.append('mode', action.startsWith('direct') ? 'direct_post' : (action.startsWith('facebg') ? 'neon_black' : 'face_only'));
        fd.append('neon_word', (document.getElementById('csNeon')?.value || '').trim());
        fd.append('context', (document.getElementById('csContext')?.value || '').trim());
        fd.append('platforms', JSON.stringify(studioPlatforms('cs')));
        fd.append('destination', action.endsWith('queue') ? 'queue' : 'publish');
        studioMsg(action.startsWith('direct')
          ? 'Working… preparing ready-made video (no face swap) — see Activity Log.'
          : 'Working… face swap running — see the Activity Log (bottom right).', true);
        try {
          const r = await fetch('api/mansi/process_and_post', { method: 'POST', body: fd });
          const d = await r.json();
          studioMsg(d.ok ? (d.message || 'Started!') : (d.error || 'Failed'), !!d.ok);
          setTimeout(() => { loadChannelStudio(); loadOverview(); }, 1500);
        } catch (e) {
          studioMsg('Request failed: ' + e, false);
        }
        return;
      }

      const payload = { channel: p.channel, action: action, platforms: studioPlatforms('cs') };
      if (p.mode === 'clip') {
        payload.url = (document.getElementById('csUrl')?.value || '').trim();
        payload.start_sec = parseFloat(document.getElementById('csStart')?.value || 0);
        payload.end_sec = parseFloat(document.getElementById('csEnd')?.value || 15);
        payload.title = (document.getElementById('csTitle')?.value || '').trim();
        payload.days = 3;
        const noUrlNeeded = action.startsWith('trend') || action.startsWith('own_');
        if (!noUrlNeeded && !payload.url) { studioMsg('Paste a YouTube link first.', false); return; }
        if (action.startsWith('trend')) { studioMsg('Finding the top trending GTA 6 video from the last 3 days…', true); }
      } else if (p.mode === 'generate') {
        payload.count = parseInt(document.getElementById('csCount')?.value || 1);
      } else if (p.mode === 'puzzle') {
        payload.puzzle_type = document.getElementById('csPuzzleType')?.value || '';
        payload.count = parseInt(document.getElementById('csCount')?.value || 1);
      }

      studioMsg('Working… check the live console below.', true);
      try {
        const r = await fetch('api/channel/action', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
        });
        const d = await r.json();
        studioMsg(d.ok ? (d.message || 'Started!') : (d.error || 'Failed'), !!d.ok);
        setTimeout(() => { loadChannelStudio(); loadOverview(); loadQueue(); }, 2500);
      } catch (e) { studioMsg('Error: ' + e, false); }
    }

    async function studioTopup() {
      if (!CHANNEL_PROFILE) return;
      studioMsg('Checking the queue and topping it up…', true);
      try {
        const r = await fetch('api/channel/action', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ channel: CHANNEL_PROFILE.channel, action: 'topup', force: true })
        });
        const d = await r.json();
        studioMsg(d.ok ? (d.message || 'Top-up started') : (d.error || 'Failed'), !!d.ok);
      } catch (e) { studioMsg('Error: ' + e, false); }
    }

    async function studioAddPuzzleType() {
      const label = prompt('New puzzle type name (e.g. "🔍 Hidden Object"):');
      if (!label) return;
      try {
        const r = await fetch('api/puzzle/types', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ label })
        });
        const d = await r.json();
        if (!d.ok) { alert(d.error || 'Failed'); return; }
        loadChannelStudio();
      } catch (e) { alert('Error: ' + e); }
    }

    async function queueSetOrder(videoId, value) {
      const pos = parseInt(value, 10);
      if (!pos || pos < 1) return;
      try {
        const res = await fetch('api/queue/reorder', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ video_id: videoId, position: pos })
        });
        const d = await res.json();
        if (d.ok) { loadQueue(); loadChannelStudio(); }
      } catch (err) { alert('Error reordering: ' + err); }
    }

    async function loadOverview() {
      const box = document.getElementById('allChannelsTile');
      if (!box) return;
      try {
        const r = await fetch('api/overview');
        const d = await r.json();
        if (!d.ok) return;
        const rows = Object.entries(d.channels || {}).map(([ch, info]) => {
          const queued = info.queued || 0;
          const uns = info.not_synced || 0;
          const queueLine = (info.queue_titles || []).length
            ? info.queue_titles.map((t, i) => `<div style="font-size:11px;color:#d1d5db;">${i + 1}. ${(t || '').replace(/</g, '&lt;')}</div>`).join('')
            : '<div style="font-size:11px;color:#6b7280;font-style:italic;">Queue empty</div>';
          const missLine = uns
            ? (info.unsynced_titles || []).slice(0, 3).map(t => `<div style="font-size:11px;color:#fca5a5;">• ${(t || '').replace(/</g, '&lt;')}</div>`).join('')
            : '<div style="font-size:11px;color:#6ee7b7;">All published videos synced</div>';
          return `<div style="background:#0f172a;border:1px solid #1f2937;border-left:4px solid ${info.accent};border-radius:10px;padding:12px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
              <strong style="color:#f3f4f6;font-size:13px;">${info.label}</strong>
              <div style="display:flex;gap:6px;">
                <span style="font-size:11px;background:#1e293b;color:#93c5fd;padding:2px 7px;border-radius:5px;">Queued ${queued}</span>
                <span style="font-size:11px;background:#064e3b;color:#6ee7b7;padding:2px 7px;border-radius:5px;">Published ${info.published}</span>
                <span style="font-size:11px;background:${uns ? '#7f1d1d' : '#1f2937'};color:${uns ? '#fca5a5' : '#9ca3af'};padding:2px 7px;border-radius:5px;">Not synced ${uns}</span>
              </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
              <div><div style="font-size:10px;color:#6b7280;font-weight:700;margin-bottom:3px;">IN QUEUE</div>${queueLine}</div>
              <div><div style="font-size:10px;color:#6b7280;font-weight:700;margin-bottom:3px;">MISSING SYNC</div>${missLine}</div>
            </div>
            <div style="display:flex;gap:8px;margin-top:10px;">
              <button class="btn btn-secondary" onclick="openChannelQueue('${ch}')" style="padding:5px 10px;font-size:11px;">Open queue</button>
            </div>
          </div>`;
        }).join('');
        const dr = d.drive || {};
        const driveLine = dr.connected
          ? `<div style="font-size:11px;color:#6ee7b7;">☁️ Drive exports → ${d.drive_account}</div>`
          : `<div style="font-size:11px;color:#fca5a5;">☁️ Drive not connected — on this PC run <code>gdrive auth login</code> with ${d.drive_account}, then every published video is copied to Drive.</div>`;
        box.innerHTML = `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px;">${rows}</div><div style="margin-top:10px;">${driveLine}</div>`;
      } catch (e) { console.error('Overview failed', e); }
    }

    async function openChannelQueue(ch) {
      await fetch('api/channels/select', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ channel: ch })
      });
      await loadStatus();
      switchTab('tab-review');
      loadQueue();
    }

    async function connectActiveYouTube() {
      try {
        const r = await fetch('api/youtube/oauth_start');
        const d = await r.json();
        if (d.ok && d.auth_url) window.location.href = d.auth_url;
        else alert(d.error || 'OAuth start failed');
      } catch (e) { alert('Error: ' + e); }
    }

    // ---- Logins & Accounts tab ----
    async function loadLogins() {
      loginsMetaPageCheck();
      const box = document.getElementById('loginsBody');
      if (!box) return;
      box.innerHTML = '<div style="color:var(--text-muted);">Checking the saved tokens...</div>';
      try {
        const r = await fetch('api/logins/status');
        const d = await r.json();
        if (!d.ok) throw new Error(d.error || 'check failed');
        const cell = 'padding:10px 8px;border-bottom:1px solid var(--card-border);vertical-align:top;';
        const rows = (d.channels || []).map(c => {
          const yt = c.yt || {}, m = c.meta || {}, a = c.accounts || {};
          const ytOk = !!yt.ok, mOk = !!m.ok;
          const ytTxt = ytOk ? '✅ can upload and comment'
                             : '❌ ' + (yt.error || 'youtube.force-ssl is missing');
          const mTxt = mOk ? '✅ all ' + (m.scopes || []).length + ' rights present'
            : (m.publish_ok ? '✅ can post · ⚠️ no insights: ' +
                 (((m.missing || []).length) ? m.missing.join(', ') : 'rights off')
            : '❌ cannot post: ' + (((m.no_post || []).length) ? 'missing ' + m.no_post.join(', ')
                                                              : (m.note || m.error || 'unknown')));
          const ytScopes = (yt.scopes || []).join(', ') || 'no scopes';
          return '<tr>' +
            '<td style="' + cell + '"><b>' + c.channel + '</b></td>' +
            '<td style="' + cell + '">' + (a.yt_email || '—') +
              '<br><span style="color:' + (ytOk ? '#6ee7b7' : '#fca5a5') + ';">' + ytTxt + '</span>' +
              '<br><span style="color:#6b7280;font-size:11px;">' + ytScopes + '</span></td>' +
            '<td style="' + cell + '">' + (a.meta_email || '—') +
              '<br><span style="color:' + (mOk ? '#6ee7b7' : '#fcd34d') + ';">' + mTxt + '</span></td>' +
            '<td style="' + cell + '"><button class="btn btn-secondary" style="padding:6px 10px;font-size:12px;" ' +
              'onclick="loginsYtConnect(\'' + c.channel + '\')">Re-login YouTube</button></td>' +
          '</tr>';
        }).join('');
        const head = 'text-align:left;padding:6px 8px;color:var(--text-muted);font-size:11px;letter-spacing:.5px;';
        box.innerHTML = '<table style="width:100%;border-collapse:collapse;font-size:13px;">' +
          '<tr><th style="' + head + '">CHANNEL</th>' +
          '<th style="' + head + '">YOUTUBE (GOOGLE ACCOUNT)</th>' +
          '<th style="' + head + '">FACEBOOK + INSTAGRAM (META ACCOUNT)</th><th></th></tr>' +
          rows + '</table>';
      } catch (e) {
        box.innerHTML = '<div style="color:#fca5a5;">Check failed: ' + e + '</div>';
      }
    }

    async function loginsYtConnect(ch) {
      try {
        const r = await fetch('api/youtube/oauth_start?channel=' + encodeURIComponent(ch));
        const d = await r.json();
        if (d.ok && d.auth_url) window.location.href = d.auth_url;
        else alert(d.error || 'Could not start the Google login.');
      } catch (e) { alert('Error: ' + e); }
    }

    function loginsMetaRender(d) {
      const sc = document.getElementById('loginsMetaScopeState');
      if (sc) {
        const list = (d && d.scopes) || [];
        sc.textContent = 'Rights in the next login (' + list.length + '): ' + (list.join(', ') || 'none') +
          ((d && d.extra) ? '  ·  all 10 rights, so the first comment can work.'
                          : '  ·  the 4 extra rights are OFF (META_EXTRA_SCOPES=0). The first comment will fail.');
      }
      const el = document.getElementById('loginsMetaPageState');
      if (!el) return;
      if (d && d.ok) {
        el.style.color = '#6ee7b7';
        el.textContent = '\u2705 The secure page answers on port ' + (d.port || 8443) + '.';
      } else {
        el.style.color = '#fca5a5';
        el.textContent = '\u274c Secure page is DOWN: ' + ((d && d.detail) || 'no answer') +
          ' Click the blue button to start it.';
      }
    }

    async function loginsMetaGaps() {
      const el = document.getElementById('loginsMetaGap');
      if (!el) return;
      try {
        const d = await (await fetch('api/logins/status')).json();
        const gaps = (d.channels || []).filter(c => (((c.meta || {}).missing) || []).length);
        if (!gaps.length) { el.textContent = ''; return; }
        const all = [];
        gaps.forEach(c => c.meta.missing.forEach(m => { if (all.indexOf(m) < 0) all.push(m); }));
        el.textContent = '\u26a0 Missing rights on ' + gaps.map(c => c.channel).join(', ') +
          ': ' + all.join(', ') + '. Add each one in the app (Use cases -> Customize -> Add),' +
          ' then log in again.';
      } catch (e) { el.textContent = ''; }
    }

    async function loginsMetaPageCheck() {
      const el = document.getElementById('loginsMetaPageState');
      if (el) { el.style.color = 'var(--text-muted)'; el.textContent = 'Checking the secure page...'; }
      try {
        const r = await fetch('api/logins/meta_page');
        const d = await r.json();
        loginsMetaRender(d);
        loginsMetaGaps();
        return d;
      } catch (e) {
        const d = {ok: false, detail: String(e)};
        loginsMetaRender(d);
        return d;
      }
    }

    async function openMetaPage(msgId, extra) {
      const msg = document.getElementById(msgId);
      // Open the tab now, so the browser does not block it after the check.
      const tab = window.open('', '_blank');
      if (msg) { msg.style.color = '#ffd300'; msg.textContent = 'Checking the secure page...'; }
      const d = await loginsMetaPageCheck();
      if (d.ok) {
        const url = d.url + (extra === true ? '?extra=1' : (extra === 'base' ? '?extra=0' : ''));
        if (tab) tab.location.href = url; else window.open(url, '_blank');
        if (msg) {
          msg.style.color = '#ffd300';
          msg.textContent = 'Opening the secure page. Accept the certificate warning once, then tick all four Pages.';
        }
      } else {
        if (tab) tab.close();
        if (msg) {
          msg.style.color = '#ef4444';
          msg.textContent = 'The secure page is down: ' + (d.detail || 'no answer');
        }
      }
    }

    function loginsMetaSecure() { openMetaPage('loginsMetaMsg'); }
    function loginsMetaSecureExtra() { openMetaPage('loginsMetaMsg', true); }
    function loginsMetaSecureBase() { openMetaPage('loginsMetaMsg', 'base'); }

    function loginsCopyMetaLink() {
      const msg = document.getElementById('loginsMetaCopyMsg');
      navigator.clipboard.writeText('https://localhost:8443/meta/start').then(
        () => { msg.textContent = 'Link copied.'; },
        () => { msg.textContent = 'Copy failed. Select the link text and copy it.'; });
    }

    async function loginsMetaPaste() {
      const el = document.getElementById('loginsManualTok');
      const msg = document.getElementById('loginsMetaMsg');
      const tok = (el.value || '').trim();
      if (!tok) { msg.style.color = '#ef4444'; msg.textContent = 'Paste a Meta token first.'; return; }
      msg.style.color = '#ffd300';
      msg.textContent = 'Saving the page tokens...';
      try {
        const r = await fetch('api/meta/save_token', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({access_token: tok})
        });
        const d = await r.json();
        if (d.ok) {
          msg.style.color = '#10b981';
          msg.textContent = '✅ ' + d.message;
          el.value = '';
          loadLogins();
        } else {
          msg.style.color = '#ef4444';
          msg.textContent = '❌ ' + (d.error || 'failed');
        }
      } catch (e) { msg.style.color = '#ef4444'; msg.textContent = '❌ ' + e; }
    }

    async function loadNightLinks() {
      try {
        const r = await fetch('api/night_links');
        const d = await r.json();
        if (!d.ok) return;
        const badge = document.getElementById('nightIstBadge');
        if (badge) badge.innerText = `${d.ist_time} ${d.in_window ? '(🟢 ACTIVE 3-9 AM)' : '(⏳ Waits for 3 AM IST)'}`;
        const list = document.getElementById('nightLinksList');
        if (!list) return;
        if (!d.items || d.items.length === 0) {
          list.innerHTML = '<div style="color:var(--text-muted);font-size:12px;padding:14px;background:#090d13;border-radius:8px;">No night batch links queued yet.</div>';
          return;
        }
        list.innerHTML = d.items.slice().reverse().map(it => `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;background:#090d13;border:1px solid var(--card-border);padding:10px 12px;border-radius:8px;font-size:12px;">
            <div style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;">
              <b style="color:#ffd300;">[${it.channel}]</b> <span style="color:#38bdf8;">(${it.mode})</span> ${it.url}
              ${it.error ? `<div style="color:#ef4444;font-size:11px;">${it.error}</div>` : ''}
            </div>
            <span style="font-weight:700;color:${it.status==='DONE'?'#10b981':(it.status==='ERROR'?'#ef4444':'#ffd300')};">${it.status}</span>
            <button class="btn btn-secondary" onclick="deleteNightLink('${it.id}')" style="padding:4px 8px;font-size:11px;">🗑️</button>
          </div>
        `).join('');
      } catch (e) {}
    }

    async function addNightLinks() {
      const links = document.getElementById('nightLinksInput').value.trim();
      if (!links) { alert('Paste at least one link!'); return; }
      const r = await fetch('api/night_links/add', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({
          links,
          channel: document.getElementById('nightChannel').value,
          mode: document.getElementById('nightMode').value,
          neon_word: document.getElementById('nightNeonWord').value.trim(),
          context: document.getElementById('nightContext').value.trim()
        })
      });
      const d = await r.json();
      if (d.ok) { document.getElementById('nightLinksInput').value = ''; loadNightLinks(); }
      else alert(d.error || 'Failed');
    }

    async function deleteNightLink(id) {
      await fetch('api/night_links/delete', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({id}) });
      loadNightLinks();
    }

    async function runNightLinksNow() {
      const r = await fetch('api/night_links/run_now', { method: 'POST' });
      const d = await r.json();
      alert(d.message || d.error || 'Started');
      loadNightLinks();
    }

    // Option 3: AI Metadata Generator from Simple Context
    async function generateDirectMetadata() {
      const ctx = document.getElementById('directContext').value.trim();
      if (!ctx) {
        alert("Please enter a simple context/story first!");
        return;
      }
      const btn = document.getElementById('genDirectMetaBtn');
      const oldText = btn.innerText;
      btn.disabled = true;
      btn.innerText = "⏳ Generating with AI...";
      try {
        let isVideo = true;
        const fname = (selectedDirectFile ? selectedDirectFile.name : document.getElementById('directLocalPath').value).toLowerCase();
        if (fname.endsWith('.jpg') || fname.endsWith('.jpeg') || fname.endsWith('.png') || fname.endsWith('.webp')) {
          isVideo = false;
        }
        const res = await fetch('api/media/generate_metadata', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ context: ctx, is_video: isVideo })
        });
        const data = await res.json();
        if (!data.ok) {
          alert(data.error || "Failed to generate metadata");
        } else {
          document.getElementById('directTitle').value = data.title || "";
          document.getElementById('directSubtitle').value = data.subtitle || "";
          document.getElementById('directCaption').value = data.caption || "";
          document.getElementById('directTags').value = (data.tags || []).join(', ');
        }
      } catch (e) {
        alert("AI generation error: " + e);
      } finally {
        btn.disabled = false;
        btn.innerText = oldText;
      }
    }

    // Option 3: Direct Media Publish
    async function publishDirectMedia() {
      const localPath = document.getElementById('directLocalPath').value.trim();
      if (!selectedDirectFile && !localPath) {
        alert("Please select a file to upload or enter a local disk path!");
        return;
      }

      const _chk = id => !!(document.getElementById(id) && document.getElementById(id).checked);
      const platforms = {
        youtube: _chk('dirPlatYt'),
        facebook: _chk('dirPlatFb'),
        instagram: _chk('dirPlatIg'),
        telegram: _chk('dirPlatTg')
      };

      const context = document.getElementById('directContext').value.trim();
      const title = document.getElementById('directTitle').value.trim();
      const subtitle = document.getElementById('directSubtitle').value.trim();
      const caption = document.getElementById('directCaption').value.trim();
      const tags = document.getElementById('directTags').value.split(',').map(s => s.trim()).filter(Boolean);
      const cleanMode = document.getElementById('directCleanMode').checked;
      const burnSubtitle = document.getElementById('directBurnSub').checked;

      if (selectedDirectFile) {
        const formData = new FormData();
        formData.append('file', selectedDirectFile);
        formData.append('context', context);
        formData.append('title', title);
        formData.append('subtitle', subtitle);
        formData.append('caption', caption);
        formData.append('tags', tags.join(','));
        formData.append('platforms', JSON.stringify(platforms));
        formData.append('clean_mode', cleanMode);
        formData.append('burn_subtitle', burnSubtitle);

        const res = await fetch('api/media/direct_post', {
          method: 'POST',
          body: formData
        });
        const data = await res.json();
        if (!data.ok) alert(data.error);
      } else {
        const res = await fetch('api/media/direct_post', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            file_path: localPath,
            context: context,
            title: title,
            subtitle: subtitle,
            caption: caption,
            tags: tags,
            platforms: platforms,
            clean_mode: cleanMode,
            burn_subtitle: burnSubtitle
          })
        });
        const data = await res.json();
        if (!data.ok) alert(data.error);
      }
      loadStatus();
    }

    loadStatus();
    loadChannelStudio();
    loadOverview();
    setInterval(loadStatus, 3500);
    setInterval(loadOverview, 60000);

    // ═══════════ ACTIVITY LOG — every click, API call and server step ═══════════
    let actSeq = 0;
    let actOpen = true;

    function actLine(e) {
      const colors = { error: '#ef4444', click: '#60a5fa', net: '#9ca3af', warn: '#f59e0b', info: '#d1d5db' };
      const c = colors[e.level] || '#9ca3af';
      const msg = String(e.msg).replace(/</g, '&lt;');
      return `<div style="display:flex;gap:6px;margin-bottom:2px;"><span style="color:#6b7280;flex-shrink:0;">${e.ts}</span><span style="color:${c};word-break:break-word;">${msg}</span></div>`;
    }

    function actAppend(items) {
      const body = document.getElementById('actBody');
      if (!body || !items.length) return;
      const nearBottom = body.scrollHeight - body.scrollTop - body.clientHeight < 40;
      body.insertAdjacentHTML('beforeend', items.map(actLine).join(''));
      while (body.children.length > 250) body.removeChild(body.firstChild);
      if (nearBottom) body.scrollTop = body.scrollHeight;
    }

    async function actPoll() {
      try {
        const r = await fetch('api/activity?after=' + actSeq);
        const d = await r.json();
        if (!d || d.ok === false) return;
        actAppend(d.items || []);
        if (typeof d.seq === 'number') actSeq = Math.max(actSeq, d.seq);
        const c = document.getElementById('actCount');
        if (c) c.textContent = actSeq ? '(' + actSeq + ')' : '';
      } catch (e) { /* server restarting */ }
    }

    function actSend(msg, level) {
      try {
        fetch('api/activity', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ msg: String(msg).slice(0, 400), level: level || 'info' })
        }).catch(() => {});
      } catch (e) {}
    }

    function actToggle() {
      actOpen = !actOpen;
      document.getElementById('actBody').style.display = actOpen ? 'block' : 'none';
      document.getElementById('actAlive').style.color = actOpen ? '#10b981' : '#6b7280';
    }

    function actClear() {
      document.getElementById('actBody').innerHTML = '';
      actSend('Log view cleared in the browser (the full history is still in logs/dashboard.log)', 'info');
    }

    function actIsQuietURL(u) {
      const p = String(u).split('?')[0].replace(/^\.?\//, '');
      return p === 'api/activity' || p === 'api/status' || p === 'api/overview' || p === 'api/queue'
        || p === 'api/channel/profile' || p === 'api/puzzle/types' || p === 'api/drive/status'
        || p === 'api/sync/status' || p === 'api/meta/check_tokens' || p === 'api/autopilot/status'
        || p === 'api/night_links' || p.startsWith('stream_thumb') || p.startsWith('stream_video');
    }

    const _actFetch = window.fetch.bind(window);
    window.fetch = async function (input, init) {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      const method = ((init && init.method) || 'GET').toUpperCase();
      const t0 = performance.now();
      try {
        const res = await _actFetch(input, init);
        if (!actIsQuietURL(url)) {
          let note = '';
          try {
            if ((res.headers.get('content-type') || '').includes('json')) {
              const j = await res.clone().json();
              if (j && (j.error || j.message)) note = ' — ' + (j.error || j.message);
            }
          } catch (e) {}
          actSend(`${method} ${url.split('?')[0]} → ${res.status}${note} (${Math.round(performance.now() - t0)}ms)`,
                  res.ok ? 'net' : 'error');
        }
        return res;
      } catch (err) {
        actSend(`${method} ${url.split('?')[0]} → network error: ${err}`, 'error');
        throw err;
      }
    };

    document.addEventListener('click', (ev) => {
      const el = ev.target.closest('button, a[onclick], input[type=submit], [role=button]');
      if (!el) return;
      const label = (el.innerText || el.value || el.getAttribute('onclick') || el.id || el.tagName || '')
        .trim().replace(/\s+/g, ' ').slice(0, 90);
      actSend('🖱️ ' + (label || 'element'), 'click');
    }, true);

    actPoll();
    setInterval(actPoll, 1500);
    window.addEventListener('beforeunload', () => actSend('📴 Dashboard tab closed', 'warn'));
  </script>

  <!-- ═══ FLOATING ACTIVITY LOG ═══ -->
  <div id="actPanel" style="position:fixed;right:14px;bottom:14px;width:440px;max-width:calc(100vw - 28px);background:#05070b;border:1px solid #374151;border-radius:10px;box-shadow:0 12px 32px rgba(0,0,0,.6);z-index:9999;font-family:Consolas,monospace;">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;border-bottom:1px solid #1f2937;">
      <span style="font-size:12px;font-weight:700;color:#ffd300;">🛰️ Activity Log <span id="actCount" style="color:#6b7280;font-weight:400;font-size:11px;"></span>
        <span id="actAlive" style="color:#10b981;font-size:11px;">●</span></span>
      <span style="display:flex;gap:6px;">
        <button onclick="actClear()" style="background:#1f2937;color:#9ca3af;border:1px solid #374151;border-radius:5px;padding:3px 8px;font-size:10px;cursor:pointer;">Clear</button>
        <button onclick="actToggle()" style="background:#1f2937;color:#9ca3af;border:1px solid #374151;border-radius:5px;padding:3px 9px;font-size:11px;cursor:pointer;">▾</button>
      </span>
    </div>
    <div id="actNow" style="padding:5px 10px;border-bottom:1px solid #1f2937;font-size:11px;color:#ffd300;background:#0a0f18;">💤 Idle: Ready — 0%</div>
    <div id="actBody" style="max-height:250px;overflow:auto;padding:8px 10px;font-size:11px;line-height:1.5;color:#d1d5db;">
      <div style="color:#6b7280;">Watching for clicks and jobs… full history: logs/dashboard.log</div>
    </div>
  </div>
</body>
</html>
"""

@app.route("/api/video_intelligence")
def api_video_intelligence():
    """Read-only report for the Video Intelligence tab. No write, no network."""
    try:
        from video_intelligence import build_report
        return jsonify({"ok": True, **build_report(request.args.get("channel"))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:300]}), 500


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)

if __name__ == "__main__":
    print(f"\n========================================================")
    print(f"🎬 AI Shorts Studio Web Dashboard starting on: http://localhost:5050")
    print(f"========================================================\n")
    try:
        start_meta_https_server()
        print(f"🔒 Meta login page on: {LOGIN_HTTPS}")
        print(f"   Facebook redirect URI to allow: {META_REDIRECT}")
    except Exception as e:
        print(f"[!] no https page on {META_LOGIN_PORT}: {e}")
        print("[!] the Meta button will fail with 'isn't using a secure connection'")
    print(f"========================================================\n")
    app.run(host="127.0.0.1", port=5050, debug=False)
