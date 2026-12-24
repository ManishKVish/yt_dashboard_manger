"""
produce_rust_johny_demo.py
==========================
Generates a 60fps TinyTunes "Johny Johny Yes Papa" poem video rendered in Rust
with Papa (GuyNeural) + Johny (AnaNeural) dual-voice dialogue + cheerful nursery BGM.
"""

import asyncio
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


async def _gen_dialogue(out_dir: Path) -> list[Path]:
    lines = [
        ("en-US-GuyNeural", "-4%", "+0Hz", "Johny, Johny!"),
        ("en-US-AnaNeural", "-4%", "+8Hz", "Yes, Papa!"),
        ("en-US-GuyNeural", "-4%", "+0Hz", "Eating sugar?"),
        ("en-US-AnaNeural", "-4%", "+8Hz", "No, Papa!"),
        ("en-US-GuyNeural", "-4%", "+0Hz", "Telling lies?"),
        ("en-US-AnaNeural", "-4%", "+8Hz", "No, Papa!"),
        ("en-US-GuyNeural", "-4%", "+0Hz", "Open your mouth!"),
        ("en-US-AnaNeural", "+0%", "+10Hz", "Ha, ha, ha!"),
    ]
    files = []
    for idx, (voice, rate, pitch, txt) in enumerate(lines):
        p = out_dir / f"tmp_j_{idx}.mp3"
        await edge_tts.Communicate(txt, voice, rate=rate, pitch=pitch).save(str(p))
        files.append(p)
    return files


def get_dur(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def make_bgm(dur: float, out_wav: Path):
    sr = 44100
    n = int(sr * dur)
    notes = [523.25, 523.25, 587.33, 659.25, 523.25, 659.25, 587.33, 392.00]
    sig = np.zeros(n, dtype=np.float64)
    t = 0.0
    idx = 0
    while t < dur - 0.1:
        i0 = int(t * sr)
        ds = min(int(0.42 * sr), n - i0)
        lt = np.linspace(0, ds / sr, ds, endpoint=False)
        f = notes[idx % len(notes)]
        sig[i0:i0 + ds] += 0.12 * np.exp(-lt * 6.5) * (np.sin(2 * np.pi * f * lt) + 0.22 * np.sin(2 * np.pi * 2 * f * lt))
        t += 0.42
        idx += 1
    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main():
    out_mp4 = OUT_DIR / "tinytunes_rust_johny_johny.mp4"
    thumb_jpg = OUT_DIR / "tinytunes_rust_johny_johny_cover.jpg"
    voice_all = OUT_DIR / "tmp_johny_voice.mp3"
    bgm_wav = OUT_DIR / "tmp_johny_bgm.wav"
    mix_m4a = OUT_DIR / "tmp_johny_mix.m4a"

    parts = asyncio.run(_gen_dialogue(OUT_DIR))
    concat_txt = OUT_DIR / "tmp_concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.name}'" for p in parts), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "libmp3lame", str(voice_all)], check=True)

    dur = max(12.0, get_dur(voice_all) + 0.8)
    make_bgm(dur, bgm_wav)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(voice_all), "-i", str(bgm_wav),
        "-filter_complex", "[1:a]volume=0.28[b];[0:a][b]amix=inputs=2:duration=first:dropout_transition=1[a]",
        "-map", "[a]", "-c:a", "aac", "-b:a", "192k", str(mix_m4a),
    ], check=True)

    print("Building Rust renderer (--release)...", flush=True)
    subprocess.run(["cargo", "build", "--release"], cwd=str(RUST_DIR), check=True)
    exe = RUST_DIR / "target" / "release" / "rust_tinytunes_anim.exe"

    total_frames = int(dur * FPS)
    t0 = time.time()
    rust_proc = subprocess.Popen([str(exe), str(total_frames), "johny"], stdout=subprocess.PIPE)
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

    for p in [*parts, concat_txt, voice_all, bgm_wav, mix_m4a]:
        p.unlink(missing_ok=True)

    generate_high_ctr_thumbnail(out_mp4, "JOHNY JOHNY!", "tinytunes", thumb_jpg)
    print(f"✅ Rendered {out_mp4.name} ({dur:.1f}s @ 60fps) in {time.time() - t0:.2f}s", flush=True)


if __name__ == "__main__":
    main()
