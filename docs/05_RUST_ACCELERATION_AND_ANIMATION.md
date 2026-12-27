# 05 — Rust Acceleration & 60fps Animation Engine

## 1. `puzzle_accel` PyO3 + Rayon Extension (`motion_puzzles/rust_accel/`)
- **Functions:** `render_cosmic_sphere_rgba`, `apply_frosted_box_rgb`, `render_25d_road_frame` (highway, f1, canyon), `synth_collision_audio`, `synth_racing_audio`, `synth_number_bgm`.
- **Safe Fallback:** Wired via `try: import puzzle_accel` in `generate_mot_3marbles.py`, `generate_racing_40s.py`, `generate_race_canyon_gt3.py`, and `produce_number_series.py`.
  - Set `PUZZLE_NO_RUST=1` to force pure Python.
  - Set `PUZZLE_NO_CACHE=1` to bypass sprite/text LRU caches.
- **Parity Verified:** `parity_accel.py` (`27/27 PASS`), `verify_video_parity.py` (`4/4 PASS`, `< 0.8/255` mean pixel diff; `0.0000` diff for sprite/text cache).
- **Speedups:** `2.47x` full clip on `produce_number_series.py` (`40.7s -> 16.5s`); `1.40x–1.85x` slice speedup (`~1.2x–1.3x` full clip) on racing/canyon with sprite + text caches.

## 2. Standalone 60fps TinyTunes Rust Renderer (`rust_tinytunes_anim/`)
- **Crate:** `rayon = "1.10"`, `fontdue = "0.9"` (built with `stable-x86_64-pc-windows-gnu`).
- **Modes:**
  - `rainbow` (`produce_rust_tinytunes_demo.py`): 60fps `1080x1920` Rainbow Count 1–5.
  - `johny` (`produce_rust_johny_demo.py`): 60fps `1080x1920` Johny Johny Yes Papa with dual-voice `edge-tts` dialogue (`GuyNeural` + `AnaNeural`).
