# 02 — Channels & Content Generation

## 1. `tinytunes` (Tiny Tunes World)
- **Content:** Alphabet phonics & 1–10 counting Shorts (`1080x1920`).
- **Generators:**
  - `produce_number_series.py` — 1–10 counting series (`output/tinytunes/numbers/number_01_one.mp4` ... `number_10_ten.mp4`) using `edge-tts` (`en-US-AnaNeural`) + xylophone melody.
  - `produce_rust_tinytunes_demo.py` & `produce_rust_johny_demo.py` — 60fps Rust-rendered Rainbow 1–5 & Johny Johny Yes Papa animations (`output/tinytunes/rust_demo/`).
- **Rules:** `madeForKids=True` is strictly enforced in `pipeline_engine.py` ONLY for `tinytunes`. YouTube comments are disabled by YouTube on MFK videos; Facebook first comments still post.

## 2. `sharper_daily` (1% Sharper Every Day)
- **Content:** 2.5D/3D visual focus & brain-teaser Shorts (`1080x1920`, `60fps`).
- **Generators (in `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\motion_puzzles\`):**
  - `generate_racing_40s.py` — 40s F1 NYC Statue of Liberty City Blast (`race_40s_01_highway_storm.mp4`) & F1 Circuit (`race_40s_02_f1_circuit_storm.mp4`).
  - `generate_race_canyon_gt3.py` — 40s Neon Canyon GT3 Chase (`race_40s_03_canyon_gt3.mp4`).
  - `generate_mot_3marbles.py` — 22s 3D Cosmic Glassmorphism 3-Marble tracking (`mot_3marbles_review.mp4`).
  - `generate_city_view_25d.py` — 18s 2.5D City View puzzle (`car_11_city_view_25d.mp4`).

## 3. `gta6_central` (GTA 6 Central)
- **Content:** Original narrated GTA 6 news & commentary Shorts (`gta6_news_producer.py`, `channels/gta6_central/news_scripts*.json`).
- **Rules:** Avoid raw third-party reposts due to YouTube's reused-content policy. `madeForKids=False`.

## 4. `mansi_wanders` (Mansi Wanders)
- **Content:** Ready-made uploads via Hub **Direct Media Publisher** or `mansi_producer.py`. Auto-generation is intentionally disabled unless media is supplied (`0 SCHEDULED` by design).

## Thumbnails & Covers
- `growth_optimizer.py`: `generate_high_ctr_thumbnail()` creates cover JPGs; `bake_cover_into_video()` bakes a `t=0.0s` cover frame into a temp `*_3plat_cover.mp4` for IG/FB Reels and cleans it up after upload.
- `pipeline_engine.py` validates every video with `reliability.media.validate()` BEFORE thumbnail baking or any platform API call.
