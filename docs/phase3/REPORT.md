# Phase 3 — Report

Date: 2026-12-14. Scope: `growth_os/channels.py`, `growth_os/storytelling.py`,
`growth_os/production.py`, as written in `docs/phase0/08_PHASE_PLAN.md` §Phase 3.

No existing file was edited. No queue file was written. Nothing was published, and
`production.py` has no upload path at all.

## 1. What changed

| File | Change | Risk |
|---|---|---|
| `growth_os/channels.py` | new: brand sheet and story template per channel; hooks read from `hook_library.json` | none, it only reads |
| `growth_os/storytelling.py` | new: one storyboard per topic; concept, hook, beats, narration, visual prompts, music, payoff, CTA | none, it only reads |
| `growth_os/production.py` | new: renders one preview per channel with FFmpeg and edge_tts, then runs QC | writes only `out/preview/` and `state/` |
| `tests/test_storytelling.py` | new: 24 tests | none |
| `state/storyboards_2026-W51.json` | 4 storyboards, one per channel | none |
| `out/preview/*.mp4` | 4 previews, 15.4 s to 25.3 s | none |
| `out/preview/*.jpg` | first-frame thumbnails | none |
| `state/preview_2026-W51.json` | QC result for each preview | none |
| `PROBLEMS.md` | B25 to B29 added | none |

## 2. channels.py

One sheet per channel: name, handle, logo, colours, font, voice, rate, music mood,
art style, audience, tone, language, formats, restrictions and CTA.

`hook_library.json` stays the source for hooks and "avoid" rules. `channels.py` reads
it and never rewrites it. `brand()` returns a copy, so a caller cannot change the
file by accident. A missing library is reported as `hook_library: missing`.

The story templates are the beat order, not the copy:

| Channel | Template | Beats |
|---|---|---|
| tinytunes | `learn_together` | hook, name, play, payoff, cta |
| sharper_daily | `question_then_reveal` | hook, setup, tension, reveal, cta |
| gta6_central | `news_in_three` | hook, fact, why, source, cta |
| mansi_wanders | `place_and_pause` | hook, wide, detail, pause, cta |

Every template starts with the hook and ends with the call to action, because the QC
checks that order.

## 3. storytelling.py

Input is one calendar entry. Output is a storyboard with:

- `concept` — one sentence, in the channel's voice.
- `hook` and `first_frame` — the same words, so the cover and the caption match.
- `beats` — role, words on screen, words spoken, visual prompt, seconds, image. Seconds
  and image are empty until production fills them.
- `narration` — the spoken lines joined, for the voice step.
- `visual_prompts` — one per beat, with the brand art style and a free-text hint.
- `music` — the mood, plus a real file only when `channels/<channel>/music/` holds one.
- `caption_timing` — empty here; production fills the real times.
- `payoff`, `cta`, `risk_flags`, `planted_slot`, `approval: DRAFT`.

`lint()` reports the problems a human should fix: hook over 45 characters, wrong beat
count, first beat not the hook, last beat not the CTA, more than 14 spoken words in a
beat, empty screen text, empty narration, missing visual prompt, missing
`made_for_kids` flag.

Speech text goes through `speakable()`: plain words are lowered ("Three Quiet Minutes"
becomes "three quiet minutes"), names and acronyms are kept ("GTA 5" stays "GTA 5").

## 4. production.py

Steps for one storyboard:

1. Pick an image already on this machine: a place folder for mansi, poster art for GTA 6,
   letter art for tinytunes. No download and no paid model.
2. Draw the rest of the card: brand gradient, a 3 by 3 number grid for a puzzle channel
   with no puzzle art, a top bar with the channel name, the logo, and the handle.
3. Speak each beat with edge_tts, the free voice the existing producers already use.
4. Time the captions from the real audio, with 0.22 s between beats.
5. Render 1080x1920 at 30 fps, h264 and AAC, faststart, with the captions burned in.
6. Run QC.

QC checks, each with the number that proves it: file size, video stream, audio stream,
resolution, 9:16 aspect, 30 fps, length 8.0 to 59.9 s, mean audio level above -50 dB,
zero black runs of 0.3 s or more, one caption event per beat, hook as the first
caption, hook at or under 45 characters, a mark on the card, the source image opens,
and no queue write.

`--limit` counts per channel. A global slice would render one preview for the whole
file, which is not the exit test.

## 5. Checks run

| Check | Result |
|---|---|
| `py_compile` on the three modules | exit 0 |
| `python -m unittest tests.test_storytelling` | 24 tests, OK |
| `python -m unittest discover -s tests` | 59 tests, OK |
| `python -m growth_os.channels` | 4 sheets, hooks from the library |
| `python -m growth_os.storytelling --week 2026-W51 --limit 1` | 4 storyboards, lint clean |
| `python -m growth_os.production --week 2026-W51 --limit 1` | 4 previews, 4 pass QC |
| `md5sum -c` on the four queues, before and after a full run | all OK, byte-identical |

Preview results:

| Channel | Topic | Length | Art | QC |
|---|---|---|---|---|
| tinytunes | Three Quiet Minutes Before Bed | 25.3 s | brand card | pass |
| sharper_daily | Fold the Box: Which Lid Fits? | 21.1 s | drawn 3x3 grid | pass |
| gta6_central | GTA 5 vs GTA 6: Traffic Density | 19.7 s | poster art `goty_trophy_stage.jpg` | pass |
| mansi_wanders | Dance Trend at Gateway of India | 15.4 s | brand card, MW badge | pass |

I looked at three first frames (gta6, sharper_daily, mansi_wanders), not at the moving
files. The stills show the caption, the top bar, the mark and the handle in place. I did
not watch the videos, so the cut timing and the voice are unchecked by eye and ear.

## 6. Limits of this phase

- The preview art is a placeholder for tinytunes, sharper_daily and mansi_wanders. No
  puzzle, travel or cartoon art exists for these topics, and this phase uses only free
  local files. The file records `image_note` for each preview.
- The motion is a hard cut per beat. There is no camera move, no transition and no SFX.
- There is no music, because no channel has a music file. The mood is recorded for a
  later step, not mixed.
- The spoken lines are drafts. A human approves them in Phase 4.
- One template per channel, not per format. A nursery rhyme topic therefore gets the
  same lesson lines as a counting topic. See B27.
- The gta6 art pick is by hash, so it does not always fit the topic. A "Traffic Density"
  short got award-show art.
- The previews are not queue items. They carry a topic id, not a queue id, and no
  approval.

## 7. Rollback

Delete the three new modules, the test file, `state/storyboards_2026-W51.json`,
`state/preview_2026-W51.json` and `out/preview/`. Nothing else reads them.

## 8. Next

Phase 4: `growth_os/packaging.py` with three different packages per video and the
platform limits enforced; `growth_os/approval.py` with `content_hash` and the
`PENDING_APPROVAL` state. Phase 4 needs a real storyboard and a real preview file, and
both now exist.
