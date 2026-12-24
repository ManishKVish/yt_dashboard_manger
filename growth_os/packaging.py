#!/usr/bin/env python3
"""growth_os.packaging - three different packages for one video.

What it builds
--------------
- youtube: a searchable title with #Shorts, a description, and tags.
- facebook: a hook-led title and a short description.
- instagram: a caption that starts with the hook.

Rules
-----
- Every length comes from `growth_os.limits`, in one place.
- A cut happens at a word boundary. No mid-word cut, no dropped #Shorts.
- No bait. A short list of phrases is refused, so "99% fail" cannot appear by
  accident. A copy check reports every hit.
- The first line of the description and of the caption is the hook, because
  `hook_library.json` asks for the same words in the title and the first line.

`queue_row()` builds a queue item from a package, in the same shape the existing
rows use, with status PENDING_APPROVAL. That status is not SCHEDULED or PARTIAL,
so `three_channel_autopilot.py` ignores it. This module never writes a queue.

Usage
  python -m growth_os.packaging --week 2026-W51 --limit 1
  python -m growth_os.packaging --storyboards state/storyboards_2026-W51.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import channels as gchannels
    from . import limits
except ImportError:                                  # run as a plain script
    import channels as gchannels                     # type: ignore
    import limits                                    # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"

SCHEMA = 1
PENDING_STATUS = "PENDING_APPROVAL"
SHORTS_TAG = "#Shorts"

# A phrase here is refused in any package. Each one promises something the
# video cannot prove, or asks for an action the platform punishes.
BAIT = (
    "you won't believe",
    "you wont believe",
    "99% fail",
    "99% get this wrong",
    "shocking",
    "gone wrong",
    "must watch",
    "guaranteed",
    "click here",
    "comment yes",
    "share or",
    "last chance",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def cut_words(text: str, limit: int) -> str:
    """Cut to `limit` characters at a word boundary, never inside a word.

    Line breaks stay. A description is one line per idea, and the first line has
    to remain the hook; collapsing the breaks put the hook inside a paragraph.
    """
    text = "\n".join(" ".join(line.split())
                     for line in str(text or "").splitlines())
    if len(text) <= limit:
        return text
    head = text[:limit + 1]
    if " " in head:
        head = head[:head.rindex(" ")]
    # A single word longer than the limit has no space to cut at, so clamp it.
    # Without the clamp a 130-character word made a 101-character title.
    return head[:limit].rstrip(" ,;:-")


def _tags(title: str, channel: str, extra: list) -> list:
    """Tags that fit the 500-character budget, in a stable order."""
    sheet = gchannels.brand(channel)
    words = [w for w in re.findall(r"[A-Za-z0-9']+", title) if len(w) > 3]
    wanted = list(extra) + words[:4] + list(sheet.get("hashtags") or [])
    seen, out, total = set(), [], 0
    for tag in wanted:
        tag = tag.strip().lstrip("#")
        if not tag or tag.lower() in seen:
            continue
        if total + len(tag) + 1 > limits.YOUTUBE_TAGS_TOTAL_CHARS:
            break
        seen.add(tag.lower())
        out.append(tag)
        total += len(tag) + 1
    return out


def hashtag_line(channel: str, count: int) -> str:
    tags = [t for t in (gchannels.brand(channel).get("hashtags") or [])
            if str(t).startswith("#")]
    return " ".join(tags[:count])


def _first_line(text: str) -> str:
    return (str(text or "").splitlines() or [""])[0].strip()


def build(storyboard: dict, preview: dict | None = None) -> dict:
    """Three packages for one storyboard. Pure: it writes nothing."""
    channel = storyboard["channel"]
    sheet = gchannels.brand(channel)
    topic = storyboard.get("topic") or {}
    title = topic.get("title") or ""
    hook = (storyboard.get("hook") or "").strip()
    concept = storyboard.get("concept") or ""
    cta = storyboard.get("cta") or sheet["cta"]
    angle = topic.get("angle") or ""

    # YouTube: the topic first, so search can find it. #Shorts is kept whole.
    yt_title = cut_words(f"{title}", limits.YOUTUBE_TITLE - len(SHORTS_TAG) - 1)
    yt_title = f"{yt_title} {SHORTS_TAG}"
    yt_body = "\n\n".join(part for part in (
        hook, concept, angle, cta,
        hashtag_line(channel, 5),
    ) if part)
    youtube = {
        "title": yt_title,
        "description": cut_words(yt_body, limits.YOUTUBE_DESCRIPTION),
        "tags": _tags(title, channel, ["Shorts", sheet["name"]]),
    }

    # Facebook: the hook leads, because the feed shows the first two lines.
    # The short topic after a bar keeps this title different from the Instagram
    # first line; with a plain space a long topic was cut away and the two
    # matched. A platform pair with the same first line is one package, not two.
    short_topic = cut_words(title, 40)
    fb_title = cut_words(f"{hook} | {short_topic}" if short_topic else hook,
                         limits.FACEBOOK_TITLE)
    fb_body = "\n\n".join(part for part in (
        hook, cut_words(concept, 180), cta, hashtag_line(channel, 3),
    ) if part)
    facebook = {
        "title": fb_title,
        "description": cut_words(fb_body, limits.FACEBOOK_DESCRIPTION),
    }

    # Instagram: a caption, hook first, tags last.
    ig_body = "\n\n".join(part for part in (
        hook, cut_words(concept, 220), cta, hashtag_line(channel, 8),
    ) if part)
    instagram = {"caption": cut_words(ig_body, limits.INSTAGRAM_CAPTION)}

    packages = {"youtube": youtube, "facebook": facebook,
                "instagram": instagram}
    checks = check(packages, storyboard)
    return {
        "schema": SCHEMA,
        "channel": channel,
        "storyboard_id": storyboard.get("storyboard_id") or "",
        "topic_id": topic.get("id") or "",
        "built_at": _now(),
        "hook": hook,
        "packages": packages,
        "checks": checks,
        "passed": all(c["ok"] for c in checks),
        "content_hash": content_hash(packages),
        "source": {
            "video": (preview or {}).get("file") or "",
            "seconds": (preview or {}).get("seconds") or 0,
            "image_note": (preview or {}).get("image_note") or "",
            "preview_passed": (preview or {}).get("qc", {}).get("passed"),
        },
        "status": PENDING_STATUS,
        "notes": [
            "Three different packages, one per platform. The file is not copied.",
            "Nothing here writes a queue. queue_row() only builds the shape.",
        ],
    }


def check(packages: dict, storyboard: dict) -> list:
    """Copy checks with the number that proves each one."""
    rows = []
    youtube = packages.get("youtube") or {}
    facebook = packages.get("facebook") or {}
    instagram = packages.get("instagram") or {}
    hook = (storyboard.get("hook") or "").strip()

    def add(name: str, ok: bool, detail: str) -> None:
        rows.append({"name": name, "ok": bool(ok), "detail": detail})

    add("youtube title length",
        len(youtube.get("title", "")) <= limits.YOUTUBE_TITLE,
        f"{len(youtube.get('title', ''))} of {limits.YOUTUBE_TITLE}")
    add("youtube #Shorts",
        youtube.get("title", "").endswith(SHORTS_TAG),
        "the tag is kept whole at the end")
    add("youtube description length",
        len(youtube.get("description", "")) <= limits.YOUTUBE_DESCRIPTION,
        f"{len(youtube.get('description', ''))} of {limits.YOUTUBE_DESCRIPTION}")
    tags = youtube.get("tags") or []
    add("youtube tags budget",
        sum(len(t) + 1 for t in tags) <= limits.YOUTUBE_TAGS_TOTAL_CHARS,
        f"{sum(len(t) + 1 for t in tags)} chars in {len(tags)} tags")
    add("facebook title length",
        len(facebook.get("title", "")) <= limits.FACEBOOK_TITLE,
        f"{len(facebook.get('title', ''))} of {limits.FACEBOOK_TITLE}")
    add("facebook description length",
        len(facebook.get("description", "")) <= limits.FACEBOOK_DESCRIPTION,
        f"{len(facebook.get('description', ''))} of {limits.FACEBOOK_DESCRIPTION}")
    add("instagram caption length",
        len(instagram.get("caption", "")) <= limits.INSTAGRAM_CAPTION,
        f"{len(instagram.get('caption', ''))} of {limits.INSTAGRAM_CAPTION}")

    add("hook first line on youtube",
        _first_line(youtube.get("description")) == hook,
        f"{_first_line(youtube.get('description'))!r}")
    add("hook first line on instagram",
        _first_line(instagram.get("caption")) == hook,
        f"{_first_line(instagram.get('caption'))!r}")

    titles = [youtube.get("title", ""), facebook.get("title", ""),
              _first_line(instagram.get("caption"))]
    add("packages differ", len(set(titles)) == 3,
        f"{len(set(titles))} different first lines")

    blob = " ".join([
        youtube.get("title", ""), youtube.get("description", ""),
        facebook.get("title", ""), facebook.get("description", ""),
        instagram.get("caption", ""),
    ]).lower()
    hits = [phrase for phrase in BAIT if phrase in blob]
    add("no bait", not hits, ", ".join(hits) or "no refused phrase")

    over = []
    for platform, package in packages.items():
        for field, value in package.items():
            if isinstance(value, str) and value != value.strip():
                over.append(f"{platform}.{field}")
    add("no stray whitespace", not over, ", ".join(over) or "clean")
    return rows


def content_hash(packages: dict) -> str:
    """One hash over the words that go live. Any edit changes it."""
    blob = json.dumps(packages, sort_keys=True, ensure_ascii=False)
    return "sha256:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


def queue_row(package_doc: dict, preview: dict | None = None) -> dict:
    """A queue item in the shape the existing rows use, waiting for approval."""
    packages = package_doc["packages"]
    channel = package_doc["channel"]
    youtube = packages["youtube"]
    facebook = packages["facebook"]
    instagram = packages["instagram"]
    preview = preview or {}
    video = Path(preview.get("file") or "")
    topic_id = package_doc.get("topic_id") or ""
    row_id = f"{channel}_{topic_id}" if topic_id else f"{channel}_preview"
    return {
        "id": row_id,
        "slug": row_id,
        "channel": channel,
        "title": youtube["title"],
        "yt_title": youtube["title"],
        "description": youtube["description"],
        "tags": youtube["tags"],
        "fb_title": facebook["title"],
        "fb_caption": facebook["description"],
        "ig_caption": instagram["caption"],
        "hook": package_doc.get("hook") or "",
        "cover_hook": package_doc.get("hook") or "",
        "video_file": video.name,
        "video_path": str(video),
        "thumbnail_file": Path(preview.get("thumb") or "").name,
        "thumbnail_path": preview.get("thumb") or "",
        "duration": preview.get("seconds") or 0,
        "status": PENDING_STATUS,
        "order": 0,
        "generated_at": _now(),
        "published_at": None,
        "live_urls": {},
        "platform_gaps": [],
        "approval": {"status": PENDING_STATUS,
                     "content_hash": package_doc.get("content_hash") or "",
                     "storyboard_id": package_doc.get("storyboard_id") or ""},
    }


def print_summary(doc: dict) -> None:
    print(f"{doc['channel']:14s} {doc['packages']['youtube']['title']}")
    for platform, package in doc["packages"].items():
        for field, value in package.items():
            text = value if isinstance(value, str) else ", ".join(value)
            print(f"  {platform}.{field}: {len(text)} chars")
    for row in doc["checks"]:
        if not row["ok"]:
            print(f"  FAIL {row['name']}: {row['detail']}")
    print(f"  {'all checks pass' if doc['passed'] else 'CHECKS FAILED'}")


def _latest(path: Path) -> Path | None:
    files = sorted(path.glob("storyboards_*.json"))
    return files[-1] if files else None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", help="ISO week, for example 2026-W51")
    parser.add_argument("--storyboards", help="use this storyboards file")
    parser.add_argument("--previews", help="use this preview file for the video")
    parser.add_argument("--channel", action="append",
                        choices=list(gchannels.BRANDS))
    parser.add_argument("--out", help="write here instead of state/")
    args = parser.parse_args(argv)

    stories_path = (Path(args.storyboards) if args.storyboards
                    else _latest(STATE_DIR if not args.week else STATE_DIR))
    if stories_path is None:
        print("No storyboards file. Run growth_os.storytelling first.")
        return 2
    stories = json.loads(stories_path.read_text(encoding="utf-8"))
    week = stories.get("week") or ""

    previews = {}
    if args.previews:
        preview_doc = json.loads(Path(args.previews).read_text(encoding="utf-8"))
        previews = {row["channel"]: row for row in preview_doc.get("previews") or []}

    docs = []
    for story in stories.get("storyboards") or []:
        if args.channel and story.get("channel") not in args.channel:
            continue
        docs.append(build(story, previews.get(story.get("channel"))))

    out = Path(args.out) if args.out else STATE_DIR / f"packages_{week}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"schema": SCHEMA, "week": week,
                               "generated_at": _now(), "packages": docs},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    for doc in docs:
        print_summary(doc)
        print()
    print(f"{len(docs)} package set(s), "
          f"{sum(1 for d in docs if d['passed'])} pass all checks")
    print(f"File: {out}")
    return 0 if all(d["passed"] for d in docs) else 1


if __name__ == "__main__":
    sys.exit(main())
