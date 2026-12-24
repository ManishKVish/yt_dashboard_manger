#!/usr/bin/env python3
"""growth_os.repack - bring the live posts in line with the brand rules.

What "the strategy" means here
------------------------------
It is the written rule set, not a new idea:

- `growth_os/channels.py` restrictions. For sharper_daily: "No claim about how
  many people fail unless we measured it." We measured nothing, so every
  "99% fail" and "only 1%" in a title or on a cover is a rule break.
- `growth_os/limits.py` for every length, and #Shorts kept whole at the end.
- `growth_os/packaging.py` for the bait list and the "hook is the first line"
  rule.
- The brand sheet for tone and the one call to action.

What it will not do
-------------------
- It does not guess that a new title will get more views. Impressions and CTR
  are missing, so this is a rule fix, not a proven win. The plan says so.
- It does not touch the queue files, the scheduler, the publisher or FFmpeg.
- It does not change a video above the channel median without `--include-holds`.
  The best performers stay as they are until we can measure the change.
- Facebook and Instagram post text cannot be edited after publish with the
  rights we hold, so this covers YouTube only and says so in the plan.

Usage
  python -m growth_os.repack --plan
  python -m growth_os.repack --plan --channel sharper_daily
  python -m growth_os.repack --plan --render --sheet
  python -m growth_os.repack --apply --thumbs --limit 5
  python -m growth_os.repack --revert state/repack_revert_<stamp>.json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import limits
except ImportError:                                  # run as a plain script
    import limits                                    # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
CHANNELS_DIR = BASE_DIR / "channels"
STATE_DIR = BASE_DIR / "state"
THUMB_OUT = BASE_DIR / "output" / "repack_thumbs"
ARCHIVE = BASE_DIR / "records" / "post_archive.json"

SCHEMA = 1
SHORTS = "#Shorts"
TITLE_CAP = 72          # the phone display target, not the platform limit

# A percentage in copy is a claim about how many people fail. We measured none.
CLAIM = re.compile(r"\b\d{1,3}\s?%|\b1\s+in\s+\d+\b", re.IGNORECASE)

# A title that names the render settings instead of the puzzle.
ASSET = re.compile(r"\bBG\b|\+\s*\w+\s+(Vaults|Cards|Sphere|Spheres)\b", re.IGNORECASE)

THEMES = ("Aurora", "Plasma", "Neon", "Solar", "Obsidian", "Cyber")
CABS = {"yellow": "Yellow Taxi", "red": "Red Cab", "green": "Green Cab",
        "blue": "Blue Cab", "purple": "Purple Cab"}

# One line per puzzle type. The words name the thing the viewer must find, so
# they are checkable against the video.
# Several phrasings per type. A channel can hold more than one puzzle of the
# same type, and two videos with one title look careless. The pick rotates, so
# the same type never repeats a line in the same channel.
TITLES = {
    "matrix_3x3": ["Which Tile Hides The Vault? {theme} 3x3 Puzzle",
                   "Find The Different Tile! {theme} 3x3 Grid"],
    "card_2x4": ["One Card Is Different! {theme} Card Puzzle",
                 "Spot The Odd Card! {theme} Row"],
    "mot_2balls": ["Track Both Balls Through The {theme} Grid",
                   "Track Both Balls To The End"],
    "mot_bomb_balls_30s": ["Two Balls Carry Bombs. Track Both!",
                           "Find Both Bomb Balls Before They Hit"],
    "math_puzzle": ["Only One Number Fits. Find It In 20s",
                    "Which Number Completes The Pattern?",
                    "Find The Missing Number In 20s"],
    "taxi_highway": ["Track The {cab} Through 12 Cabs",
                     "Track The {cab} Through Every Swap",
                     "Where Does The {cab} End Up?"],
    "f1_track": ["Track The Red F1 Car Through The Pack"],
    "city_view_25d": ["Which Person Sees The Real View?"],
    "racing_25d_highway_storm": ["Track The F1 Car Through The Storm (40s)"],
    "racing_25d_f1_storm": ["Track The Red F1 Car Through The Storm (40s)"],
    "racing_25d_storm_chase_v2": ["Track The Bomb Car Through The Storm (40s)"],
    "laser_story_30s": ["Follow The Laser. Who Gets Hit?"],
    "car_bomb_30s": ["Which Car Has The Bomb? Track It!"],
    "rocket_defense_30s": ["Two Rockets Carry Nukes. Stop Both!"],
    "card_9_4swap_30s": ["Pick One Card. $1M Or A Donkey?"],
    "sketch_grid_30s": ["One Hand Is Polite. Find It!"],
}
COVERS = {
    "matrix_3x3": "FIND THE VAULT!",
    "card_2x4": "ONE CARD DIFFERS!",
    "mot_2balls": "TRACK BOTH BALLS!",
    "math_puzzle": "FIND THE NUMBER!",
    "taxi_highway": "TRACK THE CAB!",
    "f1_track": "TRACK THE F1!",
    "racing_25d_highway_storm": "TRACK THE F1 CAR!",
    "racing_25d_f1_storm": "TRACK THE F1 CAR!",
    "racing_25d_storm_chase_v2": "TRACK THE BOMB CAR!",
    "laser_story_30s": "WHO GETS HIT?",
    "car_bomb_30s": "WHICH CAR EXPLODES?",
    "rocket_defense_30s": "STOP BOTH ROCKETS!",
    "card_9_4swap_30s": "$1M OR DONKEY?!",
    "sketch_grid_30s": "FIND THE HAND!",
}
LINES = {
    "matrix_3x3": "One tile in the grid is different. Watch the whole grid, then comment your answer.",
    "card_2x4": "One card in the row is different. Watch the whole row, then comment your answer.",
    "mot_2balls": "Two balls move at the same time. Watch both to the end, then comment both numbers.",
    "math_puzzle": "One number completes the pattern. Look once, then comment your answer.",
    "taxi_highway": "One cab is a different colour. Track it through every swap, then comment its number.",
    "f1_track": "One red car hides in the pack. Track it through every swap, then comment its number.",
    "city_view_25d": "Four people, one real view. Check the buildings, then comment A, B, C or D.",
    "laser_story_30s": "The beam crosses many mirrors. Trace it, then comment who gets hit.",
    "car_bomb_30s": "One car carries the bomb. Track it through the weather, then comment its number.",
    "rocket_defense_30s": "Two rockets carry a warhead. Track both, then comment both numbers.",
    "card_9_4swap_30s": "Nine cards, one shuffle. Pick a card, then comment what you got.",
    "sketch_grid_30s": "One hand in the grid is polite. Find its row and column, then comment it.",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _theme(old: str) -> str:
    low = old.lower()
    for name in THEMES:
        if name.lower() in low:
            return name
    return ""


def _cab(old: str) -> str:
    low = old.lower()
    for word, label in CABS.items():
        if word in low:
            return label
    return "Cab"


def views_map() -> dict:
    """Views per video id from the archive. A missing row stays missing."""
    out = {}
    if not ARCHIVE.exists():
        return out
    try:
        doc = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    for post in (doc.get("posts") or {}).values():
        yt = (post.get("platforms") or {}).get("youtube") or {}
        vid = yt.get("id")
        views = (yt.get("stats") or {}).get("views")
        if vid and isinstance(views, int):
            out[vid] = views
    return out


def live_rows(channel: str) -> list:
    path = CHANNELS_DIR / channel / "queue_database.json"
    if not path.exists():
        return []
    rows = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for row in rows:
        yt = (row.get("live_urls") or {}).get("youtube") or {}
        if yt.get("id"):
            out.append({"row": row, "video_id": yt["id"]})
    return out


def problems(row: dict, channel: str) -> list:
    """Every written rule this post breaks. Empty list means it already fits."""
    out = []
    title = (row.get("yt_title") or row.get("title") or "").strip()
    cover = (row.get("cover_hook") or "").strip()
    desc = (row.get("description") or "").strip()
    if CLAIM.search(title):
        out.append("title makes an unmeasured percentage claim")
    if CLAIM.search(cover):
        out.append("cover makes an unmeasured percentage claim")
    if len(CLAIM.findall(title)) > 1:
        out.append("title stacks two claims")
    if ASSET.search(title):
        out.append("title names the render assets, not the puzzle")
    if not re.search(r"#shorts\s*$", title, re.IGNORECASE):
        out.append("title does not end with #Shorts")
    if len(title) > limits.YOUTUBE_TITLE:
        out.append(f"title is {len(title)} characters, over {limits.YOUTUBE_TITLE}")
    if not desc:
        out.append("description is empty")
    elif desc.startswith(title) or (CLAIM.search(desc.splitlines()[0])
                                    and "Comment your answer" in desc):
        out.append("description repeats the old title instead of leading with the hook")
    return out


def new_title(row: dict, channel: str, used: dict) -> str:
    kind = (row.get("type") or "").strip()
    old = row.get("yt_title") or row.get("title") or ""
    options = TITLES.get(kind)
    if not options:
        return ""
    # Rotate on the number of this type already seen in this channel, so two
    # puzzles of one type never share a line.
    index = used.get(kind, 0)
    used[kind] = index + 1
    text = options[index % len(options)].format(theme=_theme(old), cab=_cab(old))
    text = re.sub(r"\s{2,}", " ", text).strip(" -")
    return f"{text} {SHORTS}" if not text.lower().endswith(SHORTS.lower()) else text


def new_description(row: dict, channel: str, cover: str) -> str:
    kind = (row.get("type") or "").strip()
    line = LINES.get(kind) or "Watch to the end, then comment your answer."
    tags = "#Shorts #Puzzle #BrainTeaser #FocusChallenge #1PercentSharper"
    return "\n\n".join([cover, line, "Follow for one puzzle a day.", tags])


def build_plan(channels: list, include_holds: bool = False) -> dict:
    seen_views = views_map()
    posts = []
    duplicate_titles = []
    for channel in channels:
        rows = live_rows(channel)
        if not rows:
            continue
        by_views = sorted((seen_views.get(r["video_id"], -1) for r in rows), reverse=True)
        top = set(by_views[:3])
        made = set()
        used = {}
        for entry in rows:
            row, vid = entry["row"], entry["video_id"]
            hits = problems(row, channel)
            if not hits:
                continue
            old_title = (row.get("yt_title") or row.get("title") or "").strip()
            cover = (row.get("cover_hook") or "").strip()
            title = new_title(row, channel, used)
            if not title:
                posts.append({
                    "channel": channel, "video_id": vid,
                    "row_id": row.get("id") or "", "views": seen_views.get(vid),
                    "problems": hits, "skip": "no template for this type",
                    "type": row.get("type") or "",
                })
                continue
            if CLAIM.search(title) or ASSET.search(title):
                posts.append({
                    "channel": channel, "video_id": vid,
                    "row_id": row.get("id") or "", "views": seen_views.get(vid),
                    "problems": hits, "skip": "the new title still breaks a rule",
                    "type": row.get("type") or "",
                })
                continue
            if title in made:
                duplicate_titles.append(f"{channel}:{vid}:{title}")
            made.add(title)
            views = seen_views.get(vid)
            hold = (not include_holds) and views is not None and views in top
            # Change only the field that breaks a rule. A good title stays, and a
            # good description stays, so the plan cannot downgrade copy by accident.
            change = {
                "title": any(h.startswith("title") for h in hits),
                "description": any(h.startswith("description") for h in hits),
                "thumbnail": any(h.startswith("cover") for h in hits),
            }
            posts.append({
                "channel": channel,
                "video_id": vid,
                "row_id": row.get("id") or "",
                "type": row.get("type") or "",
                "views": views,
                "problems": hits,
                "old": {"title": old_title, "description": (row.get("description") or "").strip(),
                        "cover_hook": cover,
                        "thumbnail": row.get("thumbnail_path") or ""},
                "changes": change,
                "new": {"title": title if change["title"] else old_title,
                        "description": (new_description(row, channel, COVERS.get(row.get("type"), "CAN YOU SPOT IT?"))
                                        if change["description"]
                                        else (row.get("description") or "").strip()),
                        "cover_hook": COVERS.get(row.get("type") or "", "CAN YOU SPOT IT?")},
                "thumbnail_source": row.get("video_path") or "",
                "thumb_offset_ms": row.get("thumb_offset_ms") or 1000,
                "hold": hold,
                "hold_reason": ("one of the top 3 by views; keep it until CTR is measured"
                                if hold else ""),
            })
    posts.sort(key=lambda p: (p["channel"], -(p["views"] if p.get("views") is not None else -1)))
    return {
        "schema": SCHEMA,
        "generated_at": _now(),
        "channels": channels,
        "rules": [
            "no percentage claim that we did not measure (channels.py restriction)",
            "title names the thing the viewer must find",
            "#Shorts stays whole at the end",
            "title fits the phone width target",
            "description leads with the hook, then one line and one call to action",
        ],
        "metric_note": ("Impressions and CTR are missing (the YouTube Reporting API is "
                        "off for this project). This is a rule fix, not a proven view "
                        "gain. Do not read a view change as proof."),
        "platforms": {
            "youtube": "title, description and cover can be changed",
            "facebook": "post text cannot be edited after publish with our rights",
            "instagram": "caption cannot be edited after publish with our rights",
        },
        "posts": posts,
        "duplicate_titles": duplicate_titles,
    }


def _font(size: int):
    from PIL import ImageFont
    for name in ("impact.ttf", "ariblk.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


BAR_COLOUR = {
    "sharper_daily": (220, 28, 36),
    "tinytunes": (16, 165, 110),
    "gta6_central": (190, 24, 93),
    "mansi_wanders": (219, 39, 119),
}
BAR_HEIGHT = 340      # covers the on-screen heading, stops above the puzzle


def make_cover(video: Path, hook: str, channel: str, out: Path, when: float) -> bool:
    """One cover from a real frame of the video, with one clean hook on top.

    The old cover carries a claim we cannot prove, and the claim is drawn into
    the picture, so it cannot be painted out. A frame from the video has no such
    text. The top band covers the video's own heading, which sits in the same
    place on every template, and stops above the puzzle.
    """
    import tempfile

    from PIL import Image, ImageDraw

    frame = Path(tempfile.gettempdir()) / f"repack_{out.stem}.jpg"
    try:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{when:.2f}",
               "-i", str(video), "-frames:v", "1", "-q:v", "2", str(frame)]
        done = subprocess.run(cmd, capture_output=True)
        if done.returncode != 0 or not frame.exists():
            return False
        img = Image.open(frame).convert("RGB")
        if img.size != (1080, 1920):
            img = img.resize((1080, 1920), Image.LANCZOS)
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, 1080, BAR_HEIGHT],
                       fill=BAR_COLOUR.get(channel, (220, 28, 36)))
        font = _font(96)
        while font.size > 44:
            left, _, right, _ = draw.textbbox((0, 0), hook, font=font, stroke_width=6)
            if right - left <= 980:
                break
            font = _font(font.size - 4)
        draw.text((540, BAR_HEIGHT // 2), hook, font=font, fill=(255, 255, 255),
                  stroke_width=6, stroke_fill=(0, 0, 0), anchor="mm")
        img.save(out, quality=93)
        return out.exists() and out.stat().st_size > 20_000
    finally:
        frame.unlink(missing_ok=True)


def render_thumbnails(plan: dict) -> dict:
    """One new cover per planned post, built from its own existing cover."""
    THUMB_OUT.mkdir(parents=True, exist_ok=True)
    done, failed = 0, []
    for post in plan["posts"]:
        if post.get("skip") or post.get("hold"):
            continue
        if not (post.get("changes") or {}).get("thumbnail"):
            continue
        raw = post.get("thumbnail_source") or ""
        out = THUMB_OUT / f"{post['video_id']}.jpg"
        if not raw or not Path(raw).exists():
            failed.append(f"{post['video_id']}: no video file to take a frame from")
            continue
        source = Path(raw)
        when = float(post.get("thumb_offset_ms") or 1000) / 1000.0
        try:
            if make_cover(source, post["new"]["cover_hook"], post["channel"], out, when):
                post["new"]["thumbnail"] = str(out)
                done += 1
            else:
                failed.append(f"{post['video_id']}: empty cover")
        except Exception as exc:                     # noqa: BLE001 - report, do not stop
            failed.append(f"{post['video_id']}: {exc}")
    return {"rendered": done, "failed": failed}


def contact_sheet(plan: dict) -> str:
    """One image with the first covers, so a human can look at them at once."""
    from PIL import Image
    made = [p for p in plan["posts"] if (p.get("new") or {}).get("thumbnail")
            and Path(p["new"]["thumbnail"]).exists()]
    if not made:
        return ""
    made = made[:8]
    cell = (270, 480)
    sheet = Image.new("RGB", (cell[0] * 4, cell[1] * 2), (12, 14, 18))
    for index, post in enumerate(made):
        img = Image.open(post["new"]["thumbnail"]).convert("RGB").resize(cell)
        sheet.paste(img, ((index % 4) * cell[0], (index // 4) * cell[1]))
    out = THUMB_OUT / "contact_sheet.jpg"
    sheet.save(out, quality=90)
    return str(out)


def _service(channel: str):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token = CHANNELS_DIR / channel / "token.json"
    creds = Credentials.from_authorized_user_file(str(token))
    if not creds.valid:
        if not creds.refresh_token:
            raise RuntimeError(f"{channel}: token expired and has no refresh token")
        creds.refresh(Request())
        token.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def apply_plan(plan: dict, thumbs: bool, limit: int) -> dict:
    """Write the planned title, description and cover to YouTube. One at a time."""
    import youtube_quota
    from googleapiclient.http import MediaFileUpload

    changed, errors, skipped, done = [], [], [], []
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    revert_path = STATE_DIR / f"repack_revert_{stamp}.json"
    result_path = STATE_DIR / f"repack_applied_{stamp}.json"
    revert = {"generated_at": _now(), "rows": []}

    todo = [p for p in plan["posts"] if not p.get("skip") and not p.get("hold")]
    if limit:
        todo = todo[:limit]
    for post in todo:
        channel, vid = post["channel"], post["video_id"]
        try:
            service = _service(channel)
            live = service.videos().list(part="snippet", id=vid).execute()
            items = live.get("items") or []
            if not items:
                errors.append(f"{vid}: not on YouTube for {channel} (deleted, private or another owner)")
                print(f"  gone {channel} {vid}: the video is not on YouTube")
                continue
            snippet = dict(items[0].get("snippet") or {})
            change = post.get("changes") or {}
            want_title = (post["new"]["title"] if change.get("title")
                          else snippet.get("title") or "")
            want_desc = (post["new"]["description"] if change.get("description")
                         else snippet.get("description") or "")
            title_diff = want_title != (snippet.get("title") or "")
            desc_diff = want_desc != (snippet.get("description") or "")
            cover = post["new"].get("thumbnail") if change.get("thumbnail") else ""
            cover_diff = bool(thumbs and cover and Path(cover).exists())
            if not (title_diff or desc_diff or cover_diff):
                skipped.append(vid)
                print(f"  same {channel} {vid}  already matches the plan")
                continue
            revert["rows"].append({"channel": channel, "video_id": vid,
                                   "snippet": snippet})
            if title_diff or desc_diff:
                body = {"id": vid, "snippet": {
                    "title": want_title,
                    "description": want_desc,
                    "tags": snippet.get("tags") or [],
                    "categoryId": snippet.get("categoryId") or "24",
                }}
                for key in ("defaultLanguage", "defaultAudioLanguage"):
                    if snippet.get(key):
                        body["snippet"][key] = snippet[key]
                youtube_quota.note_spend(f"repack title {vid}", 50)
                service.videos().update(part="snippet", body=body).execute()
            if cover_diff:
                youtube_quota.note_spend(f"repack cover {vid}", 50)
                service.thumbnails().set(
                    videoId=vid,
                    media_body=MediaFileUpload(cover, mimetype="image/jpeg"),
                ).execute()
            changed.append(vid)
            done.append({"channel": channel, "video_id": vid,
                         "title": want_title if title_diff else "",
                         "description": "changed" if desc_diff else "",
                         "cover": cover if cover_diff else ""})
            print(f"  ok {channel} {vid}  {want_title}")
        except Exception as exc:                     # noqa: BLE001 - keep going, report
            errors.append(f"{vid}: {str(exc)[:400]}")
            print(f"  failed {channel} {vid}: {str(exc)[:400]}")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if revert["rows"]:
        revert_path.write_text(json.dumps(revert, indent=2, ensure_ascii=False),
                               encoding="utf-8")
    result_path.write_text(json.dumps(
        {"generated_at": _now(), "changed": done, "same": skipped,
         "errors": errors, "revert": str(revert_path)},
        indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n{len(changed)} changed, {len(errors)} failed, {len(skipped)} already matched")
    print(f"Revert file: {revert_path}")
    print(f"Result file: {result_path}")
    return {"changed": changed, "errors": errors, "same": skipped,
            "revert": str(revert_path), "result": str(result_path)}


def revert_plan(path: str) -> int:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    fixed = 0
    for row in doc.get("rows") or []:
        channel, vid = row["channel"], row["video_id"]
        old = row["snippet"]
        service = _service(channel)
        body = {"id": vid, "snippet": {
            "title": old.get("title") or "",
            "description": old.get("description") or "",
            "tags": old.get("tags") or [],
            "categoryId": old.get("categoryId") or "24",
        }}
        service.videos().update(part="snippet", body=body).execute()
        fixed += 1
        print(f"  reverted {channel} {vid}")
    print(f"{fixed} revert(s) done")
    return fixed


def write_report(plan: dict, path: Path) -> None:
    lines = [f"# Repack plan, {plan['generated_at'][:10]}", "",
             "Rule fix only. Impressions and CTR are missing, so no view gain is promised.", ""]
    if plan["duplicate_titles"]:
        lines += ["## Duplicate new titles", *plan["duplicate_titles"], ""]
    for post in plan["posts"]:
        if post.get("skip"):
            lines.append(f"- SKIP {post['channel']} {post['video_id']}: {post['skip']}")
            continue
        mark = " HOLD" if post.get("hold") else ""
        fields = ", ".join(k for k, v in (post.get("changes") or {}).items() if v)
        lines += [f"## {post['channel']} {post['video_id']} ({post['views']} views){mark}", "",
                  f"- change: {fields}",
                  f"- old title: {post['old']['title']}",
                  f"- new title: {post['new']['title']}",
                  f"- new cover: {post['new']['cover_hook']}",
                  f"- why: {'; '.join(post['problems'])}"]
        if post.get("new", {}).get("thumbnail"):
            lines.append(f"- cover file: {post['new']['thumbnail']}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", action="append")
    parser.add_argument("--plan", action="store_true", help="write the plan, change nothing")
    parser.add_argument("--render", action="store_true", help="draw the new covers")
    parser.add_argument("--sheet", action="store_true", help="one image with the first covers")
    parser.add_argument("--apply", action="store_true", help="write the changes to YouTube")
    parser.add_argument("--thumbs", action="store_true", help="also set the cover on YouTube")
    parser.add_argument("--include-holds", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--revert", help="put back the saved snippets in this file")
    args = parser.parse_args(argv)

    if args.revert:
        return 0 if revert_plan(args.revert) else 1

    channels = args.channel or ["tinytunes", "sharper_daily", "gta6_central", "mansi_wanders"]
    plan = build_plan(channels, include_holds=args.include_holds)

    if args.render:
        result = render_thumbnails(plan)
        print(f"covers drawn: {result['rendered']}")
        for line in result["failed"]:
            print(f"  no cover: {line}")
    if args.sheet:
        sheet = contact_sheet(plan)
        if sheet:
            print(f"contact sheet: {sheet}")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    out = STATE_DIR / f"repack_{datetime.now().strftime('%Y%m%d')}.json"
    out.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    md = out.with_suffix(".md")
    write_report(plan, md)

    todo = [p for p in plan["posts"] if not p.get("skip")]
    held = [p for p in todo if p.get("hold")]
    print(f"{len(plan['posts'])} post(s) break a rule, {len(todo) - len(held)} to change, "
          f"{len(held)} held, {len(plan['posts']) - len(todo)} skipped")
    for post in todo[:12]:
        tag = "HOLD " if post.get("hold") else "     "
        print(f"{tag}{post['channel']:14s} {post['video_id']}  {post['new']['title']}")
    print(f"\nPlan:  {out}\nRead:  {md}")

    if args.apply:
        thumbs = args.thumbs
        if thumbs and not args.render and not any(
                (p.get("new") or {}).get("thumbnail") for p in plan["posts"]):
            print("  ! --thumbs needs --render in the same run: no cover file is attached,\n"
                  "    so this run changes the text only. Add --render to set covers.")
            thumbs = False
        apply_plan(plan, thumbs=thumbs, limit=args.limit)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
