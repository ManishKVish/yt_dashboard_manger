#!/usr/bin/env python3
"""youtube_quota.py — one shared YouTube upload budget for all four channels.

All four channels use the same Google project (same client_id), so they share one
daily quota. One videos.insert call costs 1,600 units. The plan posts 5 uploads a
day (8,000 units); this module allows 6 (9,600 units + a 400-unit reserve).

The counter is a plan, not the truth — only the API knows the truth. When the API
answers with quotaExceeded, note_failure() marks the Pacific day as used up, so the
next slot stops at once instead of spending another attempt.

The day key is the Pacific date, because the YouTube quota resets at midnight
Pacific time, not at local midnight.

Env:
  YOUTUBE_QUOTA_UNITS_PER_DAY   default 10000
  YOUTUBE_UPLOAD_UNITS          default 1600
  YOUTUBE_QUOTA_RESERVE         default 400   (custom thumbnails, list calls)
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "youtube_quota.json"

DAILY_UNITS = int(os.getenv("YOUTUBE_QUOTA_UNITS_PER_DAY") or 10000)
UPLOAD_UNITS = int(os.getenv("YOUTUBE_UPLOAD_UNITS") or 1600)
RESERVE_UNITS = int(os.getenv("YOUTUBE_QUOTA_RESERVE") or 400)
KEEP_DAYS = 14


class QuotaBlocked(RuntimeError):
    """Raised when the next YouTube upload must not start."""


def _pt(now: datetime = None) -> datetime:
    """The zone the YouTube quota resets in: Pacific time."""
    now = now or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/Los_Angeles"))
    except Exception:
        # No time zone database: UTC-8 is close enough for a day boundary.
        return now.astimezone(timezone(timedelta(hours=-8)))


def today_key(now: datetime = None) -> str:
    return _pt(now).date().isoformat()


def _new_state(day: str) -> dict:
    return {"date": day, "uploads": 0, "used": 0, "exhausted": False,
            "detail": "", "events": [], "history": []}


def _load() -> dict:
    state = None
    if STATE_FILE.exists():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            state = None
    if not isinstance(state, dict):
        state = {}

    day = today_key()
    if state.get("date") != day:
        history = list(state.get("history") or [])
        if state.get("date") and (state.get("uploads") or state.get("used")):
            history.append({"date": state["date"], "uploads": int(state.get("uploads") or 0),
                            "used": int(state.get("used") or 0)})
        state = _new_state(day)
        state["history"] = history[-KEEP_DAYS:]

    for key, default in _new_state(day).items():
        state.setdefault(key, default)
    return state


def _save(state: dict) -> None:
    state["history"] = list(state.get("history") or [])[-KEEP_DAYS:]
    state["events"] = list(state.get("events") or [])[-40:]
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def status() -> dict:
    state = _load()
    max_uploads = max(0, (DAILY_UNITS - RESERVE_UNITS) // UPLOAD_UNITS)
    left = max(0, (DAILY_UNITS - RESERVE_UNITS - int(state["used"])) // UPLOAD_UNITS)
    return {
        "date": state["date"],
        "uploads": int(state["uploads"]),
        "used": int(state["used"]),
        "limit": DAILY_UNITS,
        "reserve": RESERVE_UNITS,
        "upload_cost": UPLOAD_UNITS,
        "max_uploads": max_uploads,
        "uploads_left": 0 if state.get("exhausted") else left,
        "exhausted": bool(state.get("exhausted")),
        "detail": state.get("detail", ""),
    }


def can_upload(units: int = None) -> tuple:
    """(ok, one short line). Does not change the counter."""
    st = status()
    units = UPLOAD_UNITS if units is None else units
    head = (f"{st['uploads']} of {st['max_uploads']} uploads today "
            f"({st['used']:,} of {st['limit']:,} units)")
    if st["exhausted"]:
        why = f" — {st['detail']}" if st["detail"] else ""
        return False, f"YouTube quota used up: {head}{why}"
    if st["used"] + units + RESERVE_UNITS > st["limit"]:
        return False, (f"YouTube quota would run out: {head}, "
                       f"next upload needs {units:,} units")
    return True, f"YouTube quota ok: {head}"


def readiness() -> tuple:
    return can_upload()


def spend(label: str = "", units: int = None) -> dict:
    """Count one upload against today. Called right before videos.insert."""
    units = UPLOAD_UNITS if units is None else units
    state = _load()
    state["uploads"] = int(state["uploads"]) + 1
    state["used"] = int(state["used"]) + units
    state["events"].append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "kind": "upload", "units": units, "label": (label or "")[:80]})
    _save(state)
    return status()


def require(label: str = "", units: int = None) -> None:
    """Stop before an upload that cannot fit. Prints the same one line every route uses."""
    ok, line = can_upload(units)
    print(f"    {'✅' if ok else '⛔'} {line}")
    if not ok:
        raise QuotaBlocked(line)
    spend(label, units)


def note_spend(label: str, units: int) -> dict:
    """Count a non-upload call, such as a comment, against today.

    It adds to `used` only. A comment costs 50 units but is not an upload, so
    it must not lower the number of uploads the plan allows.
    """
    state = _load()
    state["used"] = int(state["used"]) + max(0, int(units))
    state["events"].append({
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kind": "call", "units": int(units), "label": (label or "")[:80],
    })
    _save(state)
    return status()


def require_or_exit(label: str = "", units: int = None) -> None:
    """For run-once scripts: stop the process with a clean line, not a traceback."""
    try:
        require(label, units)
    except QuotaBlocked as e:
        print(f"     Stopped before the upload: {e}")
        raise SystemExit(1)


def mark_exhausted(detail: str = "") -> None:
    state = _load()
    state["exhausted"] = True
    state["detail"] = (detail or "the API refused the upload: quota exceeded")[:120]
    _save(state)


def note_failure(error_text: str) -> bool:
    """Mark the day used up when the API says the quota is gone. Returns True if it did."""
    text = (error_text or "").lower()
    if ("quotaexceeded" in text or "exceeded your quota" in text
            or "quota exceeded" in text):
        mark_exhausted(error_text)
        return True
    return False
