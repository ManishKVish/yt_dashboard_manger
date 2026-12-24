#!/usr/bin/env python3
"""
yt_analytics.py — make the channel measurable.

There was no analytics code in this project: every content decision so far (hook
wording, 11.5s vs 20s, meme SFX, posting at noon) is unmeasured.

Scope: needs https://www.googleapis.com/auth/yt-analytics.readonly.
      reauth_youtube.py now requests it, so each channel needs one re-consent
      (python reauth_youtube.py <channel>). Until then this fails with a message
      naming that command.

Usage
  python yt_analytics.py                  # all channels with tokens
  python yt_analytics.py --channel gta6_central
  python yt_analytics.py --report         # best/worst from the cached file
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
ANALYTICS_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"

CORE_METRICS = (
    "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
    "likes,comments,shares,subscribersGained"
)
# Thumbnail impressions and CTR are NOT here on purpose: the query API answers
# 400 "query is not supported" for every reach shape. Reach is bulk-only, so
# yt_reach.py writes those two fields into analytics.json from the Reporting API.
METRICS = CORE_METRICS
BATCH = 40
RETENTION_TOP = 10          # videos to pull a retention curve for, by views
RETENTION_POINTS = (0.01, 0.25, 0.50, 0.75, 0.99)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _queue(ch: str) -> list:
    path = CHANNELS_DIR / ch / "queue_database.json"
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def live_video_ids(ch: str) -> list:
    ids = []
    for item in _queue(ch):
        yt = (item.get("live_urls") or {}).get("youtube") or {}
        vid = yt.get("id") if isinstance(yt, dict) else None
        if vid and vid not in ids:
            ids.append(vid)
    return ids


def _credentials(ch: str):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token_file = CHANNELS_DIR / ch / "token.json"
    if not token_file.exists():
        raise FileNotFoundError(f"no token.json for {ch}")
    creds = Credentials.from_authorized_user_file(str(token_file))
    if not creds.valid:
        if not creds.refresh_token:
            raise RuntimeError(f"{ch}: token expired and has no refresh_token")
        creds.refresh(Request())
        token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


def fetch(ch: str, days: int = 28) -> dict:
    from googleapiclient.discovery import build

    creds = _credentials(ch)
    if creds.scopes and ANALYTICS_SCOPE not in creds.scopes:
        raise PermissionError(
            f"{ch}: token lacks yt-analytics.readonly. Run: python reauth_youtube.py {ch}"
        )

    ids = live_video_ids(ch)
    if not ids:
        old = _read_existing(ch)
        # Keep what the reach and Meta steps wrote: this path writes a file too.
        kept = {k: old[k] for k in ("reach", "meta") if old.get(k)}
        return {"channel": ch, "fetched_at": _now(), "videos": {}, **kept,
                "note": "no live YouTube ids"}

    service = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
    start = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    end = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    videos: dict[str, dict] = {}
    for i in range(0, len(ids), BATCH):
        query = dict(
            ids="channel==MINE",
            startDate=start,
            endDate=end,
            dimensions="video",
            filters="video==" + ",".join(ids[i:i + BATCH]),
            maxResults=200,
            sort="-views",
        )
        resp = service.reports().query(metrics=METRICS, **query).execute()
        headers = [h.get("name") for h in (resp.get("columnHeaders") or [])]
        for row in resp.get("rows") or []:
            record = dict(zip(headers, row))
            vid = record.pop("video", None)
            if vid:
                videos[vid] = record

    result = {"channel": ch, "fetched_at": _now(), "window_days": days, "videos": videos}
    # Keep what yt_reach.py wrote: a refresh of view metrics must not wipe reach.
    merge_reach(result, _read_existing(ch))

    # Retention curve for the best-watched videos: five points per video.
    by_views = sorted(videos.items(), key=lambda kv: -float(kv[1].get("views") or 0))
    curves: dict[str, dict] = {}
    for vid, _rec in by_views[:RETENTION_TOP]:
        curve = retention(service, vid, start, end)
        if curve:
            curves[vid] = curve
    if curves:
        result["retention"] = curves
    return result


def retention(service, video_id: str, start: str, end: str) -> dict:
    """Sampled audience retention for one video. Returns {} when it is not available."""
    base = dict(
        ids="channel==MINE",
        startDate=start,
        endDate=end,
        dimensions="elapsedVideoTimeRatio",
        filters=f"video=={video_id}",
    )
    rows = []
    for metrics in ("audienceWatchRatio,relativeRetentionPerformance", "audienceWatchRatio"):
        try:
            resp = service.reports().query(metrics=metrics, **base).execute()
            rows = resp.get("rows") or []
            if rows:
                break
        except Exception:
            rows = []
    if not rows:
        return {}
    pts = []
    for ratio in RETENTION_POINTS:
        nearest = min(rows, key=lambda r: abs(float(r[0]) - ratio))
        pts.append({"at": round(float(nearest[0]), 2),
                    "watch_ratio": round(float(nearest[1]), 4)})
    return {"points": pts}


REACH_FIELDS = ("videoThumbnailImpressions", "videoThumbnailImpressionsClickRate")


def merge_reach(result: dict, old: dict) -> dict:
    """Carry reach fields and the Meta section from the previous file into a fresh
    result, so a views refresh never drops numbers another script wrote."""
    videos = result.setdefault("videos", {})
    for vid, rec in (old.get("videos") or {}).items():
        keep = {k: rec[k] for k in REACH_FIELDS if k in rec}
        if not keep:
            continue
        if vid in videos:
            videos[vid].update(keep)
        else:  # reach without a view row still belongs in the file
            videos[vid] = keep
    for section in ("reach", "meta"):
        if old.get(section):
            result[section] = old[section]
    return result


def _read_existing(ch: str) -> dict:
    path = CHANNELS_DIR / ch / "analytics.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save(result: dict) -> Path:
    path = CHANNELS_DIR / result["channel"] / "analytics.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def report(ch: str, top: int = 5) -> None:
    path = CHANNELS_DIR / ch / "analytics.json"
    if not path.exists():
        print(f"{ch}: no analytics.json yet — run without --report first")
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    videos = data.get("videos") or {}
    if not videos:
        print(f"{ch}: analytics.json holds no rows")
        return

    titles = {}
    for item in _queue(ch):
        yt = (item.get("live_urls") or {}).get("youtube") or {}
        if isinstance(yt, dict) and yt.get("id"):
            titles[yt["id"]] = item.get("yt_title") or item.get("title") or ""

    def line(vid, rec):
        return (f"{float(rec.get('averageViewPercentage') or 0):8.1f}% "
                f"{int(rec.get('views') or 0):8d} "
                f"{float(rec.get('averageViewDuration') or 0):7.1f}  "
                f"{(titles.get(vid) or vid)[:52]}")

    rows = sorted(videos.items(),
                  key=lambda kv: float(kv[1].get("averageViewPercentage") or 0), reverse=True)
    print(f"\n{ch}  (window {data.get('window_days', '?')}d, fetched {data.get('fetched_at', '?')})")
    print(f"{'retention':>9} {'views':>8} {'avg s':>7}  video")
    for vid, rec in rows[:top]:
        print(line(vid, rec))
    if len(rows) > top * 2:
        print("  ...")
        for vid, rec in rows[-top:]:
            print(line(vid, rec))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="YouTube Analytics ingest")
    ap.add_argument("--channel")
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args(argv)

    channels = [args.channel] if args.channel else [
        p.name for p in sorted(CHANNELS_DIR.iterdir())
        if p.is_dir() and not p.name.startswith("_") and (p / "token.json").exists()
    ]

    if args.report:
        for ch in channels:
            report(ch)
        return 0

    failures = 0
    for ch in channels:
        try:
            result = fetch(ch, args.days)
            print(f"{ch:16s} {len(result['videos'])} video row(s) -> {save(result).name}")
        except PermissionError as e:
            print(f"{ch:16s} SCOPE: {e}")
            failures += 1
        except Exception as e:
            print(f"{ch:16s} ERROR: {str(e)[:200]}")
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
