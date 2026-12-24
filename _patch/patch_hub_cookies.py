"""Patch channel_hub_web.py: per-platform cookie jars, /api/sync_cookies, readable yt-dlp errors.

Matches LF or CRLF, asserts exactly one hit per replacement.
"""
from pathlib import Path

HUB = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\channel_hub_web.py")
raw = HUB.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
text = raw.replace("\r\n", "\n")
print(f"[*] newline = {'CRLF' if nl == chr(13) + chr(10) else 'LF'}")

REPL = []

# 1) import the shared cookie module
REPL.append((
    "from background_batch_producer import queue_batch_generation, get_batch_progress\n",
    "from background_batch_producer import queue_batch_generation, get_batch_progress\n"
    "from cookie_jars import (\n"
    "    COOKIE_JARS,\n"
    "    advice as _cookie_advice,\n"
    "    cookie_args as _cookie_args,\n"
    "    login_cookies as _cookie_login_cookies,\n"
    "    platform_for_url as _platform_for_url,\n"
    "    save_jar as _save_cookie_jar,\n"
    ")\n",
))

# 2) replace the cookie helper with thin wrappers + a yt-dlp error formatter
OLD_HELPER = '''def _ytdlp_cookie_args(url=""):
    """Extra yt-dlp args for cookies.

    YouTube and Instagram need separate sessions, so an Instagram link first looks
    for its own cookie jar (YTDLP_IG_COOKIES, then cookies_instagram.txt) and only
    then falls back to the YouTube one. YouTube links behave exactly as before.
    """
    specific = ""
    if "instagram.com" in (url or "").lower():
        specific = (os.getenv("YTDLP_IG_COOKIES") or "").strip()
        if not specific:
            ig_local = BASE_DIR / "cookies_instagram.txt"
            try:
                if ig_local.exists() and ig_local.stat().st_size > 100:
                    specific = str(ig_local)
            except Exception:
                specific = ""
    cand = specific or (os.getenv("YTDLP_COOKIES") or "").strip()
    if not cand:
        local = BASE_DIR / "cookies.txt"
        try:
            if local.exists() and local.stat().st_size > 100:
                cand = str(local)
        except Exception:
            cand = ""
    return ["--cookies", cand] if cand else []
'''

NEW_HELPER = '''def _ytdlp_cookie_args(url=""):
    """Extra yt-dlp args for cookies, from the jar that matches the platform."""
    return _cookie_args(url, raw_dir=BASE_DIR)


def _ytdlp_error(res, url=""):
    """The ERROR: line yt-dlp printed, plus what to do about it."""
    text = (res.stderr or res.stdout or "").strip()
    line = next((ln.strip() for ln in reversed(text.splitlines()) if "ERROR:" in ln), "")
    if not line:
        line = (text.splitlines()[-1].strip() if text else "yt-dlp failed")
    hint = _cookie_advice(url, raw_dir=BASE_DIR)
    return f"yt-dlp failed: {line[:300]}" + (f" — {hint}" if hint else "")
'''
REPL.append((OLD_HELPER, NEW_HELPER))

# 3) metadata probe must use the jar for that URL, not always the YouTube one
REPL.append((
    '''            ["yt-dlp", "--no-warnings", "--skip-download", "--no-playlist",
             *_ytdlp_cookie_args(),''',
    '''            ["yt-dlp", "--no-warnings", "--skip-download", "--no-playlist",
             *_ytdlp_cookie_args(url),''',
))

# 4) clip download: pass the right jar and report the real reason
REPL.append((
    '''            "-o", str(raw_video), "--no-playlist", *_ytdlp_cookie_args(), url,
        ], capture_output=True, text=True)
        if not raw_video.exists() or raw_video.stat().st_size < 1000:
            raise RuntimeError(f"yt-dlp failed: {(dl.stderr or '')[-200:]}")
''',
    '''            "-o", str(raw_video), "--no-playlist", *_ytdlp_cookie_args(url), url,
        ], capture_output=True, text=True)
        if not raw_video.exists() or raw_video.stat().st_size < 1000:
            raise RuntimeError(_ytdlp_error(dl, url))
''',
))

# 5) "Short from URL" download passed no cookies at all
REPL.append((
    '''            "--merge-output-format", "mp4",
            "-o", str(raw_video),
            "--no-playlist",
            url
        ]
        res = subprocess.run(dl_cmd, capture_output=True, text=True)
        if not raw_video.exists() or raw_video.stat().st_size < 1000:
            log(f"✗ yt-dlp download failed: {res.stderr}")
''',
    '''            "--merge-output-format", "mp4",
            "-o", str(raw_video),
            "--no-playlist",
            *_ytdlp_cookie_args(url),
            url
        ]
        res = subprocess.run(dl_cmd, capture_output=True, text=True)
        if not raw_video.exists() or raw_video.stat().st_size < 1000:
            log(f"✗ {_ytdlp_error(res, url)}")
''',
))

# 6) mansi URL download: one consistent error sentence
REPL.append((
    '''            if dl_res.returncode != 0:
                err_lines = (dl_res.stderr or dl_res.stdout or "").strip().splitlines()
                detail = (err_lines[-1] if err_lines else "yt-dlp failed")[:300]
                hint = ""
                if "instagram" in video_url.lower():
                    hint = ("  Instagram rejects anonymous downloads. Upload the MP4 instead, or save a "
                            "cookies.txt exported while logged in to Instagram as cookies_instagram.txt "
                            "(see the hint in the Activity Log).")
                raise RuntimeError(f"yt-dlp could not download that link: {detail}{hint}")
''',
    '''            if dl_res.returncode != 0:
                raise RuntimeError(_ytdlp_error(dl_res, video_url))
''',
))

# 7) the browser extension pushes cookies here; without this route it 404s
REPL.append((
    '@app.route("/api/meta/check_tokens")\n',
    '''@app.route("/api/sync_cookies", methods=["POST"])
def api_sync_cookies():
    """Accept cookies pushed by the browser extension (text/plain or JSON body)."""
    target = (request.args.get("target") or "youtube").lower()
    body = request.get_json(silent=True)
    cookies = body.get("cookies") if isinstance(body, dict) else None
    res = _save_cookie_jar(cookies or request.get_data(as_text=True) or "", target, raw_dir=BASE_DIR)
    if res.get("ok"):
        log(f"[Cookies] {res['file']}: {res['rows']} rows, login cookies: "
            f"{', '.join(res['login_cookies']) or 'none'}")
        return jsonify(res)
    return jsonify(res), 400


@app.route("/api/meta/check_tokens")
''',
))

for i, (old, new) in enumerate(REPL, 1):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"[!] replacement {i} matched {n} times, aborting (nothing written)")
    text = text.replace(old, new)

HUB.write_text(text.replace("\n", nl), encoding="utf-8")
print(f"[+] {len(REPL)} replacements written to {HUB.name}")
