"""
produce_rust_tinytunes_demo.py
==============================
Generates 1 beautiful 60fps TinyTunes Rainbow 1-to-5 video rendered by Rust
(rust_tinytunes_anim.exe) + edge-tts child voice + xylophone music bed.
"""

import asyncio
import json
import shutil
import subprocess
import time
import wave
from pathlib import Path

import edge_tts
import numpy as np
from growth_optimizer import generate_high_ctr_thumbnail

BASE_DIR = Path(__file__).resolve().parent
RUST_DIR = BASE_DIR / "rust_tinytunes_anim"
OUT_DIR = BASE_DIR / "output" / "tinytunes" / "rust_demo"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FPS = 60


async def _tts(text: str, out_mp3: Path):
    await edge_tts.Communicate(text, "en-US-AnaNeural", rate="-6%", pitch="+6Hz").save(str(out_mp3))


def get_dur(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def make_bgm(dur: float, out_wav: Path):
    sr = 44100
    n = int(sr * dur)
    notes = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50, 783.99, 659.25]
    sig = np.zeros(n, dtype=np.float64)
    t = 0.0
    idx = 0
    while t < dur - 0.1:
        i0 = int(t * sr)
        ds = min(int(0.42 * sr), n - i0)
        lt = np.linspace(0, ds / sr, ds, endpoint=False)
        f = notes[idx % len(notes)]
        sig[i0:i0 + ds] += 0.13 * np.exp(-lt * 6.0) * (np.sin(2 * np.pi * f * lt) + 0.2 * np.sin(2 * np.pi * 2 * f * lt))
        t += 0.42
        idx += 1
    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main():
    t0 = time.time()
    out_mp4 = OUT_DIR / "tinytunes_rust_rainbow_1to5.mp4"
    thumb_jpg = OUT_DIR / "tinytunes_rust_rainbow_1to5_cover.jpg"
    voice_mp3 = OUT_DIR / "tmp_voice.mp3"
    bgm_wav = OUT_DIR / "tmp_bgm.wav"
    mix_m4a = OUT_DIR / "tmp_mix.m4a"

    text = (
        "Look at the beautiful rainbow! Let's count the rainbow colors from 1 to 5! "
        "1, Red! 2, Orange! 3, Yellow! 4, Green! 5, Blue! "
        "Yay! Five bright rainbow colors! Great job!"
    )
    asyncio.run(_tts(text, voice_mp3))
    dur = max(14.0, get_dur(voice_mp3) + 0.8)
    make_bgm(dur, bgm_wav)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(voice_mp3), "-i", str(bgm_wav),
        "-filter_complex", "[1:a]volume=0.28[b];[0:a][b]amix=inputs=2:duration=first:dropout_transition=1[a]",
        "-map", "[a]", "-c:a", "aac", "-b:a", "192k", str(mix_m4a),
    ], check=True)

    print("Building Rust renderer (--release)...", flush=True)
    subprocess.run(["cargo", "build", "--release"], cwd=str(RUST_DIR), check=True)
    exe = RUST_DIR / "target" / "release" / "rust_tinytunes_anim.exe"

    total_frames = int(dur * FPS)
    t_ren0 = time.time()
    rust_proc = subprocess.Popen([str(exe), str(total_frames)], stdout=subprocess.PIPE)
    ff_proc = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS),
        "-i", "-", "-i", str(mix_m4a),
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4),
    ], stdin=rust_proc.stdout)
    rust_proc.stdout.close()
    ff_proc.wait()
    rust_proc.wait()
    ren_sec = time.time() - t_ren0

    for p in (voice_mp3, bgm_wav, mix_m4a):
        p.unlink(missing_ok=True)

    generate_high_ctr_thumbnail(out_mp4, "RAINBOW 1 TO 5!", "tinytunes", thumb_jpg)
    print(f"✅ Rust rendered {total_frames} frames ({dur:.1f}s @ 60fps) in {ren_sec:.2f}s -> {out_mp4.name}", flush=True)
    print(f"Total elapsed: {time.time() - t0:.2f}s", flush=True)


if __name__ == "__main__":
    main()
