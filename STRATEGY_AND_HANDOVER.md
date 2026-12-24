# Tiny Tunes World – Alphabet (A–Z) Shorts Production & Handover Strategy

## 1. Channels & Target Audience
- **Brand:** Tiny Tunes World (`@tinytunesworld` on YouTube, `Tiny Tunes World` on Facebook Page `1441643909035205`, `@tiny_tunes_world_official` on Instagram ID `17841468458303215`)
- **Audience:** Parents of kids 0–6 years, preschool/nursery teachers, early-language learners (`madeForKids: true`, YouTube Category `27`).
- **Goal:** Grow followers, views, watch-time retention, and parent comments across YouTube Shorts, Instagram Reels, and Facebook Reels.

---

## 2. Actual Workspace & Pipeline Location
All production scripts, assets, cache, and outputs live in:
`C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\`

| File / Folder | Purpose |
|---|---|
| `produce_alphabet_series.py` | Main CLI runner (`--letter A --review-only` or `--start A --end Z`). |
| `pipeline_engine.py` | Core `KidsShortsPipeline` (Replicate Flux/Imagen images, Minimax Music-01 song, Replicate Whisper scene sync, FFmpeg mastering, 2.5D parallax motion, ASS safe-zone subtitles, master encode). |
| `alphabet_catalog_26.json` | All 26 letters (`A`–`Z`) with `items`, `scenes` (4 prompts + 4 lines), `song_lyrics`, `yt_title`, `description`, `tags`. |
| `assets/fonts/` | Bold display fonts (e.g., `Poppins-Bold.ttf` / `Montserrat-Bold.ttf`). |
| `assets/audio_reference.mp3` | Girl-voice melodic style reference for Minimax Music-01. |
| `cache/topic_images/` | Cached 3D Pixar scene images (`letter_a_scene1.jpg` ... `letter_a_scene4.jpg`). |
| `output/` | Final timestamped master MP4s (`letter_a_safe_zone_master_YYYYMMDD_HHMMSS.mp4`) and `thumbnails/`. |

---

## 3. Approved Video Format & Visual Rules
1. **Resolution & Format:** `1080x1920` (9:16 vertical), H.264 (`libx264`), AAC stereo audio mastered to `-17.8 LUFS`.
2. **Safe-Zone Layout (`pipeline_engine.py` → `generate_safe_zone_subtitles`):**
   - **Top Hook:** `TopHook` style, `Poppins` 64pt, centered at `y=160px` (`MarginV: 160, Alignment: 8`).
   - **Oversized Letter Badge (`SideLetter`):** **No `"LETTER"` label above it.** Just the big bold letter at `\fs420` positioned at `\pos(210,360)\an5` with dark outline (`\bord18\shad8`) and cyan/yellow fill.
   - **Middle Screen (`210px–1600px`):** 100% clear of text so the 3D Pixar character stays unobstructed.
   - **Karaoke Subtitles:** `Subtitle` style, `Poppins` 58pt, bottom safe zone (`MarginV: 280, Alignment: 2`), active word highlighted in Golden Yellow (`#FFD300` / `&H0000D3FF&`).
   - **Channel Logo:** Circular `130x130` Tiny Tunes World badge overlaid top-right (`W-w-50:60`).
   - **Visible Timestamp & Filename:** FFmpeg `drawtext` adds `YYYY-MM-DD HH:MM:SS` in top-left (`x=20:y=20`, `fontsize=28`, escaped Windows `fontfile`) and saves as `<slug>_safe_zone_master_YYYYMMDD_HHMMSS.mp4`.
3. **Girl-Voice Song & Lyrics Pattern:**
   - Generated via `minimax/music-01` using `assets/audio_reference.mp3` (natural girl singing voice, never robotic TTS).
   - Lyrics use `"<Letter> for <Item>"` phrasing (e.g., `A for Apple`, `A for Aeroplane`, `A for Alligator`, `A for Astronaut`).
4. **Audio-to-Scene & Subtitle Synchronization (`align_scenes_to_audio`):**
   - Never use hardcoded `[5.5, 6.0, 6.0, ...]` durations.
   - After Minimax generates the MP3, `align_scenes_to_audio()` uses **Replicate WhisperX** (`victor-upmeet/whisperx`, `align_output=True`) for **forced wav2vec2 word-level alignment** to locate the exact singing start timestamp of each scene's keyword (`verse_starts`).
   - `scene_starts = [0.0] + verse_starts[1:]` (so Scene 1 covers any musical intro + Verse 1, and Scenes 2–4 cut at the exact millisecond the singer begins each `"<Letter> for <Item>"` line).
   - `verse_windows` aligns the glowing karaoke subtitles to the exact singing start/end of each verse (never starting subtitles during a musical intro).

---

## 4. A–Z Rollout Workflow (One-by-One Review)
1. **Update catalog entry** in `alphabet_catalog_26.json` if needed (ensure `"<Letter> for <Item>"` lyrics and 4 matching 3D Pixar scene prompts).
2. **Generate in review mode:**
   ```powershell
   python produce_alphabet_series.py --letter <X> --review-only
   ```
3. **Verify before moving to next letter:**
   - Confirm oversized letter badge (`\fs420`, no `"LETTER"` text).
   - Confirm scenes & subtitles switch in sync with the sung words.
   - Confirm visible timestamp + timestamped filename.
4. **Approve & proceed** to the next letter (`B` → `Z`), then publish via the queue manager / platform schedulers.
