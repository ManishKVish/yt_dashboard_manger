"""
freebuff_bridge/monitor_and_decide.py
=====================================
Monitors real project state (logins, quota, reliability.db, temp files,
queue runways, performance matrix, Freebuff LAST_RESULT.md) and decides
the exact next prompt to write into freebuff_bridge/NEXT_PROMPT.txt.
"""

import json
import sqlite3
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRIDGE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import youtube_quota


def fetch_json(url: str, timeout: int = 12) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"_error": str(e)}


def check_state() -> dict:
    q = youtube_quota.status()
    can_up, can_msg = youtube_quota.can_upload()
    logins = fetch_json("http://127.0.0.1:5050/api/logins/status", timeout=20)
    ap = fetch_json("http://127.0.0.1:5050/api/autopilot/status", timeout=10)

    rel_rows = 0
    rel_db = ROOT / "state" / "reliability.db"
    if rel_db.exists():
        try:
            conn = sqlite3.connect(str(rel_db))
            rel_rows = conn.execute("SELECT count(*) FROM publishing_jobs").fetchone()[0]
            conn.close()
        except Exception:
            pass

    leftover_covers = len(list((ROOT / "output").rglob("*_3plat_cover.mp4"))) if (ROOT / "output").exists() else 0

    runway = {}
    for ch in ("tinytunes", "sharper_daily", "gta6_central", "mansi_wanders"):
        qf = ROOT / "channels" / ch / "queue_database.json"
        if qf.exists():
            items = json.loads(qf.read_text(encoding="utf-8"))
            runway[ch] = sum(1 for x in items if x.get("status") == "SCHEDULED")
        else:
            runway[ch] = 0

    perf_files = sorted((ROOT / "state").glob("performance_*.json"))
    latest_perf = perf_files[-1].name if perf_files else None

    yt_ok = all(r.get("yt", {}).get("ok") for r in logins.get("channels", [])) if logins.get("channels") else False
    meta_ok = all(r.get("meta", {}).get("ok") for r in logins.get("channels", [])) if logins.get("channels") else False

    last_res = BRIDGE / "LAST_RESULT.md"
    last_res_mtime = datetime.fromtimestamp(last_res.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S") if last_res.exists() else "never"

    return {
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "yt_ok": yt_ok,
        "meta_ok": meta_ok,
        "quota": q,
        "can_upload": can_up,
        "can_msg": can_msg,
        "rel_rows": rel_rows,
        "leftover_covers": leftover_covers,
        "runway": runway,
        "latest_perf": latest_perf,
        "last_result_at": last_res_mtime,
        "error_budget": ap.get("error_budget", {}),
    }


def decide_next_task(st: dict) -> tuple[str, str]:
    """Return (goal_stage, prompt_text) based on live project state."""
    if not st["yt_ok"] or not st["meta_ok"]:
        return (
            "FIX_AUTH",
            "Check http://127.0.0.1:5050/api/logins/status, identify which channel YouTube or Meta token failed, "
            "repair or guide re-auth, verify all 4 return ok=true, and write your summary to freebuff_bridge/LAST_RESULT.md."
        )

    if st["can_upload"] and st["rel_rows"] == 0:
        return (
            "VERIFY_1400_LIVE_RUN",
            "Project: C:\\Users\\cloudbase-admin\\.gemini\\antigravity\\scratch\\kids-shorts-automator\n\n"
            "YouTube quota is available now. Run the 14:00 live verification:\n"
            "1. Check logs/autopilot_service.log — if the 14:00 slot has not posted race_40s_03_canyon_gt3 (sharper_daily) and tt_num_01 (tinytunes) yet, run `python three_channel_autopilot.py --now --slot 14:00 --force`.\n"
            "2. Verify state/reliability.db publishing_jobs now has > 0 PUBLISHED rows.\n"
            "3. Verify 0 leftover *_3plat_cover.mp4 files exist in output/, madeForKids=True ONLY on tinytunes, and first comments posted on YT/FB/IG.\n"
            "4. Run yt_analytics.py, meta_insights.py, python -m growth_os.analytics --snapshot, and python -m growth_os.performance.\n"
            "5. Write full results (URLs, reliability rows, thumbnail 403 status) to freebuff_bridge/LAST_RESULT.md."
        )

    low_channels = [ch for ch in ("tinytunes", "sharper_daily", "gta6_central") if st["runway"].get(ch, 0) < 5]
    if low_channels:
        return (
            "TOP_UP_RUNWAY",
            f"Project: C:\\Users\\cloudbase-admin\\.gemini\\antigravity\\scratch\\kids-shorts-automator\n\n"
            f"Queue runway is low (<5 SCHEDULED) for: {', '.join(low_channels)}.\n"
            "1. Generate fresh original videos for those low channels using the latest winning format/experiment tags in state/performance_*.json (never generate for mansi_wanders).\n"
            "2. Queue them as SCHEDULED and verify py_compile + unit tests.\n"
            "3. Write summary to freebuff_bridge/LAST_RESULT.md."
        )

    return (
        "CLOSE_GROWTH_LOOP",
        "Project: C:\\Users\\cloudbase-admin\\.gemini\\antigravity\\scratch\\kids-shorts-automator\n\n"
        "Live publishing & auth are healthy. Focus on growing YouTube views & subscribers:\n"
        "1. Refresh yt_analytics.py, meta_insights.py, growth_os.analytics --snapshot, and growth_os.performance.\n"
        "2. Wire growth_os/production.py to automatically use winning experiment variants (n >= 3, no single-outlier bias) from state/performance_*.json.\n"
        "3. Apply the top packaging/hook fix to the next 3 unposted items in sharper_daily and tinytunes.\n"
        "4. Run py_compile + `python -m unittest discover -s tests` and write results to freebuff_bridge/LAST_RESULT.md."
    )


def main():
    st = check_state()
    stage, prompt = decide_next_task(st)

    (BRIDGE / "NEXT_PROMPT.txt").write_text(prompt + "\n", encoding="utf-8")

    board = [
        "# Freebuff Handoff & Decision Board",
        f"- **Checked at:** {st['checked_at']}",
        f"- **Current Decision Stage:** `{stage}`",
        f"- **Last Freebuff Report (`LAST_RESULT.md`):** {st['last_result_at']}",
        "",
        "## Live System Snapshot",
        f"- **Logins:** YouTube OK=`{st['yt_ok']}` | Meta OK=`{st['meta_ok']}`",
        f"- **YouTube Quota:** {st['quota'].get('uploads')}/6 uploads ({st['quota'].get('used')}/{st['quota'].get('limit')} units) | `can_upload={st['can_upload']}`",
        f"- **Reliability DB (`publishing_jobs`):** {st['rel_rows']} rows",
        f"- **Leftover `*_3plat_cover.mp4`:** {st['leftover_covers']}",
        f"- **Queue Runway (`SCHEDULED`):** {json.dumps(st['runway'])}",
        f"- **Latest Performance Matrix:** `{st['latest_perf']}`",
        "",
        "## How to Run Next Task in Freebuff",
        "Paste this 1-line command into Freebuff:",
        "```text",
        r"Read C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\freebuff_bridge\NEXT_PROMPT.txt, execute every step, and write your full output to freebuff_bridge\LAST_RESULT.md.",
        "```",
    ]
    (BRIDGE / "TASK_BOARD.md").write_text("\n".join(board) + "\n", encoding="utf-8")
    print(f"STAGE={stage} | can_upload={st['can_upload']} | rel_rows={st['rel_rows']} | runway={st['runway']}")


if __name__ == "__main__":
    main()
