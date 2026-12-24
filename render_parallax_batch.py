import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

from motion_engine import ParallaxMotionEngine

IMG_DIR = BASE_DIR / "cache" / "topic_images"
TEMP_DIR = BASE_DIR / "temp"

engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

# Vehicles
print("[*] Rendering Vehicles Parallax scenes...")
engine.generate_single_scene_motion(str(IMG_DIR / "vehicle_scene2.jpg"), duration=6.0, effect="cinematic_zoom", output_path=str(TEMP_DIR / "vehicle_seg2.mp4"))
print("  ✅ vehicle_seg2.mp4 rendered")
engine.generate_single_scene_motion(str(IMG_DIR / "vehicle_scene3.jpg"), duration=6.0, effect="parallax_dolly", output_path=str(TEMP_DIR / "vehicle_seg3.mp4"))
print("  ✅ vehicle_seg3.mp4 rendered")
engine.generate_single_scene_motion(str(IMG_DIR / "vehicle_scene4.jpg"), duration=7.0, effect="beat_pulse", output_path=str(TEMP_DIR / "vehicle_seg4.mp4"))
print("  ✅ vehicle_seg4.mp4 rendered")

# Fruits
print("[*] Rendering Fruits Parallax scenes...")
engine.generate_single_scene_motion(str(IMG_DIR / "fruit_scene2.jpg"), duration=6.0, effect="cinematic_zoom", output_path=str(TEMP_DIR / "fruit_seg2.mp4"))
print("  ✅ fruit_seg2.mp4 rendered")
engine.generate_single_scene_motion(str(IMG_DIR / "fruit_scene3.jpg"), duration=6.0, effect="parallax_dolly", output_path=str(TEMP_DIR / "fruit_seg3.mp4"))
print("  ✅ fruit_seg3.mp4 rendered")
engine.generate_single_scene_motion(str(IMG_DIR / "fruit_scene4.jpg"), duration=7.0, effect="beat_pulse", output_path=str(TEMP_DIR / "fruit_seg4.mp4"))
print("  ✅ fruit_seg4.mp4 rendered")

print("All Vehicles & Fruits parallax scenes completed!")
