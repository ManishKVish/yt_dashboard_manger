import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
TEMP_DIR = BASE_DIR / "temp"

raw_audio = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\humpty_26s.mp3")
out_soft = TEMP_DIR / "humpty_soft_master_test.aac"

# Audio chain:
# 1. pan to rebalance and center the stereo image
# 2. warm EQ (boost warm body, cut harsh 3.6kHz, gentle lowpass at 11kHz)
# 3. soft acompressor
# 4. gentle loudnorm at -18.5 LUFS (soft, relaxing, toddler-friendly)
# 5. smooth exponential fades

filter_chain = (
    "pan=stereo|c0=0.60*c0+0.40*c1|c1=0.40*c0+0.60*c1,"
    "equalizer=f=250:t=q:w=1.2:g=2.5,"
    "equalizer=f=800:t=q:w=1.0:g=-1.5,"
    "equalizer=f=3600:t=q:w=1.5:g=-4.0,"
    "equalizer=f=7500:t=q:w=1.0:g=-3.5,"
    "lowpass=f=11000,"
    "acompressor=threshold=-20dB:ratio=2.0:attack=20:release=250:makeup=1.0,"
    "afade=t=in:ss=0:d=0.4:curve=exp,afade=t=out:st=23.0:d=1.5:curve=exp,"
    "loudnorm=I=-18.5:TP=-2.0:LRA=8.0"
)

cmd = [
    "ffmpeg", "-y",
    "-t", "24.5",
    "-i", str(raw_audio),
    "-af", filter_chain,
    "-c:a", "aac", "-b:a", "192k",
    str(out_soft)
]

res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode != 0:
    print("Error:", res.stderr)
else:
    print("Soft audio created successfully:", out_soft)

# Let's inspect loudnorm and stats of out_soft
cmd_stat = [
    "ffmpeg", "-i", str(out_soft),
    "-af", "loudnorm=print_format=json",
    "-f", "null", "-"
]
res_stat = subprocess.run(cmd_stat, capture_output=True, text=True)
print("\n=== New Soft Audio Loudnorm Stats ===")
for line in res_stat.stderr.splitlines():
    if any(k in line for k in ["input_i", "input_tp", "input_lra", "input_thresh"]):
        print(line)
