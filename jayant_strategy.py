"""
Tiny Tunes World - Social Growth Operating System & Audience Conversion Engine
Implements:
1. The 4-Part Architecture (HOOK / VALUE / SOLUTION / CTA)
2. Single-Goal CTA Matrix (Follow, Comment, Save, Share, Lead Funnel)
3. 3-Zone Safe Screen Geometry (14% Top, 35% Bottom clear, 50-60% Center Subtitles)
4. 2-Font Rule (Hook: Bebas Neue / Subtitles: Montserrat ExtraBold)
5. Color Formula (White + 3px Black Outline + #FFD300 Golden Yellow Accent)
6. 2-4 Word Kinetic Pacing (Never long paragraphs, never blocked by IG UI)
"""

from typing import Dict, List, Tuple
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FONTS_DIR = BASE_DIR / "assets" / "fonts"

# -----------------------------------------------------------------------------
# SAFE ZONE GEOMETRY CONSTANTS (1080 x 1920 CANVAS)
# -----------------------------------------------------------------------------
CANVAS_WIDTH = 1080
CANVAS_HEIGHT = 1920

# Safe Margins (Percentages & Exact Pixels)
TOP_SAFE_MARGIN_PCT = 0.14       # 14% Top buffer for IG/YT app header icons
BOTTOM_SAFE_MARGIN_PCT = 0.35    # 35% Bottom buffer for IG/Shorts UI buttons & captions
SIDE_SAFE_MARGIN_PCT = 0.06      # 6% Side padding (65px)

TOP_SAFE_Y = int(CANVAS_HEIGHT * TOP_SAFE_MARGIN_PCT)       # 268px
BOTTOM_SAFE_Y = int(CANVAS_HEIGHT * (1.0 - BOTTOM_SAFE_MARGIN_PCT)) # 1248px
SAFE_HEIGHT = BOTTOM_SAFE_Y - TOP_SAFE_Y                    # 980px of pure safe canvas

# -----------------------------------------------------------------------------
# 2-FONT DESIGN SYSTEM
# -----------------------------------------------------------------------------
FONT_HOOK = "Bebas Neue"              # Primary Hook / Headline (Punchy, Tall, ALL CAPS)
FONT_SUBTITLES = "Montserrat ExtraBold" # Subtitles / Action Lyrics (Heavy, Wide, Readable)
COLOR_WHITE = "&H00FFFFFF"           # Base Text (KaTeX/ASS BGR format)
COLOR_BLACK = "&H00000000"           # Stroke / Outline
COLOR_ACCENT_YELLOW = "&H0000D3FF"   # #FFD300 Golden Yellow Accent (BGR)
COLOR_FOOTER_GREEN = "&H0033FF33"    # #33FF33 Subscribe Accent

def generate_safe_zone_ass_styles() -> str:
    """
    Returns broadcast-grade ASS style block enforcing:
    - 2-font system (Bebas Neue + Montserrat ExtraBold)
    - 50-60% vertical center placement (marginV=820 on 1920 canvas = y~1050-1100px)
    - 3px solid black outline + soft shadow
    - Bottom 35% completely clear of text
    """
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {CANVAS_WIDTH}
PlayResY: {CANVAS_HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,{FONT_HOOK},64,{COLOR_WHITE},&H00000000,{COLOR_BLACK},&H90000000,-1,0,0,0,100,100,2,0,1,6,3,8,65,65,300,1
Style: SubtitleBase,{FONT_SUBTITLES},48,{COLOR_WHITE},&H00000000,{COLOR_BLACK},&H90000000,-1,0,0,0,102,102,1,0,1,6,3,2,65,65,820,1
Style: SubtitleAccent,{FONT_SUBTITLES},50,{COLOR_ACCENT_YELLOW},&H00000000,{COLOR_BLACK},&HA0000000,-1,0,0,0,104,104,1,0,1,7,4,2,65,65,820,1
"""

def get_platform_cta(goal: str, keyword: str, channel_handle: str = "@tinytunesworld") -> Dict[str, str]:
    """Generate ONE clear next action matching the selected reel goal."""
    if goal == "saves":
        return {
            "on_screen": "Bookmark For Bedtime 🌙",
            "caption": "🚗 Save this to your 'Toddler Calming' folder for your next car ride or bedtime routine.",
            "yt_pinned": f"Tap the bookmark or save button to keep this gentle rhyme ready for bedtime! Subscribe to {channel_handle} for daily calm toddler music 👉 https://youtube.com/{channel_handle}"
        }
    elif goal == "shares":
        return {
            "on_screen": "Share With A Mama 💖",
            "caption": "Send this to a fellow parent who needs 5 quiet minutes today! 🧸✨",
            "yt_pinned": f"Know a parent who needs a peaceful moment today? Share this Short with them and subscribe to {channel_handle} for daily soothing songs!"
        }
    elif goal == "leads":
        return {
            "on_screen": f"Comment {keyword.upper()} For Free Guide 📩",
            "caption": f"Comment '{keyword.upper()}' and I'll send you our free Toddler Calming Activity Guide & Sing-Along Audio link directly to your DMs!",
            "yt_pinned": f"Want our free 30-Minute Calming Bedtime Audio Playlist? Listen here 👉 https://youtube.com/{channel_handle}"
        }
    elif goal == "comments":
        return {
            "on_screen": "What's Their Favorite? 👇",
            "caption": "What song does your little one ask to play on repeat? Tell us below! 👇",
            "yt_pinned": f"What song does your toddler sing along with the loudest? Drop your favorite below! 👇"
        }
    else: # Default: 'followers'
        return {
            "on_screen": "Follow For Daily Calm 🎶",
            "caption": f"Follow @tiny_tunes_world_official for daily gentle, low-stimulation toddler songs that won't cause tantrums.",
            "yt_pinned": f"Subscribe to {channel_handle} for daily soothing 3D Pixar toddler songs that bring peace and smiles to your home!"
        }

def build_short_form_package(topic_name: str, clean_topic: str, goal: str = "leads", keyword: str = "SONG") -> Dict:
    """Builds a high-converting, safe-zone compliant publishing package."""
    cta_data = get_platform_cta(goal=goal, keyword=keyword)
    
    yt_title = f"{clean_topic}! 🎶👶 Toddler Nursery Rhyme #Shorts"
    if len(yt_title) > 60:
        yt_title = f"{clean_topic[:45]}! 🎶 #Shorts"
        
    yt_desc = (
        f"HOOK: Can your toddler sing along to {clean_topic}?\n\n"
        f"VALUE: Designed specifically for toddlers and babies with sensory-soft audio mastering (-16 to -18 LUFS) "
        f"and gentle 3D Pixar animation that engages without overstimulation or bedtime tantrums.\n\n"
        f"SOLUTION: Sing along with our cheerful characters and learn rhythm, rhyming, and early vocabulary!\n\n"
        f"CTA: Subscribe to @tinytunesworld for daily wholesome toddler learning rhymes! 🦕🎶"
    )
    
    yt_tags = [
        clean_topic.lower(),
        f"{clean_topic.lower()} nursery rhyme",
        "nursery rhymes for toddlers",
        "low stimulation kids songs",
        "baby sensory music",
        "toddler learning songs",
        "3d pixar animation kids",
        "tiny tunes world"
    ]
    
    ig_caption = (
        f"Need screen time that doesn't end in an overstimulation meltdown? 🧸✨\n\n"
        f"Most kids' cartoons use rapid cuts and strobe lighting that spike toddler cortisol. "
        f"We designed {clean_topic} in gentle 3D Pixar animation with soothing acoustic pacing so your little one stays calm and happy.\n\n"
        f"Sing along with clear vocal pronunciation to help toddlers learn speech rhythm and early vocabulary.\n\n"
        f"{cta_data['caption']}\n\n"
        f"Follow @tiny_tunes_world_official for daily gentle toddler songs.\n\n"
        f"#{clean_topic.replace(' ', '')} #NurseryRhymes #LowStimulation #ToddlerMom #BabySensory #ParentingWin #TinyTunesWorld"
    )
    
    fb_desc = (
        f"Every parent remembers singing this sweet rhyme as a child! ❤️\n\n"
        f"Brought to life with gentle 3D animation and soft music that calms little minds during busy days.\n\n"
        f"Share this with a fellow parent or grandparent who needs 5 quiet minutes today! 🌟\n\n"
        f"Follow Tiny Tunes World for daily soothing toddler nursery rhymes.\n\n"
        f"#ParentingLife #ToddlerMom #NurseryRhymes #KidsSongs #TinyTunesWorld"
    )
    
    return {
        "topic": clean_topic,
        "selected_goal": goal,
        "ass_styles": generate_safe_zone_ass_styles(),
        "youtube_shorts": {
            "title": yt_title,
            "description": yt_desc,
            "tags": yt_tags,
            "pinned_comment": cta_data["yt_pinned"]
        },
        "instagram_reels": {
            "caption": ig_caption,
            "on_screen_hook": f"Calm Screen Time: {clean_topic} 🎶",
            "keyword_trigger": keyword.upper(),
            "first_comment": f"Drop a 💖 below if your little one loves {clean_topic}! What song should we animate next?"
        },
        "facebook_reels": {
            "description": fb_desc,
            "first_comment": "Who else sang this with their parents growing up? Tag them below! ❤️"
        }
    }
