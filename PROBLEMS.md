# Problems List (one file for all problems)

Rule: when we find a problem, add it here. One file. One list. Do not open a new list.

How to use this file:
- Add a row or a short block for each new problem.
- Write the date, what fails, the proof (log line or API error), and the next step.
- Move an item to "Fixed" only after a check passes. Say which check passed.
- Keep it short. One idea per line.

Last update: 2026-12-23 (Phases 1-6: reliability, observability, publishing, runway, feedback, scheduled tasks)

Note: the status below comes from our run logs and notes. I did not re-run every check on
2026-12-13. Items marked "not checked now" need a fresh test.

---

## A. Blocked now (needs you or a wait)

### A1. Facebook first comment fails on all 4 Pages
- Error: `(#200) The permission(s) pages_read_user_content,pages_manage_engagement are not available`.
- Cause: the Meta app `TinyTunesAuto` does not have these 2 rights. The token cannot get them.
- Effect: no first comment on any Facebook Reel. Reach and clicks drop.
- Fix: add the 4 optional rights in the Meta app (Use cases), then log in again.
- Proof: `logs/post_one_each.log` has the `(#200)` lines.
- Checked 2026-12-23: live `/api/logins/status` shows `meta.ok=true`, `missing=[]`,
  `no_post=[]` for all 4 channels. The tokens now carry `pages_manage_engagement`
  and `pages_read_user_content`.
- Status: FIXED in the tokens. A live first-comment post was not made after the fix.

### A2. Meta login asks 10 rights, but the app gives only 6
- The login now asks for 10 rights by default (`META_EXTRA_SCOPES=1`).
- The app lacks 4 of them, so the next login may stop with "Invalid Scopes".
- Escape hatch: the "Try base rights only" button (`?extra=0`) asks for 6 rights.
- Checked 2026-12-23: all 4 channels have the extra rights (`missing=[]`, `no_post=[]`).
- Status: FIXED.

### A3. Facebook app has no valid redirect URI for the local page
- The app still needs `https://localhost:8443/meta/callback` as a valid OAuth redirect URI.
- Without it, the new login does not land on our page.
- Status: OPEN. Waits for the app setting.

### A4. Hub is not restarted, so the new code is not live
- Hub on `127.0.0.1:5050` is UP, but it runs the code from before the 2026-12-23 edits.
  Live check: `/api/autopilot/status` has no `error_budget` key yet.
- The new hub code was checked only through the Flask test client (home 200).
- Status: OPEN. You restart the hub to load B51, B52, the error-budget card, the queue
  card fixes and the locked publish path. New task `KidsShorts_Hub` starts it at logon.

### A5. YouTube quota is spent for today
- 6 of 6 uploads used. 9,900 of 10,000 units used.
- Effect: no YouTube upload until the reset.
- Reset: 13:30 IST on 2026-12-14 (midnight Pacific).
- Status: FIXED by the daily reset. Quota comes back every day at 13:30 IST.

---

## B. Open, no blocker

### B1. Custom thumbnails are refused on 2 channels
- Error: `HttpError 403 ... reason: forbidden`.
- Channels: `gta6_central`, `mansi_wanders`.
- Works on: `tinytunes`, `sharper_daily`.
- Effect: those 2 channels show a random video frame, not our thumbnail.
- Checked 2026-12-23: all 4 channel tokens are live and valid, so the token is not
  the cause. A 403 `forbidden` on `thumbnails.set` is a channel-level block, not quota.
  Likely a YouTube account or channel check (phone verification, or channel features).
  This cannot be fixed in code and was not tested against the live API today.
- Status: OPEN. HUMAN: open YouTube Studio for both channels, check for a banner or
  a verification request for custom thumbnails, then try one thumbnail by hand.

### B2. Root `.env` Meta token is dead
- `META_ACCESS_TOKEN` in the root `.env` fails with code 190, subcode 467.
- The per-channel tokens work. The code must keep using them, never the root token.
- Checked 2026-12-23: the root `.env` no longer has a `META_ACCESS_TOKEN` key.
  `meta_insights.py` now reads channel `.env` files only (B46 fixed).
- Status: FIXED (dead key is gone; no root fallback is left in the insights reader).

### B3. YouTube reach report is blocked for `tinytunes`
- `youtubereporting.googleapis.com` is disabled for project `284338235866`.
- Effect: `yt_reach.py` gives no data for `tinytunes`.
- Status: OPEN. HUMAN (1 click): in Google Cloud console, project `theta-maker-515017-s9`,
  open APIs & Services > Library, enable `YouTube Reporting API`. Also confirm that
  `YouTube Analytics API` is enabled. Then run `python yt_reach.py --channel tinytunes`.

### B4. Wrong "made for kids" flag on tinytunes videos
- Bug in `pipeline_engine.py` is fixed (`self.env` now beats `os.getenv`). Compile passed.
- Live video `hdyCEa7Hk88` still reads `madeForKids=False`.
- `temp/fix_tinytunes_kids.py` sent `selfDeclaredMadeForKids=True`. The read-back stayed False.
- Risk: the channel is "made for kids". A wrong flag can break the rules.
- Older tinytunes uploads probably have the same wrong flag. Not checked yet. Each API fix costs about 50 units.
- Status: OPEN. Check the flag again after the quota reset.

### B5. Music claim and mute check is not done
- No check yet on the dance posts for a music claim or a muted track.
- Status: OPEN. Do the check by hand on the Studio pages.

### B6. Meta insight numbers cannot be read
- Error: `(#10) Application does not have permission for this action`.
- The token needs `read_insights` and `instagram_manage_insights`.
- Effect: no Facebook or Instagram views, saves or follows in the record. Only YouTube can be judged today.
- Proof: `meta_insights.py --channel sharper_daily --limit 2 --dry-run`, 2026-12-13.
- FIX 2026-12-23: all 4 channel tokens now carry all Meta rights (live `/api/logins/status`:
  `missing=[]`, `no_post=[]`). `python meta_insights.py` read real data for all channels
  and wrote `channels/<ch>/analytics.json`. Examples: sharper_daily Instagram 7 items,
  594,984 views, 182 saves, 196 shares; tinytunes Instagram 8 items, 9 FB items;
  gta6_central 1 IG + 7 FB items; mansi_wanders ran and stored its Meta section.
- Status: FIXED (live read passed).

### B7. Many live posts have no YouTube link on record
- 30 of 84 live posts have no YouTube link.
- Most are Facebook-only, Instagram-only, or closed items. A few may be a real lost upload.
- Status: OPEN. Check the list in `records/POSTS_REPORT.md` before you trust a YouTube total.

### B8. Hooks are missing or not repeated
- 5 live posts have no hook at all: `gta6_ishowspeed_gameplay`, `gta6_mrbeast_fresh_02_cop_test`, `gta6_mrbeast_fresh_03_nolaws`, `vid_letter_a_flow`, `vid_letter_b_flow`.
- 53 live posts have a hook problem: missing, longer than 45 characters, or not repeated in the title or caption.
- Status: OPEN. Run `python post_archive.py --lint-hooks` for the full list.

### B9. Almost all views sit on a few videos
- 43 posts have YouTube numbers. Total 3,046 views.
- 4 videos hold 2,848 of them (about 94%). Most other videos have 1 to 5 views.
- A video with 1 view was barely shown. The hook cannot be judged at 1 view.
- Status: OPEN. This is a reach problem first, not a hook problem.

### B11. Stored titles are cut in the middle of a word
- Proof: `Playful Puppies Song for Kids! 🎵 | 3D Pixar Animation | T... #Shorts` is 68 chars in the queue. The "T..." is in the data, not in the display.
- 10 tinytunes posts and some sharper_daily posts (`... + Neon Magenta & Cyan Sphere` becomes `Sphe`) have this cut.
- Effect: the YouTube title looks broken, and the words after the cut are lost for search.
- Fixed for new items 2026-12-13: `_shorten_mobile_title` now cuts at a word boundary.
- The old rows cannot be repaired. The queue `title` field holds the cut string, so the
  full text is gone. A repair pass would copy `... Rose Spher` into `yt_title`. Do not run one.
- Status: FIXED for new items. Old rows stay as they are.

### B10. Two channels have a thin queue
- `mansi_wanders`: 0 SCHEDULED.
- `gta6_central`: 4 SCHEDULED.
- Ready masters with thumbnails for `mansi_wanders`: bali, hampi, munnar, palolem, rishikesh.
- FIX 2026-12-23: `gta6_central` now has 5 SCHEDULED (3 new original news videos made
  from unused scripts: `pc_wait_pattern`, `why_no_pc_version`, `launch_sales_record`;
  own poster art + TTS, no third-party footage). `tinytunes` 10, `sharper_daily` 15.
- `mansi_wanders` stays at 0 by design: it only makes a video when you supply media
  or ask for one. `ensure_queues_have_content` now skips it.
- Status: FIXED for gta6_central. mansi_wanders is a rule, not a gap.

### B12. Two publishers do the same upload
- `pipeline_engine.publish_video` and `multi_publisher.publish_to_all_platforms` each upload to Facebook and Instagram.
- `web_server.py`, `pipeline.py`, `dynamic_producer.py` and `autonomous_studio.py` call the second one. It has no ledger, no quota guard and no preflight.
- Status: OPEN. Found in the Phase 0 audit. Detail: `docs/phase0/04_DEFECTS.md`.

### B13. `daily_scheduler.py` can post a video twice
- It picks `SCHEDULED` items itself, does not read `platform_targets.json`, and does not use the ledger.
- `RUN_DAILY_12PM_AUTOPILOT.bat` starts it. If the autopilot also runs, the same video can go live two times.
- FIX 2026-12-23: `daily_scheduler.py` was rewritten. It takes the shared publish lock
  (`publish_ledger.publish_lock()`), passes `channel_id`, checks the ledger for platform
  gaps only, marks `PUBLISHED`, and uses the channel error budget. The autopilot wraps the
  whole run in the same lock. `temp/check_phase6_dry.py` passed the lock and gap-only
  retry checks. No live concurrent run was made yet.
- Status: FIXED in code (dry check passed).

### B14. The publisher guesses the channel from a file path
- `publish_video` reads `"gta6" in env_str` and similar text checks.
- A renamed folder or a new caller posts with the wrong category and the wrong kids flag.
- FIX 2026-12-23: `three_channel_autopilot.py`, `daily_scheduler.py` and the hub
  `_publish_queue_item` now pass `channel_id=ch`. `publish_photo` also takes `channel_id`.
  `madeForKids=True` is forced ONLY for `tinytunes`; all other channels get `False`.
  Dry check passed. The old path guess stays only for old callers.
- Status: FIXED for the main callers. No live upload has used it yet.

### B15. The title cut is not word-safe and is not measured
- `_shorten_mobile_title` cuts at an index and then adds `... #Shorts`, so a word breaks and the real length changes.
- Fixed 2026-12-13: the cut is at a space, the length is measured in UTF-16 units (an emoji
  counts as 2), the result is capped at 100, and a second run changes nothing.
- Check: `tests/test_titles.py`, 11 tests, pass.
- Status: FIXED.

### B16. Each publish makes another cover copy
- `<name>_3plat_cover.mp4` is written on every call, also on a PARTIAL retry.
- FIX 2026-12-23: the normal path and the quota-stop path now delete the generated
  `*_3plat_cover.mp4` copy after use. `temp/check_phase6_dry.py` passed the
  quota-stop temp-file cleanup check.
- Status: FIXED in code (dry check passed).

### B17. No way to compare formats at the same age
- Only `sharper_daily` has a `type` key. No experiment field exists.
- Status: OPEN. Phase 6 builds it.

### B18. The archive is not in the schedule
- `post_archive.py --fetch` runs only by hand, so `records/` can be days old.
- Fixed 2026-12-13: `refresh_archive_once_a_day()` runs it after the last slot (20:00),
  in its own process, once a day. A failure prints one line and never stops the run.
- Also fixed: `records/POSTS_REPORT.md` now starts with the age of the newest number and
  says "Numbers are N h old" when it is older than 24 h.
- Status: FIXED. Not yet seen on a live 20:00 run.

### B19. Closed rows sit in the live queue
- `tinytunes` has 23 `WONT_POST` rows in `queue_database.json` next to 1 ready row.
- Status: OPEN. Move them to a closed file after approval.

### B20. No tests and no git
- Nothing checks the ledger rules. A bad edit is found only by a live run.
- Fixed in part: `tests/test_publish_ledger.py` (11 tests, pass) and `backups/phase0_20261213/`.
- Still open: no repository, so there is no revert.

### B21. Emoji prints can crash a redirected run
- Some scripts force UTF-8 on stdout, some do not. Always run with `PYTHONIOENCODING=utf-8`.
- Status: OPEN, low cost.

### B22. The sharper_daily topic pool is smaller than its week
- `sharper_daily` fills two slots a day (09:00 and 14:00), so a 7-day week needs 14 topics.
- Its seed list in `growth_os/research.py` has 12. Week 2026-W51 left 2 of its 12 slots empty.
- The calendar says so in `checks.empty_slots` and `channels.sharper_daily.shortage`.
- Status: FIXED. Four seeds were added, so the pool is 16 topics for 14 slots.
  `tests/test_remaining_fixes.py` checks the count. The next calendar run can fill all 14.

### B23. Only one channel records a content format
- `type` is set on 58 `sharper_daily` queue items and on none of the other 104.
- `growth_os/research.py` therefore infers the format from title words for tinytunes,
  gta6_central and mansi_wanders, and marks each row `inferred_format`.
- 39 of 39 tinytunes posts are inferred, so their format gaps rest on word matches.
- Status: OPEN. Next: write `type` when a producer creates an item.

### B24. A trend read is a keyword match, not a real trend
- The free source is YouTube autocomplete. A topic is marked `trending` when one word is shared
  with a suggestion. Example: "bedtime" matched "nursery rhymes for toddlers bedtime".
- No search volume exists, so the file must not be read as a ranking. It says `freshness: trending`
  and keeps the exact suggestion and the query.
- The cache in `state/trend_cache.json` is reused for 12 hours.
- Status: OPEN, by design. Next: compare the same hook with and without the trend word (Phase 6).

### B25. The preview art is a placeholder on three channels
- Only gta6_central has poster art for its topics, and tinytunes has letter art.
- tinytunes, sharper_daily and mansi_wanders previews use a brand card, or a drawn
  3 by 3 grid for sharper_daily. The file records this in `qc` and `image_note`.
- No paid model was used, as the standing rule says.
- Status: OPEN by design. Next: generate one art set per channel with a free tool, or
  film the mansi places.

### B26. A preview has no motion and no music
- Each beat is one still card, cut to the next. No zoom, no transition, no SFX.
- No channel has a music file, so `state/preview_<week>.json` records the mood only.
- The existing gta6 producer has a zoompan and a BGM path that this phase did not copy.
- Status: OPEN. Next: add the zoompan filter and one music file per channel.

### B27. One story template per channel, not per format
- A nursery rhyme topic gets the same lesson lines as a counting topic
  ("Today we look at Three Quiet Minutes Before Bed").
- The templates live in `growth_os/channels.py`; a format-specific template would be a
  new entry in `STORY_TEMPLATES`, keyed by format.
- Status: OPEN. Next: add a `wind_down` template for nursery rhyme and bedtime topics.

### B28. The voice reads a capitalised hook as letters
- `GTA` in a hook is spoken as G T A. Caps are kept because the hook is also the
  on-screen card and the caption line.
- `speakable()` lowers plain words and keeps acronyms, but it cannot know that GTA is
  said as a word when the brand wants that.
- Status: OPEN, low cost. Next: keep a short say-form per brand for names.

### B29. mansi_wanders has no logo file
- `channels/mansi_wanders/` holds `branding.json`, `source_face.jpg` and no logo.
- Production draws an initials badge "MW" in the brand colour and records it as
  `initials badge MW (no logo file)` in the QC row.
- Status: OPEN. Next: add a real profile image to `channels/mansi_wanders/logo.jpg`.

### B30. The approval view is a file, not a hub tab
- `python -m growth_os.approval --html PATH` writes one read-only page with the three
  packages, both hashes and the history. It has no form and no button.
- The 6,312-line hub was not edited. A tab that shows this page needs one link in the hub,
  which is a separate change.
- Status: OPEN. Next: add the hub link, or move the page into the hub's HTTP server.

### B31. The previews are not queue items
- Phase 4 approved nothing: all four items sit at `PENDING_APPROVAL`, and no live queue
  holds their id.
- The queue write path was tested on a copy only. The live queue files are byte-identical
  to their state before this work.
- Status: OPEN by design. Next: approve one item and write it when a real video is ready.

### B32. The queue lock is advisory
- `growth_os.adapter.queue_lock()` stops two growth_os writers. The autopilot and the old
  producers still write `queue_database.json` without taking it.
- A publish read and a queue write can still overlap.
- Status: FIXED in part. `save_queue()` now takes the same lock. If a writer holds
  the lock for 10 s, it prints a warning and saves anyway, so a publish never stops.
  Only the shared writer is covered; other old scripts were not edited.

### B33. The approval store and a queue can disagree
- A record can say `SCHEDULED` while no queue holds its id, if the queue write is skipped
  or undone. Nothing reconciles the two files.
- The store was reset after the copy test, so it does not claim a scheduled item now.
- Status: OPEN. Next: a `--reconcile` command that compares the store with each queue.

### B34. The autopilot does not pass channel_id
- `publish_video(channel_id=...)` exists, and `adapter.publish_once()` passes it, but the
  autopilot call at `three_channel_autopilot.py:597` does not.
- So the scheduler still uses the env-file path guess. B14 stays open for that path.
- Status: FIXED. The call now passes `channel_id=ch`, and a test checks it with `ast`.
  No real upload has used it yet, so B35 stays open.

### B35. The publisher edit is checked by reading the code only
- The new `channel_id` argument is tested through `ast` (it exists and defaults to None)
  and through the fake publisher.
- No real `publish_video()` call was made, so the YouTube and Meta paths are unchecked with
  the new argument.
- Status: OPEN. Next: one unpaid manual call with `platforms` all False, then a real one.

### B36. No format stands out
- YouTube medians: tinytunes 1.5 views, sharper_daily 6, gta6_central 0, mansi 3 (n=1).
- Two car puzzle videos hold 1,206 and 1,052 views out of 43 measured posts. They are
  outliers in a group of 6, not proof.
- The gap is reach, not format choice.
- Status: OPEN. The next step is not more formats; it is a reason for a stranger to stop.

### B37. 339 archive rows carry no channel
- They are legacy records. `growth_os.analytics` counts them in `posts_without_channel`
  and leaves them out of every table.
- Status: OPEN, harmless for now.

### B38. Meta numbers are still not read
- Every Facebook and Instagram row in an analytics file says `not_read` because
  `read_insights` and `instagram_manage_insights` are not granted.
- The file states the reason on each row, so a reader cannot mistake it for zero.
- FIX 2026-12-23: the 2 rights are now granted and `meta_insights.py` ran for all
  channels. `growth_os.analytics` now uses the copied Meta stats: Instagram rows with
  `views` count as `ok` (sharper_daily median 2589, tinytunes median 85, gta6 137).
  Facebook returns no view metric (only followers + shares/comments), so FB rows with
  copied stats show `null` with the reason "Meta returned no view count".
- Status: FIXED for Instagram views/saves/shares. Facebook has no view number by design.

### B39. A reading age is approximate
- `published_at` is empty on most archive rows, so the age is measured from `generated_at`.
  A bucket is a range, not an exact hour.
- Status: OPEN by design.

### B40. One reading is not a curve
- The archive keeps the latest numbers, so each post has one reading. The history file
  records the first and the last value per post, platform and bucket.
- A 1 h, 6 h, 24 h shape needs a scheduled read. Nothing schedules one yet.
- Status: FIXED in part. `python -m growth_os.analytics --snapshot` reads fresh numbers
  with `post_archive.py --fetch`, then writes the day file and the history.
  `RUN_ANALYTICS_SNAPSHOT.bat` runs that step and then the performance report.
  It must run at 1 h, 6 h and 24 h after a post to give a curve. Nothing schedules it yet.

### B41. A filtered analytics run overwrote the day file
- `python -m growth_os.analytics --channel sharper_daily` replaced the full day file with
  one channel, and the next performance report lost three channels.
- Fixed: a filtered run now writes `analytics_<date>_partial_<channels>.json`, and
  performance reads only `analytics_<YYYY-MM-DD>.json`.
- Status: FIXED, seen in the file names.

---

### B42. The hit videos are not explained by content or retention
- Date: 2026-12-14.
- Same batch, same script, same style: `taxi_highway` got 1,206, 7, 4 and 2 views.
- The 298-view race video kept 49.5% of its viewers. A 4-view taxi kept 178%.
- The 1,206 and 1,052 videos have no stored retention number at all.
- Effect: "the 25D chase format wins" is not supported. Three hits in about ten attempts is a
  hit rate, not a recipe we can copy.
- Next: read impressions and traffic source in Studio. See `docs/proof_test/PLAN.md`, Step 0.
- Status: OPEN. No code can fill this. It needs one Studio read.

### B43. A root run used the dead root token and tinytunes' Page
- Checked 2026-12-14 in `pipeline_engine.py` `_load_env()`.
- Outside a channel folder the code read the root `.env` and fell back to
  `FACEBOOK_PAGE_ID=1441643909035205` and tinytunes' Instagram id.
- The root Meta token is not valid. It expired on 2026-11-28.
- So a root run posted with a dead token to the wrong Page.
- Effect: a wrong-account failure looked like a content failure.
- Status: FIXED by a fail-closed check. A Meta publish with no channel folder
  and no `channel_id` stops before the upload. No default Page is left.

### B44. The Instagram failure kept the last reason, not the first
- Checked 2026-12-14 in `_ig_upload_container` and `_publish_instagram_reel`.
- The upload body went to one log line. The queue kept only
  `last_errors["instagram"]`, which the later 9007 overwrote.
- Effect: the 400 that caused the fault was gone. The cause is still unproven.
- Status: PARTLY FIXED. The new layer stores every attempt with its full body,
  but the old log line is unchanged.

### B46. The insights reader still borrows the root Meta token
- Checked 2026-12-14 in `meta_insights.py` lines 113-114.
- `env.get("META_ACCESS_TOKEN")` falls back to `root.get("META_ACCESS_TOKEN")`.
- That token is not valid. It expired on 2026-11-28.
- The read fails. It cannot publish, because that file only reads numbers.
- Not changed: the analytics path is outside this layer, and the read is the
  only thing that breaks.
- FIX 2026-12-23: `meta_insights.channel_config()` now reads the channel `.env`
  only and has no root fallback. Live read passed for all 4 channels.
- Status: FIXED.

### B47. The root Meta token must stay for now
- Checked 2026-12-14. Five one-off scripts read `META_ACCESS_TOKEN` from the
  root `.env`: `multi_publisher.py`, `publish_kids_meta.py`,
  `publish_both_to_meta.py`, `web_server.py`, `inspect_channels.py`.
- So the dead token was not deleted. The publisher no longer uses it, and the
  new layer never reads the root file.
- Checked 2026-12-23: the root `.env` no longer has a `META_ACCESS_TOKEN` key.
- Status: FIXED (dead key removed; per-channel tokens are used).

### B45. One item status covered four platforms
- Checked 2026-12-14 in `publish_ledger.py`.
- An item is PUBLISHED, PARTIAL or SCHEDULED. A Facebook success and an
  Instagram failure of the same video shared one row.
- Effect: the record cannot say "Facebook worked, Instagram did not".
- Status: FIXED in the new layer. Each platform gets its own job row with its
  own state. The queue format is unchanged.

### B48. Beat detection can read the wrong tempo
- Checked 2026-12-14 with `mansi_dance_producer.py` and a test click track.
- A 120 bpm click was read as 150 bpm. The cut length follows that number.
- Effect: cuts stay even, but they do not sit on the real beats.
- Cause: `motion_engine.analyze_audio_bpm_and_beats` uses RMS peaks, not onsets.
- Workaround now: `--beats-per-cut` and `--offset`, then check the first cut by ear.
- Status: OPEN. Fix means measuring onset spacing. Not done.

### B49. The hub status poll writes to a missing element
- Seen 2026-12-14 in the browser console, on the new Video Intelligence tab.
- `loadStatus` sets `credsBadges.innerHTML`, but no element has that id.
- Effect: the console logs an error every 3.5 seconds. The page still works.
- Cause: the badge row left the template, but the write stayed in the script.
- Status: OPEN. Not fixed here, because this task added the new tab only.

### B50. The reliability record never writes from a real publish
- Seen 2026-12-15 in `logs/post_one_each_1215.log`, after every upload.
- Message: `reliability record skipped: record_publish() got an unexpected keyword argument 'channel_id'`.
- Cause: `pipeline_engine.publish_video` calls `reliability_gate.record_publish(channel_id=...)`,
  but `reliability/gate.py` `record_publish()` takes `channel=` as its first argument.
- Effect: the per-platform job rows the reliability layer is meant to write are never written.
  The publish itself still works (it is caught and only printed).
- FIX 2026-12-23: `pipeline_engine.py` now calls `reliability_gate.record_publish(channel=channel_id, ...)`.
  Dry publish check (`temp/check_b50_dry_publish.py`, fake YouTube service, temp DB) wrote
  1 `publishing_jobs` row: channel `sharper_daily`, platform `youtube`, status `PUBLISHED`,
  `platform_post_id` `dryYT001`.
- Status: FIXED (dry publish check passed). Not seen on a live upload yet.

### B51. Two hub tab buttons open a blank card
- Seen 2026-12-18 on the live hub page at `127.0.0.1:5050`.
- The top card has 6 tab buttons, but the page holds only 4 tab panes.
- No pane has the id `tab-direct` (Direct Media Publisher) or `tab-review` (Review & Schedule Queue).
- Cause: `switchTab()` hides all panes, then looks for the target pane. It finds nothing,
  so the card goes blank. The queue render code still looks for `queueCardsGrid`, which is gone.
- Effect: those 2 buttons show an empty card. No publish or queue data is lost.
- Checked and fixed 2026-12-23: `channel_hub_web.py` now has both panes (`tab-direct`,
  `tab-review`). Every missing id (`credsBadges`, `gen10Btn`, `genDirectMetaBtn`,
  `gtaBrandingWrap`) is guarded before use; filter pills and platform cells are guarded too.
  Static id scan shows no unguarded missing id. Flask test client home page returns 200.
- Status: FIXED in code. The live hub still runs the old code until you restart it.

### B52. The Logins tab says YouTube is OK when the YouTube token is dead
- Checked 2026-12-20: the refresh token in all four `channels/<ch>/token.json`
  files returns `invalid_grant: Token has been expired or revoked`.
- `/api/logins/status` still reports `yt.ok=true` for all four channels. That
  check only looks for `youtube.force-ssl` in the scopes and a refresh token
  string. It does not call Google.
- Effect: the board shows a green YouTube row while every YouTube upload fails.
  On 2026-12-20 three videos went live on Facebook and Instagram, and YouTube
  stayed a gap on each one.
- Cause: the Google OAuth app is in "Testing" status. Google expires refresh
  tokens for that status after 7 days.
- Next: sign in again for each channel with `python reauth_youtube.py <channel>`
  (one Google account per run). Then run
  `python temp/post_f1_1220.py` (without `--no-youtube`) to post only the
  YouTube gaps.
- FIX 2026-12-23: `/api/logins/status` now calls Google (Credentials.refresh) before it sets
  `yt.ok`. With `refresh` mocked to raise `invalid_grant`, the Flask test client returned
  `yt.ok=false` with the error for all 4 channels. The 4 token.json files were re-signed at
  21:13-21:18 on 2026-12-23; a live refresh now succeeds for all 4.
- Note: the hub process must be restarted to load this change. If the Google OAuth app stays
  in "Testing" status, the tokens will expire again after 7 days.
- Status: FIXED in code (mock check passed; live hub not restarted here).

### B53. The F1 car puzzle video is flat 2D, but the generator calls it 2.5D
- Checked 2026-12-20: `generate_car_batch_01.py` docstring says "20 high-quality 2.5D
  car puzzle videos", but the render is a flat top-down view: fixed trapezoid road,
  no horizon, no depth rows, same-size sprites. The user asked for the 2.5D one
  after `car_batch01_12` went live on Facebook and Instagram.
- Fix: new `motion_puzzles/render_f1_25d.py` re-renders the same puzzle (seed 3021,
  same 18 swaps, answer Position #11) with the 2.5D chase-cam engine from
  `generate_racing_40s.py`: horizon, sky, mountains, striped grass, scrolling
  kerbs, bollards, depth scaling, pass arcs and yaw. Output:
  `motion_puzzles/batch_car_01/car_12_f1_monza_25d.mp4` (16.0 s, 1080x1920 @ 60fps).
  The CTA emoji 👇 showed as a box in this font, so the CTA has no emoji.
- Posted 2026-12-20 as new queue item `car_batch01_12_25d` (order 59):
  Facebook https://facebook.com/watch/?v=1200069026045451 ,
  Instagram 18251559982314600, IG first comment 18024415706736905.
  YouTube gap: token still dead (invalid_grant).
- Still open: the flat 2D post (`car_batch01_12`) stays live on Facebook
  (1771186671090500) and Instagram (18198649093393958). Removing it was not asked.
- Fix 2026-12-23: `motion_puzzles/render_f1_25d.py` now takes CLI args
  (`--seed --answer --out --title --rgb`). `car_batch01_14` was re-rendered as 2.5D
  (`car_14_f1_silverstone_25d.mp4`, seed 3023, answer #8) and the queue item was
  swapped to it. Backup: `channels/sharper_daily/queue_database.json.bak_car14_25d_20261223_231356`.
  `car_batch01_13` is not in the queue. `inject_sharper_daily_car_puzzles` now skips a
  flat 2D F1 item when no 2.5D file exists. Flat taxi items 09 and 10 and PNG item 19
  stay as they are.
- Status: FIXED for car_batch01_14. 13 was not in the queue.
- Status: PARTLY FIXED. The queue still holds the flat `car_batch01_12` item and
  other flat `car_batch01_*` F1 items (`car_batch01_13`, `car_batch01_14`).

## C. Not checked yet (we changed code, but did not test it live)

### C1. Real Facebook consent screen
- The new 10-right login was not run. We do not know what Facebook shows.
- Status: NOT CHECKED.

### C2. The new red "missing rights" warning
- Shown on the login page and on the dashboard Logins tab. No login was run, so it never showed.
- If the login stops at "Invalid Scopes", the warning cannot show. That is a known gap.
- Status: NOT CHECKED.

### C3. Checks that did pass (code only, not live)
- `python -m py_compile channel_hub_web.py`: pass.
- `temp/check_scope_split.py`: no failures (10 rights by default, 6 with `?extra=0`, 6 with `META_EXTRA_SCOPES=0`).
- `temp/check_login_board.py`: no failures.
- `temp/check_meta_link.py`: no failures.
- Live scope report: all 4 Page tokens are valid, still missing `pages_manage_engagement,pages_read_user_content`.
- `post_archive.py`: build, fetch, report and hook lint all ran on 2026-12-13. 423 posts on record, 43 with YouTube numbers.
- `post_archive.py --fetch`: YouTube numbers read for 43 posts, no API error. Uses quota units, no money.
- `post_archive.py --lint-hooks`: 53 hook problems found.

---

### C4. The reliability layer never made a real post
- Built 2026-12-14. 157 tests pass, all with mocked APIs.
- No upload, no queue write and no schedule change was made.
- Not checked: one real post on each platform with `RELIABILITY_MODE=enforce`.
- Use `docs/reliability/PLAN.md` section 7 for the order. Start with
  `sharper_daily` only.

## D. Fixed (checked)

### D1. Instagram "processing failed" (9007) parked a channel for 168 h
- Fix: transient faults rest 3 h and retry up to 5 times. Real faults keep 168 h.
- Check: `publish_ledger.py` rules applied; posts ran after the fix.

### D2. Instagram account mix-up between channels
- Fix: `_ig_account_problem()` guard, `_ig_detail()`, `_log_ig_error()` (log: `logs/ig_upload_errors.log`).

### D3. Channel env leak (one channel's keys used by another)
- Fix: `pipeline_engine.py` channel env isolation.

### D4. Dashboard queue controls
- Fix: per-video ▲▼✕ with `/api/queue/move` and `/api/queue/drop`.
- Check: `temp/check_queue_controls.py` 21/21 pass.

### D5. Login page and status board
- Fix: one `/login` page, board shows each channel and each platform.
- Check: `temp/check_login_board.py` 12/12 pass.

### D8. Title cut broke words and could pass 100 characters (B11, B15)
- Fix: `growth_optimizer._shorten_mobile_title` cuts at a space, counts UTF-16 units, caps at
  100, keeps `#Shorts`, and is idempotent. `_clip()` does the same for the 80-char Facebook title.
- Check: `tests/test_titles.py` 11/11 pass; `python -m unittest discover -s tests` 22/22 pass.

### D9. One list of platform limits (Phase 1)
- Fix: `growth_os/limits.py` holds title 100, FB title 80, FB description 63,206,
  IG caption 2,200, Telegram caption 1,024 and the per-channel mobile target.
  `growth_optimizer` reads these numbers instead of its own copies.
- Check: `tests/test_titles.py::test_limits_are_the_agreed_numbers` passes.

### D7. The "made for kids" flag on live tinytunes videos
- Checked 2026-12-13: `videos.list` now returns `madeForKids: True` for `hdyCEa7Hk88`.
- The earlier read-back said False. The flag is correct now.
- Status: FIXED for this video. The other tinytunes uploads are not checked one by one.

### D6. Meta extras default
- Fix: `META_EXTRA_SCOPES=1` is the default. `0/false/no/off` turns it off. `?extra=0` and `?extra=1` force one try.
- Backup of the old file: `.env.bak_extra1`.

---

## E. Standing limits (do not forget)

- No paid services. No paid tool, no paid API.
- 2 attempts, then park the platform.
- Instagram: wait 5 minutes between tries.
- 3 runs, then pause the channel.
- You restart the hub and the scheduler. The agent does not.
- No commits and no pushes. This project has no git repo.

---

## F. Speed notes (2026-12-14)

### F1. The clip render encoded every clip twice
- Old route: `render_vertical_clip` wrote a trimmed copy, then encoded again with the blur filter.
- Cost: 232 s for a 15 s clip from a 1080p60 source, on 4 cores.
- Fix: one ffmpeg pass, and the background blur runs on a 270x480 copy.
- Check: `_patch/test_clip_speed.py` ran the real function, 85.6 s, clip is 15.000 s, 10.84 MB.
  Frames of old and new route look the same.
- Old route is still there: set `CLIP_TWO_PASS=1` to use it.
- Backup of the hub before the change: `channel_hub_web.py.bak_speed_20261214_173652`.

### F2. No hardware encoder on this machine
- `ffmpeg -encoders` lists `h264_nvenc`, but the test fails: `Conversion failed!`.
- `nvidia-smi` is not found. The machine has 4 CPU cores and no NVIDIA GPU.
- Effect: hardware encode is not an option. Do not set `h264_nvenc` in any script.

### F3. Rust is not installed
- `cargo` and `rustc` are not on PATH.
- Effect: a Rust hot path needs a toolchain first. It would not help this project now,
  because the slow part is x264 inside ffmpeg, not Python. Saves and analysis run in
  under 0.2 s.
## G. Repack notes (2026-12-14)

### G1. A live post keeps its words on Facebook and Instagram
- YouTube allows a change: `videos.update` for the title and the description,
  `thumbnails.set` for the cover.
- The Meta Graph API has no call to change the text of a published video. An
  Instagram caption cannot be edited after publish either.
- Effect: a repack reaches YouTube only. The old words stay live on Meta until
  the rights and the API allow a change.

### G2. The old cover text is part of the picture
- The claim ("99% MISS IT!") is drawn into the JPEG. It cannot be painted out
  without cutting the puzzle.
- Solution used: take a frame from the video, draw one red band at the top, put
  the new hook there. The band is y 0..340 and stops above the puzzle.
- A video with no local file cannot get a new cover. The plan says so.

### G3. A repack spends YouTube quota
- `videos.update` costs 50 units. `thumbnails.set` costs 50 units.
- One channel of 23 titles and 17 covers costs about 2,000 units of the 10,000
  a day. One upload already costs 1,600.
- Run a repack on a day with few uploads, or split it.

### G4. No written packaging strategy
- The rules live in `growth_os/channels.py` (restrictions, tone, call to
  action), `growth_os/limits.py` (lengths) and `growth_os/packaging.py`
  (bait list, hook first line). There is no single page called "the strategy".
- Effect: every repack must name the rule it follows. `growth_os/repack.py`
  does that in its header and in each plan row.

### G5. YouTube caps thumbnail uploads per account
- Seen 2026-12-14 during the first repack. Ten covers went up, then every
  `thumbnails.set` call returned HTTP 429: "The user has uploaded too many
  thumbnails recently".
- The cap is per account, not per video and not quota units. It does not show
  in `youtube_quota.py`. We do not know the reset time. It is hours, not seconds.
- Effect: a repack cannot set 19 covers in one run. Do about 10, wait, then run
  again. A second run skips videos that already match, so nothing is sent twice.
- Command to finish the covers later:
  `python -m growth_os.repack --render --apply --thumbs --include-holds`

### G6. Nine queue rows point at videos that are not on YouTube
- Ids: `LUSnXSpCQJQ`, `9kO6NrPrQGQ`, `-8SINzPz8Ug`, `ZpcX6-_zdgc`,
  `uaaLUXFfsrY`, `XkMDh1T13Qw`, `mW_fZUNb1ZY`, `JveEeEfZp8c`, `OSURnKgSMyM`.
- `videos.list` with all four channel tokens returns no item. `oembed` returns
  404, so the video is not public either.
- Effect: the queue calls them live, but there is nothing to update. A repack
  reports them as missing. This is not a packaging fault.
- Cause not known. The archive rows for these ids hold no view count and no
  post time, so the upload may never have finished.
- FIX 2026-12-23: 7 dead-YouTube PUBLISHED rows were moved to
  `channels/sharper_daily/queue_archived_dead_yt.json`. The 2 PARTIAL rows had the
  dead YouTube link removed, so they now show gaps `youtube, instagram`. Backup:
  `queue_database.json.bak_deadyt_20261223_231144`. The hub queue now shows PARTIAL
  and WONT_POST with missing platforms.
- Status: FIXED for the sharper_daily queue rows. The 2 PARTIAL rows still need their
  YouTube (and Instagram) gap filled by the normal retry.

### G7. `--apply --thumbs` alone sends no cover
- A cover file path is filled only by `--render` in the same run.
- Seen 2026-12-14: the first apply changed 17 titles and descriptions and set
  zero covers, with no error.
- Fixed: the run now says so and turns the cover step off. Use `--render`.


---


---

## H. Work of 2026-12-23 (phases 1-6)

### H1. What changed
- Phase 1 (login/dashboard): `/api/logins/status` already calls Google and Meta; live check shows
  `yt.ok=true` and `meta.ok=true`, `missing=[]`, `no_post=[]` for all 4 channels. Hub IDs
  `credsBadges`, `gen10Btn`, `genDirectMetaBtn`, `gtaBrandingWrap` are guarded. Filter pills and
  platform cells are guarded.
- Phase 2 (logs/observability): added `POST /api/autopilot/resume_channel`, `error_budget` in
  `/api/autopilot/status`, and an error-budget card (`ap-error-budget`) with a resume button.
  Photo publish now takes and passes `channel_id`.
- Phase 3 (publishing/sync/duplicates): `publish_ledger.publish_lock()` is a cross-process lock.
  The autopilot, `daily_scheduler.py` and the hub publish path use it. Gap-only retry from the
  ledger. `madeForKids=True` only for `tinytunes`. `drive_delivery._call` retries 403/429/5xx
  and timeouts. `meta_insights.channel_config` has no root `.env` fallback.
- Phase 4 (runway): `inject_sharper_daily_car_puzzles` prefers 2.5D F1. `gta6_news_producer.py`
  is the fallback when the funny catalog is empty. Queue write in `gta6_news_producer.py` uses a
  backup and `queue_lock`. `render_f1_25d.py` has CLI args. `ensure_queues_have_content` skips
  `mansi_wanders`.
- Phase 5 (performance loop): new `growth_os/feedback.py`. One experiment variable per item
  (`title` or `cover_hook`). `production.py` prints and stores `feedback`. `three_channel_autopilot`
  calls `apply_feedback_plan()` after each run and tops up the queues every run (not mansi).
  Meta insights are now read and copied into the matrix. `performance.py` gives
  `confidence=none` when one video leads the group (outlier).
  Result today: `tinytunes` letter phonics n=6 median 85 confidence=low (promoted);
  `sharper_daily` car puzzle n=4 median 4395 confidence=none (one reel holds 98%);
  `gta6_central` gameplay clip n=4 confidence=none; `mansi_wanders` n=2 none.
- Phase 6 (unattended): new `SERVICE_HUB.bat`, `SERVICE_AUTOPILOT_SLOT.bat`,
  `SERVICE_ANALYTICS.bat`, `temp/install_tasks.ps1`. Five tasks are installed and `Ready`:
  `KidsShorts_Hub` (at logon), `KidsShorts_Autopilot_0900`, `_1400`, `_2000` (daily),
  `KidsShorts_Analytics_Snapshot` (daily 23:30).

### H2. Checks done
- `py_compile` OK for all edited files.
- `python -m unittest discover -s tests`: exit 0.
- `temp/check_phase6_dry.py`: PASS (publish lock, madeForKids force, reliability rows,
  quota-stop cleanup, ledger SCHEDULED -> PARTIAL -> PUBLISHED gap-only retry).
- Flask test client: home 200 (has error-budget card and queue notes), `/api/logins/status` 200,
  `/api/video_intelligence` 200. Live hub still runs old code (no `error_budget` key).
- `python meta_insights.py` (all channels): real Meta numbers written to
  `channels/<ch>/analytics.json`.
- `python -m growth_os.analytics --snapshot` and `python -m growth_os.performance`: exit 0.
- `python -m growth_os.production --week 2026-W51 --dry-run --limit 1`: feedback lines printed.
- No live upload was made after these edits. No live concurrent run was made.

### H3. One-time human clicks left
1. Restart the hub so the new code is live (or log off and on; `KidsShorts_Hub` starts it).
2. Google OAuth (project `theta-maker-515017-s9`, app `284338235866`): in Google Auth Platform,
   Branding, fill App name, User support email and Developer contact email (logo and links are
   optional), then Audience > Publish app. This stops the 7-day refresh token expiry.
3. Google Cloud: enable `youtubereporting.googleapis.com` (B3).
4. Meta app `1738663900564643` (`TinyTunesAuto`): confirm
   `https://localhost:8443/meta/callback` is in Valid OAuth Redirect URIs.
5. YouTube Studio for `gta6_central` and `mansi_wanders`: check why custom thumbnails get 403 (B1).

### H4. Follow-up verification pass, 2026-12-24 00:35 IST (live checks)
- Hub is live with the new code (`has_error_budget: True`). All 4 channels: `yt.ok=true`,
  `meta.ok=true`, `missing=[]`, `no_post=[]`. Error budget: 0 failures, no channel paused.
  All 5 scheduled tasks are `Ready`.
- YouTube quota has NOT reset. Tracker: Pacific date 2026-12-23, 5 uploads, 8,250 of
  10,000 units used. `youtube_quota.can_upload()` is False (400 units reserve; one upload
  needs 1,600). Reset is at midnight Pacific = 13:30 IST on 2026-12-24.
  Steps 2 and 3 of the follow-up (1 tinytunes + 1 sharper_daily live post, thumbnail
  403 test) were NOT run. Two uploads need about 3,300 units. The 09:00 IST slot runs
  before the reset; its preflight stops cleanly with no failure record.
- Old-code live publish seen at 23:05 IST: `gta6_pc_where_is_it` went live on YouTube
  (`U2F7mzpsUrE`) and Facebook (`2700258247101484`). First comments were stored for both
  (YouTube `UgxctYji63-EPOStZ5R4AaABAg`, Facebook `2700258247101484_1572194428289983`).
  That run happened before the hub restart, so it used old code: it left
  `output/pc_where_is_it_master_3plat_cover.mp4` (mtime 23:05:29) and `state/reliability.db`
  still has 0 `publishing_jobs` rows. B16 cleanup and the B50 live proof are NOT yet seen
  with the new code. Old `*_3plat_cover.mp4` files from earlier days also remain in
  `output/` and `output/direct_uploads/`.
- Google OAuth "Publish app" status and YouTube Studio phone verification cannot be read
  from this machine by API. Only a live thumbnail call (after quota reset) and a token
  refresh after 7 days can prove them.
- Re-ran `meta_insights.py` (gta6 7 items, sharper_daily 10, tinytunes 9, mansi 0 in 28 days),
  `growth_os.analytics --snapshot` (431 posts, 1724 readings, exit 0) and
  `growth_os.performance` (exit 0). Runway: tinytunes 10, sharper_daily 15, gta6_central 5,
  mansi_wanders 0.

### H5. Cleanup, schedule alignment, experiment tagging, 2026-12-24 01:30 IST
- Temp cleanup done: deleted 23 legacy `*_3plat_cover.mp4` files in `output/` and
  `output/direct_uploads/`. 272 MB freed. 0 remain. All 67 master `.mp4` files kept.
- Time check: Google HTTP `Date` and the local clock agree: 2026-12-24 01:32 IST
  (2026-12-23 20:02 UTC). The YouTube quota still has NOT reset at this time. Tracker:
  Pacific date 2026-12-23, 5 uploads, 8,250 of 10,000 units used. `can_upload()` is
  False. Reset is at 13:30 IST on 2026-12-24. The 2 live posts (1 tinytunes + 1
  sharper_daily) were NOT run at 01:30 IST; they need the reset.
- Schedule aligned after the reset: slots are now 14:00 (sharper_daily + tinytunes),
  17:00 (sharper_daily + mansi_wanders), 20:00 (gta6_central). 2 uploads per slot,
  4-5 a day, under the 6-upload cap. Windows tasks updated: `KidsShorts_Autopilot_1400`,
  `KidsShorts_Autopilot_1700`, `KidsShorts_Autopilot_2000` are Ready; the 09:00 task
  was removed. The 14:00 slot today will post `race_40s_03_canyon_gt3` (sharper_daily,
  order 1) and `tt_num_01` (tinytunes, first counting item) if the quota reset holds.
  `growth_os/calendar.py`, `SERVICE_AUTOPILOT_SLOT.bat` and `temp/install_tasks.ps1`
  match the new slots.
- Experiment tagging: all 30 SCHEDULED items are tagged with one variable
  (`cover_hook` or `title`) by `growth_os/feedback.py`. `post_archive.py` now copies
  the tag into archive posts, and `growth_os.performance` now writes each row's
  `experiment` / `experiment_arm` and an `experiments` block per channel (variable ->
  platform -> n, median views). Rebuilt archive + snapshot + matrix: 431 posts, 1,724
  readings, exit 0. Only 2 measured posts carry a tag today, so the experiment table is
  still empty for the new batch; it fills as new tagged posts publish.
- `yt_analytics.py` ran for all 4 channels and refreshed numbers (gta6 8, mansi 3,
  sharper 20, tinytunes 14 rows). The `invalid_grant` line in `/api/autopilot/status`
  is stale from an earlier failed run; tokens refreshed at 00:40 and `yt_analytics`
  now works. The status line clears at the next slot.
- Fixed a stale test: `tests/test_analytics_performance.py::test_meta_is_not_read`
  now expects the current "not copied yet" reason.
- Still unverified (needs a live run after reset): `publishing_jobs` rows in
  `state/reliability.db` (0 now), zero new `*_3plat_cover.mp4`, `madeForKids` on the
  live YouTube upload, first comments on YT/FB/IG, thumbnail 403 status on
  gta6_central / mansi_wanders / sharper_daily / tinytunes.

### H6. Pre-14:00 work: refresh, experiment loop, runway check, packaging, 2026-12-24 01:45-02:10 IST
- Time check again: Google HTTP clock says 2026-12-23 20:15 UTC = 2026-12-24 01:45 IST.
  The 14:00 IST slot has NOT run. `logs/autopilot_service.log` does not exist yet.
  Quota is still the Pacific 2026-12-23 day: 5 uploads, 8,250 of 10,000 units.
  `can_upload()` is False. Live-run checks (a-e) are therefore still NOT done:
  `publishing_jobs` = 0, no live `madeForKids` proof, no first-comment proof,
  no thumbnail 403 proof. The 14:00 task will attempt the 2 posts after the reset.
- Analytics refresh run (`refresh_analytics_once_a_day`): `yt_analytics.py` updated all
  4 channels, `yt_reach.py` ran (jobs exist, no report file yet), `meta_insights.py`
  updated, `growth_os.analytics --snapshot` and `growth_os.performance` ran.
  `autopilot_state.json.analytics_refresh` is now `date 2026-12-24, ok true,
  "views updated; reach updated; meta updated; matrix updated"`. The stale
  `invalid_grant` line is gone from `/api/autopilot/status`.
- CTR data: `yt_reach.py --setup` created reporting jobs for all 4 channels
  (gta6 52c4de94, mansi c9e7e7d1, sharper 5644cd39, tinytunes 9d5252d6). Bulk report
  files appear about a day later, so thumbnail CTR is NOT available yet.
- Retention data: only `sharper_daily` has retention curves (7 videos; median average
  view 76%). `tinytunes` has no retention rows. Instagram API gives no retention data.
  So "YouTube retention/CTR lags Instagram" is NOT proven from the data on this machine.
  The clear gap is views/exposure (YT median vs IG median), not measured retention.
- Experiment loop wired: `growth_os/feedback.py` now has `experiment_arms()` and
  `experiment_winner()` (n >= 3 per arm, higher median views, reject an arm led by a
  single outlier > 3x median with >= 50% share). `tag_item()` adopts the winner for
  untagged and pending items. `growth_os/production.py` prints the winner in its
  feedback plan (it stays read-only and does not write queues by design). New items
  from `background_batch_producer.py` are tagged at creation. The autopilot also
  runs `apply_feedback_plan()` before a slot picks items. Today no arm reaches n >= 3,
  so `experiment_winner` is `null`; logic tested directly (winner, outlier, small n).
- Low-runway check: `LOW_RUNWAY_MIN = 5`, `RUNWAY_CHANNELS = tinytunes, sharper_daily,
  gta6_central` (mansi skipped). The autopilot tops up before a slot and warns in
  `--status`; `/api/autopilot/status` now returns `runway_alerts` after the hub restart.
  Current runway: tinytunes 10, sharper_daily 15, gta6_central 5, mansi 0.
- Packaging: removed the synthetic "Wait For It:" title prefix and " - Answer Inside"
  cover suffix from pending items (30 items updated; queue backups kept). Top YouTube
  posts on both channels start with the hook words; no measured post using the prefix
  beat its base title. Next unposted titles: sharper_daily
  `race_40s_03_canyon_gt3` -> "ONLY 1% TRACK IT! 40s Neon Canyon GT3 Chase — Which Car
  Is It? #Shorts"; tinytunes `tt_num_01` -> "Learn Number 1 (One)! Count 1 Apple for
  Toddlers 🎵 #Shorts" (cover arm, title unchanged). This is a small test, not a proven win.
- Checks: `py_compile` OK for all edited files. `python -m unittest discover -s tests`:
  159 tests, OK (exit 0).
- Browser-only / manual actions still open: Google OAuth "Publish app" status and
  YouTube Studio feature verification (thumbnail 403 on gta6_central / mansi_wanders)
  cannot be checked by API. Hub restart is needed to expose `runway_alerts` in the
  running hub process (the file on disk already has it).

### H7. Zero-quota tasks before 13:30 IST: B53 check, arm balance, GTA 6 buffer, 2026-12-24 ~10:15-10:25 IST
- Time check: Google HTTP clock says 2026-12-24 04:51 UTC = 10:21 IST. No upload was
  attempted (quota is still closed until 13:30 IST).
- B53 check: `car_batch01_13` is NOT in `channels/sharper_daily/queue_database.json`.
  It is only in `queue_deleted.json`. No flat 2D F1 item remains in the queue;
  `car_batch01_14` is already the 2.5D render. Flat taxi items 09/10 and PNG item 19
  stay as they are (same as the B53 decision). Nothing was re-rendered.
- Experiment arm balance (next 6 SCHEDULED, via `growth_os/feedback._apply_variable`):
  - `sharper_daily`: `batch_20_19_matrix_obsidian_emerald` (order 20) flipped
    title -> cover_hook. Next 6 arms now 3 title + 3 cover_hook.
  - `tinytunes`: `tt_num_06` (order 46) flipped title -> cover_hook. Next 6 arms now
    3 title + 3 cover_hook.
  - Backups: `queue_database.json.bak_armbalance_20261224` in both channel folders.
- GTA 6 runway: the only 2 unqueued scripts were `patch_1003000` and
  `chapter4_90_percent`. Added one new original script
  `channels/gta6_central/news_scripts_batch4.json` (`snow_in_the_files`, based on the
  22 Dec 2026 snow-in-files reports from Rolling Out and CTC News, art
  `night_lights.jpg`). Ran `gta6_news_producer.py --limit 3`: queued
  `gta6_patch_1003000` (32.2 s), `gta6_chapter4_90_percent` (29.0 s),
  `gta6_snow_in_the_files` (31.4 s). All 3 tagged cover_hook with `feedback.tag_item`.
  Backup: `channels/gta6_central/queue_database.json.bak_batch4_20261224`.
  GTA 6 runway is now 8 SCHEDULED. `mansi_wanders` untouched.
- Runways: tinytunes 10, sharper_daily 15, gta6_central 8, mansi_wanders 0.
- Checks: `py_compile` OK on `growth_os/feedback.py`, `three_channel_autopilot.py`,
  `gta6_news_producer.py`; `python -m unittest discover -s tests`: 159 tests, OK.
  `monitor_and_decide.py` exit 0, stage CLOSE_GROWTH_LOOP, can_upload=False,
  rel_rows=0.
- Still open: the 14:00 IST live slot has not run yet (needs after 13:30 IST).
