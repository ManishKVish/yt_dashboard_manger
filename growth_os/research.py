#!/usr/bin/env python3
"""growth_os.research - topic candidates for each channel.

Where the topics come from
--------------------------
1. Our own data: records/post_archive.json. It shows which format we posted,
   how often, and how long ago.
2. The queues: channels/<channel>/queue_database.json. They show what is
   ready and what is already used.
3. A public trend page, only when you ask for it: YouTube autocomplete.
   No key, no money. If the page does not answer, the topic says
   "not checked". It never guesses.

What it writes
--------------
state/research_<YYYY-MM-DD>.json only. It never writes to a queue and it
never publishes anything.

Gap rules (all from our own data)
--------------------------------
- format idle: a format that we posted before, but not in N days.
- topic never covered: a seed topic whose words are in no posted title.
- format lost: a format with 3 or more measured posts below half of the
  channel median. This is a warning, not a request to repeat it.

Usage
  python -m growth_os.research
  python -m growth_os.research --trends
  python -m growth_os.research --channel sharper_daily --trends
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
CHANNELS_DIR = BASE_DIR / "channels"
ARCHIVE = BASE_DIR / "records" / "post_archive.json"
TREND_CACHE = STATE_DIR / "trend_cache.json"

CHANNELS = ("tinytunes", "sharper_daily", "gta6_central", "mansi_wanders")

SCHEMA = 1
MIN_TOPICS = 10
MAX_TOPICS = 20
IDLE_DAYS = {"tinytunes": 14, "sharper_daily": 10,
             "gta6_central": 10, "mansi_wanders": 14}
SAME_TOPIC = 0.75          # similarity above this means "already covered"
TREND_TTL_HOURS = 12
SUGGEST_URL = ("https://suggestqueries.google.com/complete/search"
               "?client=firefox&hl=en&q=")

# Formats are families of content, not file names. `types` are the queue
# `type` values that belong to the family. `words` is the fallback when an
# older item has no type: then the format is a guess and is marked inferred.
FORMATS = {
    "tinytunes": {
        "letter phonics": {"types": ["letter_phonics"],
                           "words": ["letter", "phonics", "abc", "alphabet"],
                           "cost": "low"},
        "counting": {"types": [],
                     "words": ["count", "counting", "number", "numbers"],
                     "cost": "low"},
        "colors": {"types": [],
                   "words": ["color", "colors", "colour", "colours"],
                   "cost": "low"},
        "shapes": {"types": [],
                   "words": ["shape", "shapes", "circle", "square"],
                   "cost": "low"},
        "animals": {"types": [],
                    "words": ["animal", "animals", "monkey", "duck", "cow"],
                    "cost": "low"},
        "vehicles": {"types": [],
                     "words": ["vehicle", "vehicles", "bus", "truck", "train"],
                     "cost": "medium"},
        "nursery rhyme": {"types": [],
                          "words": ["rhyme", "song", "sing", "lullaby", "baby"],
                          "cost": "medium"},
        "first words": {"types": [],
                        "words": ["word", "words", "opposite", "body",
                                  "fruit", "weather"],
                        "cost": "low"},
    },
    "sharper_daily": {
        "car puzzle": {"types": ["taxi_highway", "f1_track",
                                "racing_25d_highway_storm",
                                "racing_25d_f1_storm",
                                "racing_25d_storm_chase_v2",
                                "car_bomb_30s"],
                       "words": ["car", "taxi", "track", "race"], "cost": "medium"},
        "pov puzzle": {"types": ["pov_quiz"], "words": ["pov"], "cost": "medium"},
        "grid puzzle": {"types": ["matrix_3x3", "card_2x4",
                                 "card_9_4swap_30s", "sketch_grid_30s"],
                        "words": ["grid", "card", "cards", "matrix"], "cost": "low"},
        "math puzzle": {"types": ["math_puzzle"],
                        "words": ["math", "number", "sum"], "cost": "low"},
        "motion puzzle": {"types": ["mot_2balls", "mot_bomb_balls_30s",
                                   "rocket_defense_30s"],
                          "words": ["ball", "balls", "motion"], "cost": "medium"},
        "laser puzzle": {"types": ["laser_image", "laser_story_30s"],
                         "words": ["laser", "mirror", "beam"], "cost": "medium"},
        "scene puzzle": {"types": ["city_view_25d"],
                         "words": ["city", "scene", "street"], "cost": "high"},
        "memory": {"types": [], "words": ["memory", "moved", "remember"],
                   "cost": "low"},
        "spatial": {"types": [], "words": ["fold", "spatial", "cube", "box"],
                    "cost": "medium"},
        "logic": {"types": [], "words": ["logic", "lying", "liar"],
                  "cost": "low"},
    },
    "gta6_central": {
        "news": {"types": [],
                 "words": ["news", "release", "date", "confirmed", "official",
                           "price"],
                 "cost": "low"},
        "comparison": {"types": [], "words": ["vs", "compare", "changed"],
                       "cost": "medium"},
        "funny clip": {"types": [], "words": ["funny", "meme", "gator", "panic"],
                       "cost": "low"},
        "gameplay clip": {"types": [],
                          "words": ["gameplay", "chase", "drive", "night",
                                    "rain"],
                          "cost": "medium"},
    },
    "mansi_wanders": {
        "dance trend": {"types": [], "words": ["dance", "trend"], "cost": "low"},
        "food": {"types": [], "words": ["food", "eat", "thali", "chai"],
                 "cost": "low"},
        "budget": {"types": [], "words": ["500", "budget", "cheap", "free"],
                   "cost": "low"},
        "travel": {"types": [],
                   "words": ["ghat", "sunrise", "view", "road", "street",
                             "lake", "beach"],
                   "cost": "medium"},
    },
}

# A starting point, not a claim. Each seed is a subject we never posted.
# `keywords` decide "never covered": one hit in a posted title means covered.
SEEDS = {
    "tinytunes": [
        {"title": "The Letter B Sound Hunt", "format": "letter phonics",
         "angle": "One letter, five objects that start with it.",
         "keywords": ["letter b", "b sound"]},
        {"title": "Count 1 to 5 With Ducks", "format": "counting",
         "angle": "The child counts along, one duck per beat.",
         "keywords": ["count 1", "five ducks"]},
        {"title": "Red Apple, Green Leaf", "format": "colors",
         "angle": "Two colours only, named twice each.",
         "keywords": ["red apple", "green leaf"]},
        {"title": "Circle Bus Wheel, Square Window", "format": "shapes",
         "angle": "A shape on a thing the child knows.",
         "keywords": ["circle bus", "square window"]},
        {"title": "What Does the Cow Say?", "format": "animals",
         "angle": "Sound first, then the name.",
         "keywords": ["cow say", "cow sounds"]},
        {"title": "Fire Truck Siren Song", "format": "vehicles",
         "angle": "A vehicle with its own sound.",
         "keywords": ["fire truck"]},
        {"title": "Three Quiet Minutes Before Bed", "format": "nursery rhyme",
         "angle": "Slow pictures, soft voice, no plot.",
         "keywords": ["before bed", "quiet minutes", "bedtime"]},
        {"title": "Big and Small: The Same Toy", "format": "first words",
         "angle": "One object in two sizes, one word each.",
         "keywords": ["big and small", "opposite"]},
        {"title": "Clap Your Hands, Touch Your Nose", "format": "first words",
         "angle": "A body word with a move the child copies.",
         "keywords": ["clap your hands", "body parts"]},
        {"title": "Mango and Banana: Fruit Names", "format": "first words",
         "angle": "Two fruits, two names, one colour each.",
         "keywords": ["mango", "banana"]},
        {"title": "Rain, Rain: Weather Words", "format": "first words",
         "angle": "One weather word per scene.",
         "keywords": ["rain rain", "weather words"]},
        {"title": "Count Backwards From 5", "format": "counting",
         "angle": "The numbers go down, the objects leave.",
         "keywords": ["count backwards", "5 to 1"]},
    ],
    "sharper_daily": [
        {"title": "Which Exit Does the Car Take?", "format": "car puzzle",
         "angle": "One junction, one honest answer.",
         "keywords": ["which exit", "exit does the car"]},
        {"title": "Which Driver Sees the Red Light?", "format": "pov puzzle",
         "angle": "The camera is inside one car.",
         "keywords": ["sees the red light"]},
        {"title": "Swap Two Cards to Fix the Row", "format": "grid puzzle",
         "angle": "One move only, stated before the timer.",
         "keywords": ["swap two cards", "fix the row"]},
        {"title": "The Missing Number in the Grid", "format": "math puzzle",
         "angle": "A rule the viewer can check by hand.",
         "keywords": ["missing number"]},
        {"title": "Which Ball Leaves the Box Last?", "format": "motion puzzle",
         "angle": "Follow the order, not the speed.",
         "keywords": ["leaves the box", "last ball"]},
        {"title": "Which Mirror Sends the Beam Home?", "format": "laser puzzle",
         "angle": "Trace the beam, then choose.",
         "keywords": ["mirror", "beam home"]},
        {"title": "Which Shape Moved?", "format": "memory",
         "angle": "Two frames, one change.",
         "keywords": ["which shape moved", "memory"]},
        {"title": "Fold the Box: Which Lid Fits?", "format": "spatial",
         "angle": "A flat net, one correct box.",
         "keywords": ["fold the box", "lid fits"]},
        {"title": "Odd One Out: One Card Is Wrong", "format": "grid puzzle",
         "angle": "The wrong card breaks one visible rule.",
         "keywords": ["odd one out"]},
        {"title": "How Many Balls? Estimate First", "format": "motion puzzle",
         "angle": "A guess, then the count.",
         "keywords": ["how many balls", "estimate"]},
        {"title": "Who Is Lying? Three Statements", "format": "logic",
         "angle": "Only one statement can be false.",
         "keywords": ["who is lying"]},
        {"title": "What Comes Next in the Sequence?", "format": "logic",
         "angle": "A short sequence with one clean rule.",
         "keywords": ["comes next", "sequence"]},
        {"title": "Which Glass Fills First?", "format": "physics puzzle",
         "angle": "Water, one hole and one guess.",
         "keywords": ["fills first", "which glass"]},
        {"title": "Count the Triangles in One Shape", "format": "math puzzle",
         "angle": "A shape with a countable set of triangles.",
         "keywords": ["count the triangles", "triangles"]},
        {"title": "Which Key Opens the Lock?", "format": "logic",
         "angle": "Three keys, one turns.",
         "keywords": ["which key", "opens the lock"]},
        {"title": "Two Ropes, One Minute: Time It", "format": "logic",
         "angle": "A timing puzzle with a shown answer.",
         "keywords": ["two ropes", "time it"]},
    ],
    "gta6_central": [
        {"title": "GTA 6 Map: What Changed in Vice City",
         "format": "comparison",
         "angle": "Same district, two games, side by side.",
         "keywords": ["map", "vice city"]},
        {"title": "GTA 5 vs GTA 6: Traffic Density", "format": "comparison",
         "angle": "Count the cars in the same street.",
         "keywords": ["traffic"]},
        {"title": "GTA 6: The Official Release Window", "format": "news",
         "angle": "Only the date and the source that said it.",
         "keywords": ["release window", "release date"]},
        {"title": "Jason's Voice: What the Actor Said", "format": "news",
         "angle": "A quote with the interview link.",
         "keywords": ["jason", "voice actor"]},
        {"title": "NPC Panic in Traffic", "format": "funny clip",
         "angle": "One behaviour that looks human.",
         "keywords": ["npc", "panic"]},
        {"title": "Night Rain Drive Through Vice City", "format": "gameplay clip",
         "angle": "Weather and light, no talking.",
         "keywords": ["night rain", "rain drive"]},
        {"title": "GTA 6 Radio: Stations We Know", "format": "news",
         "angle": "Confirmed stations only.",
         "keywords": ["radio", "stations"]},
        {"title": "GTA 6 Price: The Official Word", "format": "news",
         "angle": "The price, or the fact that there is none yet.",
         "keywords": ["price"]},
        {"title": "The Gator in the Pool", "format": "funny clip",
         "angle": "A small detail that fits Florida.",
         "keywords": ["gator", "pool"]},
        {"title": "How the Wanted Stars Work Now", "format": "gameplay clip",
         "angle": "One mechanic, shown once.",
         "keywords": ["wanted", "police chase"]},
        {"title": "Will GTA Online Carry Over?", "format": "news",
         "angle": "The question, then the official answer if one exists.",
         "keywords": ["gta online", "carry over"]},
        {"title": "Every Detail on the Cover Art", "format": "comparison",
         "angle": "Zoom on one part of the art per second.",
         "keywords": ["cover art"]},
    ],
    "mansi_wanders": [
        {"title": "Varanasi at 4 AM", "format": "travel",
         "angle": "The ghats before the first boat.",
         "keywords": ["varanasi"]},
        {"title": "The Hidden View in Hampi", "format": "travel",
         "angle": "A viewpoint that is not on the main path.",
         "keywords": ["hampi"]},
        {"title": "Jaipur in 500 Rupees", "format": "budget",
         "angle": "A full day with the cost on screen.",
         "keywords": ["jaipur"]},
        {"title": "Blue Hour at Marine Drive", "format": "travel",
         "angle": "One place, one light, one minute.",
         "keywords": ["marine drive"]},
        {"title": "Monsoon in Udaipur", "format": "travel",
         "angle": "Rain on the lake, no voice needed.",
         "keywords": ["udaipur"]},
        {"title": "Old Delhi Street Food Walk", "format": "food",
         "angle": "Three stalls, three prices.",
         "keywords": ["old delhi", "street food"]},
        {"title": "Kerala Backwater Sunrise", "format": "travel",
         "angle": "The water wakes before the village.",
         "keywords": ["kerala", "backwater"]},
        {"title": "Ladakh Road: First Light", "format": "travel",
         "angle": "A road at the hour when nobody drives.",
         "keywords": ["ladakh"]},
        {"title": "Dance Trend at Gateway of India", "format": "dance trend",
         "angle": "One local step, one landmark.",
         "keywords": ["gateway of india"]},
        {"title": "Local Train at Rush Hour", "format": "travel",
         "angle": "The sound and the crowd, nothing else.",
         "keywords": ["local train"]},
        {"title": "Rann of Kutch: White Night", "format": "travel",
         "angle": "The salt flat under moonlight.",
         "keywords": ["rann", "kutch"]},
        {"title": "Mumbai Rooftop at 6 PM", "format": "travel",
         "angle": "The city changes colour in one shot.",
         "keywords": ["rooftop", "6 pm"]},
    ],
}

# A short hook stem per format. The final hook is Phase 3 work; this is a
# working line that already fits a title card (45 characters or less).
HOOK_STEMS = {
    "tinytunes": {"letter phonics": "MAGIC LETTER!", "counting": "COUNT WITH ME!",
                  "colors": "FIND THE COLOUR!", "shapes": "SPOT THE SHAPE!",
                  "animals": "WHAT DOES IT SAY?", "vehicles": "WHEELS GO ROUND!",
                  "nursery rhyme": "SING WITH ME!", "first words": "FIRST WORDS!"},
    "sharper_daily": {"car puzzle": "WHICH ROAD?", "pov puzzle": "WHICH VIEW?",
                      "grid puzzle": "FIND THE ODD CARD",
                      "math puzzle": "WHAT NUMBER FITS?",
                      "motion puzzle": "WHICH BALL WINS?",
                      "laser puzzle": "WHERE DOES IT HIT?",
                      "scene puzzle": "WHERE IS THIS?",
                      "memory": "WHAT MOVED?", "spatial": "WHICH BOX FITS?",
                      "logic": "WHO IS LYING?"},
    "gta6_central": {"news": "GTA 6 NEWS!",
                     "comparison": "GTA 5 vs GTA 6",
                     "funny clip": "FLORIDA MAN IN GTA 6",
                     "gameplay clip": "GTA 6 GAMEPLAY"},
    "mansi_wanders": {"travel": "HIDDEN VIEW!", "dance trend": "DANCE TREND!",
                      "food": "STREET FOOD!", "budget": "IN 500 RUPEES"},
}

TREND_QUERIES = {
    "tinytunes": ["nursery rhymes for toddlers", "letter sounds for kids"],
    "sharper_daily": ["brain puzzle shorts", "iq test question"],
    "gta6_central": ["gta 6 news", "gta 6 gameplay"],
    "mansi_wanders": ["india travel shorts", "varanasi ghat morning"],
}

STOPWORDS = {"the", "and", "for", "with", "from", "that", "this", "you",
             "your", "his", "her", "are", "was", "has", "have", "will",
             "what", "which", "who", "how", "not", "but", "all", "one",
             "two", "out", "new", "now", "its", "our", "does", "did"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _read_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def _age_days(stamp: str, today: date) -> float | None:
    """Days since a stamp. None when the stamp is missing or unreadable."""
    text = str(stamp or "")
    if not text:
        return None
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
            - when).total_seconds() / 86400


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", str(text or "").lower())
    return [w for w in words if len(w) >= 3 and w not in STOPWORDS]


def similarity(a: str, b: str) -> float:
    """0 to 1. Token overlap, plus a character ratio for short titles."""
    ta, tb = set(_tokens(a)), set(_tokens(b))
    jac = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
    return round(max(jac, SequenceMatcher(None, _norm(a), _norm(b)).ratio()), 3)


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def clip_words(text: str, limit: int = 100) -> str:
    """Cut at a space, never inside a word."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit + 1]
    space = cut.rfind(" ")
    return (cut[:space] if space > 0 else text[:limit]).rstrip(" ,.;:-")


def topic_id(channel: str, title: str) -> str:
    raw = f"{channel}|{_norm(title)}".encode("utf-8")
    return "t_" + hashlib.sha1(raw).hexdigest()[:10]


def format_of(channel: str, item: dict) -> tuple[str, bool]:
    """(format name, inferred?). The type field wins; words are a fallback."""
    family = FORMATS.get(channel) or {}
    kind = str(item.get("type") or "")
    if kind:
        for name, spec in family.items():
            if kind in spec["types"]:
                return name, False
    words = set(_tokens(item.get("title") or ""))
    for name, spec in family.items():
        if words & set(spec["words"]):
            return name, True
    return "other", True


# ─────────────────────────── own data ───────────────────────────


def load_archive() -> dict:
    data = _read_json(ARCHIVE, {})
    return data if isinstance(data, dict) else {}


def load_queue(channel: str) -> list:
    data = _read_json(CHANNELS_DIR / channel / "queue_database.json", [])
    return data if isinstance(data, list) else []


def _views(post: dict) -> int | None:
    stats = ((post.get("platforms") or {}).get("youtube") or {}).get("stats") or {}
    value = stats.get("views")
    return int(value) if isinstance(value, (int, float)) else None


def format_stats(channel: str, posts: dict, today: date) -> dict:
    """Facts per format: how many, when last, median views, inferred count."""
    family = FORMATS.get(channel) or {}
    rows = {name: {"posts": 0, "measured": 0, "views": [], "last_at": "",
                   "inferred": 0} for name in family}
    rows["other"] = {"posts": 0, "measured": 0, "views": [], "last_at": "",
                     "inferred": 0}
    for post in posts.values():
        if post.get("channel") != channel:
            continue
        name, inferred = format_of(channel, post)
        rec = rows.setdefault(name, {"posts": 0, "measured": 0, "views": [],
                                     "last_at": "", "inferred": 0})
        rec["posts"] += 1
        if inferred:
            rec["inferred"] += 1
        views = _views(post)
        if views is not None:
            rec["measured"] += 1
            rec["views"].append(views)
        stamp = str(post.get("published_at") or post.get("generated_at") or "")
        if stamp > rec["last_at"]:
            rec["last_at"] = stamp
    out = {}
    for name, rec in rows.items():
        if rec["posts"] == 0 and name == "other":
            continue
        idle = _age_days(rec["last_at"], today)
        out[name] = {
            "posts": rec["posts"],
            "measured": rec["measured"],
            "inferred_format": rec["inferred"],
            "last_posted_days": None if idle is None else round(idle, 1),
            "median_views": (round(statistics.median(rec["views"]), 1)
                             if rec["views"] else None),
            "cost": (family.get(name) or {}).get("cost", "medium"),
        }
    return out


def gaps(channel: str, stats: dict, titles: list[str],
         views: list[int]) -> list[dict]:
    """The three gap rules. Every gap carries the number that proves it."""
    out = []
    idle_limit = IDLE_DAYS.get(channel, 10)
    channel_median = statistics.median(views) if views else None

    for name, row in stats.items():
        if name == "other":
            continue
        days = row["last_posted_days"]
        if row["posts"] and days is not None and days > idle_limit:
            out.append({
                "kind": "format idle",
                "format": name,
                "detail": (f"{name} was last posted {days:.1f} days ago "
                           f"(limit {idle_limit} for {channel})."),
                "evidence": {"days": days, "limit": idle_limit,
                             "posts": row["posts"]},
            })
        if (channel_median and row["measured"] >= 3
                and row["median_views"] < 0.5 * channel_median):
            out.append({
                "kind": "format lost",
                "format": name,
                "detail": (f"{name} has a median of {row['median_views']} views "
                           f"over {row['measured']} posts; the channel median "
                           f"is {channel_median}. Do not repeat it without a change."),
                "evidence": {"median": row["median_views"],
                             "channel_median": channel_median,
                             "n": row["measured"]},
            })

    for seed in SEEDS.get(channel, []):
        hit = [t for t in titles
               if any(k in _norm(t) for k in seed["keywords"])]
        if not hit:
            out.append({
                "kind": "topic never covered",
                "format": seed["format"],
                "detail": (f"No posted title on {channel} mentions "
                           f"{seed['keywords'][0]!r}."),
                "evidence": {"checked_titles": len(titles),
                             "format_posts": (stats.get(seed["format"]) or {})
                             .get("posts", 0)},
            })
    return out


# ─────────────────────────── trends ───────────────────────────


def load_trend_cache() -> dict:
    data = _read_json(TREND_CACHE, {})
    return data if isinstance(data, dict) else {}


def save_trend_cache(cache: dict) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = TREND_CACHE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cache, indent=2, ensure_ascii=False),
                       encoding="utf-8")
        tmp.replace(TREND_CACHE)
    except OSError as e:
        print(f"  ! trend cache not saved: {e}")


def fetch_suggestions(query: str, timeout: float = 5.0) -> list[str]:
    """Public YouTube autocomplete. Free, no key. Raises on any problem."""
    url = SUGGEST_URL + urllib.parse.quote(query)
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (growth_os research)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8", "replace"))
    items = data[1] if isinstance(data, list) and len(data) > 1 else []
    return [str(s).strip() for s in items if str(s).strip()]


def channel_trends(channel: str, enabled: bool, cache: dict,
                   today: date) -> dict:
    """Trend answers for one channel, or an honest 'not checked'."""
    queries = TREND_QUERIES.get(channel, [])
    if not enabled:
        return {"status": "not checked",
                "why": "trend pages were not read: run with --trends",
                "queries": queries, "suggestions": [],
                "checked_at": ""}
    suggestions, errors, used = [], [], []
    for query in queries:
        cached = cache.get(query) or {}
        fresh = False
        if cached.get("items"):
            age = _age_days(cached.get("at") or "", today)
            fresh = age is not None and age * 24 <= TREND_TTL_HOURS
        if fresh:
            used.append({"query": query, "at": cached.get("at")})
            suggestions += [{"text": s, "query": query, "at": cached["at"]}
                            for s in cached["items"]]
            continue
        try:
            items = fetch_suggestions(query)
        except Exception as e:                      # network, DNS, rate limit
            errors.append(f"{query}: {str(e)[:120]}")
            if cached.get("items"):
                suggestions += [{"text": s, "query": query,
                                 "at": cached.get("at") or "",
                                 "stale": True} for s in cached["items"]]
            continue
        stamp = _now()
        cache[query] = {"at": stamp, "items": items}
        used.append({"query": query, "at": stamp})
        suggestions += [{"text": s, "query": query, "at": stamp}
                        for s in items]
    status = "checked" if used else "error"
    if errors and used:
        status = "partial"
    return {"status": status, "why": "; ".join(errors) if errors else "",
            "queries": queries, "suggestions": suggestions,
            "checked_at": _now() if used else ""}


def trend_hit(seed: dict, trends: dict) -> dict | None:
    """The first suggestion that shares a word with the seed title."""
    words = set(_tokens(seed["title"])) | set(_tokens(" ".join(seed["keywords"])))
    for item in trends.get("suggestions") or []:
        if set(_tokens(item["text"])) & words:
            return item
    return None


# ─────────────────────────── topics ───────────────────────────


def build_channel(channel: str, posts: dict, queue_items: list,
                  trends: dict | None = None, archive_at: str = "",
                  today: date | None = None) -> dict:
    """All topics for one channel, with the reason and the source of each."""
    today = today or date.today()
    trends = trends or {"status": "not checked", "why": "no trend lookup",
                        "queries": TREND_QUERIES.get(channel, []),
                        "suggestions": [], "checked_at": ""}
    own = [p for p in posts.values() if p.get("channel") == channel]
    titles = [str(p.get("title") or "") for p in own]
    queue_titles = [str(i.get("title") or i.get("yt_title") or "")
                     for i in queue_items]
    known_titles = titles + queue_titles
    stats = format_stats(channel, posts, today)
    found = gaps(channel, stats, titles,
                 [v for v in (_views(p) for p in own) if v is not None])
    idle_formats = {g["format"] for g in found if g["kind"] == "format idle"}
    lost_formats = {g["format"] for g in found if g["kind"] == "format lost"}

    candidates = []
    for seed in SEEDS.get(channel, []):
        seed_titles = [t for t in known_titles
                       if any(k in _norm(t) for k in seed["keywords"])]
        covered = bool(seed_titles)
        hit = trend_hit(seed, trends) if trends.get("status") != "not checked" else None
        score = 1.0
        reasons = []
        if seed["format"] in idle_formats:
            score += 3.0
            row = stats.get(seed["format"]) or {}
            reasons.append(
                f"{seed['format']} was last posted "
                f"{(row.get('last_posted_days') or 0):.1f} days ago.")
        if not covered:
            score += 1.5
            reasons.append("No posted or queued title covers this subject.")
        else:
            score -= 0.5
            reasons.append("A similar title already exists; the angle must change.")
        if hit:
            score += 2.0
            freshness = "trending"
            reasons.append(f"The public suggestion '{hit['text']}' is live now.")
        elif seed.get("season"):
            freshness = "seasonal"
        elif trends.get("status") == "not checked":
            freshness = "not checked"
        else:
            freshness = "evergreen"

        risks = []
        if channel == "tinytunes":
            risks.append("made for kids: review the flag before upload")
        if channel == "gta6_central":
            risks.append("use licensed footage only")
            if seed["format"] == "news":
                risks.append("a news claim needs a named source")
        if seed["format"] in lost_formats:
            risks.append("this format is below the channel median")
        if covered:
            risks.append("similar to an earlier post")
        if len(own) < 5:
            risks.append("thin data: this choice is a guess")

        sources = [{"kind": "own_data",
                    "ref": (f"records/post_archive.json, {len(own)} "
                            f"{channel} posts"),
                    "checked_at": archive_at or "not checked"}]
        if hit:
            sources.append({"kind": "public_trend", "query": hit["query"],
                            "value": hit["text"],
                            "ref": SUGGEST_URL + urllib.parse.quote(hit["query"]),
                            "checked_at": hit.get("at") or ""})
        elif trends.get("status") == "not checked":
            sources.append({"kind": "public_trend", "status": "not checked",
                            "why": trends.get("why") or "no trend lookup"})
        elif trends.get("status") == "error":
            sources.append({"kind": "public_trend", "status": "not checked",
                            "why": trends.get("why") or "trend page did not answer"})
        else:
            sources.append({"kind": "public_trend", "status": "checked",
                            "why": "no suggestion matched this subject"})

        candidates.append({
            "id": topic_id(channel, seed["title"]),
            "channel": channel,
            "title": clip_words(seed["title"]),
            "angle": seed["angle"],
            "reason": " ".join(reasons),
            "gap_kinds": sorted({g["kind"] for g in found
                                 if g["format"] == seed["format"]}),
            "format": seed["format"],
            "hook": HOOK_STEMS.get(channel, {}).get(
                seed["format"], "WATCH THIS!"),
            "hook_status": "stem only; the final hook is Phase 3 work",
            "complexity": (FORMATS.get(channel, {})
                           .get(seed["format"], {}).get("cost", "medium")),
            "freshness": freshness,
            "risk_flags": risks,
            "sources": sources,
            "researched_at": _now(),
            "_score": score,
        })

    candidates.sort(key=lambda t: (-t["_score"], t["title"]))
    chosen, dropped = [], 0
    for cand in candidates:
        if len(chosen) >= MAX_TOPICS:
            break
        if any(similarity(cand["title"], other["title"]) >= SAME_TOPIC
               for other in chosen):
            dropped += 1
            continue
        chosen.append(cand)
    for cand in chosen:
        cand["score"] = round(cand.pop("_score"), 2)

    return {
        "channel": channel,
        "posts_on_record": len(own),
        "posts_with_numbers": sum(1 for p in own if _views(p) is not None),
        "queue_items": len(queue_items),
        "formats": stats,
        "gaps": found,
        "trends": {"status": trends.get("status"),
                   "why": trends.get("why") or "",
                   "queries": trends.get("queries") or [],
                   "suggestions": trends.get("suggestions") or [],
                   "checked_at": trends.get("checked_at") or ""},
        "topics": chosen,
        "topics_dropped_as_duplicate": dropped,
        "enough_topics": len(chosen) >= MIN_TOPICS,
    }


def run(channels: list[str] | None = None, with_trends: bool = False,
        today: date | None = None, out: Path | None = None) -> tuple[dict, Path]:
    today = today or date.today()
    archive = load_archive()
    posts = archive.get("posts") or {}
    archive_at = archive.get("generated_at") or ""
    cache = load_trend_cache()

    doc = {
        "schema": SCHEMA,
        "generated_at": _now(),
        "day": today.isoformat(),
        "trend_mode": "on" if with_trends else "off",
        "archive_generated_at": archive_at,
        "archive_posts": len(posts),
        "channels": {},
        "notes": [
            "Topics come from our own archive and queue first.",
            "A public trend page is read only with --trends. No paid service is used.",
            "Instagram and Facebook numbers are missing, so this file cannot "
            "say which format wins there.",
        ],
    }
    for channel in (channels or CHANNELS):
        trends = channel_trends(channel, with_trends, cache, today)
        doc["channels"][channel] = build_channel(
            channel, posts, load_queue(channel), trends, archive_at, today)

    if with_trends:
        save_trend_cache(cache)

    out = Path(out) if out else STATE_DIR / f"research_{today.isoformat()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    return doc, out


def print_summary(doc: dict) -> None:
    print(f"Research written for {doc['day']}  (trend mode: {doc['trend_mode']})")
    print(f"{'channel':16s} {'posts':>5s} {'gaps':>5s} {'topics':>6s}  trend")
    for channel, block in doc["channels"].items():
        print(f"{channel:16s} {block['posts_on_record']:5d} "
              f"{len(block['gaps']):5d} {len(block['topics']):6d}  "
              f"{block['trends']['status']}")
        if not block["enough_topics"]:
            print(f"  ! only {len(block['topics'])} topics, need {MIN_TOPICS}")
    missing = [ch for ch, b in doc["channels"].items()
               if any(not t["sources"] for t in b["topics"])]
    if missing:
        print(f"  ! topics without a source in: {', '.join(missing)}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", action="append", choices=list(CHANNELS),
                        help="only this channel (repeatable)")
    parser.add_argument("--trends", action="store_true",
                        help="read the public trend page (free, slow)")
    parser.add_argument("--out", help="write here instead of state/")
    args = parser.parse_args(argv)
    doc, path = run(channels=args.channel, with_trends=args.trends,
                    out=Path(args.out) if args.out else None)
    print_summary(doc)
    print(f"\nFile: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
