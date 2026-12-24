"""Tests for the Phase 3 modules: channels, storytelling, production QC.

No network and no render happen here. The render is checked on the machine.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from growth_os import channels as gchannels          # noqa: E402
from growth_os import production as gproduction      # noqa: E402
from growth_os import storytelling                    # noqa: E402

ENTRY = {
    "topic_id": "t_deadbeef01",
    "title": "Which Exit Does the Car Take?",
    "format": "car puzzle",
    "hook": "WHICH ROAD?",
    "angle": "One junction, one honest answer.",
    "reason": "car puzzle is 31 days idle",
    "freshness": "evergreen",
    "risk_flags": [],
    "sources": [{"type": "own_data"}],
    "platforms": ["youtube", "instagram", "facebook"],
    "date": "2026-12-14",
    "time": "09:00",
    "channel": "sharper_daily",
}


class ChannelsTest(unittest.TestCase):
    def test_every_channel_has_a_full_sheet(self):
        for channel in gchannels.CHANNELS:
            sheet = gchannels.brand(channel)
            for key in ("name", "handle", "audience", "tone", "language",
                        "formats", "restrictions", "hooks", "story",
                        "voice", "colors", "cta"):
                self.assertTrue(sheet.get(key), f"{channel} has no {key}")
            self.assertGreaterEqual(len(sheet["formats"]), 4)

    def test_hooks_come_from_the_library(self):
        library = json.loads(
            (Path(__file__).resolve().parent.parent / "hook_library.json")
            .read_text(encoding="utf-8"))
        for channel in gchannels.CHANNELS:
            expected = [f["template"] for f in
                        library["channels"][channel]["formulas"]]
            got = [f["template"] for f in gchannels.hook_formulas(channel)]
            self.assertEqual(expected, got)
            self.assertEqual(gchannels.hook_status(), "ok")

    def test_made_for_kids_is_tinytunes_only(self):
        kids = [c for c in gchannels.CHANNELS
                if gchannels.brand(c)["made_for_kids"]]
        self.assertEqual(kids, ["tinytunes"])

    def test_story_template_order(self):
        for channel in gchannels.CHANNELS:
            beats = gchannels.story_template(channel)["beats"]
            self.assertTrue(4 <= len(beats) <= 6, channel)
            self.assertEqual(beats[0]["role"], "hook")
            self.assertEqual(beats[-1]["role"], "cta")
            self.assertEqual(len({b["role"] for b in beats}), len(beats))

    def test_brand_is_a_copy(self):
        sheet = gchannels.brand("tinytunes")
        sheet["restrictions"].append("changed")
        self.assertNotIn("changed", gchannels.brand("tinytunes")["restrictions"])

    def test_unknown_channel_is_an_error(self):
        with self.assertRaises(KeyError):
            gchannels.brand("nope")


class StorytellingTest(unittest.TestCase):
    def test_hook_is_first_and_cta_is_last(self):
        story = storytelling.build_storyboard(ENTRY)
        self.assertEqual(story["beats"][0]["show"], story["hook"])
        self.assertEqual(story["beats"][-1]["role"], "cta")
        self.assertEqual(story["cta"], story["beats"][-1]["say"])

    def test_hook_fits_the_library_rule(self):
        story = storytelling.build_storyboard(ENTRY)
        self.assertLessEqual(len(story["hook"]), storytelling.HOOK_MAX)

    def test_every_beat_has_words_and_a_visual_prompt(self):
        story = storytelling.build_storyboard(ENTRY)
        self.assertEqual(len(story["visual_prompts"]), len(story["beats"]))
        for beat, prompt in zip(story["beats"], story["visual_prompts"]):
            self.assertTrue(beat["show"].strip())
            self.assertTrue(beat["say"].strip())
            self.assertIn("9:16", prompt)

    def test_no_placeholder_is_left_unfilled(self):
        for channel in gchannels.CHANNELS:
            entry = dict(ENTRY, channel=channel, format=
                         gchannels.brand(channel)["formats"][0])
            story = storytelling.build_storyboard(entry)
            for beat in story["beats"]:
                self.assertNotIn("{", beat["show"])
                self.assertNotIn("{", beat["say"])

    def test_clean_storyboard_has_no_lint(self):
        story = storytelling.build_storyboard(ENTRY)
        self.assertEqual(storytelling.lint(story), [])

    def test_long_hook_is_flagged(self):
        # 50 characters: over the 45-character rule in hook_library.json.
        story = storytelling.build_storyboard(
            dict(ENTRY, hook="THIS HOOK IS FAR TOO LONG FOR ONE SMALL TITLE CARD"))
        self.assertGreater(len(story["hook"]), storytelling.HOOK_MAX)
        self.assertTrue(any("hook" in p.lower()
                            for p in storytelling.lint(story)))

    def test_speech_lowers_plain_words_and_keeps_names(self):
        self.assertEqual(storytelling.speakable("Three Quiet Minutes Before Bed"),
                         "three quiet minutes before bed")
        self.assertEqual(storytelling.speakable("GTA 5 vs GTA 6: Traffic Density"),
                         "GTA 5 vs GTA 6: traffic density")
        self.assertEqual(storytelling.speakable("Varanasi at 4 AM"),
                         "varanasi at 4 AM")

    def test_missing_cta_is_flagged(self):
        story = storytelling.build_storyboard(ENTRY)
        story["beats"][-1]["role"] = "extra"
        self.assertTrue(any("call to action" in p
                            for p in storytelling.lint(story)))

    def test_made_for_kids_flag(self):
        story = storytelling.build_storyboard(
            dict(ENTRY, channel="tinytunes", format="counting"))
        self.assertTrue(story["made_for_kids"])
        self.assertIn("made_for_kids", story["risk_flags"])

    def test_week_build_uses_one_entry_per_channel(self):
        calendar = {"week": "2026-W51", "generated_at": "x",
                    "days": [{"date": "2026-12-14", "slots": [
                        dict(ENTRY),
                        dict(ENTRY, channel="gta6_central", topic_id="t2",
                             title="GTA 6 Price", format="news", hook="PRICE?"),
                        dict(ENTRY, topic_id="t3", title="Second puzzle",
                             format="grid puzzle"),
                    ]}]}
        doc = storytelling.build(calendar, limit=1)
        self.assertEqual(len(doc["storyboards"]), 2)
        self.assertEqual({s["channel"] for s in doc["storyboards"]},
                         {"sharper_daily", "gta6_central"})


class ProductionQCTest(unittest.TestCase):
    def facts(self, **over):
        base = {"bytes": 5_000_000, "video": True, "audio": True,
                "width": 1080, "height": 1920, "fps": 30.0,
                "duration": 14.0, "mean_volume": -18.4, "black_frames": 0}
        base.update(over)
        return base

    def story(self):
        # production.check() adds these two facts before it calls judge().
        story = storytelling.build_storyboard(ENTRY)
        story["_mark"] = "logo logo.jpg"
        story["_image_note"] = "poster art night_lights.jpg"
        return story

    def test_good_file_passes(self):
        checks = gproduction.judge(self.facts(), self.story(), 5)
        self.assertTrue(all(c["ok"] for c in checks),
                        [c for c in checks if not c["ok"]])

    def test_wrong_size_fails(self):
        checks = gproduction.judge(self.facts(width=1920, height=1080),
                                   self.story(), 5)
        failed = [c["name"] for c in checks if not c["ok"]]
        self.assertIn("resolution", failed)
        self.assertIn("aspect", failed)

    def test_silent_audio_fails(self):
        checks = gproduction.judge(self.facts(mean_volume=None),
                                   self.story(), 5)
        self.assertIn("audio level",
                      [c["name"] for c in checks if not c["ok"]])

    def test_long_file_fails(self):
        checks = gproduction.judge(self.facts(duration=75.0),
                                   self.story(), 5)
        self.assertIn("duration",
                      [c["name"] for c in checks if not c["ok"]])

    def test_black_frames_fail(self):
        checks = gproduction.judge(self.facts(black_frames=2),
                                   self.story(), 5)
        self.assertIn("black frames",
                      [c["name"] for c in checks if not c["ok"]])

    def test_missing_captions_fail(self):
        checks = gproduction.judge(self.facts(), self.story(), 0)
        self.assertIn("subtitles",
                      [c["name"] for c in checks if not c["ok"]])

    def test_missing_mark_fails(self):
        story = self.story()
        story["_mark"] = ""
        checks = gproduction.judge(self.facts(), story, 5)
        self.assertIn("watermark",
                      [c["name"] for c in checks if not c["ok"]])

    def test_frame_rate_parse(self):
        self.assertEqual(gproduction._fps("30/1"), 30.0)
        self.assertEqual(gproduction._fps("30000/1001"), 29.97)
        self.assertEqual(gproduction._fps(None), 0.0)


if __name__ == "__main__":
    unittest.main()
