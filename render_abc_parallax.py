import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from motion_engine import ParallaxMotionEngine

IMG_DIR = BASE_DIR / "cache" / "topic_images"
TEMP_DIR = BASE_DIR / "temp"

engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

seg2 = TEMP_DIR / "abc_seg2.mp4"
seg3 = TEMP_DIR / "abc_seg3.mp4"
seg4 = TEMP_DIR / "abc_seg4.mp4"

print("Rendering Scene 2 (Letter B): cinematic_zoom (6.0s)...")
engine.generate_single_scene_motion(str(IMG_DIR / "abc_scene2.jpg"), duration=6.0, effect="cinematic_zoom", output_path=str(seg2))
print(f"Scene 2 done: {seg2} ({seg2.stat().st_size} bytes)")

print("Rendering Scene 3 (Letter C): parallax_dolly (6.0s)...")
engine.generate_single_scene_motion(str(IMG_DIR / "abc_scene3.jpg"), duration=6.0, effect="parallax_dolly", output_path=str(seg3))
print(f"Scene 3 done: {seg3} ({seg3.stat().st_size} bytes)")

print("Rendering Scene 4 (Letter D): beat_pulse (7.0s)...")
engine.generate_single_scene_motion(str(IMG_DIR / "abc_scene4.jpg"), duration=7.0, effect="beat_pulse", output_path=str(seg4))
print(f"Scene 4 done: {seg4} ({seg4.stat().st_size} bytes)")

print("All 3 ABC parallax scenes rendered successfully!")
