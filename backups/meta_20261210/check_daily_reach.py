"""Check the daily analytics hook: views then reach, once a day, never fatal.

Fake stand-in scripts are used for the order and parsing checks, so this never
touches the real channels/*/analytics.json files. One extra call runs the real
yt_reach.py, which is read-only, to prove the production wiring.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE))

import three_channel_autopilot as ap  # noqa: E402

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    print(("PASS " if ok else "FAIL ") + f"{name}: got {got!r} want {want!r}")
    if not ok:
        fails += 1


# Timeout budget: a large default, an override from the environment, and no crash
# on a bad value.
check("default reach budget", ap._env_timeout("YT_REACH_TIMEOUT", 300), 300)
check("default views budget", ap._env_timeout("YT_ANALYTICS_TIMEOUT", 300), 300)
os.environ["YT_REACH_TIMEOUT"] = "1234"
check("env override wins", ap._env_timeout("YT_REACH_TIMEOUT", 300), 1234)
os.environ["YT_REACH_TIMEOUT"] = "abc"
check("bad env falls back", ap._env_timeout("YT_REACH_TIMEOUT", 300), 300)
os.environ["YT_REACH_TIMEOUT"] = "0"
check("zero env falls back", ap._env_timeout("YT_REACH_TIMEOUT", 300), 300)
del os.environ["YT_REACH_TIMEOUT"]

# Cheap proof that the limit is enforced: a script that sleeps past a 1s budget.
tmp = Path(tempfile.mkdtemp())
slow_dir = tmp / "slow"
slow_dir.mkdir()
(slow_dir / "slow.py").write_text("import time\ntime.sleep(5)\n", encoding="utf-8")
real_base = ap.BASE_DIR
ap.BASE_DIR = slow_dir
slow_ok, slow_line = ap._run_step("slow.py", 1)
ap.BASE_DIR = real_base
check("timeout is enforced", slow_ok, False)
check("timeout is reported", "timed out after 1s" in slow_line, True)

# A crash writes to stderr only; that reason must reach the run log.
(slow_dir / "crash.py").write_text(
    "import sys\nsys.stderr.write('Traceback: channel token missing\\n')\n"
    "raise SystemExit(1)\n", encoding="utf-8")
ap.BASE_DIR = slow_dir
crash_ok, crash_line = ap._run_step("crash.py", 60)
ap.BASE_DIR = real_base
check("crash is not ok", crash_ok, False)
check("crash reason comes from stderr", "token missing" in crash_line, True)

state_file = tmp / "autopilot_state.json"
ap.STATE_FILE = state_file

# Stand-in scripts: they only print, so no channel file is read or written.
(tmp / "yt_analytics.py").write_text(
    "print('views done')\n", encoding="utf-8")
(tmp / "yt_reach.py").write_text(
    "print('reach blocked: test')\nraise SystemExit(1)\n", encoding="utf-8")
ap.BASE_DIR = tmp

# The configured budget must reach each step.
calls = []
real_run_step = ap._run_step


def spy(script, timeout):
    calls.append((script, timeout))
    return real_run_step(script, timeout)


ap._run_step = spy
os.environ["YT_ANALYTICS_TIMEOUT"] = "77"

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    ap.refresh_analytics_once_a_day()
out1 = buf.getvalue()
check("hook names both numbers", "views and retention, then impressions" in out1, True)
check("views step ran", "Views: views done" in out1, True)
check("views step ok", "✅  Views:" in out1, True)
check("reach step ran", "Reach: reach blocked: test" in out1, True)
check("reach step failed", "↷   Reach:" in out1, True)
check("views runs before reach", out1.find("Views:") < out1.find("Reach:"), True)
del os.environ["YT_ANALYTICS_TIMEOUT"]
check("steps called in order", [c[0] for c in calls], ["yt_analytics.py", "yt_reach.py"])
check("views step gets the env budget", calls[0][1], 77)
check("reach step gets the default budget", calls[1][1], 300)
ap._run_step = real_run_step

state = json.loads(state_file.read_text(encoding="utf-8"))
rec = state.get("analytics_refresh") or {}
check("state key renamed", "reach_refresh" in state, False)
check("state records a date", bool(rec.get("date")), True)
check("state ok is false when one step fails", rec.get("ok"), False)
check("state line names views", "views" in rec.get("line", ""), True)
check("state line names reach", "reach" in rec.get("line", ""), True)

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    ap.refresh_analytics_once_a_day()
out2 = buf.getvalue()
check("second call skips", "already tried today" in out2, True)
check("second call does not re-run", "Views:" in out2, False)

# Missing scripts must not raise.
ap.BASE_DIR = tmp / "empty"
(ap.BASE_DIR).mkdir()
ap.STATE_FILE = tmp / "state2.json"
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    ap.refresh_analytics_once_a_day()
out3 = buf.getvalue()
state2 = json.loads(ap.STATE_FILE.read_text(encoding="utf-8"))
check("missing scripts do not raise", "Views:" in out3, True)
check("missing scripts recorded as not ok", state2["analytics_refresh"]["ok"], False)
check("missing scripts recorded a line", bool(state2["analytics_refresh"]["line"]), True)

# Real wiring: yt_reach.py in the project answers, and its failure is a line only.
ap.BASE_DIR = BASE
ok, line = ap._run_step("yt_reach.py", 300)
check("real reach step returns a line", bool(line), True)
check("real reach step reports the blocker", "Reporting API" in line, True)

# The guard at the end of run_daily_post swallows a broken refresh. The run is made
# empty on purpose (no item, no error-budget write), so nothing can upload or pause.
ap.STATE_FILE = tmp / "state3.json"
ap.STATE_FILE.write_text("{}", encoding="utf-8")


def boom():
    raise RuntimeError("boom")


ap.refresh_analytics_once_a_day = boom
ap.meta_readiness = lambda: (True, "ok")
ap.youtube_quota.readiness = lambda: (True, "ok")
ap.get_next_scheduled = lambda ch: None
ap.record_channel_result = lambda ch, had: (False, 0)

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    ap.run_daily_post(slot=ap.SLOTS[0], force=True)
out4 = buf.getvalue()
check("guard printed a skip line", "Analytics refresh skipped" in out4, True)
check("slot reached the end", "Slot 09:00 complete" in out4, True)
check("no upload line in output", "YouTube  :" in out4, False)
check("no pipeline was built", "📹  Title" in out4, False)
check("refresh runs after the slot summary",
      out4.find("Analytics refresh skipped") > out4.find("Slot 09:00 complete"), True)

print(f"\n{fails} failed")
raise SystemExit(1 if fails else 0)
