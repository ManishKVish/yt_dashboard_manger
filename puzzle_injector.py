"""
Load all puzzle batches into sharper_daily queue, generate clickbait thumbnails,
and prioritize the last 3 generated videos as Next 3.
"""
import datetime as _dt
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
SHARPER_QUEUE = BASE_DIR / "channels" / "sharper_daily" / "queue_database.json"
THUMBS_DIR = BASE_DIR / "output" / "thumbnails"
MOTION_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles")
PUZZLE20_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\20-second-puzzle\output")

CLICKBAIT_HOOKS = {
    "card": ("99% LOSE THE CARD!", "DON'T BLINK"),
    "mot": ("98% FAIL THIS TRACK!", "EYES ON TARGET"),
    "matrix": ("ONLY 1% FIND IT!", "GENIUS TEST"),
    "laser": ("WHICH ONE SURVIVES?", "95% GUESS WRONG"),
    "rocket": ("CAN YOU STOP IT?", "10 SEC TEST"),
    "sketch": ("ONLY 2% SPOT IT!", "IQ 130+ TEST"),
    "car": ("98% LOSE THE CAR!", "WATCH CLOSELY"),
    "math": ("95% FAIL THIS MATH!", "GENIUS ONLY"),
}


def _get_font(size: int):
    for fp in [
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
    ]:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _pick_hook(vid_id: str, ptype: str):
    key = (vid_id + " " + ptype).lower()
    for k, v in CLICKBAIT_HOOKS.items():
        if k in key:
            return v
    return ("99% FAIL THIS!", "SOLVE IN 10s")


def _extract_frame(media_path: Path, out_jpg: Path) -> bool:
    if media_path.suffix.lower() in (".png", ".jpg", ".jpeg"):
        try:
            with Image.open(media_path) as im:
                im.convert("RGB").resize((720, 1280), Image.Resampling.LANCZOS).save(out_jpg, quality=90)
            return True
        except Exception:
            return False
    for sec in ("4", "2", "0.5"):
        cmd = [
            "ffmpeg", "-y", "-ss", sec, "-i", str(media_path),
            "-frames:v", "1", "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280",
            "-q:v", "3", str(out_jpg)
        ]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode == 0 and out_jpg.exists() and out_jpg.stat().st_size > 5000:
            return True
    return False


def make_clickbait_thumbnail(media_path: Path, out_jpg: Path, top_text: str, badge_text: str) -> bool:
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_jpg = out_jpg.with_suffix(".raw.jpg")
    if not _extract_frame(media_path, tmp_jpg):
        return False
    try:
        with Image.open(tmp_jpg) as im:
            img = im.convert("RGB")
        draw = ImageDraw.Draw(img)
        w, h = img.size

        # Bold red/yellow clickbait border
        draw.rectangle([0, 0, w - 1, h - 1], outline=(255, 215, 0), width=14)
        draw.rectangle([14, 14, w - 15, h - 15], outline=(220, 20, 20), width=8)

        # Top clickbait banner
        banner_h = 165
        draw.rectangle([22, 22, w - 22, 22 + banner_h], fill=(205, 15, 15), outline=(255, 220, 0), width=6)
        f_top = _get_font(62)
        bbox = draw.textbbox((0, 0), top_text, font=f_top)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = max(30, (w - tw) // 2)
        ty = 22 + (banner_h - th) // 2 - 8
        draw.text((tx + 4, ty + 4), top_text, font=f_top, fill=(0, 0, 0))
        draw.text((tx, ty), top_text, font=f_top, fill=(255, 235, 0))

        # Center-right red target circle for visual clickbait pop
        cx, cy, r = w // 2, h // 2, 110
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 30, 30), width=12)
        draw.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], outline=(255, 225, 0), width=4)

        # Bottom badge
        b_h = 110
        draw.rectangle([60, h - b_h - 40, w - 60, h - 40], fill=(15, 15, 20), outline=(255, 215, 0), width=6)
        f_bot = _get_font(52)
        bb2 = draw.textbbox((0, 0), badge_text, font=f_bot)
        bw, bh = bb2[2] - bb2[0], bb2[3] - bb2[1]
        draw.text(((w - bw) // 2, h - b_h - 40 + (b_h - bh) // 2 - 6), badge_text, font=f_bot, fill=(255, 255, 255))

        img.save(out_jpg, quality=92)
        return True
    finally:
        if tmp_jpg.exists():
            tmp_jpg.unlink(missing_ok=True)


def _collect_all_puzzles() -> list[dict]:
    items = []
    # 1. v3_final_30s
    mf = MOTION_DIR / "v3_final_30s" / "final_30s_manifest.json"
    if mf.exists():
        for idx, e in enumerate(json.loads(mf.read_text(encoding="utf-8")), 1):
            fp = Path(e["file"])
            if fp.exists():
                items.append({
                    "id": f"final30s_{fp.stem}",
                    "title": f"{e.get('name', fp.stem)} — 99% Fail! 🧠 #Shorts",
                    "file": fp,
                    "answer": str(e.get("answer", "")),
                    "type": "v3_final_30s",
                })

    # 2. batch_20, batch_15, batch_10
    for bname in ("batch_20", "batch_15", "batch_10"):
        bmf = MOTION_DIR / bname / f"{bname}_manifest.json"
        if bmf.exists():
            for e in json.loads(bmf.read_text(encoding="utf-8")):
                fp = Path(e["file"])
                if fp.exists():
                    style = e.get("style", e.get("id", fp.stem))
                    items.append({
                        "id": f"{bname}_{e.get('id', fp.stem)}",
                        "title": f"Only 1% Solve This! {style[:42]} 🧠 #Shorts",
                        "file": fp,
                        "answer": str(e.get("answer", "")),
                        "type": e.get("type", bname),
                    })

    # 3. batch_car_01
    cmf = MOTION_DIR / "batch_car_01" / "batch_car_01_manifest.json"
    if cmf.exists():
        for e in json.loads(cmf.read_text(encoding="utf-8")):
            fp = Path(e["file"])
            if fp.exists():
                items.append({
                    "id": f"car_batch01_{e['index']:02d}",
                    "title": e.get("yt_title", fp.stem)[:70],
                    "file": fp,
                    "answer": str(e.get("answer", "")),
                    "type": e.get("type", "car_puzzle"),
                    "yt_description": e.get("yt_description", ""),
                    "yt_tags": e.get("yt_tags", []),
                    "ig_caption": e.get("ig_caption", ""),
                    "fb_caption": e.get("fb_caption", ""),
                    "pinned_comment": e.get("pinned_comment_bait", ""),
                })

    # 4. 20-second-puzzle math/spot videos
    if PUZZLE20_DIR.exists():
        for fp in sorted(PUZZLE20_DIR.rglob("*.mp4")):
            if "test_" in fp.name.lower():
                continue
            items.append({
                "id": f"puz20_{fp.stem}",
                "title": f"95% Fail This Brain Teaser! {fp.stem.replace('_', ' ').title()[:36]} 🧠 #Shorts",
                "file": fp,
                "answer": "",
                "type": "math_puzzle",
            })
    return items


def inject_all_puzzles_and_thumbs(regenerate_thumbs: bool = False) -> dict:
    queue = json.loads(SHARPER_QUEUE.read_text(encoding="utf-8")) if SHARPER_QUEUE.exists() else []
    existing_ids = {it.get("id") for it in queue}
    existing_files = {Path(it.get("video_path", "")).name for it in queue if it.get("video_path")}
    existing_files |= {it.get("video_file", "") for it in queue if it.get("video_file")}

    added = 0
    for e in _collect_all_puzzles():
        fp = e["file"]
        if e["id"] in existing_ids or fp.name in existing_files:
            continue
        title = e["title"]
        desc = e.get("yt_description") or f"{title}\n\nComment your answer below! 🧠🔥\n#Shorts #Puzzle #BrainTeaser #IQTest"
        tags = e.get("yt_tags") or ["shorts", "puzzle", "brainteaser", "iqtest", "riddle"]
        queue.append({
            "id": e["id"],
            "slug": e["id"],
            "channel": "sharper_daily",
            "title": title[:60],
            "hook": "99% FAIL THIS!",
            "yt_title": title,
            "description": desc,
            "tags": tags,
            "ig_caption": e.get("ig_caption") or f"{title}\nComment your answer! 👇🧠 #puzzle #brainteaser #reels",
            "fb_caption": e.get("fb_caption") or f"{title}\nComment your answer! 👇🧠",
            "pinned_comment": e.get("pinned_comment") or f"Drop your answer before checking! Solution: {e['answer']}",
            "answer": e["answer"],
            "video_file": fp.name,
            "video_path": str(fp),
            "thumbnail_file": "",
            "thumbnail_path": "",
            "type": e["type"],
            "is_image_only": fp.suffix.lower() in (".png", ".jpg", ".jpeg"),
            "status": "SCHEDULED",
            "order": 500,
            "generated_at": _dt.datetime.utcnow().isoformat() + "Z",
            "published_at": None,
            "live_urls": {},
        })
        existing_ids.add(e["id"])
        existing_files.add(fp.name)
        added += 1

    # Generate clickbait thumbnails for all SCHEDULED items
    thumbs_created = 0
    scheduled = [it for it in queue if it.get("status") == "SCHEDULED"]
    for it in scheduled:
        vp = Path(it.get("video_path", ""))
        if not vp.exists():
            continue
        thumb_name = f"{it['id']}_clickbait.jpg"
        thumb_out = THUMBS_DIR / thumb_name
        if regenerate_thumbs or not thumb_out.exists() or it.get("thumbnail_file") != thumb_name:
            top_txt, bot_txt = _pick_hook(it["id"], it.get("type", ""))
            if make_clickbait_thumbnail(vp, thumb_out, top_txt, bot_txt):
                it["thumbnail_file"] = thumb_name
                it["thumbnail_path"] = str(thumb_out)
                thumbs_created += 1
        else:
            it["thumbnail_file"] = thumb_name
            it["thumbnail_path"] = str(thumb_out)

    # Prioritize last 3 generated videos (.mp4) as order 1, 2, 3
    def _mtime(it):
        p = Path(it.get("video_path", ""))
        return p.stat().st_mtime if p.exists() else 0.0

    sched_videos = sorted(
        [it for it in scheduled if not it.get("is_image_only")],
        key=_mtime,
        reverse=True,
    )
    top3_ids = {it["id"] for it in sched_videos[:3]}
    for idx, it in enumerate(sched_videos[:3], 1):
        it["order"] = idx
    next_order = 10
    for it in scheduled:
        if it["id"] not in top3_ids:
            it["order"] = next_order
            next_order += 1

    SHARPER_QUEUE.parent.mkdir(parents=True, exist_ok=True)
    SHARPER_QUEUE.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "ok": True,
        "added": added,
        "thumbs_created": thumbs_created,
        "total_scheduled": len(scheduled),
        "next_3": [it["video_file"] for it in sched_videos[:3]],
    }


if __name__ == "__main__":
    print(json.dumps(inject_all_puzzles_and_thumbs(regenerate_thumbs=True), indent=2))
