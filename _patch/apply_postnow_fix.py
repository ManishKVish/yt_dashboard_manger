# -*- coding: utf-8 -*-
"""Fix: 'Post 1 Video per Channel NOW' silently did nothing.

Cause: the Flask route launched three_channel_autopilot.py with a piped stdout.
On Windows a redirected Python uses cp1252, so the script's first emoji print
raised UnicodeEncodeError and the child died before posting anything. The route
never checked the return code, so the UI said "started".

This patch:
  1. child script forces UTF-8 stdout/stderr
  2. route uses sys.executable, UTF-8 env/decoding, checks exit code, keeps a log tail
  3. /api/autopilot/status exposes that run state
  4. UI polls and shows the real output instead of a blind "started!" toast
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def load(p):
    with open(p, "r", encoding="utf-8", newline="") as f:
        return f.read()


def save(p, text):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def apply(path, edits):
    text = load(path)
    for i, (old, new) in enumerate(edits, 1):
        old_c = old.replace("\r\n", "\n").replace("\n", "\r\n")
        new_c = new.replace("\r\n", "\n").replace("\n", "\r\n")
        n = text.count(old_c)
        if n != 1:
            raise SystemExit(f"[{path.name}] edit #{i}: anchor count={n} (expected 1)")
        text = text.replace(old_c, new_c)
    save(path, text)
    print(f"OK {path.name}: {len(edits)} edits")


# ─────────────────────────── three_channel_autopilot.py ───────────────────────────
AUTOPILOT_EDITS = [(
"""import uuid
import shutil
from pathlib import Path
""",
"""import uuid
import shutil
from pathlib import Path

# When stdout/stderr are redirected (a pipe, a log file), Windows Python falls back
# to cp1252 and the emoji prints below crash the whole run with UnicodeEncodeError.
# Force UTF-8 so this script survives being launched from the dashboard/any redirect.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
"""
)]

# ─────────────────────────── channel_hub_web.py ───────────────────────────
HUB_EDITS = [
# 1. run state tracker
(
"""    "scheduler_active": False,
    "last_run": None
}
""",
"""    "scheduler_active": False,
    "last_run": None
}

# Last "Post 1 video per channel" child run, so the UI can show what really happened
AUTOPILOT_JOB = {
    "running": False,
    "started_at": None,
    "finished_at": None,
    "returncode": None,
    "ok": None,
    "error": None,
    "log_tail": [],
}
"""
),
# 2. the route
(
'''@app.route("/api/autopilot/post_now", methods=["POST"])
def api_autopilot_post_now():
    """Post 1 video per channel (3 total) right now — runs in background thread."""
    def _run():
        try:
            import subprocess
            result = subprocess.run(
                ["python", str(BASE_DIR / "three_channel_autopilot.py"), "--now", "--force"],
                capture_output=True, text=True, cwd=str(BASE_DIR)
            )
            log(f"[Autopilot] Run complete — {result.stdout[-300:] if result.stdout else 'no output'}")
            if result.stderr:
                log(f"[Autopilot] Stderr: {result.stderr[-200:]}")
        except Exception as e:
            log(f"[Autopilot] Error: {e}")

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return jsonify({"ok": True, "message": "3-channel daily post started in background — check console for progress!"})
''',
'''@app.route("/api/autopilot/post_now", methods=["POST"])
def api_autopilot_post_now():
    """Post 1 video per channel right now (background thread, real exit status kept)."""
    if AUTOPILOT_JOB.get("running"):
        return jsonify({
            "ok": False,
            "error": f"A run is already in progress (started {AUTOPILOT_JOB.get('started_at')}). Wait for it to finish.",
        }), 409

    def _run():
        AUTOPILOT_JOB.update(running=True, started_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                             finished_at=None, returncode=None, ok=None, error=None, log_tail=[])
        env = os.environ.copy()
        # stdout/stderr are pipes here; Windows Python then defaults to cp1252 and the
        # autopilot's emoji prints would kill it instantly. Force UTF-8.
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        try:
            result = subprocess.run(
                [sys.executable, str(BASE_DIR / "three_channel_autopilot.py"), "--now", "--force"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                cwd=str(BASE_DIR), env=env, timeout=1800,
            )
            out = result.stdout or ""
            if result.stderr:
                out += "\\n" + result.stderr
            tail = [ln.rstrip() for ln in out.splitlines() if ln.strip()][-40:]
            ok = result.returncode == 0
            AUTOPILOT_JOB.update(
                running=False, finished_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                returncode=result.returncode, ok=ok, log_tail=tail,
                error=None if ok else (tail[-1] if tail else f"exit code {result.returncode}"),
            )
            log(f"[Autopilot] Run finished (exit {result.returncode}) — {tail[-1] if tail else 'no output'}")
        except subprocess.TimeoutExpired:
            AUTOPILOT_JOB.update(running=False, finished_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                                 ok=False, error="Timed out after 30 minutes", log_tail=["Timed out after 30 minutes"])
            log("[Autopilot] Run timed out after 30 minutes")
        except Exception as e:
            AUTOPILOT_JOB.update(running=False, finished_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                                 ok=False, error=str(e), log_tail=[str(e)])
            log(f"[Autopilot] Error: {e}")

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"ok": True, "message": "Posting 1 video per channel now — live log appears below (takes a few minutes)."})
'''
),
# 3. expose run state
(
'''    return jsonify({"channels": result, "last_run": state.get("last_run_date"), "runs": state.get("runs", [])[-5:]})''',
'''    return jsonify({"channels": result, "last_run": state.get("last_run_date"), "runs": state.get("runs", [])[-5:], "job": AUTOPILOT_JOB})'''
),
# 4. log box in the panel
(
'''        <div id="ap-msg" style="margin-top:10px;font-size:13px;color:#10b981;min-height:20px;"></div>''',
'''        <div id="ap-msg" style="margin-top:10px;font-size:13px;color:#10b981;min-height:20px;"></div>
        <pre id="ap-job-log" style="display:none;margin-top:8px;max-height:260px;overflow:auto;background:#090d13;border:1px solid #1f2937;border-radius:8px;padding:10px;font-size:11px;line-height:1.5;white-space:pre-wrap;font-family:Consolas,monospace;"></pre>'''
),
# 5. render run state on refresh
(
'''          set('ap-last-run', d.last_run ? '✅ Last run: ' + d.last_run : '⏰ No run yet today');''',
'''          set('ap-last-run', d.last_run ? '✅ Last run: ' + d.last_run : '⏰ No run yet today');
          apRenderJob(d.job);'''
),
# 6. the button
(
'''      async function apPostNow() {
        const msg = document.getElementById('ap-msg');
        msg.style.color='#ffd300'; msg.textContent='⏳ Starting 3-channel post... check console below!';
        try {
          const r = await fetch('api/autopilot/post_now', {method:'POST'});
          const d = await r.json();
          msg.style.color='#10b981'; msg.textContent='✅ ' + (d.message || 'Started!');
          setTimeout(apRefresh, 8000);
        } catch(e) { msg.style.color='#ef4444'; msg.textContent='❌ Error: ' + e; }
      }''',
'''      let apJobTimer = null;

      function apRenderJob(job) {
        const box = document.getElementById('ap-job-log');
        if (!box) return;
        const tail = (job && job.log_tail) || [];
        if (!job || (!job.running && !job.finished_at && !tail.length)) { box.style.display='none'; return; }
        const lines = tail.slice(-16).join('\\n');
        let head = '';
        if (job.running) {
          head = '⏳ Running since ' + (job.started_at || '—') + ' — this takes a few minutes (60s pause between channels).';
        } else if (job.ok) {
          head = '✅ Run finished ' + (job.finished_at || '');
        } else {
          head = '❌ Run failed ' + (job.finished_at || '') + '\\n' + (job.error || '');
        }
        box.textContent = head + (lines ? '\\n──────────────\\n' + lines : '');
        box.style.display = 'block';
        box.style.color = job.running ? '#ffd300' : (job.ok ? '#10b981' : '#ef4444');
      }

      async function apPollJob() {
        const msg = document.getElementById('ap-msg');
        try {
          const r = await fetch('api/autopilot/status');
          const d = await r.json();
          apRenderJob(d.job);
          if (!d.job) return;
          if (d.job.running) {
            msg.style.color='#ffd300';
            msg.textContent='⏳ Posting 1 video per channel… live log below.';
          } else if (d.job.finished_at) {
            msg.style.color = d.job.ok ? '#10b981' : '#ef4444';
            msg.textContent = d.job.ok
              ? '✅ Run finished — full output below.'
              : '❌ Run failed: ' + (d.job.error || 'see log below');
            if (apJobTimer) { clearInterval(apJobTimer); apJobTimer = null; }
            apRefresh();
          }
        } catch(e) { console.error(e); }
      }

      async function apPostNow() {
        const msg = document.getElementById('ap-msg');
        msg.style.color='#ffd300'; msg.textContent='⏳ Starting 1 video per channel...';
        try {
          const r = await fetch('api/autopilot/post_now', {method:'POST'});
          const d = await r.json();
          if (!d.ok) { msg.style.color='#ef4444'; msg.textContent='❌ ' + (d.error || 'Could not start'); return; }
          msg.style.color='#ffd300'; msg.textContent='⏳ ' + (d.message || 'Started');
          if (apJobTimer) clearInterval(apJobTimer);
          apJobTimer = setInterval(apPollJob, 5000);
          setTimeout(apPollJob, 1500);
        } catch(e) { msg.style.color='#ef4444'; msg.textContent='❌ Error: ' + e; }
      }'''
),
]

apply(BASE / "three_channel_autopilot.py", AUTOPILOT_EDITS)
apply(BASE / "channel_hub_web.py", HUB_EDITS)
print("DONE")
