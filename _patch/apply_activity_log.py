# -*- coding: utf-8 -*-
"""Fix mansi link-only submits + add a persistent activity log."""
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")


def load(p):
    with open(p, "r", encoding="utf-8", newline="") as f:
        return f.read()


def save(p, text):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)


EDITS = []

# ───────────────────────── 1. import ─────────────────────────
EDITS.append((
"""import json
import shutil
""",
"""import json
import shutil
import collections
"""))

# ───────────────────────── 2. activity log + safer log() ─────────────────────────
EDITS.append((
'''def log(msg):
    ts = time.strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    print(entry)
    JOB_STATE["logs"].append(entry)
    if len(JOB_STATE["logs"]) > 250:
        JOB_STATE["logs"].pop(0)
''',
'''# Windows: a redirected stdout defaults to cp1252, and any emoji print would kill
# the whole server. Force UTF-8 once, at import.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ── Persistent activity log: every click, API call and server step ──────────
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "dashboard.log"

ACTIVITY = {"seq": 0, "items": collections.deque(maxlen=600)}
_ACTIVITY_LOCK = threading.Lock()


def activity(msg, level="info", source="server"):
    """Record one line in the dashboard activity log (memory + logs/dashboard.log)."""
    with _ACTIVITY_LOCK:
        ACTIVITY["seq"] += 1
        entry = {
            "seq": ACTIVITY["seq"],
            "ts": time.strftime("%H:%M:%S"),
            "level": level,
            "source": source,
            "msg": str(msg)[:600],
        }
        ACTIVITY["items"].append(entry)
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d')} {entry['ts']} [{level}] [{source}] {entry['msg']}\\n")
        except Exception:
            pass
    return entry


def log(msg):
    ts = time.strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    print(entry)
    JOB_STATE["logs"].append(entry)
    if len(JOB_STATE["logs"]) > 250:
        JOB_STATE["logs"].pop(0)
    try:
        activity(msg, "info", "job")
    except Exception:
        pass
'''))

# ───────────────────────── 3. mansi route: read multipart fields ─────────────────────────
EDITS.append((
'''    else:
        data = request.json or {}
        raw_path = (data.get("file_path") or "").strip()
        if raw_path and Path(raw_path).exists():
            file_path = Path(raw_path)
        video_url = (data.get("video_url") or "").strip()
        mode = (data.get("mode") or "neon_black").strip()
        destination = (data.get("destination") or "publish").strip()
        neon_word = (data.get("neon_word") or "MANSI").strip()
        context = (data.get("context") or "").strip()
        title = (data.get("title") or "").strip()
        caption = (data.get("caption") or "").strip()
        tags = data.get("tags") or []
        platforms = data.get("platforms") or platforms
''',
'''    else:
        # The studio form always sends multipart, even when only a link is pasted
        # (no file chosen). request.json is None for multipart, so reading only it
        # wiped every field and rejected the job with "paste a video URL" although
        # one was there. Read the form first, then fall back to JSON.
        data = request.get_json(silent=True) or {}

        def _field(key, default=""):
            if key in request.form:
                return (request.form.get(key) or default).strip()
            val = data.get(key, default)
            if isinstance(val, str):
                return val.strip()
            return default if val is None else val

        raw_path = _field("file_path")
        if raw_path and Path(raw_path).exists():
            file_path = Path(raw_path)
        video_url = _field("video_url")
        mode = _field("mode", "neon_black") or "neon_black"
        destination = _field("destination", "publish") or "publish"
        neon_word = _field("neon_word", "MANSI")
        context = _field("context")
        title = _field("title")
        caption = _field("caption")
        tags_raw = _field("tags")
        if tags_raw:
            if isinstance(tags_raw, str):
                try:
                    parsed_tags = json.loads(tags_raw)
                    tags = parsed_tags if isinstance(parsed_tags, list) else [t.strip() for t in tags_raw.split(",") if t.strip()]
                except Exception:
                    tags = [t.strip().lstrip("#") for t in tags_raw.split(",") if t.strip()]
            else:
                tags = tags_raw
        plat_raw = _field("platforms")
        if plat_raw:
            try:
                platforms = json.loads(plat_raw) if isinstance(plat_raw, str) else plat_raw
            except Exception:
                pass
'''))

# ───────────────────────── 4. link download: cookies + readable error ─────────────────────────
EDITS.append((
'''            dl_out = work_dir / "source_dl.mp4"
            subprocess.run([
                "yt-dlp",
                "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "--merge-output-format", "mp4",
                "-o", str(dl_out),
                video_url
            ], check=True)
            src_video = dl_out
            JOB_STATE["progress_percent"] = 20
''',
'''            dl_out = work_dir / "source_dl.mp4"
            dl_cmd = [
                "yt-dlp",
                *_ytdlp_cookie_args(),
                "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "--merge-output-format", "mp4",
                "-o", str(dl_out),
                video_url
            ]
            dl_res = subprocess.run(dl_cmd, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace")
            if dl_res.returncode != 0:
                err_lines = (dl_res.stderr or dl_res.stdout or "").strip().splitlines()
                detail = (err_lines[-1] if err_lines else "yt-dlp failed")[:300]
                hint = ""
                if "instagram" in video_url.lower():
                    hint = ("  Instagram normally needs a signed-in cookies file. Upload the MP4 "
                            "instead, or point YTDLP_COOKIES at a cookies.txt exported while logged in to Instagram.")
                raise RuntimeError(f"yt-dlp could not download that link: {detail}{hint}")
            if not dl_out.exists():
                found = sorted(work_dir.glob("source_dl*"))
                if not found:
                    raise RuntimeError("Download finished but no MP4 was written.")
                dl_out = found[0]
            src_video = dl_out
            JOB_STATE["progress_percent"] = 20
            log(f"Downloaded source clip: {dl_out.name}")
'''))

# ───────────────────────── 5. /api/activity route ─────────────────────────
EDITS.append((
'''@app.route("/api/status")
def api_status():''',
'''@app.route("/api/activity", methods=["GET", "POST"])
def api_activity():
    """Activity log: POST records a client event, GET returns lines after ?after=seq."""
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        msg = (data.get("msg") or "").strip()
        if not msg:
            return jsonify({"ok": False, "error": "msg required"}), 400
        level = (data.get("level") or "info").strip()[:12]
        entry = activity(msg[:400], level, "ui")
        return jsonify({"ok": True, "seq": entry["seq"]})

    after = request.args.get("after", type=int) or 0
    items = [e for e in list(ACTIVITY["items"]) if e["seq"] > after]
    return jsonify({"ok": True, "seq": ACTIVITY["seq"], "items": items[-250:]})


@app.route("/api/status")
def api_status():'''))

# ───────────────────────── 6. mansi JS try/catch ─────────────────────────
EDITS.append((
'''        studioMsg('Working… face swap running, check the console.', true);
        const r = await fetch('api/mansi/process_and_post', { method: 'POST', body: fd });
        const d = await r.json();
        studioMsg(d.ok ? (d.message || 'Started!') : (d.error || 'Failed'), !!d.ok);
        setTimeout(() => { loadChannelStudio(); loadOverview(); }, 1500);
        return;''',
'''        studioMsg('Working… face swap running — see the Activity Log (bottom right).', true);
        try {
          const r = await fetch('api/mansi/process_and_post', { method: 'POST', body: fd });
          const d = await r.json();
          studioMsg(d.ok ? (d.message || 'Started!') : (d.error || 'Failed'), !!d.ok);
          setTimeout(() => { loadChannelStudio(); loadOverview(); }, 1500);
        } catch (e) {
          studioMsg('Request failed: ' + e, false);
        }
        return;'''))

# ───────────────────────── 7. floating activity panel + hooks ─────────────────────────
EDITS.append((
'''    setInterval(loadStatus, 3500);
    setInterval(loadOverview, 60000);
  </script>
</body>''',
'''    setInterval(loadStatus, 3500);
    setInterval(loadOverview, 60000);

    // ═══════════ ACTIVITY LOG — every click, API call and server step ═══════════
    let actSeq = 0;
    let actOpen = true;

    function actLine(e) {
      const colors = { error: '#ef4444', click: '#60a5fa', net: '#9ca3af', warn: '#f59e0b', info: '#d1d5db' };
      const c = colors[e.level] || '#9ca3af';
      const msg = String(e.msg).replace(/</g, '&lt;');
      return `<div style="display:flex;gap:6px;margin-bottom:2px;"><span style="color:#6b7280;flex-shrink:0;">${e.ts}</span><span style="color:${c};word-break:break-word;">${msg}</span></div>`;
    }

    function actAppend(items) {
      const body = document.getElementById('actBody');
      if (!body || !items.length) return;
      const nearBottom = body.scrollHeight - body.scrollTop - body.clientHeight < 40;
      body.insertAdjacentHTML('beforeend', items.map(actLine).join(''));
      while (body.children.length > 250) body.removeChild(body.firstChild);
      if (nearBottom) body.scrollTop = body.scrollHeight;
    }

    async function actPoll() {
      try {
        const r = await fetch('api/activity?after=' + actSeq);
        const d = await r.json();
        if (!d || d.ok === false) return;
        actAppend(d.items || []);
        if (typeof d.seq === 'number') actSeq = Math.max(actSeq, d.seq);
        const c = document.getElementById('actCount');
        if (c) c.textContent = actSeq ? '(' + actSeq + ')' : '';
      } catch (e) { /* server restarting */ }
    }

    function actSend(msg, level) {
      try {
        fetch('api/activity', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ msg: String(msg).slice(0, 400), level: level || 'info' })
        }).catch(() => {});
      } catch (e) {}
    }

    function actToggle() {
      actOpen = !actOpen;
      document.getElementById('actBody').style.display = actOpen ? 'block' : 'none';
      document.getElementById('actAlive').style.color = actOpen ? '#10b981' : '#6b7280';
    }

    function actClear() {
      document.getElementById('actBody').innerHTML = '';
      actSend('Log view cleared in the browser (the full history is still in logs/dashboard.log)', 'info');
    }

    function actIsQuietURL(u) {
      const p = String(u).split('?')[0].replace(/^\\.?\\//, '');
      return p === 'api/activity' || p === 'api/status' || p === 'api/overview' || p === 'api/queue'
        || p === 'api/channel/profile' || p === 'api/puzzle/types' || p === 'api/drive/status'
        || p === 'api/sync/status' || p === 'api/meta/check_tokens' || p === 'api/autopilot/status'
        || p === 'api/night_links' || p.startsWith('stream_thumb') || p.startsWith('stream_video');
    }

    const _actFetch = window.fetch.bind(window);
    window.fetch = async function (input, init) {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      const method = ((init && init.method) || 'GET').toUpperCase();
      const t0 = performance.now();
      try {
        const res = await _actFetch(input, init);
        if (!actIsQuietURL(url)) {
          let note = '';
          try {
            if ((res.headers.get('content-type') || '').includes('json')) {
              const j = await res.clone().json();
              if (j && (j.error || j.message)) note = ' — ' + (j.error || j.message);
            }
          } catch (e) {}
          actSend(`${method} ${url.split('?')[0]} → ${res.status}${note} (${Math.round(performance.now() - t0)}ms)`,
                  res.ok ? 'net' : 'error');
        }
        return res;
      } catch (err) {
        actSend(`${method} ${url.split('?')[0]} → network error: ${err}`, 'error');
        throw err;
      }
    };

    document.addEventListener('click', (ev) => {
      const el = ev.target.closest('button, a[onclick], input[type=submit], [role=button]');
      if (!el) return;
      const label = (el.innerText || el.value || el.getAttribute('onclick') || el.id || el.tagName || '')
        .trim().replace(/\\s+/g, ' ').slice(0, 90);
      actSend('🖱️ ' + (label || 'element'), 'click');
    }, true);

    actPoll();
    setInterval(actPoll, 1500);
    window.addEventListener('beforeunload', () => actSend('📴 Dashboard tab closed', 'warn'));
  </script>

  <!-- ═══ FLOATING ACTIVITY LOG ═══ -->
  <div id="actPanel" style="position:fixed;right:14px;bottom:14px;width:440px;max-width:calc(100vw - 28px);background:#05070b;border:1px solid #374151;border-radius:10px;box-shadow:0 12px 32px rgba(0,0,0,.6);z-index:9999;font-family:Consolas,monospace;">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;border-bottom:1px solid #1f2937;">
      <span style="font-size:12px;font-weight:700;color:#ffd300;">🛰️ Activity Log <span id="actCount" style="color:#6b7280;font-weight:400;font-size:11px;"></span>
        <span id="actAlive" style="color:#10b981;font-size:11px;">●</span></span>
      <span style="display:flex;gap:6px;">
        <button onclick="actClear()" style="background:#1f2937;color:#9ca3af;border:1px solid #374151;border-radius:5px;padding:3px 8px;font-size:10px;cursor:pointer;">Clear</button>
        <button onclick="actToggle()" style="background:#1f2937;color:#9ca3af;border:1px solid #374151;border-radius:5px;padding:3px 9px;font-size:11px;cursor:pointer;">▾</button>
      </span>
    </div>
    <div id="actBody" style="max-height:250px;overflow:auto;padding:8px 10px;font-size:11px;line-height:1.5;color:#d1d5db;">
      <div style="color:#6b7280;">Watching for clicks and jobs… full history: logs/dashboard.log</div>
    </div>
  </div>
</body>'''))

text = load(BASE / "channel_hub_web.py")
for i, (old, new) in enumerate(EDITS, 1):
    old_c = old.replace("\r\n", "\n").replace("\n", "\r\n")
    new_c = new.replace("\r\n", "\n").replace("\n", "\r\n")
    n = text.count(old_c)
    if n != 1:
        raise SystemExit(f"edit #{i}: anchor count={n} (expected 1)\n---\n{old[:200]}")
    text = text.replace(old_c, new_c)
save(BASE / "channel_hub_web.py", text)
print(f"OK channel_hub_web.py: {len(EDITS)} edits")
