"""Movie Budget & Box Office Breakdown Shorts Producer (9:16, 1080x1920, 30fps)."""
import asyncio
import math
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path
import edge_tts
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "output" / "movies"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FONTS_DIR = Path(r"C:\Windows\Fonts")

W, H, FPS = 1080, 1920, 30
VOICE = "en-US-AndrewMultilingualNeural"


def get_font(name: str, size: int):
    for cand in [FONTS_DIR / name, FONTS_DIR / "segoeuib.ttf", FONTS_DIR / "arialbd.ttf"]:
        if cand.exists():
            return ImageFont.truetype(str(cand), size)
    return ImageFont.load_default()


def synth_tts(text: str, out_mp3: Path) -> float:
    voices = [VOICE, VOICE, "en-US-AndrewNeural", "en-US-BrianMultilingualNeural", "en-US-GuyNeural"]
    last_err = None
    for i, v in enumerate(voices):
        try:
            asyncio.run(edge_tts.Communicate(text, voice=v, rate="+10%").save(str(out_mp3)))
            if out_mp3.exists() and out_mp3.stat().st_size > 200:
                time.sleep(0.8)
                out = subprocess.check_output([
                    "ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "csv=p=0", str(out_mp3)
                ], text=True).strip()
                return float(out)
        except Exception as e:
            last_err = e
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"TTS failed: {last_err}")


def gen_cinema_bgm(wav_path: Path, duration: float):
    sr = 44100
    n = int(duration * sr)
    frames = bytearray()
    freqs = [55.0, 82.41, 110.0, 164.81]
    for i in range(n):
        t = i / sr
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 1.8 * t)
        val = sum(math.sin(2 * math.pi * f * t) for f in freqs) * 0.04 * (0.6 + 0.4 * pulse)
        s = max(-32767, min(32767, int(val * 32767)))
        frames += struct.pack("<h", s)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(frames)


def render_movie_short(spec: dict) -> Path:
    slug = spec["slug"]
    work = OUT_DIR / f"_work_{slug}"
    work.mkdir(parents=True, exist_ok=True)

    # 1. Synthesize narration per beat
    beats = []
    cur = 0.0
    concat_inputs = []
    for idx, b in enumerate(spec["beats"]):
        mp3 = work / f"b{idx}.mp3"
        dur = synth_tts(b["say"], mp3)
        beats.append({**b, "start": cur, "end": cur + dur})
        cur += dur + 0.12
        concat_inputs.append(mp3)

    # Concatenate narration with 0.12s silence gaps + mix cinema BGM
    nar_wav = work / "narration.wav"
    cmd = ["ffmpeg", "-y"]
    flt = []
    for i, m in enumerate(concat_inputs):
        cmd += ["-i", str(m)]
        flt.append(f"[{i}:a]adelay=0|0,apad=pad_dur=0.12[a{i}]")
    joined = "".join(f"[a{i}]" for i in range(len(concat_inputs)))
    flt.append(f"{joined}concat=n={len(concat_inputs)}:v=0:a=1[nar]")
    cmd += ["-filter_complex", ";".join(flt), "-map", "[nar]", "-ar", "44100", "-ac", "1", str(nar_wav), "-loglevel", "error"]
    subprocess.run(cmd, check=True)

    bgm_wav = work / "bgm.wav"
    gen_cinema_bgm(bgm_wav, cur + 0.5)
    mix_aac = work / "mix.aac"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(nar_wav), "-i", str(bgm_wav),
        "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.35[b];[v][b]amix=inputs=2:duration=first[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(mix_aac), "-loglevel", "error"
    ], check=True)

    # 2. Pre-build static background
    bg = Image.new("RGB", (W, H), (8, 12, 22))
    bd = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / (H - 1)
        r = int(10 + 18 * math.sin(k * math.pi))
        g = int(14 + 14 * k)
        b = int(28 + 26 * (1 - k))
        bd.line([(0, y), (W, y)], fill=(r, g, b))

    f_brand = get_font("impact.ttf", 48)
    f_badge = get_font("segoeuib.ttf", 28)
    f_title = get_font("segoeuib.ttf", 38)
    f_sub = get_font("segoeuib.ttf", 34)
    f_num = get_font("impact.ttf", 52)
    f_verdict = get_font("impact.ttf", 64)

    out_mp4 = OUT_DIR / f"{slug}.mp4"
    total_frames = int((cur + 0.3) * FPS)
    enc = subprocess.Popen([
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(mix_aac),
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out_mp4),
    ], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    rows = spec["rows"]
    max_val = max(r["gross_m"] for r in rows)

    for fn in range(total_frames):
        t = fn / FPS
        frame = bg.copy()
        d = ImageDraw.Draw(frame)

        # Header
        d.rectangle([0, 0, W, 145], fill=(12, 16, 28))
        d.line([(0, 145), (W, 145)], fill=(255, 195, 35), width=4)
        d.text((54, 46), "BOX OFFICE NUMBERS", font=f_brand, fill=(255, 210, 60))
        d.rounded_rectangle([730, 42, 1026, 102], radius=24, fill=(220, 38, 38))
        d.text((878, 72), spec["kicker"], font=f_badge, fill=(255, 255, 255), anchor="mm")

        # Topic headline
        d.rounded_rectangle([54, 175, 1026, 305], radius=20, fill=(18, 26, 44), outline=(56, 189, 248), width=3)
        d.text((540, 240), spec["headline"], font=f_title, fill=(255, 255, 255), anchor="mm")

        # Animated Bars
        y0 = 360
        row_h = 205 if len(rows) <= 5 else 175
        prog_global = min(1.0, t / max(4.0, cur * 0.72))
        for idx, r in enumerate(rows):
            ry = y0 + idx * row_h
            # Row card
            d.rounded_rectangle([54, ry, 1026, ry + row_h - 22], radius=18, fill=(16, 22, 38), outline=(45, 58, 86), width=2)
            d.text((82, ry + 34), f"#{idx + 1}  {r['name']}", font=f_sub, fill=(255, 255, 255), anchor="lm")
            d.text((998, ry + 34), r["verdict"], font=f_badge, fill=r.get("color", (34, 197, 94)), anchor="rm")

            # Staggered animation per row
            u = max(0.0, min(1.0, (prog_global - idx * 0.08) / 0.45))
            u = 1 - (1 - u) ** 3

            # Budget bar (Amber)
            bw = max(8, int(620 * (r["budget_m"] / max_val) * u))
            d.rounded_rectangle([82, ry + 68, 82 + bw, ry + 96], radius=8, fill=(245, 158, 11))
            d.text((96 + bw, ry + 82), f"Budget: ${r['budget_m']}M", font=f_badge, fill=(253, 224, 71), anchor="lm")

            # Box Office bar (Emerald/Cyan)
            gw = max(8, int(620 * (r["gross_m"] / max_val) * u))
            d.rounded_rectangle([82, ry + 108, 82 + gw, ry + 142], radius=8, fill=(16, 185, 129))
            cur_g = r["gross_m"] * u
            lbl = f"${cur_g / 1000:.2f}B" if cur_g >= 1000 else f"${int(cur_g)}M"
            d.text((96 + gw, ry + 125), f"Box Office: {lbl}", font=f_badge, fill=(110, 231, 183), anchor="lm")

        # Active beat caption pill
        active = next((b for b in beats if b["start"] <= t <= b["end"] + 0.12), beats[-1])
        d.rounded_rectangle([74, 1545, 1006, 1735], radius=24, fill=(10, 14, 24), outline=(255, 210, 60), width=3)
        d.text((540, 1640), active["show"], font=f_num, fill=(255, 255, 255), anchor="mm", align="center")

        # Footer CTA
        d.text((540, 1815), spec["cta"], font=f_sub, fill=(56, 189, 248), anchor="mm")
        enc.stdin.write(frame.tobytes())

    enc.stdin.close()
    enc.wait()
    print(f"✅ Rendered {out_mp4} ({cur:.1f}s, {out_mp4.stat().st_size/1e6:.1f} MB)", flush=True)
    return out_mp4


SAMPLES = [
    {
        "slug": "movie_2026_top_hits",
        "kicker": "2026 TOP HITS",
        "headline": "2026 Highest-Grossing Movies (Budget vs Gross)",
        "cta": "WHICH ONE WAS YOUR FAVORITE? COMMENT!",
        "rows": [
            {"name": "Spider-Man: Brand New Day", "budget_m": 225, "gross_m": 2540, "verdict": "11.3x MEGA HIT"},
            {"name": "The Odyssey", "budget_m": 250, "gross_m": 1810, "verdict": "7.2x HIT"},
            {"name": "Avengers: Doomsday", "budget_m": 400, "gross_m": 1710, "verdict": "4.3x HIT"},
            {"name": "Toy Story 5", "budget_m": 200, "gross_m": 1150, "verdict": "5.8x HIT"},
            {"name": "Michael", "budget_m": 150, "gross_m": 1030, "verdict": "6.9x HIT"},
        ],
        "beats": [
            {"say": "These five movies crushed the twenty twenty six worldwide box office.", "show": "TOP 5 MOVIES OF 2026"},
            {"say": "At number five, Michael earned one point zero three billion on a one hundred fifty million budget.", "show": "#5 MICHAEL: $1.03B"},
            {"say": "Number four, Toy Story five crossed one point one five billion.", "show": "#4 TOY STORY 5: $1.15B"},
            {"say": "Number three, Avengers Doomsday hit one point seven one billion, even with a massive four hundred million budget.", "show": "#3 AVENGERS: $1.71B"},
            {"say": "Number two, Nolan's The Odyssey reached one point eight one billion.", "show": "#2 THE ODYSSEY: $1.81B"},
            {"say": "And number one, Spider-Man Brand New Day dominated the year with two point five four billion.", "show": "#1 SPIDER-MAN: $2.54B"},
        ],
    },
    {
        "slug": "movie_dec_2026_doomsday",
        "kicker": "DEC 2026 HIT",
        "headline": "December 2026 Box Office: Budget vs Earnings",
        "cta": "DID YOU WATCH DOOMSDAY YET? COMMENT!",
        "rows": [
            {"name": "Avengers: Doomsday (Dec 18)", "budget_m": 400, "gross_m": 1710, "verdict": "4.3x BLOCKBUSTER"},
            {"name": "Hunger Games: Sunrise", "budget_m": 115, "gross_m": 600, "verdict": "5.2x HIT"},
            {"name": "King (Dec Global/India)", "budget_m": 75, "gross_m": 185, "verdict": "2.5x HIT"},
        ],
        "beats": [
            {"say": "December twenty twenty six belonged to one massive holiday blockbuster.", "show": "DECEMBER 2026\nBOX OFFICE"},
            {"say": "Avengers Doomsday launched December eighteenth on an estimated four hundred million dollar budget.", "show": "BUDGET: ~$400M"},
            {"say": "It opened to three hundred sixty five million in the US alone and passed one point seven one billion worldwide.", "show": "EARNED: $1.71B+"},
            {"say": "Meanwhile Hunger Games Sunrise hit six hundred million on a one hundred fifteen million budget.", "show": "HUNGER GAMES: $600M+"},
            {"say": "And King crossed eighteen hundred crore globally for a huge December run.", "show": "KING: ₹1500+ CRORE"},
            {"say": "Which December hit surprised you most? Drop a comment and follow.", "show": "COMMENT & FOLLOW!"},
        ],
    },
]

if __name__ == "__main__":
    for s in SAMPLES:
        render_movie_short(s)
