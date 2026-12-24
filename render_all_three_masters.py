import os
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
FONTS_DIR = BASE_DIR / "assets" / "fonts"
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"
ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")

OUTPUT_DIR.mkdir(exist_ok=True)

topics = [
    {
        "id": "vehicles",
        "name": "Different Vehicle Names",
        "hook_ai": TEMP_DIR / "minimax_vehicle_hook.mp4",
        "segs": [TEMP_DIR / "vehicle_seg2.mp4", TEMP_DIR / "vehicle_seg3.mp4", TEMP_DIR / "vehicle_seg4.mp4"],
        "audio": TEMP_DIR / "vehicles_mastered_audio.aac",
        "ass": TEMP_DIR / "vehicles_safe_zone_subtitles.ass",
        "out": OUTPUT_DIR / "PREVIEW_ONLY_vehicles_safe_zone_master.mp4",
        "prefix": "veh"
    },
    {
        "id": "fruits",
        "name": "Fruit Names",
        "hook_ai": TEMP_DIR / "minimax_fruit_hook.mp4",
        "segs": [TEMP_DIR / "fruit_seg2.mp4", TEMP_DIR / "fruit_seg3.mp4", TEMP_DIR / "fruit_seg4.mp4"],
        "audio": TEMP_DIR / "fruits_mastered_audio.aac",
        "ass": TEMP_DIR / "fruits_safe_zone_subtitles.ass",
        "out": OUTPUT_DIR / "PREVIEW_ONLY_fruits_safe_zone_master.mp4",
        "prefix": "fruit"
    },
    {
        "id": "numbers",
        "name": "Fun Number Counting",
        "hook_ai": TEMP_DIR / "minimax_number_hook.mp4",
        "segs": [TEMP_DIR / "number_seg2.mp4", TEMP_DIR / "number_seg3.mp4", TEMP_DIR / "number_seg4.mp4"],
        "audio": TEMP_DIR / "numbers_mastered_audio.aac",
        "ass": TEMP_DIR / "numbers_safe_zone_subtitles.ass",
        "out": OUTPUT_DIR / "PREVIEW_ONLY_numbers_safe_zone_master.mp4",
        "prefix": "num"
    }
]

def render_topic(t):
    tid = t["id"]
    print(f"\n==========================================")
    print(f"MASTERING: {t['name']} ({tid})")
    print(f"==========================================")
    
    # Check if out exists and is newer than ass
    if t["out"].exists() and t["out"].stat().st_size > 5000000:
        if t["out"].stat().st_mtime > t["ass"].stat().st_mtime:
            print(f"[*] Already rendered and up to date: {t['out'].name}")
            return
        else:
            print(f"[*] ASS file newer than output video, re-rendering {t['out'].name}...")

    # 1. Scale AI Hook
    scaled_ai = TEMP_DIR / f"scaled_ai_{tid}_scene1.mp4"
    if not scaled_ai.exists() or scaled_ai.stat().st_size < 100000:
        print(f"[1] Scaling Minimax hook to 1080x1920 (5.5s)...")
        subprocess.run([
            "ffmpeg", "-y", "-i", str(t["hook_ai"]),
            "-t", "5.5",
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
            "-preset", "fast", "-crf", "18",
            str(scaled_ai)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    # 2. Concat
    concat_txt = TEMP_DIR / f"concat_{tid}.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        f.write(f"file '{scaled_ai.resolve()}'\n")
        for seg in t["segs"]:
            f.write(f"file '{seg.resolve()}'\n")
    
    raw_concat = TEMP_DIR / f"raw_{tid}_concat.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c", "copy",
        str(raw_concat)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"[2] Stitched video segments: {raw_concat.stat().st_size} bytes")

    # 3. Master with Audio + ASS Subtitles + Logo
    sub_escaped = str(t["ass"]).replace("\\", "/").replace(":", "\\:")
    fonts_escaped = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")

    filter_str = (
        f"[2:v]scale=130:130,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-65)*(X-65)+(Y-65)*(Y-65),65*65),255,0)'[logo];"
        f"[0:v][logo]overlay=W-w-50:60[vbranded];"
        f"[vbranded]subtitles='{sub_escaped}':fontsdir='{fonts_escaped}'[vfinal]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(raw_concat),
        "-i", str(t["audio"]),
        "-i", str(LOGO_FILE),
        "-filter_complex", filter_str,
        "-map", "[vfinal]",
        "-map", "1:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        str(t["out"])
    ]
    print(f"[3] Encoding final video with ASS subtitles and mastered audio...")
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"🎉 MASTER VIDEO CREATED: {t['out'].name} ({t['out'].stat().st_size / (1024*1024):.2f} MB)")

    # 4. Extract Snapshots for Review
    print(f"[4] Extracting snapshot frames...")
    snapshot_times = [
        ("00:00:04.80", f"{t['prefix']}_sz_frame1.jpg"),
        ("00:00:09.80", f"{t['prefix']}_sz_frame2.jpg"),
        ("00:00:15.00", f"{t['prefix']}_sz_frame3.jpg"),
        ("00:00:20.50", f"{t['prefix']}_sz_frame4.jpg")
    ]
    for ts, fname in snapshot_times:
        dest_snap = ARTIFACT_DIR / fname
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(t["out"]),
            "-ss", ts,
            "-vframes", "1", "-q:v", "2",
            str(dest_snap)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print(f"  ✅ Saved {fname}")

for top in topics:
    if top["hook_ai"].exists() and top["hook_ai"].stat().st_size > 100000:
        render_topic(top)
    else:
        print(f"[*] Skipping {top['name']}, hook video not ready yet: {top['hook_ai'].name}")
