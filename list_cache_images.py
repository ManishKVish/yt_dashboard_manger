from pathlib import Path

p = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\cache\topic_images")
for f in sorted(p.glob("*.*")):
    print(f"{f.name:25s} {f.stat().st_size:>8d} bytes")
