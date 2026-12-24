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

# -----------------------------------------------------------------------------
# HELPER: Synthesize Gentle Acoustic Marimba Soundtrack
# -----------------------------------------------------------------------------
def synthesize_soundtrack(key_root: str, output_path: Path, bpm: float = 116.0, duration_sec: float = 24.5):
    sample_rate = 48000
    total_samples = int(duration_sec * sample_rate)
    beat_dur = 60.0 / bpm

    # Note frequencies
    notes = {
        'C3': 130.81, 'D3': 146.83, 'E3': 164.81, 'F3': 174.61, 'G3': 196.00, 'A3': 220.00, 'B3': 246.94,
        'C4': 261.63, 'D4': 293.66, 'E4': 329.63, 'F4': 349.23, 'G4': 392.00, 'A4': 440.00, 'B4': 493.88,
        'C5': 523.25, 'D5': 587.33, 'E5': 659.25, 'F5': 698.46, 'G5': 783.99
    }

    if key_root == "G": # Cheerful transport vibe
        progression = [
            [('G3', 0.0, 0.4), ('G4', 0.0, 0.25), ('B4', 0.25, 0.25), ('D5', 0.5, 0.25), ('G4', 0.75, 0.25)],
            [('C4', 0.0, 0.4), ('E4', 0.0, 0.25), ('G4', 0.25, 0.25), ('C5', 0.5, 0.25), ('E4', 0.75, 0.25)],
            [('D3', 0.0, 0.4), ('D4', 0.0, 0.25), ('F4', 0.25, 0.25), ('A4', 0.5, 0.25), ('D5', 0.75, 0.25)],
            [('G3', 0.0, 0.4), ('B4', 0.0, 0.25), ('D5', 0.25, 0.25), ('G5', 0.5, 0.25), ('B4', 0.75, 0.25)]
        ]
    elif key_root == "F": # Sweet fruity lullaby vibe
        progression = [
            [('F3', 0.0, 0.4), ('F4', 0.0, 0.25), ('A4', 0.25, 0.25), ('C5', 0.5, 0.25), ('F5', 0.75, 0.25)],
            [('C3', 0.0, 0.4), ('E4', 0.0, 0.25), ('G4', 0.25, 0.25), ('C5', 0.5, 0.25), ('E4', 0.75, 0.25)],
            [('A3', 0.0, 0.4), ('C4', 0.0, 0.25), ('E4', 0.25, 0.25), ('A4', 0.5, 0.25), ('C5', 0.75, 0.25)],
            [('B3', 0.0, 0.4), ('D4', 0.0, 0.25), ('F4', 0.25, 0.25), ('B4', 0.5, 0.25), ('D5', 0.75, 0.25)]
        ]
    else: # C Major counting vibe
        progression = [
            [('C3', 0.0, 0.4), ('C4', 0.0, 0.25), ('E4', 0.25, 0.25), ('G4', 0.5, 0.25), ('C5', 0.75, 0.25)],
            [('G3', 0.0, 0.4), ('G4', 0.0, 0.25), ('B4', 0.25, 0.25), ('D5', 0.5, 0.25), ('G4', 0.75, 0.25)],
            [('A3', 0.0, 0.4), ('A4', 0.0, 0.25), ('C5', 0.25, 0.25), ('E5', 0.5, 0.25), ('A4', 0.75, 0.25)],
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
                env = math.exp(-4.5 * t_rel)
                val = 0.65 * math.sin(2.0 * math.pi * note_freq * t_rel) + 0.25 * math.sin(4.0 * math.pi * note_freq * t_rel)
                sample = val * env * 0.28
                samples_left[idx] += sample * 0.95
                samples_right[idx] += sample * 1.05

        # Gentle soft kick and woodblock pulse
        for b in range(2):
            beat_t = curr_t + (b * beat_dur)
            b_idx = int(beat_t * sample_rate)
            if b == 0:
                for k in range(int(0.10 * sample_rate)):
                    k_idx = b_idx + k
                    if k_idx < total_samples:
                        t_k = k / sample_rate
                        f_k = 90.0 * math.exp(-20.0 * t_k)
                        kick = math.sin(2.0 * math.pi * f_k * t_k) * math.exp(-12.0 * t_k) * 0.25
                        samples_left[k_idx] += kick
                        samples_right[k_idx] += kick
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

    max_amp = max(max(abs(l) for l in samples_left), max(abs(r) for r in samples_right), 0.001)
    scale = 32767.0 * 0.70 / max_amp

    with wave.open(str(output_path), 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        packed = bytearray()
        for l, r in zip(samples_left, samples_right):
            il = max(-32767, min(32767, int(l * scale)))
            ir = max(-32767, min(32767, int(r * scale)))
            packed.extend(struct.pack('<hh', il, ir))
        wf.writeframes(packed)

# -----------------------------------------------------------------------------
# MASTERING FUNCTION
# -----------------------------------------------------------------------------
def master_track(music_wav: Path, vocals_wav: Path, out_aac: Path):
    master_chain = (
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
    subprocess.run([
        "ffmpeg", "-y",
        "-t", "24.5",
        "-i", str(music_wav),
        "-i", str(vocals_wav),
        "-filter_complex", master_chain,
        "-map", "[master]",
        "-ar", "48000",
        "-c:a", "aac", "-b:a", "192k",
        str(out_aac)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

# -----------------------------------------------------------------------------
# GENERATE AUDIO FOR ALL 3 TOPICS
# -----------------------------------------------------------------------------
async def build_all_audio():
    print("=== PRODUCING MASTERED SOFT AUDIO FOR ALL 3 TOPICS ===")

    topics = [
        {
            "id": "vehicles",
            "key": "G",
            "lines": [
                ("veh_vo0.mp3", "Welcome to Tiny Tunes!"),
                ("veh_vo1.mp3", "Here comes the Fire Truck! Wee-woo, wee-woo!"),
                ("veh_vo2.mp3", "Here comes the Police Car! Beep, beep!"),
                ("veh_vo3.mp3", "Choo-choo goes the Train! Chugga, chugga, choo-choo!"),
                ("veh_vo4.mp3", "Fly high Airplane! Sing along with Tiny Tunes!")
            ]
        },
        {
            "id": "fruits",
            "key": "F",
            "lines": [
                ("fruit_vo0.mp3", "Welcome to Tiny Tunes!"),
                ("fruit_vo1.mp3", "Look at the Banana! Sweet and yellow!"),
                ("fruit_vo2.mp3", "Juicy round Orange! So yummy!"),
                ("fruit_vo3.mp3", "Sweet red Strawberry! Rosy and sweet!"),
                ("fruit_vo4.mp3", "Big Watermelon slice! Sing along with Tiny Tunes!")
            ]
        },
        {
            "id": "numbers",
            "key": "C",
            "lines": [
                ("num_vo0.mp3", "Let's count together!"),
                ("num_vo1.mp3", "Number One! One little baby dino!"),
                ("num_vo2.mp3", "Number Two! Two bouncing bunnies!"),
                ("num_vo3.mp3", "Number Three! Three shiny star balloons!"),
                ("num_vo4.mp3", "Four and Five! Great job! Sing with Tiny Tunes!")
            ]
        }
    ]

    for top in topics:
        tid = top["id"]
        print(f"\n--- Processing topic: {tid} ---")
        
        # 1. Vocals with edge-tts
        vfiles = []
        for fname, text in top["lines"]:
            dest = TEMP_DIR / fname
            comm = edge_tts.Communicate(text, voice="en-US-AnaNeural", rate="+2%", pitch="+2Hz")
            await comm.save(str(dest))
            vfiles.append(dest)
        
        # 2. Arrange vocals
        filter_v = (
            "[0:a]adelay=400|400[a0];"
            "[1:a]adelay=3000|3000[a1];"
            "[2:a]adelay=8000|8000[a2];"
            "[3:a]adelay=13500|13500[a3];"
            "[4:a]adelay=18800|18800[a4];"
            "[a0][a1][a2][a3][a4]amix=inputs=5:duration=longest:dropout_transition=0"
        )
        v_mix = TEMP_DIR / f"{tid}_vocals_arranged.wav"
        cmd_v = ["ffmpeg", "-y"]
        for vf in vfiles:
            cmd_v.extend(["-i", str(vf)])
        cmd_v.extend(["-filter_complex", filter_v, "-ar", "48000", "-ac", "2", str(v_mix)])
        subprocess.run(cmd_v, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # 3. Synthesize Music
        m_wav = TEMP_DIR / f"{tid}_music_raw.wav"
        synthesize_soundtrack(key_root=top["key"], output_path=m_wav)

        # 4. Master
        out_aac = TEMP_DIR / f"{tid}_mastered_audio.aac"
        master_track(music_wav=m_wav, vocals_wav=v_mix, out_aac=out_aac)
        print(f"✅ Created soft audio master: {out_aac} ({out_aac.stat().st_size} bytes)")

    print("\n🎉 All 3 audio tracks mastered successfully!")

asyncio.run(build_all_audio())
