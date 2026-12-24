"""Exercise cookie_jars against temp jars. No network, no hub import."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cookie_jars as cj

tmp = Path(tempfile.mkdtemp(prefix="cookie_jars_"))
fails = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  -> {detail}" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def jar(name, rows):
    p = tmp / name
    p.write_text("# Netscape HTTP Cookie File\n\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return p


anon = jar("cookies.txt", [
    ".youtube.com\tTRUE\t/\tFALSE\t0\tPREF\thl=en&tz=UTC",
    ".youtube.com\tTRUE\t/\tTRUE\t0\tSOCS\tCAI",
    ".youtube.com\tTRUE\t/\tTRUE\t0\tVISITOR_INFO1_LIVE\tabc",
] * 4)
check("anonymous jar detected as no-login", cj.login_cookies(anon, "youtube") == [], cj.login_cookies(anon, "youtube"))
check("advice names missing login cookies", "no YouTube login cookies" in cj.advice("https://youtu.be/x", raw_dir=tmp))
check("youtube args point at cookies.txt", cj.cookie_args("https://www.youtube.com/shorts/x", raw_dir=tmp)[1].endswith("cookies.txt"))

authed = jar("cookies_auth.txt", [
    ".youtube.com\tTRUE\t/\tTRUE\t0\tSID\tabc",
    ".youtube.com\tTRUE\t/\tTRUE\t0\t__Secure-1PSID\tdef",
] * 4)
check("login cookies found", set(cj.login_cookies(authed, "youtube")) == {"SID", "__Secure-1PSID"})
check("no advice when jar is signed in", cj.advice("https://youtu.be/x", env_get=lambda k: str(authed) if k == "YTDLP_COOKIES" else "") == "")

# Platform selection: IG and FB must not silently reuse the YouTube jar.
check("ig uses its own jar name", cj.COOKIE_JARS[cj.platform_for_url("https://instagram.com/reel/x")][1] == "cookies_instagram.txt")
check("fb url detected", cj.platform_for_url("https://www.facebook.com/watch/?v=1") == "facebook")
check("fb.watch detected", cj.platform_for_url("https://fb.watch/abc/") == "facebook")
ig_advice = cj.advice("https://www.instagram.com/reel/x", raw_dir=tmp)
check("ig advice names cookies_instagram.txt", "cookies_instagram.txt" in ig_advice, ig_advice)
fb_advice = cj.advice("https://www.facebook.com/watch/?v=1", raw_dir=tmp)
check("fb advice names cookies_facebook.txt", "cookies_facebook.txt" in fb_advice, fb_advice)

fbjar = jar("cookies_facebook.txt", [".facebook.com\tTRUE\t/\tTRUE\t0\tc_user\t123", ".facebook.com\tTRUE\t/\tTRUE\t0\txs\tabc"] * 4)
check("fb picks the facebook jar", cj.cookie_args("https://www.facebook.com/watch/?v=1", raw_dir=tmp)[1].endswith("cookies_facebook.txt"))
check("fb signed-in jar gives no advice", cj.advice("https://www.facebook.com/watch/?v=1", raw_dir=tmp) == "")

# save_jar: junk rejected, good payload written atomically with no .tmp left behind.
bad = cj.save_jar("not a cookie file at all", "facebook", raw_dir=tmp)
check("junk payload rejected", bad.get("ok") is False, bad)
payload = "# Netscape HTTP Cookie File\n\n.instagram.com\tTRUE\t/\tTRUE\t0\tsessionid\ts3cret\n.instagram.com\tTRUE\t/\tTRUE\t0\tds_user_id\t42\n"
good = cj.save_jar(payload, "instagram", raw_dir=tmp)
check("payload saved", good.get("ok") is True, good)
check("saved rows counted", good.get("rows") == 2, good)
check("saved login cookies reported", set(good.get("login_cookies") or []) == {"sessionid", "ds_user_id"}, good)
check("no temp file left", not (tmp / "cookies_instagram.txt.tmp").exists())
check("file content persisted", "sessionid" in (tmp / "cookies_instagram.txt").read_text(encoding="utf-8"))
anon_push = cj.save_jar(".youtube.com\tTRUE\t/\tFALSE\t0\tPREF\tx\n", "youtube", raw_dir=tmp)
check("anonymous push warns", anon_push.get("ok") is True and anon_push.get("warning"), anon_push)

print("\n%d failure(s)" % len(fails))
sys.exit(1 if fails else 0)
