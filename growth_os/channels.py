#!/usr/bin/env python3
"""growth_os.channels - one brand sheet per channel, plus story templates.

What it holds
-------------
- identity: name, handle, logo, colours, voice, fonts, art style.
- audience and tone: who watches and how the channel speaks.
- restrictions: made for kids, words to avoid, claim rules.
- hooks: the formulas in `hook_library.json`, read and never rewritten.
- story templates: the beat order the storyteller fills in.

Where the data comes from
-------------------------
`hook_library.json` stays the source for hooks and "avoid" rules. This module
reads that file and adds what it does not hold. A missing or broken library
file is reported as `hook_library: missing`, never faked.

This module has no side effect. It reads files and returns dicts.

Usage
  python -m growth_os.channels
  python -m growth_os.channels --channel sharper_daily
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from . import research
except ImportError:                                  # run as a plain script
    import research                                  # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
HOOK_LIBRARY = BASE_DIR / "hook_library.json"

CHANNELS = research.CHANNELS

# --------------------------------------------------------------------------- #
# brand sheets
# --------------------------------------------------------------------------- #

BRANDS = {
    "tinytunes": {
        "name": "Tiny Tunes",
        "handle": "@tinytunesworld_official_kids",
        "logo": "channels/tinytunes/logo.jpg",
        "made_for_kids": True,
        "language": "en",
        "audience": "A parent watching with a child aged 2 to 5.",
        "tone": "Calm, warm, slow. One idea per line. No shouting.",
        "second_person": "we",
        "colors": {"top": "#2B1B4A", "mid": "#6B3FA0", "bottom": "#F5C26B",
                   "accent": "#FFD166", "text": "#FFFFFF"},
        "font": "Fredoka.ttf",
        "caption_font": "Anton-Regular.ttf",
        "voice": "en-US-AnaNeural",
        "rate": "-8%",
        "music": "music box or soft piano, 60 to 70 BPM, no drums",
        "art_style": "soft 3D storybook, rounded shapes, warm light, no text",
        "cta": "Sing it again with me. Follow Tiny Tunes.",
        "hashtags": ["#TinyTunes", "#Phonics", "#KidsLearning", "#ABC",
                     "#ToddlerLearning", "#Shorts"],
        "restrictions": [
            "Made for kids: no scary image, no fast cut, no loud sound.",
            "No reading test, no score, no failure.",
            "One letter, one number or one word per video.",
        ],
    },
    "sharper_daily": {
        "name": "1% Sharper",
        "handle": "@1percent_sharper_daily",
        "logo": "channels/sharper_daily/logo.jpg",
        "made_for_kids": False,
        "language": "en",
        "audience": "An adult who likes puzzles, tests and quick facts.",
        "tone": "Short, direct, a little competitive. Never smug.",
        "second_person": "you",
        "colors": {"top": "#07121F", "mid": "#123047", "bottom": "#0B3B4A",
                   "accent": "#3BE8B0", "text": "#FFFFFF"},
        "font": "Poppins-Bold.ttf",
        "caption_font": "Anton-Regular.ttf",
        "voice": "en-US-GuyNeural",
        "rate": "+4%",
        "music": "low electronic pulse, 110 BPM, under the voice",
        "art_style": "clean 2D puzzle graphics, high contrast, one clear subject",
        "cta": "Follow for one puzzle a day.",
        "hashtags": ["#Puzzle", "#BrainTeaser", "#IQTest", "#LogicPuzzle",
                     "#1PercentSharper", "#Shorts"],
        "restrictions": [
            "The answer stays out of the hook and out of the first frame.",
            "No claim about how many people fail unless we measured it.",
            "The answer must be checkable by hand.",
        ],
    },
    "gta6_central": {
        "name": "GTA 6 Central",
        "handle": "@gta6centralclips-j3g",
        "logo": "channels/gta6_central/logo.png",
        "made_for_kids": False,
        "language": "en",
        "audience": "A GTA fan who wants news, leaks or a funny moment.",
        "tone": "Fast, plain, no hype words that we cannot prove.",
        "second_person": "you",
        "colors": {"top": "#120018", "mid": "#3A0B3F", "bottom": "#0A1A2A",
                   "accent": "#FF2E88", "text": "#FFFFFF"},
        "font": "BebasNeue-Regular.ttf",
        "caption_font": "Anton-Regular.ttf",
        "voice": "en-US-ChristopherNeural",
        "rate": "+6%",
        "music": "dark synth pulse, 120 BPM, no melody over the voice",
        "art_style": "poster art in the GTA 6 look, neon night, vertical framing",
        "cta": "Follow GTA 6 Central for the next update.",
        "hashtags": ["#GTA6", "#GTA6News", "#RockstarGames", "#ViceCity",
                     "#GTA6Central", "#Shorts"],
        "restrictions": [
            "A leak is called a leak. Only an official source is called confirmed.",
            "No image that pretends to be in-game footage when it is not.",
            "No third-party footage. Generated art and our own script only.",
        ],
    },
    "mansi_wanders": {
        "name": "Mansi Wanders",
        "handle": "@mansiwanders",
        # No logo file exists for this channel on this machine, so production
        # draws an initials badge and says so. It does not fake a logo.
        "logo": "channels/mansi_wanders/logo.jpg",
        "made_for_kids": False,
        "language": "en",
        "audience": "A traveller in India who plans a trip from short videos.",
        "tone": "Quiet, personal, first person. Few words, let the place speak.",
        "second_person": "I",
        "colors": {"top": "#1C1410", "mid": "#4A3A2A", "bottom": "#0E1A18",
                   "accent": "#F2B45A", "text": "#FFFFFF"},
        "font": "Montserrat-ExtraBold.ttf",
        "caption_font": "Anton-Regular.ttf",
        "voice": "en-IN-NeerjaNeural",
        "rate": "-4%",
        "music": "single acoustic instrument, room sound, no beat drop",
        "art_style": "natural travel photograph, golden light, one clear subject",
        "cta": "Save this place for your next trip.",
        "hashtags": ["#MansiWanders", "#TravelIndia", "#BudgetTravel",
                     "#HiddenPlacesIndia", "#IndiaTravel", "#Shorts"],
        "restrictions": [
            "A price is shown only when we paid it.",
            "No place called hidden unless it is off the main path.",
            "No borrowed footage without a rights row.",
        ],
    },
}

# Beat order per channel. `role` is what the beat does, `show` is the text on
# screen and `say` is the narration. The storyteller fills the braces.
# The first beat must be the hook and the last beat must be the call to action,
# because the QC checks that order.
STORY_TEMPLATES = {
    "tinytunes": {
        "name": "learn_together",
        "why": "A small child needs one job, one word and a slow repeat.",
        "beats": [
            {"role": "hook", "show": "{hook}",
             "say": "{hook} Let us look together."},
            {"role": "name", "show": "{subject_short}",
             "say": "Today we look at {subject_lower}."},
            {"role": "play", "show": "LOOK AND SAY",
             "say": "Look at the screen. Say it with me."},
            {"role": "payoff", "show": "{subject_short}",
             "say": "You did it. That was {subject_lower}."},
            {"role": "cta", "show": "SING IT AGAIN",
             "say": "Sing it again with me. Follow Tiny Tunes."},
        ],
    },
    "sharper_daily": {
        "name": "question_then_reveal",
        "why": "A puzzle needs a question, a short look, a gap and a reveal.",
        "beats": [
            {"role": "hook", "show": "{hook}",
             "say": "{hook}"},
            {"role": "setup", "show": "{subject_short}",
             "say": "This one takes five seconds. Look closely."},
            {"role": "tension", "show": "5 SECONDS",
             "say": "Five. Four. Three. Two. One."},
            {"role": "reveal", "show": "ANSWER IN CAPTION",
             "say": "The answer is in the caption. Did you get it?"},
            {"role": "cta", "show": "FOLLOW FOR ONE PUZZLE A DAY",
             "say": "Follow for one puzzle a day."},
        ],
    },
    "gta6_central": {
        "name": "news_in_three",
        "why": "A news fan wants the fact, the reason and the source state.",
        "beats": [
            {"role": "hook", "show": "{hook}",
             "say": "{hook}"},
            {"role": "fact", "show": "{subject_short}",
             "say": "Here is what we know about {subject_lower}."},
            {"role": "why", "show": "WHY IT MATTERS",
             "say": "This is the part that most people miss."},
            {"role": "source", "show": "OFFICIAL ONLY",
             "say": "We call it confirmed only when Rockstar says it."},
            {"role": "cta", "show": "FOLLOW FOR GTA 6",
             "say": "Follow GTA 6 Central for the next update."},
        ],
    },
    "mansi_wanders": {
        "name": "place_and_pause",
        "why": "A travel short works when the place is shown before it is sold.",
        "beats": [
            {"role": "hook", "show": "{hook}",
             "say": "{hook}"},
            {"role": "wide", "show": "{subject_short}",
             "say": "This is {subject_lower}."},
            {"role": "detail", "show": "LOOK CLOSER",
             "say": "Look at the small things here."},
            {"role": "pause", "show": "ONE MINUTE",
             "say": "Stay for one quiet minute."},
            {"role": "cta", "show": "SAVE THIS PLACE",
             "say": "Save this place for your next trip."},
        ],
    },
}

# A visual hint per format, added to the visual prompt. It is a request for the
# art, not a description of a file that exists.
FORMAT_VISUALS = {
    "tinytunes": {
        "letter phonics": "one large letter and three objects that start with it",
        "counting": "the same object repeated in a row, countable at a glance",
        "colors": "one colour as the whole frame, one object in it",
        "shapes": "one shape on a thing a child knows, like a bus or a window",
        "animals": "one friendly animal, mouth open, sound implied",
        "vehicles": "one vehicle, wheels and lights clear",
        "nursery rhyme": "soft bedtime scene, low light, no motion",
        "first words": "one object and one word, two sizes",
    },
    "sharper_daily": {
        "car puzzle": "top-down road with one junction and one car",
        "pov puzzle": "driver point of view, dash and mirror visible",
        "grid puzzle": "a 3 by 3 grid of cards, one card different",
        "math puzzle": "numbers in a grid with one cell empty",
        "motion puzzle": "two balls and a path, order readable",
        "laser puzzle": "a beam, a mirror and a target",
        "scene puzzle": "one street view with a single landmark",
        "memory": "two frames of the same board, one shape moved",
        "spatial": "a flat net and one folded box",
        "logic": "three speakers, one statement each",
    },
    "gta6_central": {
        "news": "night city skyline, one bright sign",
        "comparison": "split frame, old game left, new game right",
        "funny clip": "one absurd moment in a normal street",
        "gameplay clip": "rain on a windscreen, traffic lights",
    },
    "mansi_wanders": {
        "travel": "one landmark at first light, no people in front",
        "food": "one plate, one price, one pair of hands",
        "budget": "the day's cost written beside the place",
        "dance trend": "one step at one landmark, wide frame",
    },
}

CACHE: dict = {}


def _library() -> dict:
    """hook_library.json, read once. A broken file gives an empty library."""
    if "library" not in CACHE:
        try:
            CACHE["library"] = json.loads(HOOK_LIBRARY.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            CACHE["library"] = {}
    return CACHE["library"]


def hook_status() -> str:
    return "ok" if _library().get("channels") else "missing"


def hook_formulas(channel: str) -> list:
    """The hook formulas for one channel, from hook_library.json."""
    block = (_library().get("channels") or {}).get(channel) or {}
    out = []
    for formula in block.get("formulas") or []:
        if isinstance(formula, dict) and formula.get("template"):
            out.append({"name": str(formula.get("name") or ""),
                        "template": str(formula["template"]),
                        "why": str(formula.get("why") or "")})
    return out


def hook_avoid(channel: str) -> list:
    block = (_library().get("channels") or {}).get(channel) or {}
    return [str(x) for x in block.get("avoid") or []]


def hook_rule() -> str:
    """The length rule that the library states, as one line."""
    rules = _library().get("rules") or {}
    return str(rules.get("length") or "45 characters or less.")


def story_template(channel: str) -> dict:
    if channel not in STORY_TEMPLATES:
        raise KeyError(f"No story template for {channel!r}. "
                       f"Known: {', '.join(STORY_TEMPLATES)}")
    return STORY_TEMPLATES[channel]


def visual_hint(channel: str, fmt: str) -> str:
    return (FORMAT_VISUALS.get(channel) or {}).get(fmt, "")


def brand(channel: str) -> dict:
    """The brand sheet for one channel, with the hook library merged in.

    Returns a copy. The library numbers are not changed.
    """
    if channel not in BRANDS:
        raise KeyError(f"Unknown channel {channel!r}. "
                       f"Known: {', '.join(BRANDS)}")
    sheet = json.loads(json.dumps(BRANDS[channel]))   # deep copy
    sheet["channel"] = channel
    sheet["logo_path"] = str(BASE_DIR / sheet["logo"])
    sheet["font_path"] = str(BASE_DIR / "assets" / "fonts" / sheet["font"])
    sheet["caption_font_path"] = str(
        BASE_DIR / "assets" / "fonts" / sheet["caption_font"])
    sheet["hooks"] = hook_formulas(channel)
    sheet["avoid"] = hook_avoid(channel)
    sheet["hook_rule"] = hook_rule()
    sheet["hook_library"] = hook_status()
    sheet["story"] = story_template(channel)
    sheet["formats"] = list((research.FORMATS.get(channel) or {}))
    return sheet


def all_brands() -> dict:
    return {channel: brand(channel) for channel in BRANDS}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", action="append", choices=list(BRANDS))
    args = parser.parse_args(argv)

    for channel in args.channel or list(BRANDS):
        sheet = brand(channel)
        story = sheet["story"]
        print(f"\n{sheet['name']}  ({channel})  {sheet['handle']}")
        print(f"  audience   {sheet['audience']}")
        print(f"  tone       {sheet['tone']}")
        print(f"  kids       {'yes' if sheet['made_for_kids'] else 'no'}")
        print(f"  formats    {', '.join(sheet['formats'])}")
        print(f"  hooks      {len(sheet['hooks'])} from {sheet['hook_library']}")
        print(f"  story      {story['name']}: "
              f"{' -> '.join(b['role'] for b in story['beats'])}")
        for rule in sheet["restrictions"]:
            print(f"  rule       {rule}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
