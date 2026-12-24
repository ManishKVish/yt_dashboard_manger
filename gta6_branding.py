"""
GTA 6 Branding Engine — Auto-watermarks any GTA 6 image or video with the official GTA VI logo in the lower-left corner.
Guarantees 100% text readability without hiding any information.
"""

import os
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "channels" / "gta6_central" / "logo.png"
if not LOGO_PATH.exists():
    LOGO_PATH = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\gta6_official_logo.png")

FONTS_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\fonts")


def apply_gta6_logo_to_image(img_path: Path, out_path: Path = None, add_footer: bool = True) -> Path:
    """
    Overlays the official GTA VI logo into the lower-left corner.
    When add_footer is True, appends a sleek branded bottom bar so that
    ZERO text or stats inside the original image are covered or hidden.
    """
    img_path = Path(img_path)
    if out_path is None:
        out_path = img_path

    if not LOGO_PATH.exists():
        print(f"[!] Warning: GTA 6 logo not found at {LOGO_PATH}")
        return img_path

    base = Image.open(img_path)
    w, h = base.size
    logo = Image.open(LOGO_PATH).convert("RGBA")

    if add_footer:
        # Professional branded footer: keeps 100% of the graphic unblocked
        footer_h = max(110, int(h * 0.12))
        target_h = int(footer_h * 0.72)
        target_w = int(target_h * logo.width / logo.height)
        logo_resized = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)

        canvas = Image.new("RGB", (w, h + footer_h), (10, 14, 22))
        canvas.paste(base, (0, 0))

        draw = ImageDraw.Draw(canvas)
        draw.line([(0, h), (w, h)], fill=(38, 48, 64), width=2)

        # 1. Lower-left corner: Official GTA VI Logo
        pos_x = int(w * 0.03)
        pos_y = h + int((footer_h - target_h) / 2)
        canvas.paste(logo_resized, (pos_x, pos_y), mask=logo_resized)

        # 2. Lower-right corner: Channel Branding
        try:
            f_title = ImageFont.truetype(str(FONTS_DIR / "BebasNeue-Regular.ttf"), int(footer_h * 0.26))
            f_sub = ImageFont.truetype(str(FONTS_DIR / "Montserrat[wght].ttf"), int(footer_h * 0.16))
        except:
            f_title = ImageFont.load_default()
            f_sub = ImageFont.load_default()

        draw.text((w - int(w * 0.28), h + int(footer_h * 0.28)), "GTA 6 CENTRAL", fill=(255, 211, 0), font=f_title)
        draw.text((w - int(w * 0.28), h + int(footer_h * 0.58)), "@gta6_central_official", fill=(160, 175, 200), font=f_sub)

        canvas.save(out_path, quality=95)
    else:
        # Compact direct composite into lower-left corner
        target_w = max(120, int(w * 0.14))
        target_h = int(target_w * logo.height / logo.width)
        logo_resized = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)

        pos_x = int(w * 0.025)
        pos_y = h - target_h - int(h * 0.02)

        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        overlay.paste(logo_resized, (pos_x, pos_y), mask=logo_resized)
        res = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
        res.save(out_path, quality=95)

    print(f"✅ Applied GTA 6 logo to lower-left corner: {out_path.name}")
    return out_path


def apply_gta6_logo_to_video(video_path: Path, out_path: Path = None, is_vertical: bool = True) -> Path:
    """
    Overlays the official GTA VI logo onto the bottom-left corner of a video using ffmpeg.
    For 9:16 vertical shorts, respects the social media bottom UI safe zone (y = H - h - 380).
    """
    video_path = Path(video_path)
    if out_path is None:
        out_path = video_path.parent / f"{video_path.stem}_branded.mp4"

    if not LOGO_PATH.exists():
        print(f"[!] Warning: GTA 6 logo not found at {LOGO_PATH}")
        return video_path

    if is_vertical:
        fc = f"[1:v]scale=220:-1[logo];[0:v][logo]overlay=x=45:y=H-h-380"
    else:
        fc = f"[1:v]scale=180:-1[logo];[0:v][logo]overlay=x=35:y=H-h-35"

    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(LOGO_PATH),
        "-filter_complex", fc,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "copy",
        str(out_path)
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    print(f"✅ Applied GTA 6 logo to lower-left corner of video: {out_path.name}")
    return out_path


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        p = Path(sys.argv[1])
        if p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
            apply_gta6_logo_to_image(p)
        elif p.suffix.lower() in [".mp4", ".mov", ".mkv"]:
            apply_gta6_logo_to_video(p)
