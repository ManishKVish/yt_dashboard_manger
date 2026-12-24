import subprocess
from pathlib import Path

raw_audio = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3")
out_soft = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\humpty_soft_master_v3.aac")

# Perfect Toddler Audio Mastering Recipe:
# 1. pan: Rebalance & center the stereo image (Left & Right within 2% RMS)
# 2. equalizer low: +1.5 dB at 120Hz (gentle round warmth)
# 3. equalizer body: +2.5 dB at 250Hz (toddler bedtime body)
# 4. equalizer boxy: -1.5 dB at 800Hz (de-clutter nasal boxiness)
# 5. equalizer de-harsh: -4.5 dB at 3500Hz, Q=1.5 (eliminates piercing ear-fatigue)
# 6. equalizer smooth: -3.5 dB at 7500Hz, Q=1.0 (silky highs)
# 7. lowpass: 10500Hz (soft analog rolloff, removes brittle digital hash)
# 8. acompressor: smooth 2.2:1 ratio (rounds peaks, prevents sudden jumps)
# 9. afade: 0.4s smooth fade in, 1.5s exponential fade out
# 10. loudnorm: I=-18.5 LUFS, TP=-2.0 dB, LRA=8.0 (gentle, warm, bedtime standard)

filter_chain = (
    "pan=stereo|c0=0.55*c0+0.45*c1|c1=0.45*c0+0.55*c1,"
    "equalizer=f=120:t=q:w=1.0:g=1.5,"
    "equalizer=f=250:t=q:w=1.2:g=2.5,"
    "equalizer=f=800:t=q:w=1.0:g=-1.5,"
    "equalizer=f=3500:t=q:w=1.5:g=-4.5,"
    "equalizer=f=7500:t=q:w=1.0:g=-3.5,"
    "lowpass=f=10500,"
    "acompressor=threshold=-20dB:ratio=2.2:attack=20:release=250:makeup=1.0,"
    "afade=t=in:ss=0:d=0.4:curve=exp,afade=t=out:st=23.0:d=1.5:curve=exp,"
    "loudnorm=I=-18.5:TP=-2.0:LRA=8.0"
)

cmd = [
    "ffmpeg", "-y",
    "-t", "24.5",
    "-i", str(raw_audio),
    "-af", filter_chain,
    "-ar", "48000",
    "-c:a", "aac", "-b:a", "192k",
    str(out_soft)
]
subprocess.run(cmd, check=True)
print(f"✅ Generated mastered soft audio at: {out_soft} ({out_soft.stat().st_size} bytes)")
