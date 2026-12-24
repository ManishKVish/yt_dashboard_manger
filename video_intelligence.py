#!/usr/bin/env python3
"""video_intelligence.py - read-only analysis of published videos, per channel.

What this file does
-------------------
It reads the files the pipeline already writes and turns them into one
report per channel:

  records/post_archive.json          every post, its platform ids, YouTube stats
  channels/<channel>/analytics.json  YouTube numbers: views, watch time, retention
  platform_targets.json              which platforms each channel uses
  channels/<channel>/token.json      which YouTube rights the login has

It never calls an API. It never uploads. It never writes a queue or a setting.
The report is built from local files only, so it costs nothing and it cannot
change anything.

The first block is one tape: one row per channel, the biggest gap, and the
changes to make in the next video. Use those lines in the pipeline, then
post, then come back and read the same table again.

What it cannot do
-----------------
Instagram and Facebook numbers are missing, because the app does not have the
Meta rights for insights yet. The report says "no data - right missing" for
those. It never shows a zero where the truth is "not measured".

YouTube impressions and CTR are also missing: the Reporting API is off for the
Google project. The report says so instead of guessing.

No AI is used here. Every finding is a fixed rule with the numbers beside it,
so you can check the rule by hand. A finding on fewer than five videos is
marked "low confidence".

Usage
  python video_intelligence.py                     # all channels, short table
  python video_intelligence.py --channel tinytunes
  python video_intelligence.py --json              # full report as JSON
  python video_intelligence.py --permissions       # the rights each platform needs
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
ARCHIVE = BASE_DIR / "records" / "post_archive.json"
TARGETS = BASE_DIR / "platform_targets.json"

CHANNEL_NAMES = {
    "tinytunes": "Tiny Tunes World",
    "sharper_daily": "1% Sharper Every Day",
    "gta6_central": "GTA 6 Central",
    "mansi_wanders": "Mansi Wanders",
}

# A finding from fewer videos than this is shown, but marked low confidence.
MIN_SAMPLE = 5
# A format needs this many videos before it can win or lose a comparison.
MIN_FORMAT = 3

# What each platform needs before its numbers are real. These names match the
# code: channel_hub_web.META_BASE_SCOPES / META_EXTRA_SCOPES and YOUTUBE_SCOPES.
PLATFORM_RIGHTS = {
    "youtube": {
        "label": "YouTube",
        "rights": [
            ("youtube.upload", "Post the video."),
            ("youtube.readonly", "Read the channel and its uploads."),
            ("yt-analytics.readonly", "Read views, watch time and retention."),
            ("youtube.force-ssl", "Set a thumbnail and write the first comment."),
        ],
        "also": "Enable the YouTube Reporting API in Google Cloud project "
                "284338235866. Without it there are no impressions and no CTR.",
    },
    "facebook": {
        "label": "Facebook Page",
        "rights": [
            ("pages_show_list", "Find the Page that belongs to the account."),
            ("pages_read_engagement", "Read the Page and its posts."),
            ("pages_manage_posts", "Post a Reel to the Page."),
            ("read_insights", "Read Page views, reach and plays."),
            ("pages_read_user_content", "Read the comments on a post."),
            ("pages_manage_engagement", "Write a comment or a reply."),
        ],
        "also": "Each right must be added to the app's Use cases first, or "
                "Facebook stops the whole login with 'Invalid Scopes'.",
    },
    "instagram": {
        "label": "Instagram",
        "rights": [
            ("instagram_basic", "Find the Instagram account of the Page."),
            ("instagram_content_publish", "Post a Reel."),
            ("instagram_manage_comments", "Read and write comments."),
            ("instagram_manage_insights", "Read plays, reach, saves and shares."),
        ],
        "also": "The Instagram account must be a Professional account and must "
                "be linked to the Facebook Page.",
    },
    "telegram": {
        "label": "Telegram",
        "rights": [
            ("bot token", "Post to the channel with the bot."),
        ],
        "also": "Telegram has no view or retention API for a bot, so this "
                "channel stays unmeasured here.",
    },
}

PLATFORM_TITLES = {"youtube": "YouTube", "instagram": "Instagram",
                   "facebook": "Facebook", "telegram": "Telegram"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return default


def channels_on_disk() -> list:
    return [p.name for p in sorted(CHANNELS_DIR.iterdir())
            if p.is_dir() and not p.name.startswith("_")
            and (p / "queue_database.json").exists()]


def platform_targets() -> dict:
    data = _read_json(TARGETS, {})
    return data.get("channels") or {}


def archive_posts(channel: str = None) -> list:
    data = _read_json(ARCHIVE, {})
    posts = data.get("posts") if isinstance(data, dict) else data
    if isinstance(posts, dict):
        posts = list(posts.values())
    posts = posts or []
    if channel:
        posts = [p for p in posts if p.get("channel") == channel]
    return posts


def yt_scopes(channel: str) -> list:
    """The short names of the YouTube rights in this channel's token."""
    tok = _read_json(CHANNELS_DIR / channel / "token.json", {})
    raw = tok.get("scopes") or []
    return [str(s).rsplit("/", 1)[-1] for s in raw]


def format_key(channel: str, post_id: str) -> str:
    """pov_view_01 -> pov_view. The id prefix is the closest thing to a format.

    The channel prefix is removed first, so every channel uses the same words
    for the same kind of video.
    """
    name = (post_id or "").strip()
    if channel and name.startswith(channel + "_"):
        name = name[len(channel) + 1:]
    m = re.match(r"^(.*?)[_-]?\d+$", name)
    return (m.group(1) if m else name) or "unknown"


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _median(values):
    vals = [v for v in values if v is not None]
    return statistics.median(vals) if vals else None


def _round(value, digits=1):
    return None if value is None else round(float(value), digits)


def _post_date(post: dict) -> str:
    raw = (post.get("published_at") or post.get("generated_at") or "").strip()
    return raw[:10]


def build_channel(channel: str) -> dict:
    """One channel's report: videos, platform state, formats, findings."""
    analytics = _read_json(CHANNELS_DIR / channel / "analytics.json", {})
    yt_numbers = analytics.get("videos") or {}
    meta_block = analytics.get("meta") or {}
    meta_items = meta_block.get("items") or {}
    retention = analytics.get("retention") or {}
    targets = platform_targets().get(channel) or []

    posts = archive_posts(channel)
    videos = []
    for post in posts:
        plats = post.get("platforms") or {}
        yt_id = ((plats.get("youtube") or {}).get("id") or "").strip()
        stats = (plats.get("youtube") or {}).get("stats") or {}
        numbers = yt_numbers.get(yt_id) or {} if yt_id else {}
        views = _num(numbers.get("views"))
        if views is None:
            views = _num(stats.get("views"))
        measured = bool(numbers)
        entry = {
            "key": post.get("key"),
            "id": post.get("id"),
            "title": (post.get("title") or "").strip(),
            "hook": (post.get("hook") or "").strip(),
            "format": format_key(channel, post.get("id")),
            "status": post.get("status") or "",
            "date": _post_date(post),
            "youtube_id": yt_id,
            "youtube_measured": measured,
            "views": int(views) if views is not None else None,
            "avg_view_duration": _num(numbers.get("averageViewDuration")),
            "avg_view_percent": _num(numbers.get("averageViewPercentage")),
            "likes": _num(numbers.get("likes")),
            "comments": _num(numbers.get("comments")),
            "shares": _num(numbers.get("shares")),
            "subs_gained": _num(numbers.get("subscribersGained")),
            "watched_minutes": _num(numbers.get("estimatedMinutesWatched")),
            "has_retention": bool(retention.get(yt_id)) if yt_id else False,
            "instagram": "measured" if (meta_items.get(yt_id) or {}).get("instagram")
                         else ("posted" if (plats.get("instagram") or {}).get("id")
                               else ""),
            "facebook": "measured" if (meta_items.get(yt_id) or {}).get("facebook")
                        else ("posted" if (plats.get("facebook") or {}).get("id")
                              else ""),
            "telegram": "posted" if (plats.get("telegram") or {}).get("id") else "",
        }
        if views is not None and views < 100:
            entry["sample"] = "small"
        videos.append(entry)

    videos.sort(key=lambda v: (v["date"], v["views"] or 0), reverse=True)
    measured_videos = [v for v in videos if v["youtube_measured"]]

    # Platform state: posted count, measured count, and the honest reason.
    platforms = {}
    for name in ("youtube", "instagram", "facebook", "telegram"):
        posted = 0
        for post in posts:
            if (post.get("platforms") or {}).get(name, {}).get("id"):
                posted += 1
        if name == "youtube":
            measured = len([v for v in videos if v["youtube_measured"]])
            note = ("Watch time and retention are measured. Impressions and CTR "
                    "are not: the Reporting API is off for the project.")
        elif name == "instagram":
            measured = len([v for v in meta_items.values() if v.get("instagram")])
            note = ("No Reel numbers: the app needs instagram_manage_insights."
                    if posted and not measured else "")
        elif name == "facebook":
            measured = len([v for v in meta_items.values() if v.get("facebook")])
            note = ("No Reel numbers: the app needs read_insights."
                    if posted and not measured else "")
        else:
            measured = 0
            note = "Telegram has no read API for a bot."
        platforms[name] = {
            "target": name in targets,
            "posted": posted,
            "measured": measured,
            "state": ("measured" if measured else
                      "posted, no numbers" if posted else
                      "on, nothing posted" if name in targets else "off"),
            "note": note,
        }

    formats = []
    for key in sorted({v["format"] for v in videos}):
        rows = [v for v in videos if v["format"] == key and v["views"] is not None]
        if not rows:
            continue
        measured_rows = [r for r in rows if r["youtube_measured"]]
        views = [r["views"] for r in rows]
        percents = [r["avg_view_percent"] for r in measured_rows
                    if r["avg_view_percent"] is not None]
        formats.append({
            "format": key,
            "videos": len(rows),
            "measured": len(measured_rows),
            "median_views": _median(views),
            "median_view_percent": _round(_median(percents)),
            "small_sample": len(rows) < MIN_FORMAT,
        })
    formats.sort(key=lambda f: (f["median_views"] or 0), reverse=True)
    # One video is not a format. Those ids stay in the video list, not here.
    grouped = [f for f in formats if f["videos"] >= 2]
    hidden = len(formats) - len(grouped)
    formats = grouped

    channel_median = _median([v["views"] for v in videos if v["views"] is not None])
    findings = _findings(channel, videos, measured_videos, platforms, formats,
                         channel_median)
    next_actions = _next_actions(channel, videos, measured_videos, platforms,
                                 formats, channel_median)
    row = _matrix_row(channel, videos, measured_videos, platforms,
                      channel_median)

    return {
        "channel": channel,
        "name": CHANNEL_NAMES.get(channel, channel),
        "targets": targets,
        "video_count": len(videos),
        "measured_count": len(measured_videos),
        "median_views": channel_median,
        "total_views": sum(v["views"] for v in videos if v["views"] is not None),
        "platforms": platforms,
        "formats": formats,
        "formats_hidden": hidden,
        "videos": videos[:40],
        "findings": findings,
        "next_actions": next_actions,
        "matrix_row": row,
    }


def _measured_sum(measured_videos, field):
    """Sum one field over the measured videos. None when nothing is measured."""
    if not measured_videos:
        return None
    return sum(int(v.get(field) or 0) for v in measured_videos)


def _blind_platforms(platforms) -> list:
    """Target platforms that have posts but no numbers."""
    return [PLATFORM_TITLES[n] for n, p in platforms.items()
            if p["target"] and p["posted"] and not p["measured"]]


def _gap_line(measured_videos, platforms) -> str:
    """One short sentence: the biggest gap the numbers show for this channel."""
    blind = _blind_platforms(platforms)
    if not measured_videos:
        if blind:
            return "No numbers yet. Blind on " + ", ".join(blind) + "."
        return "No numbers yet: nothing measured on this channel."
    high_ret = [v for v in measured_videos
                if (v["avg_view_percent"] or 0) >= 60 and (v["views"] or 0) < 50]
    if len(high_ret) >= 3:
        return "Reach: viewers stay, too few arrive. Change the title and the cover."
    early = [v for v in measured_videos if (v["avg_view_percent"] or 100) < 35]
    if len(early) >= 3:
        return "First seconds: viewers leave early. Cut the opening."
    if sum(v["shares"] or 0 for v in measured_videos) == 0:
        return "No shares. Nothing asks for one."
    if blind:
        return "Blind on " + ", ".join(blind) + ": the right is missing."
    return "No clear gap in the numbers yet."


def _matrix_row(channel, videos, measured_videos, platforms, channel_median) -> dict:
    """One row of the tape: this channel in one line."""
    pool = measured_videos or [v for v in videos if v["views"] is not None]
    best = max(pool, key=lambda v: v["views"] or 0) if pool else None
    views = [v["views"] for v in videos if v["views"] is not None]
    return {
        "channel": channel,
        "name": CHANNEL_NAMES.get(channel, channel),
        "videos": len(videos),
        "measured": len(measured_videos),
        "median_views": channel_median,
        "total_views": sum(views) if views else None,
        "best": ({"id": best["youtube_id"], "title": best["title"],
                  "views": best["views"]} if best else None),
        "shares": _measured_sum(measured_videos, "shares"),
        "subs": _measured_sum(measured_videos, "subs_gained"),
        "comments": _measured_sum(measured_videos, "comments"),
        "blind": _blind_platforms(platforms),
        "gap": _gap_line(measured_videos, platforms),
    }


def _next_actions(channel, videos, measured_videos, platforms, formats,
                  channel_median) -> list:
    """Short changes for the next video. Each one shows the numbers behind it."""
    out = []
    n = len(measured_videos)

    high_ret = [v for v in measured_videos
                if (v["avg_view_percent"] or 0) >= 60 and (v["views"] or 0) < 50]
    if len(high_ret) >= 3:
        out.append({
            "level": "action",
            "do": "Change the title, the cover and the posting hour. Do not re-edit these videos.",
            "why": (f"{len(high_ret)} videos keep "
                    f"{_round(_median([v['avg_view_percent'] for v in high_ret]))}% "
                    "of the viewers and still have under 50 views.")})

    early = [v for v in measured_videos if (v["avg_view_percent"] or 100) < 35]
    if len(early) >= 3:
        out.append({
            "level": "warn",
            "do": ("Cut the first 2 seconds. Start on the main action or the main "
                   "sound. Move the words later."),
            "why": (f"{len(early)} videos hold only "
                    f"{_round(_median([v['avg_view_percent'] for v in early]))}% "
                    "of the viewers.")})

    if n >= MIN_SAMPLE and sum(v["shares"] or 0 for v in measured_videos) == 0:
        out.append({
            "level": "warn",
            "do": "Add one clear ask at the end: 'Send this to one friend who needs it.'",
            "why": f"0 shares on {n} measured videos."})

    if n >= 10 and sum(v["subs_gained"] or 0 for v in measured_videos) == 0:
        out.append({
            "level": "warn",
            "do": "End on the next video: show one frame of it and say its name.",
            "why": f"0 subscribers gained on {n} measured videos."})

    if formats and channel_median:
        best = formats[0]
        if (best["videos"] >= MIN_FORMAT and best["median_views"]
                and best["median_views"] >= 3 * channel_median and len(formats) > 1):
            out.append({
                "level": "action",
                "do": (f"Make the next 3 videos in format '{best['format']}'. "
                       "Keep the same hook shape."),
                "why": (f"Median {best['median_views']} views against a channel "
                        f"median of {channel_median}.")})

    if n >= 3:
        out.append({
            "level": "info",
            "do": "Change one thing per video: either the cover or the title.",
            "why": ("CTR is not measured yet, so two changes at once cannot be "
                    "told apart.")})

    blind = _blind_platforms(platforms)
    apps = [name for name in blind if name in ("Instagram", "Facebook")]
    if apps:
        out.append({
            "level": "warn",
            "do": (f"Add the missing app rights for {', '.join(apps)}, then log "
                   "in again."),
            "why": ("Those platforms have posts but no numbers, so no change "
                    "there can be checked.")})
    if "YouTube" in blind:
        out.append({
            "level": "warn",
            "do": ("Run RUN_ANALYTICS_SNAPSHOT.bat (python -m growth_os.analytics "
                   "--snapshot). If YouTube still shows no numbers, log in to "
                   "YouTube again."),
            "why": ("YouTube has posts but no analytics rows for this channel, so "
                    "no change can be checked.")})
    return out


def _finding(channel, level, title, detail, evidence, n) -> dict:
    return {
        "channel": channel,
        "level": level,
        "title": title,
        "detail": detail,
        "evidence": evidence,
        "confidence": "low" if n < MIN_SAMPLE else "medium",
    }


def _findings(channel, videos, measured_videos, platforms, formats,
              channel_median) -> list:
    """Fixed rules. Each one carries the numbers that fired it."""
    out = []
    n = len(measured_videos)

    high_ret = [v for v in measured_videos
                if (v["avg_view_percent"] or 0) >= 60 and (v["views"] or 0) < 50]
    if len(high_ret) >= 3:
        out.append(_finding(
            channel, "action", "People stay, but few people arrive",
            "These videos keep over 60% of the viewers and still have fewer than "
            "50 views. The edit holds attention. The problem is distribution: "
            "title, cover and posting time, not the video itself.",
            {"videos": len(high_ret),
             "avg_view_percent": _round(_median([v["avg_view_percent"] for v in high_ret])),
             "best_views": max(v["views"] or 0 for v in high_ret)},
            len(high_ret)))

    early = [v for v in measured_videos if (v["avg_view_percent"] or 100) < 35]
    if len(early) >= 3:
        out.append(_finding(
            channel, "warn", "Viewers leave in the first seconds",
            "These videos lose most viewers early. Check the first frame and the "
            "first spoken line. Shorten the instruction before the main action.",
            {"videos": len(early),
             "avg_view_percent": _round(_median([v["avg_view_percent"] for v in early]))},
            len(early)))

    if n >= MIN_SAMPLE and sum(v["shares"] or 0 for v in measured_videos) == 0:
        out.append(_finding(
            channel, "warn", "No shares at all",
            "No measured video has a share. A share needs a reason: a result worth "
            "showing a friend, or one clear ask. Nothing here asks for it.",
            {"videos": n, "shares": 0}, n))

    if n >= 10 and sum(v["subs_gained"] or 0 for v in measured_videos) == 0:
        out.append(_finding(
            channel, "warn", "No subscribers gained",
            "No measured video gained a subscriber. The end card asks for a "
            "follow, but the videos do not show a reason to expect the next one.",
            {"videos": n, "subscribers_gained": 0}, n))

    if channel_median and formats:
        best = formats[0]
        if (best["videos"] >= MIN_FORMAT and best["median_views"]
                and best["median_views"] >= 3 * channel_median
                and len(formats) > 1):
            out.append(_finding(
                channel, "action", f"Format '{best['format']}' wins by a wide gap",
                "Its median views are at least three times the channel median. "
                "Test the hook inside this format before you test a new format.",
                {"format": best["format"], "median_views": best["median_views"],
                 "channel_median": channel_median, "videos": best["videos"]},
                best["videos"]))
        else:
            out.append(_finding(
                channel, "info", "No format wins yet",
                ("No format is three times better than the channel median. The "
                 "samples are too small to call a winner. Keep the formats and add "
                 "videos before you cut one.") if formats else
                ("No format has two videos yet, so a fair comparison is not "
                 "possible. The format comes from the post id."),
                {"channel_median": channel_median,
                 "formats": len(formats)},
                0))

    blind = [name for name, p in platforms.items()
             if p["target"] and p["posted"] and not p["measured"]]
    if blind:
        out.append(_finding(
            channel, "warn", "Some platforms are blind",
            "These platforms have posts but no numbers: "
            + ", ".join(PLATFORM_TITLES[b] for b in blind)
            + (". YouTube needs the analytics snapshot. The rest need an app right."
               if "YouTube" in blind else
               ". The fix is an app right, not an edit.")
            + " See the rights list.",
            {"platforms": blind}, 0))
    return out


def build_report(channel: str = None) -> dict:
    chans = [channel] if channel else channels_on_disk()
    chans = [c for c in chans if (CHANNELS_DIR / c).is_dir()]
    reports = [build_channel(c) for c in chans]
    findings = [f for r in reports for f in r["findings"]]
    platforms_tracked = sorted({name for r in reports
                                for name, p in r["platforms"].items()
                                if p["measured"]})
    return {
        "as_of": _now(),
        "read_only": True,
        "videos": sum(r["video_count"] for r in reports),
        "measured_videos": sum(r["measured_count"] for r in reports),
        "platforms_tracked": platforms_tracked,
        "total_views": sum(r["matrix_row"]["total_views"] or 0
                           for r in reports),
        "formats": sum(len(r["formats"]) for r in reports),
        "findings": findings,
        "matrix": [r["matrix_row"] for r in reports],
        "channels": reports,
        "rights": PLATFORM_RIGHTS,
        "rights_state": {c: {"youtube": yt_scopes(c)} for c in chans},
        "limits": [
            "No Instagram or Facebook numbers until the Meta insight rights are added.",
            "No YouTube impressions or CTR until the Reporting API is enabled.",
            "No comment text is stored, so reactions are judged by counts only.",
            "No AI. Every line is a fixed rule with its numbers shown.",
        ],
    }


def print_matrix(report: dict) -> None:
    """The tape: one line per channel."""
    rows = report.get("matrix") or []
    if not rows:
        return

    def cell(value) -> str:
        return "-" if value is None else str(value)

    print("\nAll channels on one tape")
    print(f"  {'channel':16s} {'videos':>6s} {'nums':>5s} {'median':>7s} "
          f"{'best':>6s} {'share':>5s} {'subs':>5s} {'comm':>5s}  gap")
    for r in rows:
        best = (r.get("best") or {}).get("views")
        print(f"  {r['channel']:16s} {r['videos']:6d} {r['measured']:5d} "
              f"{cell(r['median_views']):>7s} {cell(best):>6s} "
              f"{cell(r['shares']):>5s} {cell(r['subs']):>5s} "
              f"{cell(r['comments']):>5s}  {r['gap']}")


def print_report(report: dict) -> None:
    print(f"Video Intelligence (read-only)  {report['as_of']}")
    print(f"  videos {report['videos']} | measured {report['measured_videos']} "
          f"| platforms with numbers: {', '.join(report['platforms_tracked']) or 'none'}")
    print_matrix(report)
    for ch in report["channels"]:
        print(f"\n{ch['name']} ({ch['channel']})  videos {ch['video_count']} "
              f"measured {ch['measured_count']} median views {ch['median_views']}")
        for name, p in ch["platforms"].items():
            if p["target"]:
                print(f"   {PLATFORM_TITLES[name]:10s} posted {p['posted']:3d} "
                      f"measured {p['measured']:3d}  {p['state']}")
        for f in ch["formats"][:6]:
            pct = ("?" if f["median_view_percent"] is None
                   else f"{f['median_view_percent']}%")
            print(f"   format {f['format']:18s} n={f['videos']:2d} "
                  f"median views {f['median_views']} viewed {pct}"
                  f"{'  (small sample)' if f['small_sample'] else ''}")
        if ch.get("formats_hidden"):
            print(f"   ({ch['formats_hidden']} one-video ids hidden from the format table)")
        for f in ch["findings"]:
            print(f"   [{f['level']}/{f['confidence']}] {f['title']}")
        for a in ch.get("next_actions") or []:
            print(f"   next: {a['do']}")
    print("\nLimits:")
    for line in report["limits"]:
        print(f"  - {line}")


def permissions() -> dict:
    return {"rights": PLATFORM_RIGHTS,
            "youtube": {c: yt_scopes(c) for c in channels_on_disk()}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read-only video analysis")
    ap.add_argument("--channel")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--permissions", action="store_true")
    args = ap.parse_args(argv)

    if args.permissions:
        data = permissions()
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    report = build_report(args.channel)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_report(report)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
