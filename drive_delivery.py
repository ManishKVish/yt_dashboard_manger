"""
drive_delivery.py
=================
Copies a just-published video into manishkv9099@gmail.com Google Drive,
under the channel's folder inside "AI Shorts Studio".

Used by the dashboard and the scheduled publishers. Requires the gdrive CLI
to be logged in once:  gdrive auth login   (account: manishkv9099@gmail.com)
"""

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MAP_FILE = BASE_DIR / "gdrive_sync_map.json"
ROOT_FOLDER_ID = "13qK0SDfjbO2iZ05ou_FV_wyvG-z016k4"
ACCOUNT = "manishkv9099@gmail.com"
GDRIVE_BIN = r"C:\Users\cloudbase-admin\.gemini\antigravity\bin\gdrive.cmd"

CHANNEL_NAMES = {
    "tinytunes": "tinytunes - Tiny Tunes World",
    "sharper_daily": "sharper_daily - 1% Sharper Every Day",
    "gta6_central": "gta6_central - GTA 6 Central",
    "mansi_wanders": "mansi_wanders - Mansi Wanders",
}


def _exe():
    for cand in [GDRIVE_BIN, "gdrive.cmd", "gdrive.exe", "gdrive"]:
        if len(cand) > 2 and cand[1] == ":":
            if Path(cand).exists():
                return cand
        else:
            found = shutil.which(cand)
            if found:
                return found
    return None


def _call(args, timeout=900):
    """Run gdrive with backoff on 403/429 rate limits. Never breaks a publish."""
    exe = _exe()
    if not exe:
        raise RuntimeError("gdrive CLI not installed")
    cmd = [exe] + list(args) + ["--json"]
    retryable_text = ("403", "429", "rate limit", "ratelimit", "userratelimitexceeded",
                      "quota", "backenderror", "500", "502", "503", "504",
                      "timed out", "temporarily")
    last_err = "gdrive failed"
    for attempt in range(4):
        try:
            res = subprocess.run(subprocess.list2cmdline(cmd), shell=True, capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            last_err = f"gdrive timed out after {timeout}s"
            if attempt < 3:
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError(last_err)
        out = (res.stdout or "").strip()
        err = (res.stderr or res.stdout or "gdrive failed").strip()
        if res.returncode == 0:
            if not out:
                return {}
            try:
                return json.loads(out)
            except Exception:
                return {"raw": out}
        last_err = err[:300]
        low = (out + " " + err).lower()
        if attempt < 3 and any(t in low for t in retryable_text):
            wait = 2 ** attempt * 2
            print(f"   Drive busy ({last_err[:80]}); retry in {wait}s...")
            time.sleep(wait)
            continue
        break
    raise RuntimeError(last_err)


def _fid(res):
    if isinstance(res, dict):
        if res.get("id"):
            return res["id"]
        raw = res.get("raw", "") or ""
        m = re.search(r"\(ID:\s*([A-Za-z0-9_-]+)\)", raw) or re.search(r"ID:\s*([A-Za-z0-9_-]+)", raw)
        if m:
            return m.group(1)
    return ""


def _clean(title, ext):
    s = re.sub(r"#\w+", "", title or "")
    s = s.replace("%", " percent")
    s = re.sub(r"[^\x20-\x7E]", "", s)
    s = re.sub(r'[<>:"/\\|?*]+', "", s)
    s = re.sub(r"\s+", " ", s).strip(" .-_")
    return f"{(s or 'Video')[:95]}{ext}"


def channel_folder(ch):
    mapping = {}
    if MAP_FILE.exists():
        try:
            mapping = json.loads(MAP_FILE.read_text(encoding="utf-8"))
        except Exception:
            mapping = {}
    root = mapping.get("root_folder_id") or ROOT_FOLDER_ID
    entry = (mapping.get("channels") or {}).get(ch) or {}
    if entry.get("folder_id"):
        return entry["folder_id"]
    name = CHANNEL_NAMES.get(ch) or ch
    created = _call(["mutate", "mkdir", name, "--parent", root])
    fid = _fid(created)
    if not fid:
        raise RuntimeError("Could not create Drive folder for " + ch)
    mapping.setdefault("root_folder_id", root)
    mapping.setdefault("channels", {})[ch] = {
        "folder_id": fid,
        "folder_url": f"https://drive.google.com/drive/folders/{fid}",
    }
    MAP_FILE.write_text(json.dumps(mapping, indent=2, ensure_ascii=False), encoding="utf-8")
    return fid


def published_to_drive(ch, video_path, title):
    """Upload one published video; silent no-op if Drive is not connected."""
    p = Path(str(video_path or ""))
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": "file missing"}
    try:
        folder = channel_folder(ch)
        items = _call(["readonly", "ls", folder, "--max", "1000"])
        existing = {it["name"]: it["id"] for it in items if isinstance(it, dict) and it.get("name")} if isinstance(items, list) else {}
        name = _clean(title, p.suffix.lower())
        if name in existing:
            fid = existing[name]
            return {"ok": True, "id": fid, "url": f"https://drive.google.com/file/d/{fid}/view", "skipped": True}
        stage = BASE_DIR / "temp" / "gdrive_stage"
        stage.mkdir(parents=True, exist_ok=True)
        tmp = stage / f"{int(time.time())}_{name}"
        shutil.copy2(p, tmp)
        try:
            res = _call(["mutate", "upload", str(tmp), "--parent", folder])
        finally:
            try:
                tmp.unlink()
            except Exception:
                pass
        fid = _fid(res)
        if not fid:
            return {"ok": False, "error": "upload returned no id"}
        return {"ok": True, "id": fid, "url": f"https://drive.google.com/file/d/{fid}/view"}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("usage: python drive_delivery.py <channel> <video_path> [title]")
        raise SystemExit(1)
    print(published_to_drive(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else Path(sys.argv[2]).stem))
