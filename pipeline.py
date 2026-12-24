import os
import json
import re
import subprocess
from pathlib import Path
from dotenv import load_dotenv
from youtube_transcript_api import YouTubeTranscriptApi
import yt_dlp
from google import genai
from google.genai import types
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# Load environment configuration
load_dotenv()

# Ensure FFmpeg is in PATH
winget_ffmpeg_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links"
if winget_ffmpeg_dir.exists() and str(winget_ffmpeg_dir) not in os.environ.get("PATH", ""):
    os.environ["PATH"] = str(winget_ffmpeg_dir) + os.pathsep + os.environ.get("PATH", "")

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"
COOKIES_FILE = BASE_DIR / "cookies.txt"
LOGO_FILE = BASE_DIR / "assets" / "logo.jpg"
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
CLIENT_SECRET_FILE = str(BASE_DIR / os.getenv("YOUTUBE_CLIENT_SECRET_FILE", "client_secret.json"))
MADE_FOR_KIDS = os.getenv("YOUTUBE_MADE_FOR_KIDS", "true").lower() == "true"
PRIVACY_STATUS = os.getenv("YOUTUBE_PRIVACY_STATUS", "private")

YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


CONFIG_FILE = BASE_DIR / "config.json"
HISTORY_FILE = BASE_DIR / "history.json"

def get_current_privacy_status():
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                return cfg.get("destinations", {}).get("youtube_privacy", PRIVACY_STATUS)
        except Exception:
            pass
    return PRIVACY_STATUS

def get_uploaded_video_ids():
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
                return {h.get("id") for h in history if "id" in h}
        except Exception:
            pass
    return set()

def record_upload_history(video_id: str, title: str, topic: str):
    import datetime
    IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    time_str = datetime.datetime.now(IST).strftime("%Y-%m-%d %I:%M %p IST")
    entry = {
        "id": video_id,
        "title": title,
        "platform": "YouTube",
        "topic": topic,
        "uploaded_at_ist": time_str,
        "status": "Uploaded (Solution C)",
        "url": f"https://youtube.com/shorts/{video_id}"
    }
    history = []
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []
    if not any(h.get("id") == video_id for h in history):
        history.insert(0, entry)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    return entry


def get_gemini_client():
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not set. Please set it in your .env file.")
    return genai.Client(api_key=GEMINI_API_KEY)


def search_trending_kids_videos(query: str, max_results: int = 5):
    """Search for popular Creative Commons videos on a specific kids topic using yt-dlp."""
    ydl_opts = {
        'quiet': True,
        'extract_flat': True,
        'remote_components': ['ejs:github'],
    }
    if COOKIES_FILE.exists():
        ydl_opts['cookiefile'] = str(COOKIES_FILE)
    
    # Prioritize Creative Commons content to prevent copyright strikes
    search_query = f"ytsearch{max_results}:{query} creative commons"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        result = ydl.extract_info(search_query, download=False)
        videos = []
        if 'entries' in result:
            for entry in result['entries']:
                if entry and 'id' in entry and 'title' in entry:
                    videos.append({
                        'id': entry['id'],
                        'title': entry['title'],
                        'url': f"https://www.youtube.com/watch?v={entry['id']}",
                        'duration': entry.get('duration', 0)
                    })
        return videos


def get_transcript(video_id: str):
    """Fetch video transcript with timestamps using YouTube API or yt-dlp fallback."""
    # Method 1: Try youtube_transcript_api
    try:
        api = YouTubeTranscriptApi()
        transcript = api.fetch(video_id)
        if transcript:
            return [{'start': item.start, 'duration': item.duration, 'text': item.text} for item in transcript]
    except Exception:
        pass

    # Method 2: Fallback to yt-dlp subtitle extraction
    try:
        ydl_opts = {
            'skip_download': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['en'],
            'remote_components': ['ejs:github'],
            'quiet': True
        }
        if COOKIES_FILE.exists():
            ydl_opts['cookiefile'] = str(COOKIES_FILE)

        video_url = f"https://www.youtube.com/watch?v={video_id}"
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=False)
            subs = info.get('automatic_captions', {}).get('en', []) or info.get('subtitles', {}).get('en', [])
            # If JSON3 format is available, fetch and parse it
            for sub_format in subs:
                if sub_format.get('ext') == 'json3':
                    import requests
                    r = requests.get(sub_format['url'], timeout=10)
                    if r.status_code == 200:
                        data = r.json()
                        events = data.get('events', [])
                        parsed = []
                        for ev in events:
                            if 'segs' in ev and 'tStartMs' in ev:
                                text = "".join([s.get('utf8', '') for s in ev['segs']]).strip()
                                if text:
                                    parsed.append({
                                        'start': ev['tStartMs'] / 1000.0,
                                        'duration': ev.get('dDurationMs', 2000) / 1000.0,
                                        'text': text
                                    })
                        if parsed:
                            return parsed
    except Exception as e:
        print(f"[!] Subtitle fallback failed: {e}")

    return None


def select_best_kids_clip(transcript_data, video_title: str):
    """Use Gemini to pick the most musical and entertaining 30-45s clip for Tiny Tunes World."""
    client = get_gemini_client()
    
    # Format transcript with timestamps
    formatted_transcript = []
    for item in transcript_data:
        start = round(item['start'], 2)
        formatted_transcript.append(f"[{start}s]: {item['text']}")
    transcript_text = "\n".join(formatted_transcript[:400]) # Cap text length

    prompt = f"""
You are an expert viral content creator for YouTube Shorts for the kids music & rhymes channel: "Tiny Tunes World" (@tinytunesworld).
Target Audience: Toddlers, Preschoolers, Babies & Parents.
Source Video: "{video_title}"

Here is the transcript with timestamps:
---
{transcript_text}
---

Find the single most catchy, musical, rhythmic, or fun section that is between 25 and 45 seconds long.
It must have an instant musical or vocal hook in the first 2 seconds to grab a child's attention.

Respond ONLY with a valid JSON object in the following format:
{{
  "start_time": <float in seconds>,
  "end_time": <float in seconds>,
  "hook_reason": "<1 sentence explanation>",
  "title": "<Catchy song/rhyme Short title with emojis, max 60 chars>",
  "description": "<Fun musical caption with #TinyTunesWorld #KidsSongs #NurseryRhymes #Shorts #BabySongs>",
  "tags": ["Tiny Tunes World", "nursery rhymes", "kids songs", "baby songs", "toddler tunes", "shorts"]
}}
"""
    # Try gemini-3.1-flash-lite
    for model_name in ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.8-flash"]:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )
            return json.loads(response.text)
        except Exception as e:
            print(f"[!] Model {model_name} failed: {e}. Trying next...")
            continue
    raise RuntimeError("All Gemini models failed.")


def download_clip_segment(video_url: str, start_time: float, end_time: float, output_path: str):
    """Download only the exact segment using yt-dlp to preserve bandwidth and RAM."""
    start_str = f"*{int(start_time // 60):02d}:{int(start_time % 60):02d}"
    end_str = f"{int(end_time // 60):02d}:{int(end_time % 60):02d}"
    section = f"{start_str}-{end_str}"

    ydl_opts = {
        'format': 'bestvideo[height<=1080]+bestaudio/best',
        'download_sections': [{'section': section}],
        'outtmpl': output_path,
        'remote_components': ['ejs:github'],
        'quiet': True,
        'force_overwrites': True,
        'sleep_interval': 2,
        'max_sleep_interval': 4,
    }
    if COOKIES_FILE.exists():
        ydl_opts['cookiefile'] = str(COOKIES_FILE)
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([video_url])


def create_ass_subtitles(transcript_segment, ass_path: str, clip_duration: float = 60.0):
    """
    Generate clean, stylish SubStation Alpha (.ass) subtitles with Transformative Branding (Solution C):
    - Top Banner: 'SING ALONG WITH TINY TUNES ♪ ♫'
    - Bottom Call-to-action: 'SUBSCRIBE TO @TINYTUNESWORLD'
    - Dynamic, rhythm-chunked lyrics (5-7 words max) with all [music] and sound effects stripped out
    """
    ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KidsHeader,Arial Black,46,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,8,40,40,210,1
Style: KidsFooter,Arial Black,34,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,40,40,160,1
Style: KidsLyrics,Arial Black,48,&H0000FFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,5,2,2,60,60,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def format_time(seconds):
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int((seconds - int(seconds)) * 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    total_duration_str = format_time(clip_duration + 5.0)

    # Transformative persistent banners
    events = [
        f"Dialogue: 1,0:00:00.00,{total_duration_str},KidsHeader,,0,0,0,,SING ALONG WITH TINY TUNES ♪ ♫",
        f"Dialogue: 1,0:00:00.00,{total_duration_str},KidsFooter,,0,0,0,,SUBSCRIBE TO @TINYTUNESWORLD"
    ]

    for item in transcript_segment:
        raw_text = item.get('text', '')
        # Remove [music], (applause), etc. and clean extra whitespace
        cleaned = re.sub(r'\[.*?\]|\(.*?\)', '', raw_text)
        cleaned = re.sub(r'\s+', ' ', cleaned).strip().upper()

        if not cleaned or len(cleaned) < 2:
            continue

        words = cleaned.split()
        item_start = float(item['start'])
        item_duration = max(float(item.get('duration', 2.0)), 1.0)

        # Chunk long subtitles into bite-sized 5-7 word phrases for punchy Shorts display
        max_words_per_line = 6
        if len(words) <= max_words_per_line:
            chunks = [' '.join(words)]
        else:
            chunks = []
            cur = []
            for w in words:
                cur.append(w)
                if len(cur) >= max_words_per_line:
                    chunks.append(' '.join(cur))
                    cur = []
            if cur:
                chunks.append(' '.join(cur))

        chunk_duration = item_duration / len(chunks)
        for i, chunk_text in enumerate(chunks):
            chunk_s = item_start + (i * chunk_duration)
            chunk_e = item_start + ((i + 1) * chunk_duration)
            start_str = format_time(chunk_s)
            end_str = format_time(chunk_e)
            events.append(f"Dialogue: 0,{start_str},{end_str},KidsLyrics,,0,0,0,,{chunk_text}")

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_header + "\n".join(events))


def process_video_vertical_and_subtitles(input_path: str, ass_sub_path: str, output_path: str, start_time: float = None, end_time: float = None):
    """
    Format 16:9 to vertical 9:16:
    - Overlays Tiny Tunes World logo over the top-right corner to completely cover third-party watermarks
    - Slightly shifts speed by 1.03x to alter audio/visual fingerprints against Content ID bots
    - Blurs background canvas and centers sharp action
    - Burns clean, appropriately-sized subtitles
    """
    escaped_ass = ass_sub_path.replace("\\", "/").replace(":", "\\:")
    
    cmd = ["ffmpeg", "-y"]
    if start_time is not None and end_time is not None:
        cmd.extend(["-ss", str(start_time), "-to", str(end_time)])

    cmd.extend(["-i", input_path])

    if LOGO_FILE.exists():
        cmd.extend(["-i", str(LOGO_FILE)])
        filter_complex = (
            "[0:v]crop=iw*0.96:ih*0.96[cropped];"
            "[cropped]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg];"
            "[cropped]scale=1080:-1[fg];"
            "[1:v]scale=220:220[logo];"
            "[bg][fg]overlay=(W-w)/2:(H-h)/2[base];"
            f"[base][logo]overlay=W-w:655,ass='{escaped_ass}',setpts=PTS/1.03[v];"
            "[0:a]atempo=1.03[a]"
        )
    else:
        filter_complex = (
            "[0:v]crop=iw*0.96:ih*0.96[cropped];"
            "[cropped]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg];"
            "[cropped]scale=1080:-1[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,ass='{escaped_ass}',setpts=PTS/1.03[v];"
            "[0:a]atempo=1.03[a]"
        )

    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        output_path
    ])

    subprocess.run(cmd, check=True)


def get_authenticated_youtube_service():
    """Authenticate and return the YouTube service object, caching token for 100% automation."""
    if not os.path.exists(CLIENT_SECRET_FILE):
        raise FileNotFoundError(f"Missing '{CLIENT_SECRET_FILE}'. Required to upload to YouTube.")

    token_path = BASE_DIR / "token.json"
    creds = None

    if token_path.exists():
        try:
            from google.oauth2.credentials import Credentials
            creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_SCOPES)
        except Exception:
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            from google.auth.transport.requests import Request
            creds.refresh(Request())
        else:
            print("\n" + "="*60)
            print("Action Required: Please complete the Google OAuth login in your browser.")
            print("="*60 + "\n")
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, YOUTUBE_SCOPES)
            creds = flow.run_local_server(port=0)

        with open(token_path, "w", encoding="utf-8") as token_file:
            token_file.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)


def upload_to_youtube(video_path: str, title: str, description: str, tags: list):
    """Upload the final vertical video as a YouTube Short."""
    youtube = get_authenticated_youtube_service()

    privacy = get_current_privacy_status()
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
            "categoryId": "27" # Education / Entertainment
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": MADE_FOR_KIDS
        }
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    import youtube_quota  # same folder as this script
    youtube_quota.require_or_exit(Path(video_path).name)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploaded {int(status.progress() * 100)}%")

    print(f"Video uploaded successfully! Video ID: {response.get('id')}")
    return response


def run_pipeline(topic: str, mode: str = None, use_replicate: bool = None):
    """
    Autonomous Studio Pipeline (Hybrid 50/50, Replicate AI, or 2.5D VFX).
    Produces 100% original, copyright-clean Pixar 3D animated shorts and multi-publishes.
    """
    chosen_mode = mode or ("replicate" if use_replicate is True else ("2.5d" if use_replicate is False else "hybrid"))
    print(f"[*] [Production Mode: {chosen_mode.upper()}] Starting video production for: '{topic}'...")
    try:
        from autonomous_studio import produce_and_publish_autonomous_short
        results = produce_and_publish_autonomous_short(topic, mode=chosen_mode)
        if results and "youtube" in results:
            return {
                "id": results["youtube"]["id"],
                "title": topic,
                "url": results["youtube"]["url"]
            }
        elif results and ("instagram" in results or "facebook" in results):
            first_id = list(results.values())[0].get("id")
            return {
                "id": first_id,
                "title": topic,
                "url": list(results.values())[0].get("url")
            }
    except Exception as e:
        print(f"[-] Autonomous Studio generation error: {e}")
        import traceback
        traceback.print_exc()
    return None

def _legacy_run_pipeline(topic: str):
    """Legacy YouTube scraping pipeline fallback."""
    print(f"[*] Searching for trending videos related to: '{topic}'...")
    videos = search_trending_kids_videos(topic, max_results=8)
    
    if not videos:
        print("[-] No videos found.")
        return None

    uploaded_ids = get_uploaded_video_ids()

    for vid in videos:
        if vid['id'] in uploaded_ids:
            print(f"[*] Skipping {vid['id']} - already in upload history.")
            continue

        print(f"[*] Checking video: {vid['title']} ({vid['url']})")
        transcript = get_transcript(vid['id'])
        if not transcript or len(transcript) < 10:
            print("[-] No English transcript available. Skipping to next.")
            continue

        print("[+] Transcript retrieved. Asking Gemini to extract best viral clip...")
        clip_metadata = select_best_kids_clip(transcript, vid['title'])
        start_time = clip_metadata['start_time']
        end_time = clip_metadata['end_time']
        print(f"[+] Best clip identified: {start_time}s to {end_time}s")
        print(f"    Hook: {clip_metadata.get('hook_reason')}")
        print(f"    Title: {clip_metadata.get('title')}")

        raw_clip_base = str(TEMP_DIR / f"raw_{vid['id']}")
        ass_sub = str(TEMP_DIR / f"subs_{vid['id']}.ass")
        final_video = str(OUTPUT_DIR / f"short_{vid['id']}.mp4")

        # 1. Download slice
        print("[*] Downloading video segment...")
        download_clip_segment(vid['url'], start_time, end_time, raw_clip_base)

        # Detect the actual downloaded file (e.g. .mp4, .webm, etc.)
        matched_files = list(TEMP_DIR.glob(f"raw_{vid['id']}*"))
        if not matched_files:
            print("[-] Downloaded raw clip not found. Skipping...")
            continue
        raw_clip = str(matched_files[0])

        # 2. Extract transcript slice for subtitles (normalized relative to start_time)
        segment_transcripts = []
        for t in transcript:
            if start_time <= t['start'] <= end_time:
                segment_transcripts.append({
                    'start': max(0.0, t['start'] - start_time),
                    'duration': t['duration'],
                    'text': t['text']
                })
        create_ass_subtitles(segment_transcripts, ass_sub, end_time - start_time)

        # 3. Format 9:16 and burn subtitles
        print("[*] Formatting vertical 9:16 video and burning animated subtitles...")
        process_video_vertical_and_subtitles(raw_clip, ass_sub, final_video, start_time, end_time)
        print(f"[+] Output ready: {final_video}")

        result_entry = None
        # 4. Upload to configured platforms (YouTube, Instagram, Facebook)
        from multi_publisher import publish_to_all_platforms
        print("[*] Dispatching to active platforms (YouTube, Instagram, Facebook)...")
        results = publish_to_all_platforms(
            final_video, 
            clip_metadata['title'], 
            clip_metadata['description'], 
            clip_metadata.get('tags', []),
            topic
        )
        if "youtube" in results:
            result_entry = {
                "id": results["youtube"]["id"],
                "title": clip_metadata['title'],
                "url": results["youtube"]["url"]
            }

        # 5. Cleanup temp files
        for temp_file in [raw_clip, ass_sub]:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception:
                    pass

        print("[+] Finished processing clip successfully!")
        return result_entry

    print("[-] Could not find any suitable clip from searched videos.")
    return None


if __name__ == "__main__":
    import sys
    topic_query = sys.argv[1] if len(sys.argv) > 1 else "amazing animal fun facts"
    run_pipeline(topic_query)
