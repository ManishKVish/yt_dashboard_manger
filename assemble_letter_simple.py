"""Assemble Flow clips into a 1080x1920 kids letter Short with capital badge & synced cheerful VO."""

import argparse
import asyncio
import os
import subprocess
import edge_tts
import numpy as np
from PIL import Image, ImageDraw
from scipy.io import wavfile


def make_logo_badge(logo_src: str, out_png: str, size: int = 136):
    im = Image.open(logo_src).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((4, 4, size - 5, size - 5), fill=255)
    badge = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ring = ImageDraw.Draw(badge)
    ring.ellipse((0, 0, size - 1, size - 1), fill=(255, 255, 255, 240))
    badge.paste(im, (0, 0), mask)
    badge.save(out_png)
    return out_png


def get_dur(path: str) -> float:
    return float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                path,
            ],
            text=True,
        ).strip()
    )


async def make_clip_tts(text: str, voice: str, rate: str, pitch: str, out_dir: str, idx: int):
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    audio = bytearray()
    async for ch in comm.stream():
        if ch["type"] == "audio":
            audio.extend(ch["data"])

    mp3 = os.path.join(out_dir, f"vo_{idx}.mp3")
    wav = os.path.join(out_dir, f"vo_{idx}.wav")
    with open(mp3, "wb") as f:
        f.write(audio)
    subprocess.run(
        ["ffmpeg", "-y", "-i", mp3, "-ar", "48000", "-ac", "2", wav],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return wav, get_dur(wav)


def write_ass(letter: str, events: list[tuple[float, float, str]], total_dur: float, path: str):
    def ts(sec: float) -> str:
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = sec % 60
        return f"{h}:{m:02d}:{s:05.2f}"

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Kids,Segoe UI,76,&H00FFFFFF,&H0000FFFF,&H00101828,&H80000000,-1,0,0,0,100,100,0,0,1,6,3,2,80,80,440,1
Style: BigLetter,Segoe UI,320,&H0000EAFF,&H0000FFFF,&H00101828,&H80000000,-1,0,0,0,100,100,0,0,1,12,5,7,80,80,200,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [
        f"Dialogue: 1,0:00:00.00,{ts(total_dur)},BigLetter,,0,0,0,,{{\\an7\\pos(90,210)}}{letter.upper()}"
    ]
    for st, en, txt in events:
        lines.append(f"Dialogue: 0,{ts(st)},{ts(en)},Kids,,0,0,0,,{txt}")

    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")


def make_bgm(dur: float, path: str):
    sr = 48000
    n = int(dur * sr)
    bgm = np.zeros((n, 2), dtype=np.float64)
    notes = [261.63, 392.00, 440.00, 392.00, 349.23, 329.63, 293.66, 261.63]
    step = 0.35
    for i in range(int(np.ceil(dur / step))):
        s0 = int(i * step * sr)
        s1 = min(n, int((i * step + 0.45) * sr))
        if s1 <= s0:
            break
        lt = np.arange(s1 - s0) / sr
        f = notes[i % len(notes)]
        env = np.exp(-lt * 7.5) * np.minimum(1.0, lt / 0.005)
        tone = (0.20 * np.sin(2 * np.pi * f * lt) + 0.05 * np.sin(2 * np.pi * f * 2 * lt)) * env
        bgm[s0:s1, 0] += tone
        bgm[s0:s1, 1] += tone
    wavfile.write(path, sr, (np.clip(bgm, -0.98, 0.98) * 32767).astype(np.int16))


async def run(args):
    os.makedirs(args.project, exist_ok=True)
    letter = args.letter.upper()
    clips = args.clips
    items = args.items
    if len(clips) != len(items):
        raise ValueError("clips and items counts must match")

    durs = [get_dur(c) for c in clips]
    fade = 0.4
    total_dur = sum(durs) - fade * (len(clips) - 1)

    # Calculate each clip's start time in the joined timeline
    clip_starts = [0.0]
    for i in range(1, len(clips)):
        clip_starts.append(clip_starts[-1] + durs[i - 1] - fade)

    voice = "en-US-AnaNeural"
    vo_paths = []
    vo_delays_ms = []
    caption_events = []

    for i, item in enumerate(items):
        phrase = f"{letter} for {item}!"
        wav, vdur = await make_clip_tts(phrase, voice, "+0%", "+8Hz", args.project, i)
        start_s = clip_starts[i] + 0.55
        end_s = min(total_dur - 0.1, max(start_s + vdur + 0.4, (clip_starts[i + 1] - 0.15) if i + 1 < len(clips) else total_dur - 0.15))
        vo_paths.append(wav)
        vo_delays_ms.append(int(round(start_s * 1000)))
        caption_events.append((start_s, end_s, phrase))

    ass_file = os.path.join(args.project, "captions.ass")
    write_ass(letter, caption_events, total_dur, ass_file)

    bgm_wav = os.path.join(args.project, "bgm.wav")
    make_bgm(total_dur, bgm_wav)

    logo_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.jpg")
    logo_png = os.path.join(args.project, "logo_badge.png")
    make_logo_badge(logo_src, logo_png, size=136)

    inputs = []
    for c in clips:
        inputs.extend(["-i", c])
    bgm_idx = len(clips)
    inputs.extend(["-i", bgm_wav])
    logo_idx = len(clips) + 1
    inputs.extend(["-i", logo_png])
    vo_start_idx = len(clips) + 2
    for vp in vo_paths:
        inputs.extend(["-i", vp])

    fc = []
    for i in range(len(clips)):
        fc.append(f"[{i}:v]scale=1080:1920:flags=lanczos,setsar=1[v{i}]")

    cur_v = "[v0]"
    cur_a = "[0:a]"
    offset = durs[0] - fade
    for i in range(1, len(clips)):
        nxt_v = f"[vx{i}]"
        nxt_a = f"[ax{i}]"
        fc.append(f"{cur_v}[v{i}]xfade=transition=fade:duration={fade}:offset={offset:.2f}{nxt_v}")
        fc.append(f"{cur_a}[{i}:a]acrossfade=d={fade}{nxt_a}")
        cur_v, cur_a = nxt_v, nxt_a
        offset += durs[i] - fade

    ass_esc = ass_file.replace("\\", "/").replace(":", r"\:")
    fc.append(f"{cur_v}ass='{ass_esc}'[vsub]")
    fc.append(f"[vsub][{logo_idx}:v]overlay=832:1662[vout]")
    fc.append(f"{cur_a}volume=0.14[ca]")
    fc.append(f"[{bgm_idx}:a]volume=0.18[b]")

    vo_labels = []
    for i, delay in enumerate(vo_delays_ms):
        lbl = f"[vo{i}]"
        fc.append(f"[{vo_start_idx + i}:a]adelay={delay}|{delay},apad=whole_dur={total_dur:.2f}[vo{i}]")
        vo_labels.append(lbl)

    fc.append(f"{''.join(vo_labels)}amix=inputs={len(vo_labels)}:duration=longest:normalize=0[vomix]")
    fc.append(f"[vomix][b][ca]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")

    out_mp4 = os.path.join(args.project, "final_short.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(fc),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{total_dur:.2f}",
            out_mp4,
        ],
        check=True,
    )
    print(f"Assembled {out_mp4} ({total_dur:.2f}s)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--project", required=True)
    p.add_argument("--letter", required=True)
    p.add_argument("--items", nargs="+", required=True)
    p.add_argument("--clips", nargs="+", required=True)
    asyncio.run(run(p.parse_args()))
