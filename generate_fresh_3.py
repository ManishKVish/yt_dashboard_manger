"""
generate_fresh_3.py
===================
Builds 3 viral Shorts (1080x1920) from REAL <7-day-old IShowSpeed & MrBeast clips:
  1. speed_backflip_20261208 (Dec 8, 2026)  - IShowSpeed vs Backflip Lamp
  2. speed_ronaldo_20261207  (Dec 7, 2026)  - IShowSpeed Reunited With Ronaldo in Shanghai
  3. mrbeast_gta6_20261205   (Dec 5, 2026)  - MrBeast Gaming: GTA 6 Without Breaking Any Laws
Uses non-generic hooks, Impact + Segoe UI Bold typography (zero tofu emojis), and timed meme SFX.
"""

import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TMP = BASE / "temp"
OUT = BASE / "output"
TH = BASE / "thumbnails"
SFX = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\audio_assets\meme_sfx")
SCR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\f7845f21-c6cd-419e-b5f0-25d1211c4213\scratch")

FONT_HEAD = r"C:\Windows\Fonts\impact.ttf"
FONT_SUB = r"C:\Windows\Fonts\segoeuib.ttf"


def make_vertical_hud_rgba(hook_l1: str, hook_l2: str, sub: str, cta: str, accent: tuple, out_png: Path):
    """Transparent RGBA overlay with top/bottom dark gradient scrim + crisp typography for 9:16 clips."""
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(0, 380):
        a = int(210 * ((1.0 - y / 380.0) ** 1.2))
        d.line([(0, y), (1080, y)], fill=(8, 10, 16, a))
    for y in range(1480, 1920):
        a = int(225 * (((y - 1480) / 440.0) ** 1.15))
        d.line([(0, y), (1080, y)], fill=(8, 10, 16, a))

    fh = ImageFont.truetype(FONT_HEAD, 72)
    fs = ImageFont.truetype(FONT_SUB, 36)
    fc = ImageFont.truetype(FONT_SUB, 40)

    d.text((540, 118), hook_l1, font=fh, fill=(255, 255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0, 255), anchor="mm")
    d.text((540, 206), hook_l2, font=fh, fill=(*accent, 255), stroke_width=6, stroke_fill=(0, 0, 0, 255), anchor="mm")
    d.rounded_rectangle([150, 268, 930, 334], radius=16, fill=(14, 18, 28, 225), outline=(*accent, 255), width=3)
    d.text((540, 301), sub, font=fs, fill=(255, 255, 255, 255), anchor="mm")

    d.rounded_rectangle([90, 1595, 990, 1685], radius=20, fill=(*accent, 245))
    d.text((540, 1640), cta, font=fc, fill=(10, 12, 18, 255), anchor="mm")
    im.save(out_png)


def make_widescreen_bg(hook_l1: str, hook_l2: str, sub: str, cta: str, accent: tuple, out_png: Path, footer: str = "GTA 6 CENTRAL  |  NEW MRBEAST GAMING CLIP"):
    """Dark studio frame for 16:9 MrBeast GTA 6 clip."""
    im = Image.new("RGB", (1080, 1920), (10, 12, 18))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 444, 1080, 456], fill=accent)
    d.rectangle([0, 1064, 1080, 1076], fill=accent)

    fh = ImageFont.truetype(FONT_HEAD, 74)
    fs = ImageFont.truetype(FONT_SUB, 38)
    fc = ImageFont.truetype(FONT_SUB, 40)

    d.text((540, 138), hook_l1, font=fh, fill=(255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0), anchor="mm")
    d.text((540, 232), hook_l2, font=fh, fill=accent, stroke_width=6, stroke_fill=(0, 0, 0), anchor="mm")
    d.rounded_rectangle([120, 306, 960, 378], radius=18, fill=(20, 24, 36), outline=accent, width=4)
    d.text((540, 342), sub, font=fs, fill=(255, 255, 255), anchor="mm")

    d.rounded_rectangle([70, 1210, 1010, 1306], radius=22, fill=accent)
    d.text((540, 1258), cta, font=fc, fill=(10, 12, 18), anchor="mm")
    d.text((540, 1385), footer, font=ImageFont.truetype(FONT_SUB, 28), fill=(175, 185, 205), anchor="mm")
    im.save(out_png)


def build_audio_chain(sfx_list):
    inputs = []
    chains = ["[0:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.95[a0]"]
    labels = ["[a0]"]
    idx = 2
    for sfx_name, delay_ms, vol in sfx_list:
        sp = SFX / sfx_name
        if sp.exists():
            inputs.extend(["-i", str(sp)])
            chains.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms},volume={vol}[as{idx}]")
            labels.append(f"[as{idx}]")
            idx += 1
    return inputs, chains, labels


def render_vertical(slug, src_mp4, dur, hook_l1, hook_l2, sub, cta, accent, sfx_list):
    ov_png = SCR / f"{slug}_ov.png"
    make_vertical_hud_rgba(hook_l1, hook_l2, sub, cta, accent, ov_png)
    out_mp4 = OUT / f"{slug}_master.mp4"
    out_th = TH / f"{slug}_thumb.jpg"
    kf = SCR / f"kf_{slug}.jpg"

    sfx_in, chains, labels = build_audio_chain(sfx_list)
    fc = (
        f"[0:v]trim=0:{dur},setpts=PTS-STARTPTS,scale=1080:1920:flags=lanczos,setsar=1,fps=30[v0];"
        f"[1:v]fps=30[ov];[v0][ov]overlay=0:0[vout];"
        + ";".join(chains) + f";{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0[aout]"
    )
    cmd = [
        "ffmpeg", "-y", "-i", str(src_mp4), "-loop", "1", "-i", str(ov_png), *sfx_in,
        "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]", "-t", str(dur),
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(out_mp4)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-ss", "3.0", "-i", str(out_mp4), "-frames:v", "1", str(out_th), "-loglevel", "error"], check=True)
    subprocess.run(["ffmpeg", "-y", "-ss", "5.0", "-i", str(out_mp4), "-frames:v", "1", str(kf), "-loglevel", "error"], check=True)
    print("RENDERED:", out_mp4.name, flush=True)


def render_mrbeast_widescreen(slug, src_mp4, dur, hook_l1, hook_l2, sub, cta, accent, sfx_list, footer="GTA 6 CENTRAL  |  NEW MRBEAST GAMING CLIP"):
    bg_png = SCR / f"{slug}_bg.png"
    make_widescreen_bg(hook_l1, hook_l2, sub, cta, accent, bg_png, footer=footer)
    out_mp4 = OUT / f"{slug}_master.mp4"
    out_th = TH / f"{slug}_thumb.jpg"
    kf = SCR / f"kf_{slug}.jpg"

    sfx_in, chains, labels = build_audio_chain(sfx_list)
    fc = (
        f"[0:v]trim=0:{dur},setpts=PTS-STARTPTS,scale=1080:608:flags=lanczos,setsar=1,fps=30[gp];"
        f"[1:v]fps=30[bg];[bg][gp]overlay=0:456[vout];"
        + ";".join(chains) + f";{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0[aout]"
    )
    cmd = [
        "ffmpeg", "-y", "-i", str(src_mp4), "-loop", "1", "-i", str(bg_png), *sfx_in,
        "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]", "-t", str(dur),
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(out_mp4)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-ss", "3.0", "-i", str(out_mp4), "-frames:v", "1", str(out_th), "-loglevel", "error"], check=True)
    subprocess.run(["ffmpeg", "-y", "-ss", "8.0", "-i", str(out_mp4), "-frames:v", "1", str(kf), "-loglevel", "error"], check=True)
    print("RENDERED:", out_mp4.name, flush=True)


if __name__ == "__main__":
    render_vertical(
        "speed_fresh_01_backflip_lamp",
        TMP / "speed_backflip_20261208.mp4",
        22.0,
        "SPEED BECAME THE",
        "PIXAR LAMP IN CHINA?!",
        "WAIT FOR THE BACKFLIP AT 0:12",
        "RATE THIS BACKFLIP 1-10!",
        (255, 220, 60),
        [("vine_boom.mp3", 150, 0.85), ("bonk.mp3", 11800, 0.95)],
    )
    render_vertical(
        "speed_fresh_02_ronaldo_shanghai",
        TMP / "speed_ronaldo_20261207.mp4",
        28.0,
        "SPEED MET RONALDO",
        "IN SHANGHAI?!",
        "HIS REACTION AT 0:10 IS UNREAL",
        "WHO ELSE SCREAMED WATCHING THIS?",
        (56, 189, 248),
        [("vine_boom.mp3", 150, 0.85), ("faaa.mp3", 9800, 0.90)],
    )
    render_mrbeast_widescreen(
        "mrbeast_fresh_03_gta6_nolaws",
        TMP / "mrbeast_gta6_20261205.mp4",
        33.0,
        "MRBEAST PLAYED GTA 6",
        "WITHOUT BREAKING 1 LAW?!",
        "HE STOPPED AT EVERY RED LIGHT",
        "COULD YOU DO THIS FOR 1 HOUR? YES/NO!",
        (255, 85, 110),
        [("vine_boom.mp3", 150, 0.85), ("bruh.mp3", 12500, 0.95)],
    )
    print("ALL 3 FRESH <7D SHORTS COMPLETE!", flush=True)
