import os
import sys
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "topic_images"
OUTPUT_DIR = BASE_DIR / "output"
THUMB_DIR = OUTPUT_DIR / "thumbnails"
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"
PARTICLE_FILE = TEMP_DIR / "particles_dreamy_master.mp4"

OUTPUT_DIR.mkdir(exist_ok=True)
THUMB_DIR.mkdir(exist_ok=True)

# 1. Scale Minimax AI Clip (5.5s) to exact 1080x1920 @ 30 FPS
ai_clip = TEMP_DIR / "minimax_london_hook.mp4"
scaled_ai = TEMP_DIR / "scaled_ai_london_scene1.mp4"

if not ai_clip.exists():
    print(f"❌ Error: {ai_clip} does not exist!")
    sys.exit(1)

print("[1] Scaling Minimax AI Scene 1 to 1080x1920 @ 30 FPS (5.5s)...")
subprocess.run([
    "ffmpeg", "-y", "-i", str(ai_clip),
    "-t", "5.5",
    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
    "-preset", "fast", "-crf", "18",
    str(scaled_ai)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Scaled AI Scene 1 ready: {scaled_ai} ({scaled_ai.stat().st_size} bytes)")

# 2. Polish Scenes 2, 3, 4 with sensory diffuse glow
def polish_scene(src_path: Path, out_path: Path):
    with Image.open(src_path) as im:
        im = im.convert("RGB")
        # Gentle contrast & vibrance boost
        im = ImageEnhance.Color(im).enhance(1.08)
        im = ImageEnhance.Contrast(im).enhance(1.05)
        # Soft bloom
        blurred = im.filter(ImageFilter.GaussianBlur(radius=4))
        bloom = Image.blend(im, blurred, alpha=0.15)
        sharp = ImageEnhance.Sharpness(bloom).enhance(1.2)
        sharp.save(out_path, quality=95)

polished_scenes = []
for idx in [2, 3, 4]:
    src = CACHE_DIR / f"london_scene{idx}.jpg"
    p_img = TEMP_DIR / f"polished_17_{idx}.jpg"
    polish_scene(src, p_img)
    polished_scenes.append(p_img)
print("✅ Polished scenes 2, 3, 4 with sensory bloom.")

# 3. Render Smooth Ken Burns Camera Motion for Scenes 2, 3, 4
durations = [6.5, 6.5, 6.5]
modes = ["smooth_zoom_in", "smooth_zoom_out", "panoramic_zoom_out"]
rendered_segs = [scaled_ai]

for idx, (p_img, dur, mode) in enumerate(zip(polished_scenes, durations, modes)):
    seg_file = TEMP_DIR / f"seg_17_{idx+2}.mp4"
    frames = int(dur * 30)

    if mode == "smooth_zoom_in":
        vf = f"scale=1080:1920:flags=lanczos,zoompan=z='min(1.02+0.12*(on/{frames}),1.14)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
    elif mode == "smooth_zoom_out":
        vf = f"scale=1080:1920:flags=lanczos,zoompan=z='max(1.14-0.12*(on/{frames}),1.02)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
    else: # panoramic_zoom_out
        vf = f"scale=1080:1920:flags=lanczos,zoompan=z='max(1.14-0.14*(on/{frames}),1.00)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"

    cmd_seg = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(p_img),
        "-t", str(dur),
        "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-preset", "veryfast", "-crf", "18",
        str(seg_file)
    ]
    subprocess.run(cmd_seg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    rendered_segs.append(seg_file)
    print(f"✅ Rendered Scene {idx+2} ({mode}): {seg_file.name} ({dur}s)")

# 4. Stitch Segments
concat_txt = TEMP_DIR / "concat_17.txt"
with open(concat_txt, "w", encoding="utf-8") as f:
    for s in rendered_segs:
        f.write(f"file '{s.resolve()}'\n")

raw_stitched = TEMP_DIR / "raw_stitched_17.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", str(concat_txt),
    "-c", "copy",
    str(raw_stitched)
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"✅ Stitched full 25.0s video: {raw_stitched.name}")

# 5. Generate Dynamic ASS Subtitles
sub_content = """[Script Info]
Title: London Bridge Sensory Soft
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: MainLyrics,Arial Black,72,&H0000F5FF,&H000000FF,&H00661100,&H80000000,-1,0,0,0,100,100,0,0,1,8,4,2,40,40,280,1
Style: AccentLyrics,Arial Black,76,&H0000FFFF,&H00FFFFFF,&H00802000,&H90000000,-1,0,0,0,103,103,0,0,1,10,5,2,40,40,280,1
Style: SoftHeader,Arial Black,50,&H00FFFFFF,&H0000FFFF,&H00802000,&H80000000,-1,0,0,0,100,100,0,0,1,6,3,8,40,40,240,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.80,0:00:03.50,SoftHeader,,0,0,0,,{\\fad(200,200)}⭐ Sing Along With Us! ⭐
Dialogue: 1,0:00:20.50,0:00:24.50,SoftHeader,,0,0,0,,{\\fad(200,250)}🚗 Save For Bedtime & Car Rides 🌙
Dialogue: 0,0:00:00.04,0:00:02.34,AccentLyrics,,0,0,0,,{\\fad(150,150)}London Bridge is falling down 🌉
Dialogue: 0,0:00:02.34,0:00:04.12,MainLyrics,,0,0,0,,{\\fad(150,150)}Falling down, falling down! ✨
Dialogue: 0,0:00:04.12,0:00:06.51,AccentLyrics,,0,0,0,,{\\fad(150,150)}London Bridge is falling down 🎶
Dialogue: 0,0:00:06.51,0:00:08.27,MainLyrics,,0,0,0,,{\\fad(150,150)}My fair lady! 👑
Dialogue: 0,0:00:08.27,0:00:11.12,AccentLyrics,,0,0,0,,{\\fad(150,150)}Build it up with iron bars 🛠️
Dialogue: 0,0:00:11.12,0:00:12.80,MainLyrics,,0,0,0,,{\\fad(150,150)}Iron bars, iron bars! 🌟
Dialogue: 0,0:00:12.80,0:00:15.31,AccentLyrics,,0,0,0,,{\\fad(150,150)}Build it up with iron bars 🏰
Dialogue: 0,0:00:15.31,0:00:16.99,MainLyrics,,0,0,0,,{\\fad(150,150)}My fair lady! 💖
Dialogue: 0,0:00:16.99,0:00:19.90,AccentLyrics,,0,0,0,,{\\fad(150,150)}Iron bars will bend and break ⚡
Dialogue: 0,0:00:19.90,0:00:21.70,MainLyrics,,0,0,0,,{\\fad(150,150)}Bend and break, bend and break! 🌸
Dialogue: 0,0:00:21.70,0:00:24.15,AccentLyrics,,0,0,0,,{\\fad(150,150)}Iron bars will bend and break 🌈
Dialogue: 0,0:00:24.15,0:00:25.00,MainLyrics,,0,0,0,,{\\fad(150,300)}My fair lady! ⭐
"""

sub_file = TEMP_DIR / "sub_17.ass"
with open(sub_file, "w", encoding="utf-8") as f:
    f.write(sub_content.strip())
print(f"✅ Subtitles generated: {sub_file.name}")

# 6. Composite Master Video
out_master = OUTPUT_DIR / "PREVIEW_ONLY_london_bridge_hybrid_ai.mp4"
soft_audio = TEMP_DIR / "soft_audio_17.aac"

filter_comp = (
    "[0:v][2:v]blend=all_mode=screen:all_opacity=0.75[vparticles];"
    "[3:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    "[vparticles][logo]overlay=W-w-50:60[vbranded];"
    "subtitles=filename='sub_17.ass'[vfinal]"
)

# Note: Subtitle path is relative because cwd=TEMP_DIR
master_cmd = [
    "ffmpeg", "-y",
    "-i", str(raw_stitched),
    "-i", str(soft_audio),
    "-stream_loop", "-1", "-i", str(PARTICLE_FILE),
    "-i", str(LOGO_FILE),
    "-filter_complex",
    "[0:v][2:v]blend=all_mode=screen:all_opacity=0.75[vparticles];"
    "[3:v]scale=150:150,format=yuva420p,geq=lum='p(X,Y)':a='if(lte((X-75)*(X-75)+(Y-75)*(Y-75),75*75),255,0)'[logo];"
    "[vparticles][logo]overlay=W-w-50:60[vbranded];"
    "[vbranded]subtitles=filename='sub_17.ass'[vfinal]",
    "-map", "[vfinal]",
    "-map", "1:a",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
    "-c:a", "aac", "-b:a", "192k",
    "-pix_fmt", "yuv420p",
    "-shortest",
    str(out_master)
]

print("[6] Compositing final master video...")
subprocess.run(master_cmd, cwd=str(TEMP_DIR), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
print(f"🎉 SUCCESS! Master Preview Video created: {out_master}")
print(f"Size: {out_master.stat().st_size} bytes ({out_master.stat().st_size / (1024*1024):.2f} MB)")

# 7. Extract Thumbnail
thumb_dest = THUMB_DIR / "thumbnail_topic_17.jpg"
shutil.copyfile(CACHE_DIR / "london_scene1.jpg", thumb_dest)
print(f"✅ Thumbnail saved to: {thumb_dest}")
