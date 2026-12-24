"""
sync_to_gdrive.py
=================
Creates per-channel folders in Google Drive (AI Shorts Studio -> tinytunes, sharper_daily, gta6_central)
and uploads all available videos & clickbait thumbnails named by their clean title.
Saves gdrive_sync_map.json with folder IDs, URLs, and uploaded file IDs.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
CHANNELS_DIR = BASE_DIR / "channels"
STAGE_DIR = BASE_DIR / "temp" / "gdrive_stage"
STAGE_DIR.mkdir(parents=True, exist_ok=True)
MAP_FILE = BASE_DIR / "gdrive_sync_map.json"


import time

def run_gdrive(args: list, retries: int = 5):
    cmd = ["gdrive"] + args + ["--json"]
    for attempt in range(retries):
        res = subprocess.run(subprocess.list2cmdline(cmd), shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode == 0:
            out = res.stdout.strip()
            if not out:
                return {}
            try:
                return json.loads(out)
            except Exception:
                return {"raw": out}
        err = res.stderr.strip() or res.stdout.strip()
        if ("rateLimitExceeded" in err or "RATE_LIMIT_EXCEEDED" in err) and attempt < retries - 1:
            wait_s = 15 * (attempt + 1)
            print(f"  ⏳ Drive API rate limit — waiting {wait_s}s...", flush=True)
            time.sleep(wait_s)
            continue
        raise RuntimeError(f"gdrive {' '.join(args)} failed: {err}")


def _extract_id(res) -> str:
    if isinstance(res, dict):
        if res.get("id"):
            return res["id"]
        raw = res.get("raw", "")
        m = re.search(r"\(ID:\s*([A-Za-z0-9_-]+)\)", raw) or re.search(r"ID:\s*([A-Za-z0-9_-]+)", raw)
        if m:
            return m.group(1)
    return ""


def find_or_create_folder(name: str, parent_id: str = None) -> str:
    if parent_id:
        items = run_gdrive(["readonly", "ls", parent_id, "--max", "100"])
    else:
        items = run_gdrive(["readonly", "search", "--name-contains", name, "--max", "50"])
    if isinstance(items, list):
        for it in items:
            if it.get("mimeType") == "application/vnd.google-apps.folder" and it.get("name") == name:
                return it["id"]
    mk_args = ["mutate", "mkdir", name]
    if parent_id:
        mk_args += ["--parent", parent_id]
    created = run_gdrive(mk_args)
    fid = _extract_id(created)
    if fid:
        return fid
    raise RuntimeError(f"Could not resolve folder ID for {name}: {created}")


def list_folder_names(folder_id: str) -> dict:
    items = run_gdrive(["readonly", "ls", folder_id, "--max", "200"])
    if not isinstance(items, list):
        return {}
    return {it["name"]: it["id"] for it in items}


def clean_filename(title: str, ext: str) -> str:
    # Remove hashtags, emojis/non-ascii, % (cmd.exe env char), Windows invalid filename chars
    s = re.sub(r"#\w+", "", title or "")
    s = s.replace("%", " percent")
    s = re.sub(r"[^\x20-\x7E]", "", s)
    s = re.sub(r'[<>:"/\\|?*]+', "", s)
    s = re.sub(r"\s+", " ", s).strip(" .-_")
    if not s:
        s = "Video"
    return f"{s[:95]}{ext}"


def upload_named(src_path: Path, drive_name: str, folder_id: str, existing_map: dict) -> str:
    if drive_name in existing_map:
        return existing_map[drive_name]
    staged = STAGE_DIR / drive_name
    shutil.copy2(src_path, staged)
    try:
        res = run_gdrive(["mutate", "upload", str(staged), "--parent", folder_id])
        fid = _extract_id(res)
        if fid:
            existing_map[drive_name] = fid
        return fid
    finally:
        if staged.exists():
            staged.unlink()


def main():
    root_name = "AI Shorts Studio"
    root_id = find_or_create_folder(root_name)
    print(f"📁 Root folder '{root_name}': https://drive.google.com/drive/folders/{root_id}", flush=True)

    channel_labels = {
        "tinytunes": "tinytunes - Tiny Tunes World",
        "sharper_daily": "sharper_daily - 1% Sharper Every Day",
        "gta6_central": "gta6_central - GTA 6 Central",
        "mansi_wanders": "mansi_wanders - Mansi Wanders",
    }

    sync_map = {
        "root_folder_id": root_id,
        "root_url": f"https://drive.google.com/drive/folders/{root_id}",
        "channels": {},
    }

    for ch, folder_name in channel_labels.items():
        ch_id = find_or_create_folder(folder_name, root_id)
        thumb_fid = find_or_create_folder("thumbnails", ch_id)
        existing_vids = list_folder_names(ch_id)
        existing_thumbs = list_folder_names(thumb_fid)
        print(f"\n📂 [{ch}] https://drive.google.com/drive/folders/{ch_id}", flush=True)

        q_file = CHANNELS_DIR / ch / "queue_database.json"
        uploaded_vids = 0
        uploaded_thumbs = 0
        skipped_missing = 0
        files_info = []

        if q_file.exists():
            queue = json.loads(q_file.read_text(encoding="utf-8"))
            for item in queue:
                title = item.get("yt_title") or item.get("title") or item.get("slug") or item["id"]
                vp = Path(item.get("video_path", ""))
                tp = Path(item.get("thumbnail_path", ""))

                vid_drive_id = None
                if vp.exists() and vp.is_file():
                    dname = clean_filename(title, vp.suffix.lower())
                    already = dname in existing_vids
                    vid_drive_id = upload_named(vp, dname, ch_id, existing_vids)
                    if not already and vid_drive_id:
                        uploaded_vids += 1
                        print(f"  ⬆️ Video: {dname}", flush=True)
                else:
                    skipped_missing += 1

                thumb_drive_id = None
                if tp.exists() and tp.is_file():
                    tname = clean_filename(title, ".jpg")
                    already_t = tname in existing_thumbs
                    thumb_drive_id = upload_named(tp, tname, thumb_fid, existing_thumbs)
                    if not already_t and thumb_drive_id:
                        uploaded_thumbs += 1

                if vid_drive_id or thumb_drive_id:
                    files_info.append({
                        "id": item.get("id"),
                        "title": title,
                        "video_drive_id": vid_drive_id,
                        "thumb_drive_id": thumb_drive_id,
                    })

        sync_map["channels"][ch] = {
            "folder_id": ch_id,
            "folder_url": f"https://drive.google.com/drive/folders/{ch_id}",
            "thumbnails_folder_id": thumb_fid,
            "uploaded_videos_new": uploaded_vids,
            "uploaded_thumbs_new": uploaded_thumbs,
            "total_in_folder": len(files_info),
            "skipped_missing_local": skipped_missing,
            "items": files_info,
        }
        print(f"  ✅ [{ch}] new_vids={uploaded_vids}, new_thumbs={uploaded_thumbs}, missing_local={skipped_missing}", flush=True)

    MAP_FILE.write_text(json.dumps(sync_map, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n🎉 Saved map to {MAP_FILE}", flush=True)


if __name__ == "__main__":
    main()
