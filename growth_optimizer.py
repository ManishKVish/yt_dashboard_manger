"""
growth_optimizer.py
===================
Platform-native SEO (YouTube Shorts, Instagram Reels, Facebook Reels)
+ High-CTR Clickbait Thumbnail Generator + 3-Platform Cover Baker.
"""

import json
import re
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from growth_os import limits  # noqa: E402  (path must be set up first)
from PIL import Image, ImageDraw, ImageFont, ImageEnhance  # noqa: E402
CHANNELS_DIR = BASE_DIR / "channels"
THUMB_DIR = BASE_DIR / "output" / "thumbnails"
THUMB_DIR.mkdir(parents=True, exist_ok=True)

FONT_BOLD = "C:/Windows/Fonts/impact.ttf"
FONT_SUB = "C:/Windows/Fonts/bahnschrift.ttf"
if not Path(FONT_BOLD).exists():
    FONT_BOLD = "C:/Windows/Fonts/ariblk.ttf"


# ─── GROWTH RULES (checked December 2026) ────────────────────────────────────
# YouTube Help: Shorts rank on the % of viewers who chose to view, the average
# view duration and the average % viewed.
# Instagram for Creators: Reels rank on watch time, then shares, saves, comments
# and follows. Facebook: Reels rank on completion and on shares to Messenger or
# WhatsApp. So each platform gets one ask that it rewards, and no ask on a
# surface that the platform switches off (comments are off on kids videos).
MAX_HOOK_WORDS = 4

GROWTH_CTA = {
    "tinytunes": {
        "first_comment": "",  # comments are off on made-for-kids videos
        "instagram": "SAVE this for quiet time and send it to another parent. 💛",
        "facebook": "Share this with a parent who needs 5 quiet minutes. 💛",
    },
    "sharper_daily": {
        "first_comment": "Answer below before you check the solution. 👇",
        "instagram": "SAVE this and send it to the friend who will fail it.",
        "facebook": "Tag the friend who will get this wrong.",
    },
    "gta6_central": {
        "first_comment": "Hype 1-10? Tell us below. 👇",
        "instagram": "Send this to your squad and save it for launch day.",
        "facebook": "Tag your squad. Will GTA 6 break the record?",
    },
    "mansi_wanders": {
        "first_comment": "Would you go here? Tell us below. 👇",
        "instagram": "SAVE this for your next trip and send it to your travel friend.",
        "facebook": "Tag the person you would take here.",
    },
}

# A caption that already asks for something is left alone: two asks in one
# caption cancel each other out.
_ASK_WORDS = ("SUBSCRIBE", "FOLLOW", "SAVE", "SEND", "SHARE", "TAG ", "COMMENT")


def has_ask(caption: str) -> bool:
    """True when the caption already asks the viewer to do something."""
    text = str(caption or "").upper()
    return any(word in text for word in _ASK_WORDS)


def cta_for(channel_id: str, key: str, default: str = "") -> str:
    return (GROWTH_CTA.get(channel_id) or {}).get(key, default)


def clean_hook(text: str, fallback: str = "WATCH THIS!") -> str:
    """On-screen hook: ASCII only, at most four words, always readable."""
    s = re.sub(r"[^\x00-\x7F]+", " ", str(text or ""))
    s = re.sub(r"#\w+", " ", s)
    words = [w for w in re.split(r"\s+", s) if w]
    if not words:
        return fallback
    kept = " ".join(words[:MAX_HOOK_WORDS]).upper().strip(" -:,.!?")
    end = "?" if str(text).strip().endswith("?") else "!"
    return kept + end


def _with_cta(caption: str, cta: str) -> str:
    if not caption or not cta or cta in caption or has_ask(caption):
        return caption or ""
    return f"{caption.rstrip()}\n\n{cta}"


def apply_growth_metadata(item: dict, channel_id: str) -> dict:
    """Fill the platform copy, the cover hook and the one Ask on a queue item.

    Only empty fields are filled, and an Ask is added only to a caption that has
    none. A second run therefore changes nothing: no stored copy of the original,
    no duplicate ask.
    """
    opt = optimize_metadata(item, channel_id)

    for key in ("yt_title", "description", "tags", "ig_caption", "fb_caption", "fb_title"):
        if opt.get(key) and not item.get(key):
            item[key] = opt[key]

    item["cover_hook"] = clean_hook(opt.get("cover_hook") or item.get("title"))
    item["hook"] = clean_hook(item.get("hook") or opt.get("cover_hook"))
    item["ig_caption"] = _with_cta(item.get("ig_caption"),
                                   cta_for(channel_id, "instagram"))
    item["fb_caption"] = _with_cta(item.get("fb_caption"),
                                   cta_for(channel_id, "facebook"))
    item["pinned_comment"] = item.get("pinned_comment") or cta_for(channel_id, "first_comment")
    return item


def backfill_queues(channels=None, apply: bool = False) -> dict:
    """Fill gaps and the Ask on items that are not live yet. Dry run by default."""
    summary = {}
    for ch in channels or list(GROWTH_CTA):
        q_file = CHANNELS_DIR / ch / "queue_database.json"
        if not q_file.exists():
            summary[ch] = 0
            continue
        original = q_file.read_text(encoding="utf-8")
        queue = json.loads(original)
        changed = 0
        for item in queue:
            if item.get("status") not in ("SCHEDULED", "PARTIAL"):
                continue
            before = json.dumps(item, sort_keys=True, ensure_ascii=False)
            apply_growth_metadata(item, ch)
            if json.dumps(item, sort_keys=True, ensure_ascii=False) != before:
                changed += 1
        if apply and changed:
            (q_file.parent / (q_file.name + ".bak_growth")).write_text(original, encoding="utf-8")
            q_file.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
        summary[ch] = changed
    return summary



def _strip_tags(text: str, forbidden: list) -> str:
    for tag in forbidden:
        text = re.sub(rf"\s*{re.escape(tag)}\b", "", text, flags=re.IGNORECASE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


SHORTS_TAG = "#Shorts"
ELLIPSIS = "..."


def _title_len(text: str) -> int:
    """Length as a platform counts it: characters, and never less than UTF-16 units.

    An emoji is one character in Python but two units in UTF-16, and the platform
    checks the larger number. Taking the larger of the two is always safe.
    """
    return max(len(text), len(text.encode("utf-16-le")) // 2)


def _cut_at_word(text: str, budget: int) -> str:
    """Longest prefix of text that fits in budget, cut at a space when one exists."""
    if budget <= 0:
        return ""
    if _title_len(text) <= budget:
        return text
    cut = text
    while cut and _title_len(cut) > budget:
        cut = cut[:-1]
    cut = cut.rstrip()
    if " " in cut:
        head = cut.rsplit(" ", 1)[0].rstrip(" |-:,")
        if head:
            return head
    return cut.rstrip(" |-:,")


def _shorten_mobile_title(title: str, max_len: int = 68) -> str:
    """Title for a phone: cut at a word boundary, keep #Shorts, stay under 100 chars.

    A second run on the result gives the same string, so a repair pass is safe.
    """
    clean = _strip_tags(title, ["#Reels", "#Shorts"]).strip(" |-:")
    clean = re.sub(r"\s+", " ", clean)
    limit = min(int(max_len), limits.YOUTUBE_TITLE)
    if not clean:
        return SHORTS_TAG
    full = f"{clean} {SHORTS_TAG}"
    if _title_len(full) <= limit:
        return full
    budget = limit - _title_len(f"{ELLIPSIS} {SHORTS_TAG}")
    head = _cut_at_word(clean, budget).rstrip(".")
    if not head:
        return SHORTS_TAG
    return f"{head}{ELLIPSIS} {SHORTS_TAG}"


def _clip(text: str, limit: int) -> str:
    """Cut text at a word boundary so it fits in limit characters."""
    text = str(text or "").strip()
    if _title_len(text) <= limit:
        return text
    return _cut_at_word(text, limit)


def optimize_metadata(item: dict, channel_id: str) -> dict:
    raw_title = item.get("yt_title") or item.get("title") or "Watch Till The End!"
    raw_desc = item.get("description") or ""
    raw_tags = list(item.get("tags") or [])
    mobile = limits.MOBILE_TITLE.get(channel_id, limits.MOBILE_TITLE_DEFAULT)

    if channel_id == "sharper_daily":
        t_low = raw_title.lower()
        if "yellow taxi" in t_low:
            cover_hook = "98% LOSE THE TAXI!"
        elif "red cab" in t_low:
            cover_hook = "95% FAIL THIS!"
        elif "green" in t_low:
            cover_hook = "DON'T BLINK!"
        elif "blue" in t_low:
            cover_hook = "99% MISS IT!"
        elif "purple" in t_low:
            cover_hook = "ONLY 1% SPOT IT!"
        elif any(k in t_low for k in ("f1", "silverstone", "monaco", "monza", "singapore")):
            cover_hook = "WHERE IS #1?!"
        elif "pov" in t_low:
            cover_hook = "WHICH CAR?! A/B/C/D"
        else:
            cover_hook = "98% FAIL THIS!"

        yt_title = _shorten_mobile_title(raw_title, mobile)
        yt_desc = _strip_tags(raw_desc, ["#Reels"])
        if "#Shorts" not in yt_desc:
            yt_desc += "\n\n#Shorts #BrainTeaser #EyeTest"
        yt_tags = list(dict.fromkeys([t for t in raw_tags if "reel" not in t.lower()] + [
            "Brain Teaser", "Eye Test", "Focus Challenge", "Spot The Difference",
            "Track The Car", "Visual Puzzle", "Shorts Quiz", "1 Percent Sharper"
        ]))[:15]

        ig_base = _strip_tags(item.get("ig_caption") or raw_desc, ["#Shorts"])
        if ig_base.count("#") >= 5:
            ig_caption = f"{ig_base}\n\n💾 SAVE & tag a friend who would lose this! 👇"
        else:
            ig_caption = (
                f"{ig_base}\n\n💾 SAVE to test your friends!\n"
                "👉 Follow @1_percent_sharper_every_day for daily brain games!\n\n"
                "#Reels #ViralReels #BrainTeaser #EyeTest #FocusChallenge #PuzzleGame #CarPuzzle #MindGames #IQTest #SpotTheDifference"
            )

        fb_base = _strip_tags(item.get("fb_caption") or raw_desc, ["#Shorts"])
        fb_title = _clip(_strip_tags(raw_title, ["#Shorts", "#Reels"]), limits.FACEBOOK_TITLE)
        fb_caption = fb_base if fb_base.count("#") >= 4 else (
            f"{fb_base}\n\n👇 Comment your answer + tag someone to challenge them!\n"
            "#BrainTeaser #PuzzleChallenge #EyeTest #ViralReels #MindGames"
        )

    elif channel_id == "tinytunes":
        slug = (item.get("slug") or "").lower()
        clean_name = _strip_tags(item.get("title") or raw_title, ["#Shorts", "#Reels"]).replace("Phonics Song for Kids!", "").strip(" |-")
        m = re.search(r"letter[_\s]([a-z])", slug + " " + raw_title.lower())
        if m:
            ltr = m.group(1).upper()
            cover_hook = f"MAGIC LETTER {ltr}!"
            yt_title = f"Letter {ltr} Phonics Song for Toddlers! 🎵 Learn ABC #Shorts"
            fb_title = f"Letter {ltr} Phonics Song for Kids 🎵 | Learn ABC"
        elif "squirrel" in slug or "squirrel" in raw_title.lower():
            cover_hook = "SO CUTE! WATCH!"
            yt_title = "Cute Squirrels Song for Toddlers! 🐿️ 3D Nursery Rhyme #Shorts"
            fb_title = "Cute Squirrels Kids Song 🐿️ | 3D Animation"
        else:
            cover_hook = "KIDS LOVE THIS!"
            yt_title = _shorten_mobile_title(raw_title, mobile)
            fb_title = _clip(_strip_tags(raw_title, ["#Shorts", "#Reels"]), limits.FACEBOOK_TITLE)

        yt_desc = (
            f"🎵 {clean_name} — Fun 3D Pixar-style kids song & phonics learning!\n"
            "Sing along with Tiny Tunes World for toddlers, preschool & kindergarten.\n\n"
            "👍 Like & Subscribe for new kids songs every day!\n"
            "#Shorts #KidsSongs #NurseryRhymes #Phonics #ToddlerLearning #ABCSong #TinyTunesWorld"
        )
        yt_tags = list(dict.fromkeys([
            "kids songs", "nursery rhymes", "toddlers", "preschool learning",
            "abc phonics", "baby songs", "3d animation kids", "educational videos for kids",
            "tiny tunes world"
        ] + [t for t in raw_tags if "reel" not in t.lower()]))[:15]

        ig_caption = (
            f"🎵 Sing & learn with {clean_name}!\n"
            "💾 SAVE this for toddler screen time & share with fellow parents! 💛\n\n"
            "👉 Follow @tiny_tunes_world_official for daily kids songs!\n\n"
            "#KidsSongs #ToddlerLearning #NurseryRhymes #PhonicsForKids #PreschoolActivities #ParentingTips #KidsAnimation #ABCSong #MomLife #Reels"
        )
        fb_caption = (
            f"🎵 {clean_name} — Kids love singing along to this 3D animation!\n\n"
            "💛 Share with parents & teachers! Follow Tiny Tunes World for daily songs.\n"
            "#KidsSongs #NurseryRhymes #ToddlerLearning #Preschool #Parenting"
        )

    elif channel_id == "mansi_wanders":
        clean_m = _strip_tags(item.get("title") or raw_title, ["#Shorts", "#Reels"]).strip(" |-")
        cover_hook = "NEW PLACE, NEW LOOK!"
        yt_title = _shorten_mobile_title(raw_title, mobile)
        fb_title = _clip(clean_m, limits.FACEBOOK_TITLE)
        yt_desc = _strip_tags(raw_desc, ["#Reels"]).strip()
        if "#Shorts" not in yt_desc:
            yt_desc += "\n\n📍 Follow for a new place every week.\n#Shorts #Travel #Reels"
        yt_tags = list(dict.fromkeys([t for t in raw_tags if "reel" not in t.lower()] + [
            "travel vlog", "travel shorts", "hidden places", "travel india",
            "budget travel", "travel reels"
        ]))[:15]
        ig_caption = _strip_tags(item.get("ig_caption") or raw_desc, ["#Shorts"]).strip()
        fb_caption = _strip_tags(item.get("fb_caption") or raw_desc, ["#Shorts"]).strip()

    else:  # gta6_central
        clean_t = _strip_tags(raw_title, ["#Shorts", "#Reels"])
        cover_hook = "GTA 6 INSANE?!"
        if "record" in clean_t.lower() or "3.79" in clean_t.lower():
            cover_hook = "$3.79B RECORD?!"
        elif "map" in clean_t.lower():
            cover_hook = "3X BIGGER MAP?!"
        elif "physics" in clean_t.lower():
            cover_hook = "UNREAL PHYSICS!"

        yt_title = _shorten_mobile_title(clean_t, mobile)
        fb_title = _clip(clean_t, limits.FACEBOOK_TITLE)
        yt_desc = (
            f"{_strip_tags(raw_desc, ['#Reels', '#Shorts'])}\n\n"
            "Are you hyped for Vice City? Drop your rating 1–10 below! 👇\n"
            "#Shorts #GTA6 #GrandTheftAuto6 #ViceCity #RockstarGames #GamingShorts"
        )
        yt_tags = list(dict.fromkeys([
            "GTA 6", "Grand Theft Auto 6", "GTA VI", "Vice City", "Rockstar Games",
            "GTA 6 Leaks", "GTA 6 News", "Gaming Shorts", "GTA 6 Map", "GTA 6 Release"
        ] + [t for t in raw_tags if "reel" not in t.lower()]))[:15]

        ig_caption = (
            f"🔥 {clean_t}\n\nRate your GTA 6 hype 1–10 in the comments! 👇\n💾 SAVE & send to your squad!\n\n"
            "#GTA6 #GrandTheftAuto6 #GTAVI #ViceCity #RockstarGames #GamingReels #GamerLife #PS5 #Xbox #Reels"
        )
        fb_caption = (
            f"🎮 {clean_t}\n\nTag your gaming squad! Will GTA 6 break every record? 👇\n"
            "#GTA6 #GrandTheftAuto #ViceCity #RockstarGames #Gaming"
        )

    return {
        "yt_title": yt_title,
        "description": yt_desc,
        "tags": yt_tags,
        "ig_caption": ig_caption,
        "fb_caption": fb_caption,
        "fb_title": fb_title,
        "cover_hook": cover_hook,
    }


def generate_high_ctr_thumbnail(media_path: Path, cover_hook: str, channel_id: str, out_jpg: Path) -> Path:
    """Unified high-CTR 1080x1920 cover across all channels & platforms (YT, FB, IG)."""
    accent_map = {
        "sharper_daily": (255, 215, 0),
        "tinytunes": (255, 225, 45),
        "gta6_central": (255, 55, 130),
        "mansi_wanders": (255, 195, 65),
    }
    badge_bg_map = {
        "sharper_daily": (220, 28, 36),
        "tinytunes": (16, 165, 110),
        "gta6_central": (190, 24, 93),
        "mansi_wanders": (219, 39, 119),
    }
    brand_map = {
        "sharper_daily": "1% SMARTER EVERY DAY",
        "tinytunes": "TINYTUNES KIDS",
        "gta6_central": "GTA 6 CENTRAL",
        "mansi_wanders": "MANSI WANDERS",
    }
    cta_map = {
        "sharper_daily": "WAIT FOR THE END!",
        "tinytunes": "SING & LEARN NOW!",
        "gta6_central": "SO GOOD! WATCH NOW!",
        "mansi_wanders": "NEW PLACE, NEW LOOK!",
    }
    accent = accent_map.get(channel_id, (255, 215, 0))
    badge_bg = badge_bg_map.get(channel_id, (220, 28, 36))
    brand_label = brand_map.get(channel_id, channel_id.replace("_", " ").upper())
    cta = cta_map.get(channel_id, "WATCH TILL THE END!")
    tmp_frame = out_jpg.with_suffix(".raw.jpg")

    if media_path.suffix.lower() in (".png", ".jpg", ".jpeg"):
        img = Image.open(media_path).convert("RGB").resize((1080, 1920), Image.Resampling.BICUBIC)
    else:
        seek = "00:00:01.00" if channel_id == "sharper_daily" else "00:00:02.50"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", seek, "-i", str(media_path), "-frames:v", "1", "-q:v", "2", str(tmp_frame)],
            capture_output=True
        )
        if not tmp_frame.exists():
            return out_jpg
        img = Image.open(tmp_frame).convert("RGB").resize((1080, 1920), Image.Resampling.BICUBIC)
        tmp_frame.unlink(missing_ok=True)

    img = ImageEnhance.Contrast(img).enhance(1.18)
    img = ImageEnhance.Color(img).enhance(1.22)

    overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(0, 440):
        od.line([(0, y), (1080, y)], fill=(6, 8, 14, int(215 * (1.0 - y / 440.0))))
    for y in range(1500, 1920):
        od.line([(0, y), (1080, y)], fill=(6, 8, 14, int(220 * ((y - 1500) / 420.0))))

    od.rectangle([8, 8, 1072, 1912], outline=(*accent, 245), width=14)
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    d = ImageDraw.Draw(img)

    clean_hook = re.sub(r"[^\x00-\x7F]+", "", cover_hook).strip() or "WATCH TILL END!"
    font_head = ImageFont.truetype(FONT_BOLD, 96)
    bbox = d.textbbox((0, 0), clean_hook, font=font_head)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    while tw > 940 and font_head.size > 54:
        font_head = ImageFont.truetype(FONT_BOLD, font_head.size - 6)
        bbox = d.textbbox((0, 0), clean_hook, font=font_head)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

    px0, px1 = max(36, 540 - tw // 2 - 44), min(1044, 540 + tw // 2 + 44)
    d.rounded_rectangle([px0 + 8, 228, px1 + 8, 228 + th + 54], radius=24, fill=(0, 0, 0, 210))
    d.rounded_rectangle([px0, 220, px1, 220 + th + 54], radius=24, fill=badge_bg, outline=accent, width=7)
    d.text((540, 220 + (th + 54) // 2), clean_hook, font=font_head, fill=(255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0), anchor="mm")

    if channel_id == "sharper_daily":
        d.ellipse([440, 820, 640, 1020], outline=(255, 45, 55), width=10)
        d.line([(760, 740), (635, 865)], fill=(255, 220, 40), width=14)
        d.polygon([(620, 880), (665, 872), (632, 835)], fill=(255, 220, 40))

    font_brand = ImageFont.truetype(FONT_BOLD, 34)
    d.rounded_rectangle([290, 96, 790, 154], radius=29, fill=(14, 18, 28, 235), outline=accent, width=4)
    d.text((540, 125), brand_label, font=font_brand, fill=accent, anchor="mm")

    font_sub = ImageFont.truetype(FONT_BOLD, 50)
    d.rounded_rectangle([130, 1675, 950, 1775], radius=22, fill=accent, outline=(255, 255, 255), width=4)
    d.text((540, 1725), cta, font=font_sub, fill=(10, 12, 18), anchor="mm")

    img.convert("RGB").save(str(out_jpg), quality=93)
    return out_jpg


def bake_cover_into_video(video_path: Path, cover_jpg: Path) -> bool:
    """Prepend a 0.2s clickbait cover frame at t=0.0s so YT Shorts, IG Reels & FB Reels all show it."""
    if not video_path.exists() or not cover_jpg.exists():
        return False
    tmp_out = video_path.with_suffix(".baked.mp4")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-t", "0.20", "-i", str(cover_jpg),
        "-f", "lavfi", "-t", "0.20", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-i", str(video_path),
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=60,setsar=1,format=yuv420p[cv];"
        "[2:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=60,setsar=1,format=yuv420p[mv];"
        "[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[ca];"
        "[2:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[ma];"
        "[cv][ca][mv][ma]concat=n=2:v=1:a=1[outv][outa]",
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        str(tmp_out)
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 100_000:
        tmp_out.replace(video_path)
        return True
    if tmp_out.exists():
        tmp_out.unlink()
    return False


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Platform copy, cover hook and one Ask per platform")
    ap.add_argument("--queue", action="store_true", required=True,
                    help="fill gaps and the Ask on SCHEDULED/PARTIAL items")
    ap.add_argument("--apply", action="store_true",
                    help="write the queue file (without it, the run only reports)")
    ap.add_argument("--channel", action="append")
    args = ap.parse_args()

    res = backfill_queues(args.channel, apply=args.apply)
    print(json.dumps({"items_changed": res, "applied": args.apply}, indent=2))
