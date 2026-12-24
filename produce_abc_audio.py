import os
import math
import struct
import wave
import asyncio
import subprocess
from pathlib import Path
import edge_tts

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"
TEMP_DIR.mkdir(exist_ok=True)

# 1. Voice segments with precise timing
async def generate_vocals():
    print("[1] Generating neural toddler vocals with edge-tts...")
    lines = [
        ("abc_vo_intro.mp3", "Welcome to Tiny Tunes!"),
        ("abc_vo_a.mp3", "A is for Apple! Ah, ah, Apple!"),
        ("abc_vo_b.mp3", "B is for Ball! Buh, buh, Ball!"),
        ("abc_vo_c.mp3", "C is for Cat! Kuh, kuh, Cat!"),
        ("abc_vo_d.mp3", "D is for Dog! Sing along with Tiny Tunes!")
    ]
    for fname, text in lines:
        dest = TEMP_DIR / fname
        # Sweet, gentle child voice
        communicate = edge_tts.Communicate(text, voice="en-US-AnaNeural", rate="+2%", pitch="+2Hz")
        await communicate.save(str(dest))
        print(f"  Generated {fname}: '{text}'")

asyncio.run(generate_vocals())

# 2. Synthesize Cheerful Gentle Marimba & Nursery Bells (24.5s)
print("[2] Synthesizing gentle acoustic marimba & music box soundtrack...")
sample_rate = 48000
duration_sec = 24.5
total_samples = int(duration_sec * sample_rate)
bpm = 116.0
beat_dur = 60.0 / bpm # ~0.517s per beat

notes = {
    'C3': 130.81, 'E3': 164.81, 'F3': 174.61, 'G3': 196.00, 'A3': 220.00,
    'C4': 261.63, 'D4': 293.66, 'E4': 329.63, 'F4': 349.23,
    'G4': 392.00, 'A4': 440.00, 'B4': 493.88, 'C5': 523.25,
    'D5': 587.33, 'E5': 659.25, 'G5': 783.99
}

# Gentle 4-bar progression: C -> G -> Am -> F
progression = [
    # Bar 1: C Major
    [('C3', 0.0, 0.4), ('C4', 0.0, 0.25), ('E4', 0.25, 0.25), ('G4', 0.5, 0.25), ('C5', 0.75, 0.25)],
    # Bar 2: G Major
    [('G3', 0.0, 0.4), ('G4', 0.0, 0.25), ('B4', 0.25, 0.25), ('D5', 0.5, 0.25), ('G4', 0.75, 0.25)],
    # Bar 3: A Minor
    [('A3', 0.0, 0.4), ('A4', 0.0, 0.25), ('C5', 0.25, 0.25), ('E5', 0.5, 0.25), ('A4', 0.75, 0.25)],
    # Bar 4: F Major
    [('F3', 0.0, 0.4), ('F4', 0.0, 0.25), ('A4', 0.25, 0.25), ('C5', 0.5, 0.25), ('F5', 0.75, 0.25)]
]
bar_duration = beat_dur * 2.0

samples_left = [0.0] * total_samples
samples_right = [0.0] * total_samples

curr_t = 0.0
bar_idx = 0
while curr_t < duration_sec:
    bar = progression[bar_idx % len(progression)]
    for note_name, offset, dur in bar:
        note_start_t = curr_t + (offset * beat_dur * 2.0)
        note_freq = notes.get(note_name, 440.0)
        start_s = int(note_start_t * sample_rate)
        len_s = int(dur * sample_rate * 1.5)
        for s in range(len_s):
            idx = start_s + s
            if idx >= total_samples:
                break
            t_rel = s / sample_rate
            # Soft acoustic marimba bell envelope: soft attack, gentle exponential decay
            env = math.exp(-4.5 * t_rel)
            val = 0.65 * math.sin(2.0 * math.pi * note_freq * t_rel) + 0.25 * math.sin(4.0 * math.pi * note_freq * t_rel)
            sample = val * env * 0.28
            samples_left[idx] += sample * 0.95
            samples_right[idx] += sample * 1.05

    # Gentle acoustic kick & shaker pulse on beats
    for b in range(2):
        beat_t = curr_t + (b * beat_dur)
        b_idx = int(beat_t * sample_rate)
        # Soft warm bass tap on beat 0
        if b == 0:
            for k in range(int(0.10 * sample_rate)):
                k_idx = b_idx + k
                if k_idx < total_samples:
                    t_k = k / sample_rate
                    f_k = 90.0 * math.exp(-20.0 * t_k)
                    kick = math.sin(2.0 * math.pi * f_k * t_k) * math.exp(-12.0 * t_k) * 0.25
                    samples_left[k_idx] += kick
                    samples_right[k_idx] += kick
        # Gentle woodblock / shaker tap on beat 1
        else:
            for c in range(int(0.06 * sample_rate)):
                c_idx = b_idx + c
                if c_idx < total_samples:
                    t_c = c / sample_rate
                    shaker = math.sin(2.0 * math.pi * 1200.0 * t_c) * math.exp(-35.0 * t_c) * 0.12
                    samples_left[c_idx] += shaker
                    samples_right[c_idx] += shaker

    curr_t += bar_duration
    bar_idx += 1

music_wav = TEMP_DIR / "abc_music_raw.wav"
max_amp = max(max(abs(l) for l in samples_left), max(abs(r) for r in samples_right), 0.001)
scale = 32767.0 * 0.70 / max_amp

with wave.open(str(music_wav), 'wb') as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(sample_rate)
    packed = bytearray()
    for l, r in zip(samples_left, samples_right):
        il = max(-32767, min(32767, int(l * scale)))
        ir = max(-32767, min(32767, int(r * scale)))
        packed.extend(struct.pack('<hh', il, ir))
    wf.writeframes(packed)
print(f"✅ Music track synthesized: {music_wav} ({music_wav.stat().st_size} bytes)")

# 3. Assemble Vocal Timeline and Mix with Music
# Offsets:
# Intro: 0.4s
# A: 3.0s
# B: 8.0s
# C: 13.5s
# D: 18.8s
vocal_mix = TEMP_DIR / "abc_vocals_arranged.wav"
filter_vocal = (
    "[0:a]adelay=400|400[a0];"
    "[1:a]adelay=3000|3000[a1];"
    "[2:a]adelay=8000|8000[a2];"
    "[3:a]adelay=13500|13500[a3];"
    "[4:a]adelay=18800|18800[a4];"
    "[a0][a1][a2][a3][a4]amix=inputs=5:duration=longest:dropout_transition=0"
)

subprocess.run([
    "ffmpeg", "-y",
    "-i", str(TEMP_DIR / "abc_vo_intro.mp3"),
    "-i", str(TEMP_DIR / "abc_vo_a.mp3"),
    "-i", str(TEMP_DIR / "abc_vo_b.mp3"),
    "-i", str(TEMP_DIR / "abc_vo_c.mp3"),
    "-i", str(TEMP_DIR / "abc_vo_d.mp3"),
    "-filter_complex", filter_vocal,
    "-ar", "48000", "-ac", "2",
    str(vocal_mix)
], capture_output=True, check=True)
print("✅ Vocals arranged on timeline.")

# 4. Final Mastering Chain (Soft, gentle, non-clipping toddler master)
out_final = TEMP_DIR / "abc_mastered_audio.aac"

master_chain = (
    # Balance music and vocals
    "[0:a]volume=0.85[music];"
    "[1:a]volume=1.15[vocals];"
    "[music][vocals]amix=inputs=2:duration=first[mixed];"
    "[mixed]equalizer=f=120:t=q:w=1.0:g=1.5,"
    "equalizer=f=250:t=q:w=1.2:g=2.5,"
    "equalizer=f=800:t=q:w=1.0:g=-1.5,"
    "equalizer=f=3500:t=q:w=1.5:g=-4.0,"
    "equalizer=f=7500:t=q:w=1.0:g=-3.0,"
    "lowpass=f=11000,"
    "acompressor=threshold=-20dB:ratio=2.0:attack=20:release=250:makeup=1.0,"
    "afade=t=in:ss=0:d=0.4:curve=exp,afade=t=out:st=23.0:d=1.5:curve=exp,"
    "loudnorm=I=-18.0:TP=-2.5:LRA=8.0[master]"
)

cmd_master = [
    "ffmpeg", "-y",
    "-t", "24.5",
    "-i", str(music_wav),
    "-i", str(vocal_mix),
    "-filter_complex", master_chain,
    "-map", "[master]",
    "-ar", "48000",
    "-c:a", "aac", "-b:a", "192k",
    str(out_final)
]
subprocess.run(cmd_master, capture_output=True, check=True)
print(f"🎉 MASTERED SOFT AUDIO CREATED: {out_final} ({out_final.stat().st_size} bytes)")
