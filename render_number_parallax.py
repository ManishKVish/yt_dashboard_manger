import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from motion_engine import ParallaxMotionEngine

IMG_DIR = BASE_DIR / "cache" / "topic_images"
TEMP_DIR = BASE_DIR / "temp"

engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

print("[*] Rendering Numbers Parallax scenes...")
engine.generate_single_scene_motion(str(IMG_DIR / "number_scene2.jpg"), duration=6.0, effect="cinematic_zoom", output_path=str(TEMP_DIR / "number_seg2.mp4"))
print("  ✅ number_seg2.mp4 rendered")
engine.generate_single_scene_motion(str(IMG_DIR / "number_scene3.jpg"), duration=6.0, effect="parallax_dolly", output_path=str(TEMP_DIR / "number_seg3.mp4"))
print("  ✅ number_seg3.mp4 rendered")
engine.generate_single_scene_motion(str(IMG_DIR / "number_scene4.jpg"), duration=7.0, effect="beat_pulse", output_path=str(TEMP_DIR / "number_seg4.mp4"))
print("  ✅ number_seg4.mp4 rendered")

print("All Numbers parallax scenes completed!")
