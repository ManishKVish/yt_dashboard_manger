# Phase 4 — Report

Date: 2026-12-14. Scope: `growth_os/packaging.py` and `growth_os/approval.py`, as written in
`docs/phase0/08_PHASE_PLAN.md` §Phase 4.

No existing file was edited. No live queue was written. Nothing was published.

## 1. What changed

| File | Change | Risk |
|---|---|---|
| `growth_os/packaging.py` | new: three packages per video, limits enforced, bait refused | none, it only reads |
| `growth_os/approval.py` | new: state machine, `content_hash`, queue write with a backup | writes `state/` and, only with `--apply`, a queue path you name |
| `growth_os/channels.py` | hashtags added per brand | none |
| `tests/test_packaging_approval.py` | new: 15 tests | none |
| `state/packages_2026-W51.json` | three packages for each of the four previews | none |
| `state/approvals.json` | four items, all `PENDING_APPROVAL` | none |
| `state/approval_2026-W51.html` | read-only page with the packages and the state | none |
| `PROBLEMS.md` | B30 to B33 added | none |

## 2. packaging.py

One package per platform, all different:

| Platform | Fields | Limit from `growth_os/limits.py` |
|---|---|---|
| youtube | title, description, tags | 100, 5000, 500 characters of tags |
| facebook | title, description | 80, 63,206 |
| instagram | caption | 2,200 |

- The hook is the first line of the description and of the caption, as
  `hook_library.json` asks.
- `cut_words()` cuts at a word boundary and clamps a single word that is longer
  than the limit. The first version returned 101 characters for a 130-character
  word; the test caught it.
- `#Shorts` is added after the cut and stays whole.
- `BAIT` refuses 12 phrases, for example "99% fail", "you won't believe" and
  "guaranteed". A hit fails the package and names the phrase.
- The three first lines must differ. With a long topic the Facebook title was cut
  down to exactly the Instagram hook, so the two platforms shipped one package;
  the Facebook title now carries a short topic after a bar.

## 3. approval.py

States: `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `SCHEDULED`, `REJECTED`.

`content_hash` is one SHA-256 over the words that go live. An approval stores the
hash it saw. `edit()` changes the words and clears the approval. `schedule()` and
`write_queue()` both recompute the hash and refuse a mismatch. So the words a
human approved are the words that publish.

`queue_row()` builds an item in the shape the current queues use, with
`status: PENDING_APPROVAL`. The autopilot reads only `SCHEDULED` and `PARTIAL`
(`three_channel_autopilot.py:211`), so it cannot pick this row up.

`write_queue()` copies the queue to `<queue>.bak_approval_<time>`, then writes
through a temporary file. It refuses an item that is not `SCHEDULED`, an item
whose hash changed, and an id already in the queue.

`html()` writes one page: state, both hashes, the first frame, the three
packages and the history. It has no form and no button.

## 4. Checks run

| Check | Result |
|---|---|
| `py_compile` on both modules | exit 0 |
| `python -m unittest tests.test_packaging_approval` | 15 tests, OK |
| `python -m unittest discover -s tests` | 74 tests, OK |
| `python -m growth_os.packaging --previews state/preview_2026-W51.json` | 4 package sets, all checks pass |
| `approval --submit` | 4 items, `PENDING_APPROVAL` |
| `approval --approve` then `--edit` | state went back to `PENDING_APPROVAL`, approved hash cleared |
| `approval --approve` then `--schedule` | `SCHEDULED` |
| `approval --write-queue` dry run on a copy | no file change |
| `approval --write-queue --apply` on a copy | 58 rows became 59, row is `SCHEDULED`, backup written |
| `md5sum` of the four live queues before and after | unchanged |

The queue write test used a copy at `temp/approval_probe/queue_copy.json`. The live
`channels/sharper_daily/queue_database.json` stayed at 58 rows. The probe files
were removed after the test; the approval store was reset, so every item is
`PENDING_APPROVAL` again and nothing claims to be scheduled.

I did not open the approval page in a browser. I checked the HTML has the state
text and a relative image path (`../out/preview/...`). The look is unchecked.

## 5. Limits

- No item is in a live queue. Phase 5 builds the adapter that the pipeline calls.
- The packages are drafts until a human approves them. The store holds the four
  `PENDING_APPROVAL` items, each with a hash.
- `facebook.description` is the Facebook caption field; the existing rows call it
  `fb_caption`. Phase 5 maps the names.
- No comment text is built. `pinned_comment` and the first-comment step stay as
  they are.

## 6. Rollback

Delete `growth_os/packaging.py`, `growth_os/approval.py`,
`tests/test_packaging_approval.py`, `state/packages_2026-W51.json`,
`state/approvals.json` and `state/approval_2026-W51.html`. The hashtags added to
`channels.py` are additive.

## 7. Next

Phase 5: `growth_os/adapter.py` builds the queue item and hands it to the
unchanged autopilot, plus the queue write lock and the optional `channel_id`
argument in `pipeline_engine.publish_video`.
