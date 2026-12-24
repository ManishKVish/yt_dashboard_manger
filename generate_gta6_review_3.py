"""
generate_gta6_review_3.py
=========================
Generates 3 GTA 6 Central review Shorts (1080x1920 @ 30fps) using:
  - Non-generic, high-curiosity hooks & specific comment-bait CTAs
  - Crisp Impact + Segoe UI Bold typography with thick stroke + glow (zero tofu emojis)
  - Clean gameplay framing (no overlapping legacy captions)
  - Meme SFX (vine_boom, bruh, faaa, gta_wasted, bonk) timed to hook & punchline beats
"""

import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
OUT = BASE / "output"
TH = BASE / "thumbnails"
SFX = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\audio_assets\meme_sfx")
SCR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\f7845f21-c6cd-419e-b5f0-25d1211c4213\scratch")
OUT.mkdir(parents=True, exist_ok=True)
TH.mkdir(parents=True, exist_ok=True)
SCR.mkdir(parents=True, exist_ok=True)

FONT_HEAD = r"C:\Windows\Fonts\impact.ttf"
FONT_SUB = r"C:\Windows\Fonts\segoeuib.ttf"

SPECS = [
    {
        "slug": "gta6_review_01_police_ai",
        "src": OUT / "gta6_cop_chase_bruh_master.mp4",
        "dur": 11.5,
        "crop": "960:580:60:670",
        "hook_l1": "GTA 6 COPS TRACK",
        "hook_l2": "YOUR LICENSE PLATE?!",
        "sub": "5-STAR AI NEVER LOSES YOU",
        "cta": "COULD YOU ESCAPE THIS? YES OR NO!",
        "accent": (255, 65, 95),
        "head_col": (255, 225, 65),
        "sfx": [("vine_boom.mp3", 150, 0.9), ("bruh.mp3", 6200, 1.0)],
    },
    {
        "slug": "gta6_review_02_jet_heist",
        "src": OUT / "gta6_jet_heist_emotional_damage_master.mp4",
        "dur": 12.0,
        "crop": "940:580:0:670",
        "hook_l1": "HE STOLE A MILITARY",
        "hook_l2": "JET AT 10 HP?!",
        "sub": "WAIT FOR THE MISSILE LOCK-ON",
        "cta": "WHAT WOULD YOU DO AT 0:08? COMMENT!",
        "accent": (56, 189, 248),
        "head_col": (255, 255, 255),
        "sfx": [("vine_boom.mp3", 150, 0.9), ("gta_wasted.mp3", 7400, 1.0)],
    },
    {
        "slug": "gta6_review_03_vice_physics",
        "src": OUT / "gta6_nextgen_graphics_melt_master.mp4",
        "dur": 14.0,
        "crop": "980:600:50:660",
        "hook_l1": "GTA 6 GRAPHICS JUST",
        "hook_l2": "BROKE REALITY!",
        "sub": "LOOK AT THOSE VICE CITY STREETS",
        "cta": "REAL LIFE OR GTA 6? GUESS BELOW!",
        "accent": (255, 195, 55),
        "head_col": (110, 235, 255),
        "sfx": [("vine_boom.mp3", 150, 0.85), ("faaa.mp3", 6800, 0.95)],
    },
]


def make_overlay_bg(spec: dict) -> Path:
    im = Image.new("RGB", (1080, 1920), (10, 12, 18))
    d = ImageDraw.Draw(im)
    ac = spec["accent"]

    # Subtle top & bottom dark gradient framing + neon accent dividers
    d.rectangle([0, 410, 1080, 422], fill=ac)
    d.rectangle([0, 1468, 1080, 1480], fill=ac)

    fh = ImageFont.truetype(FONT_HEAD, 76)
    fs = ImageFont.truetype(FONT_SUB, 38)
    fc = ImageFont.truetype(FONT_SUB, 42)

    d.text((540, 132), spec["hook_l1"], font=fh, fill=spec["head_col"], stroke_width=6, stroke_fill=(0, 0, 0), anchor="mm")
    d.text((540, 226), spec["hook_l2"], font=fh, fill=(255, 225, 65), stroke_width=6, stroke_fill=(0, 0, 0), anchor="mm")

    # Pill badge for sub-hook
    d.rounded_rectangle([140, 294, 940, 366], radius=18, fill=(22, 26, 38), outline=ac, width=4)
    d.text((540, 330), spec["sub"], font=fs, fill=(255, 255, 255), anchor="mm")

    # Bottom CTA pill
    d.rounded_rectangle([80, 1560, 1000, 1656], radius=22, fill=ac)
    d.text((540, 1608), spec["cta"], font=fc, fill=(10, 12, 18), anchor="mm")

    d.text((540, 1745), "GTA 6 CENTRAL  |  FOLLOW FOR DAILY CLIPS", font=ImageFont.truetype(FONT_SUB, 28), fill=(170, 180, 200), anchor="mm")

    p = SCR / f"{spec['slug']}_bg.png"
    im.save(p)
    return p


def render_one(spec: dict):
    bg_path = make_overlay_bg(spec)
    out_mp4 = OUT / f"{spec['slug']}_master.mp4"
    out_th = TH / f"{spec['slug']}_thumb.jpg"
    kf = SCR / f"kf_{spec['slug']}.jpg"

    inputs = ["-i", str(spec["src"]), "-loop", "1", "-i", str(bg_path)]
    audio_chains = ["[0:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.85[a0]"]
    mix_labels = ["[a0]"]
    idx = 2
    for sfx_name, delay_ms, vol in spec["sfx"]:
        sfx_path = SFX / sfx_name
        if sfx_path.exists():
            inputs.extend(["-i", str(sfx_path)])
            audio_chains.append(
                f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms},volume={vol}[as{idx}]"
            )
            mix_labels.append(f"[as{idx}]")
            idx += 1

    n_mix = len(mix_labels)
    fc = (
        f"[0:v]trim=0:{spec['dur']},setpts=PTS-STARTPTS,crop={spec['crop']},scale=1080:1046:flags=lanczos,setsar=1,fps=30[gp];"
        f"[1:v]fps=30,setsar=1[bg];"
        f"[bg][gp]overlay=0:422[vout];"
        + ";".join(audio_chains)
        + f";{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:normalize=0[aout]"
    )

    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", fc,
        "-map", "[vout]", "-map", "[aout]",
        "-t", str(spec["dur"]),
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-ss", "2.5", "-i", str(out_mp4), "-frames:v", "1", str(out_th), "-loglevel", "error"], check=True)
    subprocess.run(["ffmpeg", "-y", "-ss", "5.0", "-i", str(out_mp4), "-frames:v", "1", str(kf), "-loglevel", "error"], check=True)
    print(f"RENDERED: {out_mp4.name} | {out_th.name}", flush=True)


if __name__ == "__main__":
    for sp in SPECS:
        render_one(sp)
    print("ALL 3 GTA6 REVIEW SHORTS COMPLETE!", flush=True)
