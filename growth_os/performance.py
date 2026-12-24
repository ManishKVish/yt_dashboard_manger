#!/usr/bin/env python3
"""growth_os.performance - compare like with like, and say how weak the proof is.

Rules
-----
- Equal age: two posts are compared only inside the same age bucket, because a
  2-day-old post and a 30-day-old post are not the same measurement.
- Minimum sample: fewer than 3 measured posts in a group is not evidence. The
  output says "not enough data", and no winner is named.
- Outlier: a value more than three times the median of its own group is flagged.
  A median led by one video is reported as such, not as a trend.
- Confidence is a plain word: `none`, `low` or `medium`. There is no p-value,
  because these samples are too small for one.

Every recommendation carries its evidence rows and its n. A claim without them
is not printed.

What it writes
--------------
state/performance_<YYYY-MM-DD>.json. It never writes to a queue.

Usage
  python -m growth_os.performance
  python -m growth_os.performance --channel sharper_daily
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import research
except ImportError:                                  # run as a plain script
    import research                                  # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"

SCHEMA = 1
MIN_SAMPLE = 3
OUTLIER_FACTOR = 3.0
METRIC = "views"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def latest_analytics() -> Path | None:
    # Only a full day file counts. The history file holds no readings, and a
    # `--channel` file holds one channel; picking either made every table wrong.
    import re
    pattern = re.compile(r"^analytics_\d{4}-\d{2}-\d{2}\.json$")
    files = sorted(path for path in STATE_DIR.glob("analytics_*.json")
                   if pattern.match(path.name))
    return files[-1] if files else None


def format_of(post: dict) -> tuple:
    """(format, inferred). The archive holds the type on some rows only."""
    return research.format_of(post.get("channel"), post)


def groups(doc: dict, archive: dict) -> dict:
    """{(channel, platform, bucket, format): [row, ...]} for measured rows."""
    posts = archive.get("posts") or {}
    out = defaultdict(list)
    for row in doc.get("readings") or []:
        if row.get("quality") != "ok" or row.get("bucket_hours") is None:
            continue
        post = posts.get(row["key"]) or {}
        fmt, inferred = format_of(post)
        row = dict(row)
        row["format"] = fmt
        row["format_inferred"] = inferred
        row["title"] = post.get("title") or ""
        exp = post.get("experiment") or {}
        row["experiment"] = exp.get("variable") or ""
        row["experiment_arm"] = exp.get("arm") or ""
        out[(row["channel"], row["platform"], row["bucket_hours"], fmt)].append(row)
    return out


def summarise(rows: list) -> dict:
    """n, median, mean, max and the flagged outliers for one group."""
    values = sorted(int(r[METRIC]) for r in rows if r.get(METRIC) is not None)
    if not values:
        return {"n": 0, "median": None, "mean": None, "max": None,
                "outliers": [], "enough": False}
    median = statistics.median(values)
    outliers = [r["key"] for r in rows
                if median > 0 and int(r[METRIC]) > OUTLIER_FACTOR * median]
    total = sum(values) or 1
    top_share = round(values[-1] / total, 2)
    return {
        "n": len(values),
        "median": round(median, 1),
        "mean": round(statistics.mean(values), 1),
        "max": values[-1],
        "outliers": outliers,
        "top_share": top_share,
        "enough": len(values) >= MIN_SAMPLE,
        # When one video holds most of the views in a group, the group is a
        # story about one video, not about the format.
        "led_by_outlier": bool(outliers) and top_share >= 0.5,
    }


def baseline(table: list) -> float | None:
    """The channel median of its own format medians.

    A lead is only a lead when it beats this number by a clear margin. Every
    measured format on tinytunes sat at 1 to 2 views, and naming the highest one
    a winner said more about the arithmetic than about the videos.
    """
    values = [row["median"] for row in table
              if row["enough"] and row["median"] is not None]
    if not values:
        values = [row["median"] for row in table if row["median"] is not None]
    return statistics.median(values) if values else None


def recommend(channel: str, table: list) -> dict:
    """The highest measured format, with its evidence and its sample size."""
    usable = [row for row in table if row["enough"] and row["median"] is not None]
    if not usable:
        return {
            "channel": channel,
            "verdict": "not enough data",
            "format": "",
            "n": max((row["n"] for row in table), default=0),
            "evidence": [],
            "confidence": "none",
            "why": (f"No format has {MIN_SAMPLE} measured posts in the same age "
                    f"bucket, so no winner is named."),
        }
    best = max(usable, key=lambda row: row["median"])
    base = baseline(table)
    ratio = round(best["median"] / base, 2) if base else None
    evidence = [r["key"] for r in best["rows"]]
    confidence = "low"
    if (best["n"] >= 8 and not best["led_by_outlier"]
            and ratio is not None and ratio >= 2):
        confidence = "medium"
    # A median led by one video is a story about that video, not the format.
    # It must not be promoted to the next-video plan (feedback.py checks this).
    if best["led_by_outlier"]:
        confidence = "none"

    stands_out = bool(best["median"]) and ratio is not None and ratio >= 1.5
    verdict = "test this format again" if stands_out else "no format stands out"
    why = (f"{best['n']} posts of this format in the {best['bucket_hours']} h "
           f"bucket, median {best['median']} {METRIC}")
    if base is not None:
        why += f"; the channel median of its formats is {round(base, 1)}"
    why += "."
    if not stands_out:
        why += " The difference is too small to act on."
    else:
        why += " Sample is small, so this is a lead, not a proof."
    if best["led_by_outlier"]:
        why += (f" One video holds {int(best['top_share'] * 100)}% of the "
                f"views in this group, so it is not promoted yet.")
    return {
        "channel": channel,
        "verdict": verdict,
        "format": best["format"],
        "platform": best["platform"],
        "bucket_hours": best["bucket_hours"],
        "n": best["n"],
        "median": best["median"],
        "channel_median": round(base, 1) if base is not None else None,
        "ratio": ratio,
        "evidence": evidence,
        "confidence": confidence if stands_out else "none",
        "why": why,
    }


def build(doc: dict, archive: dict, channels: list[str] | None = None) -> dict:
    """The experiment table and one recommendation per channel."""
    grouped = groups(doc, archive)
    wanted = channels or sorted({key[0] for key in grouped})
    tables = {}
    for channel in wanted:
        rows = []
        for (ch, platform, bucket, fmt), group in grouped.items():
            if ch != channel:
                continue
            summary = summarise(group)
            rows.append({
                "channel": ch, "platform": platform, "bucket_hours": bucket,
                "format": fmt, **{k: summary[k] for k in
                                  ("n", "median", "mean", "max", "outliers",
                                   "top_share", "enough", "led_by_outlier")},
                "rows": sorted(group, key=lambda r: -(r.get(METRIC) or 0)),
            })
        rows.sort(key=lambda row: (-(row["median"] or 0), -row["n"]))
        tables[channel] = rows

    # One test variable per new post (cover_hook OR title). Compare the same
    # variable on YouTube and Instagram, so the view gap has a cause, not a guess.
    experiments = {}
    for channel in wanted:
        rows_all = [r for tbl in tables[channel] for r in tbl["rows"]]
        arms = []
        for variable in ("cover_hook", "title"):
            per_platform = {}
            for platform in ("youtube", "instagram", "facebook"):
                values = sorted(int(r[METRIC]) for r in rows_all
                                if r.get("experiment") == variable
                                and r.get("platform") == platform
                                and r.get(METRIC) is not None)
                if values:
                    per_platform[platform] = {
                        "n": len(values),
                        "median": round(statistics.median(values), 1),
                    }
            if per_platform:
                arms.append({"variable": variable, "platforms": per_platform})
        experiments[channel] = arms

    return {
        "schema": SCHEMA,
        "generated_at": _now(),
        "metric": METRIC,
        "platform": "youtube",
        "min_sample": MIN_SAMPLE,
        "outlier_factor": OUTLIER_FACTOR,
        "analytics_generated_at": doc.get("generated_at") or "",
        "channels": tables,
        "experiments": experiments,
        "recommendations": [recommend(channel, tables[channel])
                            for channel in wanted],
        "notes": [
            "Only YouTube numbers exist. Meta was not read.",
            "A bucket compares posts of a similar age, not of the same day.",
            "Confidence is a word about the sample, not a statistical test.",
            "Experiments: each tagged post varies one thing (cover_hook or title). Compare the same variable across platforms only when n is equal or stated.",
        ],
    }


def print_summary(doc: dict) -> None:
    for channel, table in doc["channels"].items():
        print(f"\n{channel}")
        if not table:
            print("  no measured post")
            continue
        for row in table:
            flag = "!" if row["led_by_outlier"] else " "
            print(f" {flag}{row['format']:16s} {row['bucket_hours']:4d}h "
                  f"n={row['n']:2d} median={row['median']} max={row['max']} "
                  f"{'' if row['enough'] else '(too few)'}")
    print()
    for rec in doc["recommendations"]:
        print(f"{rec['channel']:14s} {rec['verdict']}: {rec['format'] or '-'} "
              f"n={rec['n']} confidence={rec['confidence']}")
        print(f"  {rec['why']}")
        if rec["evidence"]:
            print(f"  evidence: {', '.join(rec['evidence'])}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analytics", help="use this analytics file")
    parser.add_argument("--archive", help="use this archive file")
    parser.add_argument("--channel", action="append", choices=list(research.CHANNELS))
    parser.add_argument("--out", help="write here instead of state/")
    args = parser.parse_args(argv)

    analytics_path = Path(args.analytics) if args.analytics else latest_analytics()
    if analytics_path is None or not analytics_path.exists():
        print("No analytics file. Run python -m growth_os.analytics first.")
        return 2
    archive_path = Path(args.archive) if args.archive else (
        BASE_DIR / "records" / "post_archive.json")
    analytics = json.loads(analytics_path.read_text(encoding="utf-8"))
    archive = json.loads(archive_path.read_text(encoding="utf-8"))
    doc = build(analytics, archive, args.channel)
    out = Path(args.out) if args.out else STATE_DIR / f"performance_{doc['generated_at'][:10]}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print_summary(doc)
    print(f"\nFile: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
