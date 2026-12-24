#!/usr/bin/env python3
"""growth_os.storytelling - turn one planned topic into a storyboard.

What a storyboard holds
-----------------------
- concept: one sentence that says what the video is.
- first frame: the words on screen at 0.0 s, which are the hook.
- beats: role, words on screen, words spoken, visual prompt.
- narration: the spoken lines joined, for the voice step.
- visual prompts: one prompt per beat, with the brand art style.
- music: the mood, and the file only when one exists.
- caption timing: empty here, filled by `growth_os.production`.
- payoff and call to action.
- risk flags: carried from the topic, plus the brand rules.

What it writes
--------------
state/storyboards_<week>.json only. It never writes to a queue and it never
publishes. The lines are drafts for a human to approve, not final copy.

Usage
  python -m growth_os.storytelling
  python -m growth_os.storytelling --week 2026-W51 --channel tinytunes --limit 1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import calendar as gcal
    from . import channels as gchannels
except ImportError:                                  # run as a plain script
    import calendar as gcal                          # type: ignore
    import channels as gchannels                     # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"

SCHEMA = 1
HOOK_MAX = 45            # the rule in hook_library.json
SAY_MAX_WORDS = 14       # one line per breath
MIN_BEATS = 4
MAX_BEATS = 6


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def plain(text: str) -> str:
    """Text without emoji or hashtags.

    A question mark and a percent sign stay: a hook that asks a question needs
    its mark, and "99%" means nothing without the sign. `speakable()` and the
    screen lines rely on that.
    """
    text = re.sub(r"#[^\s]+", " ", str(text or ""))
    text = re.sub(r"[^\w\s'&:/.,!?%+-]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def speakable(text: str) -> str:
    """Text as a voice should read it: plain words lowered, names kept.

    "Three Quiet Minutes" becomes "three quiet minutes". "GTA 5" stays
    "GTA 5", because a word with two capital letters or a digit is a name or
    an acronym, and lowering it would change how it is read.
    """
    words = []
    for word in plain(text).split():
        if (len(word) > 1 and word[0].isupper() and word[1:].islower()
                and word.isalpha()):
            words.append(word.lower())
        else:
            words.append(word)
    return " ".join(words)


def short(text: str, limit: int = 34) -> str:
    """A screen line that fits one caption row. Cuts at a word boundary."""
    text = plain(text)
    if len(text) <= limit:
        return text
    cut = text[:limit + 1]
    if " " in cut:
        cut = cut[:cut.rindex(" ")]
    return cut.rstrip(",;:- ")


def _context(entry: dict, sheet: dict) -> dict:
    subject = plain(entry.get("title") or "").rstrip("?").strip()
    hook = plain(entry.get("hook") or "") or subject
    return {
        "hook": hook.upper() if len(hook) <= HOOK_MAX else hook,
        "subject": subject,
        "subject_lower": speakable(subject),
        "subject_short": short(subject),
        "angle": plain(entry.get("angle") or ""),
        "title": subject,
        "name": sheet["name"],
        "handle": sheet["handle"],
        "cta": sheet["cta"],
        "format": entry.get("format") or "",
    }


def concept_line(entry: dict, sheet: dict) -> str:
    """One sentence: what the viewer gets, in the brand's voice."""
    subject = plain(entry.get("title") or "")
    fmt = entry.get("format") or ""
    if sheet["channel"] == "tinytunes":
        return f"A short lesson on {subject} for a child aged 2 to 5."
    if sheet["channel"] == "sharper_daily":
        return (f"A {fmt or 'puzzle'} short: the viewer answers {subject} "
                f"in five seconds.")
    if sheet["channel"] == "gta6_central":
        return f"A {fmt or 'news'} short that states what is known about {subject}."
    return f"One slow look at {subject}, with the place shown before the words."


def music_for(sheet: dict) -> dict:
    """The music request, and a real file only when the channel has one."""
    folder = BASE_DIR / "channels" / sheet["channel"] / "music"
    found = ""
    for pattern in ("*.mp3", "*.wav", "*.m4a"):
        for path in sorted(folder.glob(pattern)) if folder.is_dir() else []:
            found = str(path)
            break
        if found:
            break
    return {"mood": sheet["music"], "file": found,
            "note": "no music file for this channel, so the preview has the "
                    "voice only" if not found else ""}


def build_storyboard(entry: dict, sheet: dict | None = None) -> dict:
    """Build one storyboard from one calendar entry. Pure: no file is written."""
    if sheet is None:
        sheet = gchannels.brand(entry["channel"])
    ctx = _context(entry, sheet)
    template = sheet["story"]
    beats = []
    for index, beat in enumerate(template["beats"], 1):
        try:
            show = beat["show"].format(**ctx)
            say = beat["say"].format(**ctx)
        except KeyError as exc:
            raise KeyError(f"Story template {template['name']} uses an "
                           f"unknown field {exc}.") from exc
        beats.append({
            "index": index,
            "role": beat["role"],
            "show": show,
            "say": say,
            "visual": "",
            "seconds": None,
            "image": "",
        })

    style = sheet["art_style"]
    for beat in beats:
        hint = gchannels.visual_hint(sheet["channel"], entry.get("format") or "")
        prompt = f"{style}. {beat['show']}. {hint}".strip()
        beat["visual"] = re.sub(r"\s+", " ", prompt) + ", 9:16 vertical, no text."

    risk = list(entry.get("risk_flags") or [])
    if sheet["made_for_kids"]:
        risk.append("made_for_kids")
    if sheet["channel"] == "gta6_central":
        risk.append("claim_needs_official_source")

    return {
        "schema": SCHEMA,
        "storyboard_id": f"sb_{entry.get('topic_id') or 'notopic'}",
        "channel": sheet["channel"],
        "channel_name": sheet["name"],
        "template": template["name"],
        "built_at": _now(),
        "topic": {
            "id": entry.get("topic_id") or "",
            "title": entry.get("title") or "",
            "format": entry.get("format") or "",
            "angle": entry.get("angle") or "",
            "reason": entry.get("reason") or "",
            "freshness": entry.get("freshness") or "not checked",
            "sources": entry.get("sources") or [],
        },
        "concept": concept_line(entry, sheet),
        "hook": ctx["hook"],
        "first_frame": {"text": ctx["hook"], "when": 0.0,
                        "note": "same words as the cover and the caption line"},
        "beats": beats,
        "narration": " ".join(b["say"] for b in beats),
        "visual_prompts": [b["visual"] for b in beats],
        "music": music_for(sheet),
        "caption_timing": [],
        "payoff": beats[-2]["say"] if len(beats) >= 2 else "",
        "cta": beats[-1]["say"],
        "made_for_kids": sheet["made_for_kids"],
        "risk_flags": risk,
        "planted_slot": {"date": entry.get("date") or "",
                         "time": entry.get("time") or "",
                         "platforms": entry.get("platforms") or []},
        "approval": {"status": "DRAFT", "by": "", "at": "",
                     "note": "draft copy. Phase 4 adds the approval state."},
    }


def lint(storyboard: dict) -> list:
    """Problems a human should fix before this storyboard is used.

    Returns a list of short strings. An empty list means no problem found.
    """
    problems = []
    beats = storyboard.get("beats") or []
    if not MIN_BEATS <= len(beats) <= MAX_BEATS:
        problems.append(f"{len(beats)} beats; keep {MIN_BEATS} to {MAX_BEATS}.")
    if not beats or beats[0].get("role") != "hook":
        problems.append("The first beat is not the hook.")
    if not beats or beats[-1].get("role") != "cta":
        problems.append("The last beat is not the call to action.")
    hook = storyboard.get("hook") or ""
    if not hook:
        problems.append("The hook is empty.")
    elif len(hook) > HOOK_MAX:
        problems.append(f"The hook is {len(hook)} characters, over {HOOK_MAX}.")
    for beat in beats:
        words = len((beat.get("say") or "").split())
        if words > SAY_MAX_WORDS:
            problems.append(f"Beat {beat.get('index')} says {words} words; "
                            f"keep {SAY_MAX_WORDS} or fewer.")
        if not (beat.get("show") or "").strip():
            problems.append(f"Beat {beat.get('index')} has no words on screen.")
    if not (storyboard.get("narration") or "").strip():
        problems.append("The narration is empty.")
    if (storyboard.get("first_frame") or {}).get("text") != hook:
        problems.append("The first frame does not use the hook words.")
    if not storyboard.get("visual_prompts"):
        problems.append("There is no visual prompt.")
    if storyboard.get("made_for_kids") and "made_for_kids" not in (
            storyboard.get("risk_flags") or []):
        problems.append("A kids channel must carry the made_for_kids flag.")
    return problems


def _entries(doc: dict, channels: list[str] | None, limit: int) -> list:
    """One entry per channel, or the first `limit` entries, in date order."""
    picked = []
    seen = {}
    for day in doc.get("days") or []:
        for entry in day.get("slots") or []:
            channel = entry.get("channel") or ""
            if channels and channel not in channels:
                continue
            if channel in seen and seen[channel] >= limit:
                continue
            seen[channel] = seen.get(channel, 0) + 1
            picked.append(entry)
    picked.sort(key=lambda e: (e.get("date") or "", e.get("time") or ""))
    return picked


def build(doc: dict, channels: list[str] | None = None,
          limit: int = 1) -> dict:
    """Storyboards for one week of the calendar. Pure: no file is written."""
    out = []
    for entry in _entries(doc, channels, limit):
        sheet = gchannels.brand(entry["channel"])
        story = build_storyboard(entry, sheet)
        story["lint"] = lint(story)
        out.append(story)
    return {
        "schema": SCHEMA,
        "week": doc.get("week") or "",
        "generated_at": _now(),
        "calendar_generated_at": doc.get("generated_at") or "",
        "hook_library": gchannels.hook_status(),
        "limit_per_channel": limit,
        "storyboards": out,
        "notes": [
            "The spoken lines are drafts. A human approves them in Phase 4.",
            "Caption timings are filled only when production renders the file.",
        ],
    }


def save(doc: dict, out: Path | None = None) -> Path:
    out = Path(out) if out else STATE_DIR / f"storyboards_{doc['week']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    return out


def print_summary(doc: dict) -> None:
    print(f"Week {doc['week']}: {len(doc['storyboards'])} storyboard(s)")
    for story in doc["storyboards"]:
        print(f"\n{story['channel']:14s} {story['template']:20s} "
              f"{story['hook']}")
        print(f"  concept  {story['concept']}")
        for beat in story["beats"]:
            print(f"  {beat['role']:8s} show={beat['show']!r} "
                  f"say={beat['say']!r}")
        print(f"  music    {story['music']['mood']}"
              f"{' (no file)' if not story['music']['file'] else ''}")
        if story["lint"]:
            for problem in story["lint"]:
                print(f"  LINT     {problem}")
        else:
            print("  lint     clean")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", help="ISO week, for example 2026-W51")
    parser.add_argument("--calendar", help="use this calendar file")
    parser.add_argument("--channel", action="append",
                        choices=list(gchannels.BRANDS))
    parser.add_argument("--limit", type=int, default=1,
                        help="storyboards per channel (default 1)")
    parser.add_argument("--out", help="write here instead of state/")
    args = parser.parse_args(argv)

    if args.calendar:
        path = Path(args.calendar)
    else:
        week = f"{gcal.week_start(args.week).isocalendar().year}-W" \
               f"{gcal.week_start(args.week).isocalendar().week:02d}"
        path = STATE_DIR / f"calendar_{week}.json"
    if not path.exists():
        print(f"No calendar file at {path}. Run growth_os.calendar first.")
        return 2

    doc = json.loads(path.read_text(encoding="utf-8"))
    built = build(doc, channels=args.channel, limit=max(1, args.limit))
    out = save(built, Path(args.out) if args.out else None)
    print_summary(built)
    print(f"\nFile: {out}")
    return 0 if not any(s["lint"] for s in built["storyboards"]) else 1


if __name__ == "__main__":
    sys.exit(main())
