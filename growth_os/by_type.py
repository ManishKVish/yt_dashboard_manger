"""by_type.py -- group our own posts by content type and print the real numbers.

This is the small weekly read. It joins three files that already exist:

  records/post_archive.json          what we posted and its stored views
  channels/<ch>/queue_database.json  the content type and the live video id
  channels/<ch>/analytics.json       retention, when a fetch has run

Rules that matter:
  - A missing view number is counted as unknown. It is never printed as 0.
  - A "hit" is 100 views or more. This is a label, not a proof.
  - Retention is shown beside views because it is the one number that says
    whether people watched. Do not read it as a cause; the sample is small.

Usage
  python -m growth_os.by_type
  python -m growth_os.by_type --channel sharper_daily
  python -m growth_os.by_type --json
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CHANNELS_DIR = BASE / "channels"
ARCHIVE = BASE / "records" / "post_archive.json"
HIT = 100          # views at or above this count are called a hit
UNKNOWN = "(no type)"


def _load(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def load_archive(path: Path | None = None) -> dict:
    data = _load(path or ARCHIVE) or {}
    if isinstance(data, dict) and isinstance(data.get("posts"), dict):
        return data["posts"]
    if isinstance(data, list):
        return {str(i): p for i, p in enumerate(data)}
    return {}


def load_queues(root: Path | None = None) -> dict:
    root = Path(root or BASE)
    out = {}
    for folder in sorted((root / "channels").glob("*")):
        queue = _load(folder / "queue_database.json")
        if queue is None:
            continue
        rows = queue if isinstance(queue, list) else (queue.get("items") or [])
        if isinstance(rows, list):
            out[folder.name] = rows
    return out


def load_analytics(root: Path | None = None) -> dict:
    root = Path(root or BASE)
    out = {}
    for folder in sorted((root / "channels").glob("*")):
        data = _load(folder / "analytics.json")
        if isinstance(data, dict):
            out[folder.name] = data
    return out


def yt_view(post: dict):
    """Views for this post, or None when no number is stored."""
    yt = (post.get("platforms") or {}).get("youtube") or {}
    views = (yt.get("stats") or {}).get("views")
    return views if isinstance(views, int) else None


def live_id(row: dict):
    yt = (row.get("live_urls") or {}).get("youtube") or {}
    return yt.get("id") if isinstance(yt, dict) else None


def summarise(posts: dict, queues: dict, analytics: dict | None = None) -> dict:
    analytics = analytics or {}
    type_of = {}
    id_of = {}
    for channel, rows in queues.items():
        for row in rows:
            rid = row.get("id")
            if rid:
                type_of[(channel, rid)] = row.get("type") or UNKNOWN
                vid = live_id(row)
                if vid:
                    id_of[(channel, rid)] = vid

    report: dict = {"channels": {}}
    skipped = 0
    for key, post in posts.items():
        channel = post.get("channel")
        if not channel or channel in {"unknown", "UNKNOWN"}:
            skipped += 1      # a legacy row: counted, never mixed into a channel
            continue
        rid = post.get("id") or key.split(":")[-1]
        ctype = type_of.get((channel, rid)) or post.get("type") or UNKNOWN
        block = report["channels"].setdefault(
            channel, {"posts": 0, "measured": 0, "unknown": 0, "views": 0, "types": {}}
        )
        tblock = block["types"].setdefault(
            ctype, {"posts": 0, "measured": 0, "unknown": 0, "views": 0,
                    "hits": 0, "best": None, "retention": []}
        )
        block["posts"] += 1
        tblock["posts"] += 1
        views = yt_view(post)
        if views is None:
            block["unknown"] += 1
            tblock["unknown"] += 1
        else:
            block["measured"] += 1
            block["views"] += views
            tblock["measured"] += 1
            tblock["views"] += views
            if views >= HIT:
                tblock["hits"] += 1
            if not tblock["best"] or views > tblock["best"]["views"]:
                tblock["best"] = {"id": rid, "views": views,
                                  "title": (post.get("title") or "")[:70]}
            vid = id_of.get((channel, rid))
            metrics = ((analytics.get(channel) or {}).get("videos") or {}).get(vid or "")
            pct = (metrics or {}).get("averageViewPercentage")
            if isinstance(pct, (int, float)) and pct > 0:
                tblock["retention"].append(round(float(pct), 1))

    out = {"hit_views": HIT, "posts_without_channel": skipped, "channels": {}}
    for channel, block in report["channels"].items():
        total = block["views"]
        types = {}
        for ctype, tblock in block["types"].items():
            measured = tblock["measured"]
            types[ctype] = {
                "posts": tblock["posts"],
                "measured": measured,
                "unknown": tblock["unknown"],
                "views": tblock["views"],
                "max": tblock["best"]["views"] if tblock["best"] else None,
                "median": _median_of(posts, queues, channel, ctype),
                "hits": tblock["hits"],
                "share": round(tblock["views"] / total, 3) if total else None,
                "retention_n": len(tblock["retention"]),
                "retention_median": (round(statistics.median(tblock["retention"]), 1)
                                     if tblock["retention"] else None),
                "best": tblock["best"],
            }
            # median over every stored number, not only the best one
        out["channels"][channel] = {
            "posts": block["posts"],
            "measured": block["measured"],
            "unknown": block["unknown"],
            "views": block["views"],
            "types": dict(sorted(types.items(),
                                 key=lambda kv: (kv[1]["max"] or -1), reverse=True)),
        }
    return out


def _median_of(posts: dict, queues: dict, channel: str, ctype: str):
    type_of = {}
    for ch, rows in queues.items():
        for row in rows:
            if row.get("id"):
                type_of[(ch, row["id"])] = row.get("type") or UNKNOWN
    values = []
    for key, post in posts.items():
        if post.get("channel") != channel:
            continue
        rid = post.get("id") or key.split(":")[-1]
        row_type = type_of.get((channel, rid)) or post.get("type") or UNKNOWN
        if row_type != ctype:
            continue
        views = yt_view(post)
        if views is not None:
            values.append(views)
    return statistics.median(values) if values else None


def show(report: dict) -> None:
    print(f"A hit = {report['hit_views']} views or more. "
          f"A dash means no number is stored. Unknown rows are counted, not set to 0.")
    if report.get("posts_without_channel"):
        print(f"{report['posts_without_channel']} legacy rows carry no channel "
              f"and are left out.")
    for channel, block in report["channels"].items():
        print()
        print(f"{channel}: {block['posts']} posts, {block['measured']} with a number, "
              f"{block['unknown']} unknown, {block['views']} views")
        print(f"  {'type':28} {'n':>3} {'unk':>4} {'med':>5} {'max':>5} {'hits':>4} "
              f"{'share':>6} {'ret%':>5} {'ret n':>5}")
        for ctype, t in block["types"].items():
            med = "-" if t["median"] is None else f"{t['median']:g}"
            mx = "-" if t["max"] is None else str(t["max"])
            share = "-" if t["share"] is None else f"{t['share'] * 100:.0f}%"
            ret = "-" if t["retention_median"] is None else f"{t['retention_median']:g}"
            print(f"  {ctype[:28]:28} {t['posts']:3} {t['unknown']:4} {med:>5} {mx:>5} "
                  f"{t['hits']:4} {share:>6} {ret:>5} {t['retention_n']:5}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Views grouped by content type.")
    parser.add_argument("--channel", help="one channel only")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args()

    report = summarise(load_archive(), load_queues(), load_analytics())
    if args.channel:
        report["channels"] = {k: v for k, v in report["channels"].items() if k == args.channel}
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        show(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
