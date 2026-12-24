#!/usr/bin/env python3
"""post_archive.py — one record of every post on every channel, with its numbers.

What it does
------------
1. Reads every channels/<channel>/queue_database.json plus the old
   published_database.json and writes one file: records/post_archive.json.
   Each post keeps its hook, title, publish time, status and live links.
2. --fetch reads free numbers and stores a snapshot with a date:
     YouTube  videos.list statistics (1 quota unit per 50 videos)
     Meta     the numbers that meta_insights.py already wrote to analytics.json
   Snapshots are kept, so you can see growth over time.
3. --report writes records/POSTS_REPORT.md and records/posts.csv.
4. --lint-hooks lists posts whose hook is missing, too long, or not repeated
   in the title or caption.

Cost: no money. YouTube reads use quota units, not money.

Usage
  python post_archive.py                 # build, fetch numbers, write report
  python post_archive.py --build         # record only, no API calls
  python post_archive.py --fetch         # numbers only
  python post_archive.py --report         # report from the stored file
  python post_archive.py --lint-hooks    # hook problems only

The archive is keyed by "channel:post id", so a rebuild updates a post and
never duplicates it.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
RECORDS_DIR = BASE_DIR / "records"
ARCHIVE = RECORDS_DIR / "post_archive.json"
REPORT = RECORDS_DIR / "POSTS_REPORT.md"
CSV_FILE = RECORDS_DIR / "posts.csv"
POSTS_BY_CHANNEL = RECORDS_DIR / "POSTS_BY_CHANNEL.md"
EXPORT_JSON = RECORDS_DIR / "export_posts.json"
EXPORT_CSV = RECORDS_DIR / "export_posts.csv"
EXPORT_MD = RECORDS_DIR / "EXPORT_README.md"

# Keep these account names in sync with CHANNEL_ACCOUNTS.md.
ACCOUNTS = {
    "tinytunes": {
        "name": "Tiny Tunes World",
        "youtube": "@tinytunesworld_official_kids",
        "instagram": "@tiny_tunes_world_official",
        "instagram_name": "Tiny Tunes World | Toddler Songs",
        "facebook": "https://www.facebook.com/1441643909035205",
        "facebook_name": "Tiny Tunes World",
    },
    "sharper_daily": {
        "name": "1% Sharper Every Day",
        "youtube": "@1percent_sharper_daily",
        "instagram": "@1_percent_sharper_every_day",
        "instagram_name": "1% Sharper | Brain Puzzles & IQ",
        "facebook": "https://www.facebook.com/1436885516178307",
        "facebook_name": "1% Sharper Every Day in 20 Second",
    },
    "gta6_central": {
        "name": "GTA 6 Central",
        "youtube": "@gta6centralclips-j3g",
        "instagram": "@gta6_central_official",
        "instagram_name": "GTA 6 Central | Vice City Leaks",
        "facebook": "https://www.facebook.com/1496710183518189",
        "facebook_name": "GTA 6 Central",
    },
    "mansi_wanders": {
        "name": "Mansi Wanders",
        "youtube": "@mansiwanders",
        "instagram": "@mansiwanders",
        "instagram_name": "Mansi Wanders",
        "facebook": "https://www.facebook.com/1488422831019821",
        "facebook_name": "Mansi Wanders",
    },
}

# A rough label when the record has no type of its own. The mark "inferred"
# travels with each post, so nobody reads a guess as a fact.
TYPE_HINTS = {
    "tinytunes": [("letter", "letter phonics"), ("count", "counting"),
                  ("number", "numbers"), ("color", "colors"), ("shape", "shapes"),
                  ("vehicle", "vehicles"), ("animal", "animals"),
                  ("lullaby", "lullaby"), ("song", "nursery rhyme")],
    "sharper_daily": [("car", "car puzzle"), ("pov", "POV puzzle"),
                      ("track", "tracking puzzle"), ("card", "card puzzle")],
    "gta6_central": [("news", "news"), ("funny", "funny clip"),
                     ("gameplay", "gameplay clip")],
    "mansi_wanders": [("dance", "dance trend"), ("trend", "dance trend"),
                      ("travel", "travel")],
}

# Last resort when nothing in the id or title matches. Still marked inferred.
TYPE_DEFAULT = {"gta6_central": "gameplay clip", "mansi_wanders": "travel",
                "tinytunes": "nursery rhyme", "sharper_daily": "brain puzzle"}

HASHTAG = re.compile(r"#[A-Za-z0-9_]+")
LEGACY_DB = BASE_DIR / "published_database.json"

SCHEMA = 1
YT_BATCH = 50
MAX_SNAPSHOTS = 60
FRESH_HOURS = 24   # a number older than this is shown with a warning
HOOK_MAX = 45


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def channels() -> list[str]:
    return [p.name for p in sorted(CHANNELS_DIR.iterdir())
            if p.is_dir() and not p.name.startswith("_")]


def _read_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"  ! {path.name}: not readable ({e})")
        return default


def _live(value) -> dict:
    return value if isinstance(value, dict) else {}


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def hook_checks(item: dict) -> dict:
    """Facts about the hook text. No judgement, just what the record shows."""
    hook = " ".join(str(item.get("hook") or "").split())
    shown = " ".join(str(item.get("cover_hook") or "").split())
    if not hook:
        return {"hook": "", "length": 0, "in_title": False,
                "in_caption": False, "problem": "no hook recorded"}
    title = _norm(item.get("yt_title") or item.get("title") or "")
    captions = " ".join(_norm(item.get(k)) for k in
                        ("description", "ig_caption", "fb_caption", "pinned_comment"))
    in_title = _norm(hook) in title
    in_caption = _norm(hook) in captions
    problem = ""
    if len(hook) > HOOK_MAX:
        problem = f"hook is {len(hook)} characters (max {HOOK_MAX} for a title card)"
    elif not (in_title or in_caption):
        problem = "hook is not repeated in the title or the caption"
    return {"hook": hook, "cover_hook": shown, "length": len(hook),
            "in_title": in_title, "in_caption": in_caption, "problem": problem}


def queue_posts(ch: str, old: dict) -> dict:
    """One record per queue item that has at least one live link."""
    out = {}
    queue = _read_json(CHANNELS_DIR / ch / "queue_database.json", [])
    if not isinstance(queue, list):
        return out
    for item in queue:
        live = _live(item.get("live_urls"))
        if not any(live.values()):
            continue
        pid = item.get("id") or ""
        if not pid:
            continue
        key = f"{ch}:{pid}"
        prev = old.get(key) or {}
        platforms = {}
        for name in ("youtube", "facebook", "instagram", "telegram"):
            value = live.get(name)
            if not value:
                continue
            if isinstance(value, dict):
                rec = {"id": value.get("id") or value.get("message_id"),
                       "url": value.get("url") or ""}
            else:
                rec = {"id": value, "url": ""}
            # Keep the last numbers for this platform.
            before = (prev.get("platforms") or {}).get(name) or {}
            if before.get("stats"):
                rec["stats"] = before["stats"]
                if before.get("stats_at"):
                    rec["stats_at"] = before["stats_at"]
            platforms[name] = rec
        checks = hook_checks(item)
        out[key] = {
            "key": key,
            "channel": ch,
            "id": pid,
            "source": "queue",
            "hook": checks["hook"],
            "cover_hook": checks.get("cover_hook", ""),
            "title": item.get("yt_title") or item.get("title") or "",
            "published_at": item.get("published_at") or "",
            "generated_at": item.get("generated_at") or "",
            "status": item.get("status") or "",
            "type": item.get("type") or "",
            "platforms": platforms,
            "hook_checks": checks,
            "first_comment": item.get("first_comment") or {},
            "experiment": item.get("experiment") or {},
            "publish_failures": item.get("publish_failures") or {},
            "history": prev.get("history") or [],
        }
    return out


def legacy_posts(old: dict) -> dict:
    """Rows of the old flat database. They carry no channel, so the channel stays
    unknown instead of guessing one from the title."""
    out = {}
    rows = _read_json(LEGACY_DB, [])
    if not isinstance(rows, list):
        return out
    for row in rows:
        if not isinstance(row, dict):
            continue
        stamp = row.get("timestamp") or ""
        fname = str(row.get("file") or "")
        key = f"legacy:{fname}:{stamp}"
        if key in old:
            out[key] = old[key]
            continue
        results = _live(row.get("results"))
        platforms = {}
        for name in ("youtube", "facebook", "instagram", "telegram"):
            value = results.get(name)
            if not value:
                continue
            if isinstance(value, dict):
                platforms[name] = {"id": value.get("id") or value.get("message_id"),
                                   "url": value.get("url") or ""}
            else:
                platforms[name] = {"id": value, "url": ""}
        out[key] = {
            "key": key,
            "channel": "unknown",
            "id": fname,
            "source": "legacy_db",
            "hook": "",
            "title": row.get("title") or "",
            "published_at": stamp,
            "generated_at": "",
            "status": "",
            "type": "",
            "platforms": platforms,
            "hook_checks": {"hook": "", "length": 0, "in_title": False,
                            "in_caption": False, "problem": "no hook recorded"},
            "history": [],
        }
    return out


def merge_meta_numbers(posts: dict) -> int:
    """Copy the Meta numbers meta_insights.py wrote. Returns how many posts got data."""
    filled = 0
    for ch in channels():
        data = _read_json(CHANNELS_DIR / ch / "analytics.json", {})
        items = ((data.get("meta") or {}).get("items") or {})
        for pid, rec in items.items():
            post = posts.get(f"{ch}:{pid}")
            if not post:
                continue
            for platform in ("instagram", "facebook"):
                numbers = rec.get(platform) or {}
                if not numbers:
                    continue
                target = post["platforms"].setdefault(platform, {"id": numbers.get("id"), "url": ""})
                clean = {k: v for k, v in numbers.items() if k not in ("id", "as_of")}
                if clean:
                    target["stats"] = clean
                    target["stats_at"] = numbers.get("as_of") or _now()
                    filled += 1
    return filled


def yt_credentials(ch: str):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    path = CHANNELS_DIR / ch / "token.json"
    if not path.exists():
        raise FileNotFoundError(f"no token.json for {ch}")
    creds = Credentials.from_authorized_user_file(str(path))
    if not creds.valid:
        if not creds.refresh_token:
            raise RuntimeError(f"{ch}: token expired and has no refresh_token")
        creds.refresh(Request())
        path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def fetch_youtube(posts: dict) -> tuple[int, list[str]]:
    """Read statistics for every live YouTube id. 1 unit per 50 videos."""
    from googleapiclient.discovery import build

    filled, errors = 0, []
    for ch in channels():
        ids = [p["platforms"]["youtube"]["id"] for p in posts.values()
               if p["channel"] == ch and p["platforms"].get("youtube", {}).get("id")]
        if not ids:
            continue
        try:
            service = build("youtube", "v3", credentials=yt_credentials(ch),
                            cache_discovery=False)
        except Exception as e:
            errors.append(f"{ch}: {str(e)[:160]}")
            continue
        stats = {}
        for i in range(0, len(ids), YT_BATCH):
            batch = ids[i:i + YT_BATCH]
            try:
                resp = service.videos().list(
                    part="statistics,status", id=",".join(batch)).execute()
            except Exception as e:
                errors.append(f"{ch}: {str(e)[:160]}")
                continue
            for row in resp.get("items") or []:
                st = row.get("statistics") or {}
                stats[row.get("id")] = {
                    "views": int(st.get("viewCount") or 0),
                    "likes": int(st.get("likeCount") or 0),
                    "comments": int(st.get("commentCount") or 0),
                    "made_for_kids": (row.get("status") or {}).get("madeForKids"),
                }
        stamp = _now()
        for post in posts.values():
            if post["channel"] != ch:
                continue
            rec = post["platforms"].get("youtube") or {}
            got = stats.get(rec.get("id"))
            if not got:
                continue
            rec["stats"] = got
            rec["stats_at"] = stamp
            record_snapshot(post, stamp, {"youtube": got})
            filled += 1
    return filled, errors


def record_snapshot(post: dict, stamp: str, numbers: dict) -> None:
    """Append a dated snapshot. A rebuild on the same day replaces that day's
    entry, so a re-run cannot bloat the file."""
    day = stamp[:10]
    history = [h for h in post.get("history") or [] if h.get("at", "")[:10] != day]
    history.append({"at": stamp, **numbers})
    post["history"] = history[-MAX_SNAPSHOTS:]


def load_archive() -> dict:
    data = _read_json(ARCHIVE, {})
    return data if isinstance(data, dict) else {}


def build() -> dict:
    old = load_archive().get("posts") or {}
    posts = {}
    for ch in channels():
        posts.update(queue_posts(ch, old))
    posts.update(legacy_posts(old))
    meta_filled = merge_meta_numbers(posts)
    return {"schema": SCHEMA, "generated_at": _now(), "posts": posts,
            "meta_numbers_copied": meta_filled}


def save(archive: dict) -> None:
    RECORDS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = ARCHIVE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(archive, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ARCHIVE)


def _median(values):
    return round(statistics.median(values), 1) if values else None


def _views(post: dict) -> int | None:
    yt = (post["platforms"].get("youtube") or {}).get("stats") or {}
    return yt.get("views") if "views" in yt else None


def _age_days(post: dict) -> float | None:
    stamp = post.get("published_at") or post.get("generated_at")
    if not stamp:
        return None
    try:
        when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - when).total_seconds() / 86400


def _table(headers: list, rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        out.append("| " + " | ".join(str(c) for c in row) + " |")
    return out


def freshness(archive: dict) -> tuple:
    """Age in hours of the newest stored number, and a line that says if it is old.

    A number older than FRESH_HOURS is still shown, but the report says so first.
    """
    stamps = [str((p["platforms"].get("youtube") or {}).get("stats_at") or "")
              for p in (archive.get("posts") or {}).values()]
    stamps = [s for s in stamps if s]
    if not stamps:
        return None, ("No number is stored yet. "
                      "Run `python post_archive.py --fetch` before you use this report.")
    newest = max(stamps)
    try:
        when = datetime.fromisoformat(newest.replace("Z", "+00:00"))
    except ValueError:
        return None, f"The newest number has an unreadable date: {newest}."
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    hours = (datetime.now(timezone.utc) - when).total_seconds() / 3600
    if hours <= FRESH_HOURS:
        return hours, f"Numbers are fresh: newest read {hours:.1f} h ago ({newest})."
    return hours, (f"**Numbers are {hours:.1f} h old** (newest read {newest}). "
                   f"Run `python post_archive.py --fetch` before you trust them.")


def write_report(archive: dict) -> str:
    posts = list((archive.get("posts") or {}).values())
    real = [p for p in posts if p["channel"] != "unknown"]
    _hours, fresh_line = freshness(archive)
    lines = ["# Post archive report", "",
             f"Generated {archive.get('generated_at', '?')}. "
             f"{len(posts)} post(s) on record: {len(real)} on a channel, "
             f"{len(posts) - len(real)} old row(s) with no channel.", "",
             fresh_line, ""]

    # 1. Counts per channel
    lines += ["## 1. What we posted", ""]
    rows = []
    for ch in channels() + ["unknown"]:
        group = [p for p in posts if p["channel"] == ch]
        if not group:
            continue
        per = {}
        for p in group:
            for name in p["platforms"]:
                per[name] = per.get(name, 0) + 1
        rows.append([ch, len(group),
                     per.get("youtube", 0), per.get("facebook", 0),
                     per.get("instagram", 0), per.get("telegram", 0)])
    lines += _table(["channel", "posts", "YouTube", "Facebook", "Instagram", "Telegram"], rows)
    lines.append("")

    # 2. YouTube numbers
    lines += ["## 2. YouTube numbers", ""]
    rows = []
    for ch in channels():
        group = [p for p in real if p["channel"] == ch]
        views = [v for v in (_views(p) for p in group) if v is not None]
        known = [p for p in group if _views(p) is not None]
        zero = [p for p in known if _views(p) == 0]
        rows.append([ch, len(group), len(known), sum(views) if views else "— (no data)",
                     _median(views) if views else "—", len(zero),
                     max(views) if views else "—"])
    lines += _table(["channel", "posts", "measured", "total views", "median views",
                     "0 views", "best video"], rows)
    lines.append("")
    measured = [p for p in real if _views(p) is not None]
    if measured:
        top = sorted(measured, key=lambda p: -(_views(p) or 0))[:8]
        lines += ["Top posts by views:", ""]
        lines += _table(["channel", "views", "hook", "title"],
                        [[p["channel"], _views(p), p["hook"] or "—", p["title"][:60]] for p in top])
        lines.append("")
    else:
        lines += ["No YouTube numbers stored yet. Run `python post_archive.py --fetch`.", ""]

    # 3. Meta numbers
    lines += ["## 3. Instagram and Facebook numbers", ""]
    rows = []
    for ch in channels():
        group = [p for p in real if p["channel"] == ch]
        ig = [p["platforms"]["instagram"]["stats"] for p in group
              if (p["platforms"].get("instagram") or {}).get("stats")]
        fb = [p["platforms"]["facebook"]["stats"] for p in group
              if (p["platforms"].get("facebook") or {}).get("stats")]
        ig_views = sum(int(s.get("views") or 0) for s in ig)
        fb_actions = sum(int(s.get("post_video_social_actions") or 0) for s in fb)
        rows.append([ch, len(ig), ig_views if ig else "—", len(fb),
                     fb_actions if fb else "—"])
    lines += _table(["channel", "Instagram measured", "IG views", "Facebook measured",
                     "FB comments+shares"], rows)
    lines += ["", "Meta numbers come from `meta_insights.py`. A channel with no row "
              "has no stored Meta numbers yet.", ""]

    # 4. Hooks
    lines += ["## 4. Hooks", ""]
    hooks = {}
    for p in real:
        if not p.get("hook"):
            continue
        hooks.setdefault((p["channel"], p["hook"]), []).append(p)
    rows = []
    for (ch, hook), group in hooks.items():
        views = [v for v in (_views(p) for p in group) if v is not None]
        rows.append([ch, hook[:40], len(group),
                     sum(views) if views else "—", _median(views) if views else "—"])
    rows.sort(key=lambda r: (-(r[3] if isinstance(r[3], int) else -1)))
    lines += _table(["channel", "hook", "posts", "total views", "median views"], rows[:30])
    lines.append("")
    missing = [p for p in real if not p.get("hook")]
    if missing:
        lines += [f"{len(missing)} live post(s) have no hook recorded:", ""]
        lines += _table(["channel", "post", "title"],
                        [[p["channel"], p["id"], p["title"][:60]] for p in missing[:20]])
        lines.append("")

    # 5. Problems the data shows
    lines += ["## 5. What the data shows", ""]
    findings = []
    measured = [p for p in real if _views(p) is not None]
    if measured:
        zero = [p for p in measured if _views(p) == 0]
        old_zero = [p for p in zero if (_age_days(p) or 0) > 3]
        findings.append(f"{len(measured)} of {len(real)} live posts have YouTube numbers. "
                        f"{len(zero)} have 0 views; {len(old_zero)} of those are older than 3 days.")
        if old_zero:
            findings.append("An older post with 0 views means the Short got no reach at all. "
                            "Look at the hook and the cover first, not the video length.")
    else:
        findings.append("No YouTube numbers are stored yet, so nothing can be judged.")
    no_yt = [p for p in real if not p["platforms"].get("youtube")]
    if no_yt:
        findings.append(f"{len(no_yt)} live post(s) have no YouTube link on record.")
    gap_hooks = [p for p in real if (p.get("hook_checks") or {}).get("problem")]
    if gap_hooks:
        findings.append(f"{len(gap_hooks)} live post(s) have a hook problem "
                        f"(missing, too long, or not repeated in the title).")
    if not any((p["platforms"].get("facebook") or {}).get("stats") for p in real):
        findings.append("No Facebook numbers are stored. Facebook reach cannot be judged yet.")
    if not any((p["platforms"].get("instagram") or {}).get("stats") for p in real):
        findings.append("No Instagram numbers are stored. Instagram reach cannot be judged yet.")
    lines += [f"- {f}" for f in findings]
    lines += ["", "The report shows only what is in the record. A missing number is "
              "written as missing, never as 0.", ""]
    return "\n".join(lines)


def write_csv(archive: dict) -> int:
    posts = list((archive.get("posts") or {}).values())
    RECORDS_DIR.mkdir(parents=True, exist_ok=True)
    with CSV_FILE.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["channel", "id", "published_at", "hook", "title",
                    "youtube_url", "views", "likes", "comments",
                    "facebook_url", "instagram_url", "hook_problem"])
        for p in posts:
            yt = p["platforms"].get("youtube") or {}
            st = yt.get("stats") or {}
            w.writerow([p["channel"], p["id"], p.get("published_at", ""),
                        p.get("hook", ""), p.get("title", ""),
                        yt.get("url", ""), st.get("views", ""), st.get("likes", ""),
                        st.get("comments", ""),
                        (p["platforms"].get("facebook") or {}).get("url", ""),
                        (p["platforms"].get("instagram") or {}).get("url", ""),
                        (p.get("hook_checks") or {}).get("problem", "")])
    return len(posts)


def _hashtags(*texts) -> list[str]:
    seen, out = set(), []
    for text in texts:
        for tag in HASHTAG.findall(str(text or "")):
            if tag.lower() not in seen:
                seen.add(tag.lower())
                out.append(tag)
    return out


def _video_type(ch: str, item: dict) -> tuple[str, str]:
    label = str(item.get("type") or "").strip()
    if label:
        return label, "record"
    blob = " ".join(str(item.get(k) or "") for k in
                    ("id", "slug", "title", "yt_title", "hook")).lower()
    for key, guess in TYPE_HINTS.get(ch, []):
        if key in blob:
            return guess, "inferred"
    if ch in TYPE_DEFAULT:
        return TYPE_DEFAULT[ch], "inferred"
    return "", "unknown"


def export_rows(archive: dict) -> list[dict]:
    """Every live post with the full copy used on each platform."""
    stored = archive.get("posts") or {}
    rows = []
    for ch in channels():
        queue = _read_json(CHANNELS_DIR / ch / "queue_database.json", [])
        if not isinstance(queue, list):
            continue
        for item in queue:
            live = _live(item.get("live_urls"))
            if not any(live.values()):
                continue
            key = f"{ch}:{item.get('id')}"
            rec = stored.get(key) or {}
            plats = rec.get("platforms") or {}
            yt = plats.get("youtube") or {}
            fb = plats.get("facebook") or {}
            ig = plats.get("instagram") or {}
            vtype, vtype_src = _video_type(ch, item)
            title = item.get("yt_title") or item.get("title") or ""
            desc = item.get("description") or ""
            tags = item.get("tags") if isinstance(item.get("tags"), list) else []
            rows.append({
                "channel": ch,
                "channel_name": (ACCOUNTS.get(ch) or {}).get("name", ch),
                "id": item.get("id"),
                "slug": item.get("slug") or "",
                "status": item.get("status") or "",
                "video_type": vtype,
                "video_type_source": vtype_src,
                "published_at": item.get("published_at") or "",
                "generated_at": item.get("generated_at") or "",
                "hook": item.get("hook") or "",
                "cover_hook": item.get("cover_hook") or "",
                "hook_problem": (rec.get("hook_checks") or {}).get("problem", ""),
                "title": title,
                "description": desc,
                "tags": tags,
                "hashtags_title": _hashtags(title),
                "hashtags_description": _hashtags(desc),
                "hashtags_instagram": _hashtags(item.get("ig_caption")),
                "hashtags_facebook": _hashtags(item.get("fb_caption")),
                "ig_caption": item.get("ig_caption") or "",
                "fb_caption": item.get("fb_caption") or "",
                "fb_title": item.get("fb_title") or "",
                "pinned_comment": item.get("pinned_comment") or "",
                "answer": item.get("answer") or "",
                "first_comment": item.get("first_comment") or {},
                "live_platforms": [name for name in ("youtube", "facebook", "instagram", "telegram")
                                   if (plats.get(name) or {}).get("id")],
                "youtube": {"id": yt.get("id"), "url": yt.get("url", ""),
                            "stats": yt.get("stats") or {}, "stats_at": yt.get("stats_at", "")},
                "facebook": {"id": fb.get("id"), "url": fb.get("url", ""),
                             "stats": fb.get("stats") or {}},
                "instagram": {"id": ig.get("id"), "url": ig.get("url", ""),
                              "stats": ig.get("stats") or {}},
            })
    rows.sort(key=lambda r: (r["channel"], r.get("published_at") or r.get("generated_at") or ""))
    return rows


def write_export(archive: dict) -> dict:
    """Write one JSON, one CSV and one short guide for another AI to read."""
    rows = export_rows(archive)
    legacy = [p for p in (archive.get("posts") or {}).values()
              if p.get("channel") == "unknown"]
    RECORDS_DIR.mkdir(parents=True, exist_ok=True)

    EXPORT_JSON.write_text(json.dumps({
        "generated_at": _now(),
        "what": "Every live post on the four channels with the copy used on YouTube, "
                "Facebook and Instagram, plus the YouTube numbers where we have them.",
        "accounts": ACCOUNTS,
        "platform_targets": _read_json(BASE_DIR / "platform_targets.json", {}),
        "caveats": [
            "Instagram links are not stored. An Instagram entry has the media id only.",
            "Facebook and Instagram numbers are missing until the Meta permission fix.",
            "YouTube numbers are a snapshot from the date in stats_at, not live.",
            "The 339 old rows in published_database.json have no channel and no copy; "
            "they are listed separately and must not be used as channel data.",
        ],
        "posts": rows,
        "legacy_rows": [{"file": p.get("id"), "title": p.get("title"),
                         "published_at": p.get("published_at"),
                         "platforms": list(rec.get("platforms") or {})}
                        for p in legacy for rec in [p]],
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    cols = ["channel", "id", "video_type", "video_type_source", "published_at",
            "hook", "cover_hook", "title", "views", "likes", "comments",
            "youtube_url", "facebook_url", "instagram_id", "hashtags", "tags",
            "description", "ig_caption", "fb_caption", "pinned_comment",
            "hook_problem"]
    with EXPORT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            st = r["youtube"]["stats"] or {}
            tags = " ".join(_hashtags(r["title"], r["description"],
                                      r["ig_caption"], r["fb_caption"]))
            w.writerow([r["channel"], r["id"], r["video_type"], r["video_type_source"],
                        r["published_at"], r["hook"], r["cover_hook"], r["title"],
                        st.get("views", ""), st.get("likes", ""), st.get("comments", ""),
                        r["youtube"]["url"], r["facebook"]["url"], r["instagram"]["id"],
                        tags, " ".join(r["tags"]), r["description"], r["ig_caption"],
                        r["fb_caption"], r["pinned_comment"], r["hook_problem"]])

    lines = ["# Export for analysis", "",
             f"Generated {_now()}. {len(rows)} live post(s) with full copy.", "",
             "Files:", "",
             "- `export_posts.json` — the full record. Give this to the other AI.",
             "- `export_posts.csv` — the same posts, one row each, for a sheet.",
             "- `POSTS_BY_CHANNEL.md` — the same posts with links, easy to read.",
             "- `POSTS_REPORT.md` — counts, top posts and hook results.", "",
             "## What is in each post", "",
             "| field | meaning |", "| --- | --- |",
             "| `video_type` | the kind of video. `video_type_source` says `record` "
             "(the queue has a type) or `inferred` (a guess from the id and title). |",
             "| `hook` | the first line burnt into the video and the cover. |",
             "| `title` | the YouTube title. The same string is the main caption base. |",
             "| `description` | the YouTube description and the base text for both Reels. |",
             "| `ig_caption`, `fb_caption` | the copy used on each Meta platform, when it differs. |",
             "| `tags` | the YouTube tag list. Not hashtags. |",
             "| `hashtags_*` | hashtags pulled from the title, description and captions. |",
             "| `youtube.stats` | views, likes, comments. A snapshot, not live. |",
             "| `hook_problem` | the check result from `--lint-hooks`. Empty means it passed. |", "",
             "## Accounts", ""]
    arows = [[ch, a["name"], a["youtube"], a["instagram"], a["facebook"]]
             for ch, a in ACCOUNTS.items()]
    lines += _table(["channel", "name", "YouTube", "Instagram", "Facebook"], arows)
    lines += ["", "## Counts per channel", ""]
    seen = {}
    for r in rows:
        seen.setdefault(r["channel"], []).append(r)
    crows = []
    for ch, group in seen.items():
        views = [g["youtube"]["stats"].get("views") for g in group
                 if g["youtube"]["stats"] and "views" in g["youtube"]["stats"]]
        crows.append([ch, len(group), sum(views) if views else "—",
                      _median(views) if views else "—",
                      len([g for g in group if not g["title"]]),
                      len([g for g in group if not g["hook"]]),
                      len([g for g in group if not _hashtags(g["title"], g["description"])])])
    lines += _table(["channel", "posts", "YouTube views", "median views",
                     "no title", "no hook", "no hashtag"], crows)
    lines += ["", "## What a reader must not assume", "",
              "- Only posts with a YouTube link and a stored number have views. "
              "A dash means no number, not zero views.",
              "- Instagram and Facebook numbers do not exist yet. Reach there is unknown.",
              "- 339 older rows have no channel name. Do not count them per channel.",
              "- The sample is small. One post with 1,206 views sets most of the totals.", ""]
    EXPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    return {"posts": len(rows), "legacy": len(legacy)}


def write_posts_by_channel(archive: dict) -> int:
    """One list of every live post per channel, with its links and views."""
    posts = [p for p in (archive.get("posts") or {}).values() if p["channel"] != "unknown"]
    lines = ["# Every live post, by channel", "",
             f"Generated {archive.get('generated_at', '?')}. "
             f"{len(posts)} post(s) with at least one live link.", "",
             "Links come from the queue records. A dash means no link is stored, "
             "not that the post is missing.", ""]
    for ch in channels():
        group = [p for p in posts if p["channel"] == ch]
        group.sort(key=lambda p: (p.get("published_at") or p.get("generated_at") or ""))
        lines += [f"## {ch} — {len(group)} live post(s)", ""]
        if not group:
            lines += ["No live post on record.", ""]
            continue
        rows = []
        for p in group:
            plats = p["platforms"]
            yt = plats.get("youtube") or {}
            fb = plats.get("facebook") or {}
            ig = plats.get("instagram") or {}
            links = []
            if yt.get("url"):
                links.append(f"[YouTube]({yt['url']})")
            if fb.get("url"):
                links.append(f"[Facebook]({fb['url']})")
            if ig.get("url"):
                links.append(f"[Instagram]({ig['url']})")
            elif ig.get("id"):
                links.append(f"Instagram `{ig['id']}`")
            views = _views(p)
            date = (p.get("published_at") or p.get("generated_at") or "")[:10]
            rows.append([date or "—", p.get("hook") or "—",
                         (p.get("title") or "")[:70],
                         views if views is not None else "—",
                         " ".join(links) or "—"])
        lines += _table(["date", "hook", "title", "views", "live links"], rows)
        lines.append("")
    POSTS_BY_CHANNEL.write_text("\n".join(lines), encoding="utf-8")
    return len(posts)


def lint_hooks(archive: dict) -> int:
    posts = [p for p in (archive.get("posts") or {}).values() if p["channel"] != "unknown"]
    bad = [p for p in posts if (p.get("hook_checks") or {}).get("problem")]
    print(f"{len(posts)} channel post(s) checked, {len(bad)} hook problem(s)")
    for p in bad:
        print(f"  {p['channel']:14s} {p['id'][:34]:34s} "
              f"{(p['hook_checks'].get('problem') or '')[:70]}")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Archive of every post and its numbers")
    ap.add_argument("--build", action="store_true", help="write the archive, no API calls")
    ap.add_argument("--fetch", action="store_true", help="read YouTube and Meta numbers")
    ap.add_argument("--report", action="store_true", help="write the report from the file")
    ap.add_argument("--lint-hooks", action="store_true", help="list hook problems only")
    ap.add_argument("--posts", action="store_true", help="write records/POSTS_BY_CHANNEL.md")
    ap.add_argument("--export", action="store_true", help="write the full export for analysis")
    args = ap.parse_args(argv)

    if args.report or args.lint_hooks or args.posts or args.export:
        archive = load_archive()
        if not archive.get("posts"):
            print("no archive yet — run: python post_archive.py")
            return 1
        if args.lint_hooks:
            return lint_hooks(archive)
        RECORDS_DIR.mkdir(parents=True, exist_ok=True)
        if args.posts:
            n = write_posts_by_channel(archive)
            print(f"posts  -> {POSTS_BY_CHANNEL.relative_to(BASE_DIR)} ({n} post(s))")
            return 0
        if args.export:
            counts = write_export(archive)
            print(f"export -> {EXPORT_JSON.relative_to(BASE_DIR)} "
                  f"({counts['posts']} posts, {counts['legacy']} old rows)")
            print(f"sheet  -> {EXPORT_CSV.relative_to(BASE_DIR)}")
            print(f"guide  -> {EXPORT_MD.relative_to(BASE_DIR)}")
            return 0
        REPORT.write_text(write_report(archive), encoding="utf-8")
        print(f"report -> {REPORT.relative_to(BASE_DIR)}")
        return 0

    archive = build()
    print(f"{len(archive['posts'])} post(s) in the archive")
    if args.fetch:
        filled, errors = fetch_youtube(archive["posts"])
        print(f"YouTube numbers: {filled} post(s)")
        for err in errors:
            print(f"  ! {err}")
    save(archive)
    write_csv(archive)
    REPORT.write_text(write_report(archive), encoding="utf-8")
    print(f"archive -> {ARCHIVE.relative_to(BASE_DIR)}")
    print(f"report  -> {REPORT.relative_to(BASE_DIR)}")
    print(f"sheet   -> {CSV_FILE.relative_to(BASE_DIR)}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
