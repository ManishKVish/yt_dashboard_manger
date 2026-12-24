#!/usr/bin/env python3
"""reliability.notify - one alert per channel and run, not ten per error.

Ten separate messages for one failed Reel train the reader to ignore the bot.
An alert now groups a whole run: what went live, what did not, why, what the
system already tried, and the one action a human must take.

The same facts are sent once. The notification_log table holds the key, so a
retry loop or a watchdog tick cannot repeat an alert.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from . import classify as C
from .db import utcnow

BASE_DIR = Path(__file__).resolve().parent.parent

PLATFORM_TITLE = {"youtube": "YouTube", "facebook": "Facebook",
                  "instagram": "Instagram", "telegram": "Telegram"}


def _hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def first_time(conn, key: str, channel: str = "", kind: str = "", text: str = "") -> bool:
    """True when this key is new. False means the alert already went out."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO notification_log (notif_key, channel, kind, sent_at, text_hash) "
        "VALUES (?,?,?,?,?)", (key, channel, kind, utcnow(), _hash(text)))
    return cur.rowcount == 1


def run_key(channel: str, run_id: str, facts: str) -> str:
    return f"run|{channel}|{run_id}|{_hash(facts)}"


def state_line(job: dict) -> str:
    """One line for one platform job: what happened and what it means."""
    name = PLATFORM_TITLE.get(job.get("platform"), job.get("platform"))
    status = job.get("status")
    if status == C.PUBLISHED:
        return f"{name} - Published"
    reason = job.get("last_error_message") or ""
    if status == C.AUTH_REQUIRED:
        return f"{name} - Sign in again ({reason or 'token refused'})"
    if status == C.PERMISSION_REQUIRED:
        return f"{name} - Permission missing ({reason or 'right not granted'})"
    if status == C.RETRY_WAIT:
        return f"{name} - Waiting to retry ({reason or 'temporary fault'})"
    if status == C.UNKNOWN_OUTCOME:
        return f"{name} - Result unknown ({reason or 'no answer'})"
    if status == C.FAILED_PERMANENT:
        return f"{name} - Failed ({reason or 'permanent fault'})"
    return f"{name} - {status} ({reason or 'not finished'})"


def run_report(channel: str, jobs: list) -> str:
    """The grouped message for one channel and one run."""
    if not jobs:
        return ""
    live = [j for j in jobs if j.get("status") == C.PUBLISHED]
    waiting = [j for j in jobs if j.get("status") in (C.AUTH_REQUIRED, C.PERMISSION_REQUIRED)]
    lost = [j for j in jobs if j.get("status") == C.FAILED_PERMANENT]
    unsure = [j for j in jobs if j.get("status") == C.UNKNOWN_OUTCOME]
    if len(live) == len(jobs):
        verdict = "SUCCESS"
    elif live:
        verdict = "PARTIAL SUCCESS"
    elif waiting:
        verdict = "A HUMAN MUST SIGN IN"
    else:
        verdict = "FAILED"

    lines = [f"Publishing report - {channel}", verdict, ""]
    for job in sorted(jobs, key=lambda j: j.get("platform") or ""):
        lines.append(state_line(job))
    lines.append("")

    actions = []
    if waiting:
        names = ", ".join(PLATFORM_TITLE.get(j["platform"], j["platform"]) for j in waiting)
        actions.append(f"{names} needs a new login or a granted permission.")
    if unsure:
        names = ", ".join(PLATFORM_TITLE.get(j["platform"], j["platform"]) for j in unsure)
        actions.append(f"Check {names} for the post before any retry.")
    if lost:
        actions.append("A permanent failure needs a fix in the file or the account.")
    if not actions:
        actions.append("No action needed.")
    lines.append("What to do: " + " ".join(actions))
    return "\n".join(lines)[:3800]


def daily_summary(conn, channels=("tinytunes", "sharper_daily", "gta6_central",
                                  "mansi_wanders")) -> str:
    """Counts for the day: jobs, live, waiting, stuck, oldest."""
    lines = [f"Publishing health {utcnow()[:10]}", ""]
    for channel in channels:
        rows = conn.execute(
            "SELECT platform, status, COUNT(*) AS n FROM publishing_jobs WHERE channel=? "
            "GROUP BY platform, status", (channel,)).fetchall()
        if not rows:
            lines.append(f"{channel}: no jobs recorded")
            continue
        counts = {}
        for row in rows:
            counts[row["status"]] = counts.get(row["status"], 0) + row["n"]
        total = sum(counts.values())
        lines.append(
            f"{channel}: {total} job(s) - live {counts.get(C.PUBLISHED, 0)}, "
            f"retry {counts.get(C.RETRY_WAIT, 0)}, "
            f"human {counts.get(C.AUTH_REQUIRED, 0) + counts.get(C.PERMISSION_REQUIRED, 0)}, "
            f"unknown {counts.get(C.UNKNOWN_OUTCOME, 0)}, "
            f"failed {counts.get(C.FAILED_PERMANENT, 0)}")
    oldest = conn.execute(
        "SELECT channel, platform, status, updated_at FROM publishing_jobs "
        "WHERE status NOT IN (?,?) ORDER BY updated_at LIMIT 1",
        (C.PUBLISHED, C.FAILED_PERMANENT)).fetchone()
    if oldest:
        lines.append("")
        lines.append(f"Oldest open job: {oldest['channel']} {oldest['platform']} "
                     f"{oldest['status']} since {oldest['updated_at']}")
    return "\n".join(lines)[:3800]


def telegram_target() -> tuple:
    """(token, chat) from the root .env only, for system messages."""
    from .credentials import read_env

    env = read_env(BASE_DIR / ".env")
    return ((env.get("TELEGRAM_BOT_TOKEN") or "").strip(),
            (env.get("TELEGRAM_CHAT_ID") or "").strip())


def send(text: str, dry_run: bool = True, target: tuple = None) -> str:
    """Send one message. dry_run prints the text and makes no network call."""
    if dry_run:
        return "dry run: not sent"
    token, chat = target or telegram_target()
    if not token or not chat:
        return "Telegram is not configured"
    try:
        import requests

        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat, "text": text[:3900],
                                "disable_web_page_preview": True}, timeout=20)
        return "sent" if r.status_code == 200 else f"HTTP {r.status_code}"
    except Exception as e:
        return f"failed: {str(e)[:100]}"
