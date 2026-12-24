#!/usr/bin/env python3
"""growth_os.calendar - the daily and weekly plan.

What it does
------------
1. Takes the topics from growth_os.research (or a stored research file).
2. Fills the real slots: 14:00, 17:00 and 20:00, with the channels that the
   autopilot already uses for each slot.
3. Keeps a format out of two slots in a row, and caps one format at half of a
   channel's week.
4. Drops a topic that is too close to another topic in the same week.
5. Adds the platforms from platform_targets.json to every entry.

What it writes
--------------
state/calendar_<week>.json only, for example state/calendar_2026-W51.json.
It never writes to a queue and it never publishes.

A short topic pool leaves an empty slot, and the file says so in `checks`.
An empty slot is honest; a repeated topic is not.

Usage
  python -m growth_os.calendar
  python -m growth_os.calendar --week 2026-W52 --days 5
  python -m growth_os.calendar --trends
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from . import research
except ImportError:                                  # run as a plain script
    import research                                  # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
TARGETS_FILE = BASE_DIR / "platform_targets.json"
AUTOPILOT = BASE_DIR / "three_channel_autopilot.py"

SCHEMA = 1
DUP_TITLE = 0.80          # two planned titles above this are a duplicate
MAX_FORMAT_SHARE = 0.5    # one format may not take more than half a week

# Keep this order as a fallback only. read_slots() takes the real list from
# three_channel_autopilot.py, so the two cannot drift apart.
SLOTS_FALLBACK = (
    ("14:00", ("sharper_daily", "tinytunes")),
    ("17:00", ("sharper_daily", "mansi_wanders")),
    ("20:00", ("gta6_central",)),
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def read_slots() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Read the SLOTS tuple from the autopilot source, without importing it.

    The autopilot prints and touches state at import time, so it is parsed,
    not imported. A parse failure falls back to the copy above.
    """
    try:
        tree = ast.parse(AUTOPILOT.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return SLOTS_FALLBACK
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "SLOTS"
                   for t in node.targets):
            continue
        try:
            value = ast.literal_eval(node.value)
        except ValueError:
            return SLOTS_FALLBACK
        out = []
        for slot in value:
            name = str(slot.get("name") or "")
            channels = tuple(str(c) for c in (slot.get("channels") or ()))
            if name and channels:
                out.append((name, channels))
        return tuple(out) or SLOTS_FALLBACK
    return SLOTS_FALLBACK


def load_targets() -> dict:
    """{channel: [platform, ...]} from platform_targets.json, read-only."""
    try:
        data = json.loads(TARGETS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    default = [str(p) for p in data.get("default") or []]
    out = {}
    for channel, platforms in (data.get("channels") or {}).items():
        out[str(channel)] = [str(p) for p in (platforms or default)]
    return out


def week_start(week: str | None) -> date:
    """Monday of an ISO week such as 2026-W51. Empty means this week."""
    if not week:
        today = date.today()
        return today - timedelta(days=today.weekday())
    year, _, number = week.partition("-W")
    try:
        return date.fromisocalendar(int(year), int(number), 1)
    except (ValueError, TypeError):
        raise SystemExit(f"Bad --week value {week!r}. Use a form like 2026-W51.")


def latest_research() -> Path | None:
    files = sorted(STATE_DIR.glob("research_*.json"))
    return files[-1] if files else None


def load_topics(doc: dict, channels: list[str] | None = None) -> dict:
    """{channel: [topic, ...]} from a research document."""
    out = {}
    for channel, block in (doc.get("channels") or {}).items():
        if channels and channel not in channels:
            continue
        topics = []
        for topic in block.get("topics") or []:
            if not isinstance(topic, dict) or not topic.get("title"):
                continue
            topics.append(topic)
        out[channel] = sorted(topics, key=lambda t: -float(t.get("score") or 0))
    return out


def _clean(topic: dict, channel: str, platforms: list[str]) -> dict:
    return {
        "topic_id": topic.get("id") or research.topic_id(channel, topic["title"]),
        "title": topic["title"],
        "format": topic.get("format") or "",
        "hook": topic.get("hook") or "",
        "angle": topic.get("angle") or "",
        "reason": topic.get("reason") or "",
        "freshness": topic.get("freshness") or "not checked",
        "risk_flags": topic.get("risk_flags") or [],
        "sources": topic.get("sources") or [],
        "platforms": platforms,
    }


def plan_week(doc: dict, start: date, days: int = 7,
              slots=None, targets=None,
              channels: list[str] | None = None) -> dict:
    """Build the week. Pure: it reads the arguments and returns a dict."""
    slots = slots or read_slots()
    targets = load_targets() if targets is None else targets
    pool = load_topics(doc, channels)

    used_ids: set[str] = set()
    planned_titles: list[str] = []
    per_channel = {ch: {"planned": 0, "formats": Counter(), "last_format": "",
                        "shortage": 0, "topics_in_pool": len(topics)}
                   for ch, topics in pool.items()}

    week_days = []
    duplicates: set[str] = set()
    missing_channels: list[str] = []

    for offset in range(days):
        day = start + timedelta(days=offset)
        day_slots = []
        for slot_time, slot_channels in slots:
            entries = []
            for channel in slot_channels:
                if channel not in pool:
                    continue
                state = per_channel[channel]
                platforms = targets.get(channel) or []
                cap = max(1, math.ceil(MAX_FORMAT_SHARE * (
                    days * sum(1 for _t, chs in slots if channel in chs))))

                def ok(topic: dict, strict: bool) -> bool:
                    if topic.get("id") in used_ids:
                        return False
                    if strict and (topic.get("format") or "") == state["last_format"]:
                        return False
                    if state["formats"][topic.get("format") or ""] >= cap:
                        return False
                    for title in planned_titles:
                        if research.similarity(topic["title"], title) >= DUP_TITLE:
                            duplicates.add(topic.get("id") or topic["title"])
                            return False
                    return True

                choice = None
                for strict in (True, False):
                    for topic in pool[channel]:
                        if ok(topic, strict):
                            choice = topic
                            break
                    if choice:
                        break

                if choice is None:
                    state["shortage"] += 1
                    if channel not in missing_channels:
                        missing_channels.append(channel)
                    continue

                entry = _clean(choice, channel, platforms)
                entry.update({"date": day.isoformat(),
                              "weekday": day.strftime("%A"),
                              "time": slot_time,
                              "channel": channel})
                day_slots.append(entry)
                used_ids.add(entry["topic_id"])
                planned_titles.append(entry["title"])
                state["planned"] += 1
                state["formats"][entry["format"]] += 1
                state["last_format"] = entry["format"]
        week_days.append({"date": day.isoformat(),
                          "weekday": day.strftime("%A"),
                          "slots": [e for e in day_slots]})

    total_planned = sum(len(d["slots"]) for d in week_days)
    slots_per_week = sum(len(chs) for _t, chs in slots) * days
    format_share = {}
    for channel, state in per_channel.items():
        share = {}
        for name, count in state["formats"].items():
            share[name] = {"planned": count,
                           "share": round(count / state["planned"], 2)
                           if state["planned"] else 0.0}
        format_share[channel] = share

    notes = []
    if total_planned < slots_per_week:
        notes.append(f"{slots_per_week - total_planned} of {slots_per_week} "
                     f"slot(s) stay empty: the topic pool is too small for the week.")
    if missing_channels:
        notes.append("Run research again, or plan fewer days, for: "
                     + ", ".join(missing_channels) + ".")
    if not targets:
        notes.append("platform_targets.json was not readable, so platforms are empty.")
    notes.append("This plan names no queue item. Queue work is a later phase.")
    notes.append("Instagram and Facebook numbers are missing, so a format is "
                 "chosen on YouTube numbers only.")

    return {
        "schema": SCHEMA,
        "week": f"{start.isocalendar().year}-W{start.isocalendar().week:02d}",
        "week_start": start.isoformat(),
        "week_end": (start + timedelta(days=days - 1)).isoformat(),
        "days_planned": days,
        "generated_at": _now(),
        "research_generated_at": doc.get("generated_at") or "",
        "research_trend_mode": doc.get("trend_mode") or "off",
        "slots": [{"time": t, "channels": list(chs)} for t, chs in slots],
        "channels": {
            ch: {"planned": st["planned"], "shortage": st["shortage"],
                 "topics_in_pool": st["topics_in_pool"],
                 "formats": dict(st["formats"])}
            for ch, st in per_channel.items()},
        "days": week_days,
        "checks": {
            "slots_per_week": slots_per_week,
            "planned": total_planned,
            "empty_slots": slots_per_week - total_planned,
            "duplicate_titles_rejected": len(duplicates),
            "duplicate_threshold": DUP_TITLE,
            "max_format_share": MAX_FORMAT_SHARE,
            "format_share": format_share,
            "platforms_per_channel": targets,
        },
        "notes": notes,
    }


def save_calendar(doc: dict, out: Path | None = None) -> Path:
    out = Path(out) if out else STATE_DIR / f"calendar_{doc['week']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    return out


def print_summary(doc: dict) -> None:
    print(f"Week {doc['week']}  {doc['week_start']} to {doc['week_end']}")
    for day in doc["days"]:
        print(f"\n{day['date']} {day['weekday']}")
        if not day["slots"]:
            print("  (empty: no topic left in the pool)")
            continue
        for entry in day["slots"]:
            print(f"  {entry['time']}  {entry['channel']:14s} "
                  f"{entry['format']:16s} {entry['title']}")
    checks = doc["checks"]
    print(f"\n{checks['planned']} of {checks['slots_per_week']} slot(s) filled, "
          f"{checks['empty_slots']} empty")
    for channel, block in doc["channels"].items():
        print(f"  {channel:14s} planned {block['planned']:2d}, "
              f"pool {block['topics_in_pool']:2d}, "
              f"short {block['shortage']:2d}")
    for note in doc["notes"]:
        print(f"  note: {note}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", help="ISO week, for example 2026-W51")
    parser.add_argument("--days", type=int, default=7, choices=range(1, 15),
                        help="how many days from the Monday (default 7)")
    parser.add_argument("--research", help="use this research file")
    parser.add_argument("--trends", action="store_true",
                        help="read the public trend page before planning")
    parser.add_argument("--channel", action="append",
                        choices=list(research.CHANNELS),
                        help="only this channel (repeatable)")
    parser.add_argument("--out", help="write here instead of state/")
    args = parser.parse_args(argv)

    start = week_start(args.week)
    path = Path(args.research) if args.research else latest_research()
    if path and path.exists():
        doc = json.loads(path.read_text(encoding="utf-8"))
        if args.trends:
            doc, path = research.run(channels=args.channel, with_trends=True)
            print(f"Research: {path}")
    else:
        doc, path = research.run(channels=args.channel, with_trends=args.trends)
        print(f"Research: {path}")

    calendar_doc = plan_week(doc, start, days=args.days, channels=args.channel)
    out = save_calendar(calendar_doc, Path(args.out) if args.out else None)
    print_summary(calendar_doc)
    print(f"\nFile: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
