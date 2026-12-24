#!/usr/bin/env python3
"""growth_os.feedback - turn the latest matrix into safe next-video choices.

Rules
-----
- Promote a format only when the latest performance recommendation has
  confidence != "none" (n >= 3 measured posts in the same age bucket that beat
  the channel median). Otherwise keep the current format.
- Every queued video gets ONE experiment variable: cover hook OR title, never
  both. The tag is stored on the queue item under "experiment" so the next
  7-day matrix can measure a real winner.
- Reads the latest `state/performance_<date>.json` and the read-only
  `video_intelligence.build_report()` report. Files only. No paid service.

Usage
  python -m growth_os.feedback
  python -m growth_os.feedback --channel sharper_daily
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
MIN_SAMPLE = 3


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def latest_performance() -> dict:
    files = sorted(STATE_DIR.glob("performance_*.json"))
    if not files:
        return {}
    try:
        return json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return {}


def recommendation(channel: str, perf: dict | None = None) -> dict:
    perf = perf if perf is not None else latest_performance()
    for rec in perf.get("recommendations") or []:
        if rec.get("channel") == channel:
            return rec
    return {"channel": channel, "verdict": "not enough data", "format": "",
            "n": 0, "confidence": "none", "why": "no performance file for this channel"}


def can_promote(rec: dict) -> bool:
    """True only with a real lead: confidence != none and n >= MIN_SAMPLE."""
    return (str(rec.get("confidence") or "none") != "none"
            and int(rec.get("n") or 0) >= MIN_SAMPLE
            and bool(rec.get("format")))


def _vi_actions(channel: str) -> list:
    """Next actions from the read-only video intelligence report."""
    try:
        import video_intelligence as vi
        report = vi.build_report(channel)
        for ch in report.get("channels") or []:
            if ch.get("channel") == channel:
                return [a.get("do", "") for a in (ch.get("next_actions") or []) if a.get("do")]
    except Exception:
        pass
    return []


def plan(channel: str, perf: dict | None = None) -> dict:
    """The safe format choice and the next one-variable experiment."""
    perf = perf if perf is not None else latest_performance()
    rec = recommendation(channel, perf)
    promoted = can_promote(rec)
    return {
        "channel": channel,
        "verdict": rec.get("verdict") or "not enough data",
        "format": rec.get("format") if promoted else "",
        "promoted": promoted,
        "confidence": str(rec.get("confidence") or "none"),
        "n": rec.get("n") or 0,
        "why": rec.get("why") or "",
        "variables": ["cover_hook", "title"],
        "experiment_arms": experiment_arms(perf, channel),
        "experiment_winner": experiment_winner(perf, channel),
        "intelligence_actions": _vi_actions(channel),
    }


def _variant_index(item: dict) -> int:
    raw = f"{item.get('id', '')}|{item.get('order', '')}"
    return int(hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8], 16)


def _title_variant(title: str) -> str:
    """Hook-first title: drop a synthetic "Wait For It:" prefix, keep #Shorts, <=100.

    The top YouTube posts on both channels start with the hook words. No measured
    post with a "Wait For It:" prefix beat its base title, so the prefix is not
    used. The title is trimmed at a word boundary only when it is too long.
    """
    text = str(title or "").strip()
    tail = " #Shorts"
    core = text[:-len(tail)].strip() if text.endswith(tail) else text
    while core.lower().startswith("wait for it:"):
        core = core[len("wait for it:"):].strip()
    room = 100 - len(tail)
    if len(core) > room:
        core = core[:room].rsplit(" ", 1)[0].rstrip(" ,:-")
    return f"{core}{tail}" if core else text


def experiment_arms(perf: dict | None, channel: str,
                    min_n: int = MIN_SAMPLE) -> dict:
    """Measured views per experiment variable. Same outlier rule as performance."""
    perf = perf if perf is not None else latest_performance()
    rows = []
    for table in (perf.get("channels") or {}).get(channel) or []:
        rows.extend(table.get("rows") or [])
    arms = {}
    for variable in ("cover_hook", "title"):
        vals = sorted(int(r.get("views")) for r in rows
                      if r.get("experiment") == variable and r.get("views") is not None)
        if len(vals) < min_n:
            continue
        median = statistics.median(vals)
        total = sum(vals) or 1
        top_share = vals[-1] / total
        arms[variable] = {
            "n": len(vals),
            "median": median,
            "top_share": round(top_share, 2),
            "led_by_outlier": bool(median > 0 and vals[-1] > 3 * median
                                   and top_share >= 0.5),
        }
    return arms


def experiment_winner(perf: dict | None = None, channel: str = "",
                      min_n: int = MIN_SAMPLE) -> dict | None:
    """The variant to adopt: n >= 3, higher median views, no outlier-led arm."""
    arms = experiment_arms(perf, channel, min_n)
    valid = {v: a for v, a in arms.items() if not a["led_by_outlier"]}
    if len(valid) < 2:
        return None
    best = max(valid, key=lambda v: valid[v]["median"])
    other = "title" if best == "cover_hook" else "cover_hook"
    if valid[best]["median"] <= valid[other]["median"]:
        return None
    return {
        "channel": channel,
        "variable": best,
        "n": valid[best]["n"],
        "median": valid[best]["median"],
        "other_variable": other,
        "other_median": valid[other]["median"],
        "why": (f"{best} arm n={valid[best]['n']} median {valid[best]['median']} views "
                f"beats {other} n={valid[other]['n']} median {valid[other]['median']} views; "
                f"n >= {min_n} and no single-outlier dominance."),
    }


def _restore_base(item: dict, base_key: str, key: str) -> None:
    if item.get(base_key):
        item[key] = item.pop(base_key)


def _apply_variable(item: dict, rec: dict, promoted: bool,
                    variable: str, tagged_at: str = "") -> dict:
    """Apply ONE experiment variable to an item. Idempotent."""
    exp = {
        "variable": variable,
        "arm": "title_hook_first" if variable == "title" else "cover_answer_tease",
        "format": item.get("type") or "",
        "promoted_format": rec.get("format") if promoted else "",
        "confidence": str(rec.get("confidence") or "none"),
        "n": rec.get("n") or 0,
        "tagged_at": tagged_at or _now(),
    }
    if variable == "title":
        _restore_base(item, "base_cover_hook", "cover_hook")
        if item.get("base_yt_title"):
            item["yt_title"] = item["base_yt_title"]
        base = item.get("yt_title") or item.get("title") or ""
        new = _title_variant(base)
        if new and new != base:
            item["base_yt_title"] = base
            item["yt_title"] = new
            exp["applied"] = True
        else:
            item.pop("base_yt_title", None)
    else:
        _restore_base(item, "base_yt_title", "yt_title")
        hook = item.get("hook") or ""
        base = item.get("base_cover_hook") or item.get("cover_hook") or hook
        if base and not str(base).lower().endswith("answer inside"):
            new = f"{base} - Answer Inside"[:60]
            if new != base:
                item["base_cover_hook"] = base
                item["cover_hook"] = new
                exp["applied"] = True
    exp["changed"] = bool(exp.get("applied"))
    item["experiment"] = exp
    return exp


def tag_item(item: dict, channel: str) -> bool:
    """Mutate one queue item with the next experiment. Returns True if changed.

    A measured winner (n >= 3, higher median, no single-outlier dominance) is
    adopted by every untagged item and replaces a losing arm on pending items.
    """
    if not isinstance(item, dict):
        return False
    before = json.dumps(item, sort_keys=True, ensure_ascii=False)
    rec = recommendation(channel)
    promoted = can_promote(rec)

    if promoted:
        fmt = rec.get("format")
        if fmt and item.get("promoted_format") != fmt:
            item["promoted_format"] = fmt
    elif item.get("promoted_format"):
        item.pop("promoted_format", None)

    old = item.get("experiment") if isinstance(item.get("experiment"), dict) else {}
    winner = experiment_winner(channel=channel)
    if winner:
        variable = winner["variable"]
    elif old.get("variable") in ("cover_hook", "title"):
        variable = old["variable"]
    else:
        variable = "title" if _variant_index(item) % 2 == 0 else "cover_hook"
    tagged_at = old.get("tagged_at", "") if old.get("variable") == variable else ""
    _apply_variable(item, rec, promoted, variable, tagged_at)
    return json.dumps(item, sort_keys=True, ensure_ascii=False) != before


def channel_plans(channels=None) -> dict:
    perf = latest_performance()
    wanted = channels or [r.get("channel") for r in (perf.get("recommendations") or [])
                          if r.get("channel")]
    return {ch: plan(ch, perf) for ch in wanted if ch}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--channel", action="append")
    args = ap.parse_args(argv)
    perf = latest_performance()
    plans = {ch: plan(ch, perf) for ch in (args.channel or [
        r.get("channel") for r in (perf.get("recommendations") or []) if r.get("channel")])}
    print(json.dumps({"performance": sorted(STATE_DIR.glob("performance_*.json"))[-1].name
                      if list(STATE_DIR.glob("performance_*.json")) else "",
                      "plans": plans}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
