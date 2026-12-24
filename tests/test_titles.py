"""T12 — title cut tests (B11 / B15).

No network, no writes. Checks the rule, not one stored string:
  - the cut lands on a word boundary
  - the result keeps #Shorts
  - the result is never longer than the YouTube limit of 100 characters
  - a second run on the result changes nothing
"""

import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import growth_optimizer as go  # noqa: E402
from growth_os import limits  # noqa: E402

LONG = ("Ice Blue Sphere Rolling Down The Hill In 3D Pixar Animation Style "
        "For Toddlers And Preschool Kids To Sing Along")


def body_of(title: str) -> str:
    """The title without the trailing tag or ellipsis."""
    return title.replace("... #Shorts", "").replace(" #Shorts", "")


class TitleCutTest(unittest.TestCase):

    def test_short_title_keeps_shorts(self):
        self.assertEqual(go._shorten_mobile_title("Letter A Song", 68),
                         "Letter A Song #Shorts")

    def test_cut_lands_on_a_word_boundary(self):
        out = go._shorten_mobile_title(LONG, 68)
        body = body_of(out)
        self.assertTrue(LONG.startswith(body), out)
        rest = LONG[len(body):]
        self.assertTrue(rest == "" or rest[0] == " ", f"cut inside a word: {out!r}")

    def test_never_over_the_youtube_limit(self):
        cases = [
            ("A" * 300, 68),
            (" ".join(["Supercalifragilistic"] * 20), 72),
            (LONG, 70),
            ("🎵" * 200, 68),
        ]
        for title, limit in cases:
            out = go._shorten_mobile_title(title, limit)
            self.assertLessEqual(go._title_len(out), limits.YOUTUBE_TITLE, out)

    def test_respects_the_mobile_target(self):
        for limit in (68, 70, 72):
            out = go._shorten_mobile_title(LONG, limit)
            self.assertLessEqual(go._title_len(out), limit, out)

    def test_second_run_changes_nothing(self):
        once = go._shorten_mobile_title(LONG, 68)
        self.assertEqual(go._shorten_mobile_title(once, 68), once)

    def test_existing_tags_are_stripped(self):
        self.assertEqual(go._shorten_mobile_title("Fun Song #Shorts #Reels", 68),
                         "Fun Song #Shorts")

    def test_empty_title_still_has_the_tag(self):
        self.assertEqual(go._shorten_mobile_title("", 68), "#Shorts")
        self.assertEqual(go._shorten_mobile_title("   ", 68), "#Shorts")

    def test_one_very_long_word_is_hard_cut(self):
        out = go._shorten_mobile_title("X" * 200, 68)
        self.assertTrue(out.endswith("... #Shorts"), out)
        self.assertLessEqual(go._title_len(out), 68)

    def test_emoji_counted_as_two_units(self):
        out = go._shorten_mobile_title("🎵🎵🎵 " + "word " * 40, 68)
        self.assertLessEqual(len(out.encode("utf-16-le")) // 2, 68, out)

    def test_clip_cuts_at_a_word(self):
        self.assertEqual(go._clip("one two three four five", 12), "one two")
        self.assertEqual(go._clip("short", 80), "short")

    def test_limits_are_the_agreed_numbers(self):
        self.assertEqual(limits.YOUTUBE_TITLE, 100)
        self.assertEqual(limits.FACEBOOK_TITLE, 80)
        self.assertEqual(limits.FACEBOOK_DESCRIPTION, 63206)
        self.assertEqual(limits.INSTAGRAM_CAPTION, 2200)
        self.assertEqual(limits.TELEGRAM_CAPTION, 1024)
        self.assertEqual(set(limits.MOBILE_TITLE),
                         {"tinytunes", "sharper_daily", "gta6_central", "mansi_wanders"})


if __name__ == "__main__":
    unittest.main()
