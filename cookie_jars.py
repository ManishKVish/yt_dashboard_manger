"""Per-platform cookie jars for the hub's yt-dlp calls.

YouTube, Instagram and Facebook each need their own signed-in session, so each
platform can point at its own Netscape cookie file. A jar that only holds
anonymous cookies (PREF/SOCS/ig_did) looks present but downloads nothing, so
`advice()` names the exact login cookie that is missing.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

LOGIN_COOKIES = {
    "youtube": ("SID", "HSID", "SSID", "SAPISID", "__Secure-1PSID", "__Secure-3PSID", "LOGIN_INFO"),
    "instagram": ("sessionid", "ds_user_id"),
    "facebook": ("c_user", "xs"),
}

COOKIE_JARS = {
    "youtube": ("YTDLP_COOKIES", "cookies.txt"),
    "instagram": ("YTDLP_IG_COOKIES", "cookies_instagram.txt"),
    "facebook": ("YTDLP_FB_COOKIES", "cookies_facebook.txt"),
}


def platform_for_url(url=""):
    u = (url or "").lower()
    if "instagram.com" in u:
        return "instagram"
    if "facebook.com" in u or "fb.watch" in u or "fb.me" in u:
        return "facebook"
    return "youtube"


def login_cookies(jar, platform=""):
    """Login cookie names actually present in a Netscape jar. Empty list = anonymous."""
    if not jar:
        return []
    found = set()
    try:
        for line in Path(jar).read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 7:
                found.add(parts[5])
    except Exception:
        return []
    names = LOGIN_COOKIES.get(platform or platform_for_url(), ())
    return [n for n in names if n in found]


def _sync_downloads_youtube_cookies(local: Path):
    """If Downloads has a newer YouTube Netscape cookie export, copy it to cookies.txt automatically."""
    try:
        dl_dir = Path.home() / "Downloads"
        if not dl_dir.exists():
            return
        local_mtime = local.stat().st_mtime if local.exists() else 0.0
        cands = sorted(dl_dir.glob("*cookie*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in cands[:5]:
            if p.stat().st_mtime <= local_mtime or p.stat().st_size < 1000:
                continue
            if login_cookies(p, "youtube"):
                import shutil
                shutil.copy2(p, local)
                break
    except Exception:
        pass


def _pick(env_get, raw_dir, platform):
    env_name, filename = COOKIE_JARS[platform]
    cand = (env_get(env_name) or "").strip()
    if not cand:
        local = Path(raw_dir) / filename
        if platform == "youtube":
            _sync_downloads_youtube_cookies(local)
        try:
            if local.exists() and local.stat().st_size > 100:
                cand = str(local)
        except Exception:
            cand = ""
    return cand, filename


def cookie_args(url="", env_get=None, raw_dir=None):
    """`--cookies <jar>` for this URL's platform, or [] when no jar exists."""
    env_get = env_get or os.getenv
    raw_dir = raw_dir or BASE_DIR
    platform = platform_for_url(url)
    cand, _ = _pick(env_get, raw_dir, platform)
    if not cand and platform != "youtube":
        cand = (env_get("YTDLP_COOKIES") or "").strip()
    if not cand:
        cand, _ = _pick(env_get, raw_dir, "youtube")
    return ["--cookies", cand] if cand else []


def advice(url="", env_get=None, raw_dir=None):
    """One actionable sentence explaining why this download would be anonymous."""
    env_get = env_get or os.getenv
    raw_dir = raw_dir or BASE_DIR
    platform = platform_for_url(url)
    env_name, filename = COOKIE_JARS[platform]
    args = cookie_args(url, env_get=env_get, raw_dir=raw_dir)
    jar = args[1] if args else ""
    have = login_cookies(jar, platform) if jar else []
    if have:
        return ""
    if platform == "youtube":
        if not jar:
            return "cookies.txt is missing: export YouTube cookies while signed in and save them as cookies.txt."
        return (f"{Path(jar).name} has no YouTube login cookies (no SID/SAPISID/LOGIN_INFO), so every "
                "download runs anonymous and YouTube answers with the bot check. Export cookies while "
                "signed in to YouTube and save them as cookies.txt (the Cookie Sync extension can push "
                "them to this hub).")
    label = {"instagram": "Instagram", "facebook": "Facebook"}.get(platform, platform)
    return (f"{label} needs a signed-in cookie jar: save an exported cookie file as {filename} "
            f"(or set {env_name}) and retry.")


def save_jar(text, target="youtube", raw_dir=None):
    """Write pushed Netscape cookies into that platform's jar. Returns a report dict."""
    raw_dir = Path(raw_dir or BASE_DIR)
    if target not in COOKIE_JARS:
        return {"ok": False, "error": f"unknown target {target}"}
    rows = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 7 and parts[0]:
            rows.append("\t".join(parts))
    if not rows:
        return {"ok": False, "error": "no Netscape cookie rows in payload"}
    _, filename = COOKIE_JARS[target]
    dest = raw_dir / filename
    tmp = dest.with_name(filename + ".tmp")
    tmp.write_text("\n".join(["# Netscape HTTP Cookie File", "", *rows]) + "\n", encoding="utf-8")
    os.replace(tmp, dest)
    login = login_cookies(dest, target)
    return {
        "ok": True,
        "file": filename,
        "rows": len(rows),
        "login_cookies": login,
        "warning": "" if login else "saved, but no login cookies found: sign in to the site first",
    }
