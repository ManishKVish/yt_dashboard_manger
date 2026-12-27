"""
Tiny Tunes World - Automated Master Production & Publishing Pipeline
Produces 1080x1920 30FPS Pixar 3D Animated Shorts with AI Sung Songs,
Aesthetic Safe-Zone Subtitles (Poppins Bold + Yellow #FFD300 Karaoke),
and multi-platform auto-posting to YouTube Shorts, Facebook Reels & Instagram.
"""

import os
import sys
import time
import json
import random
import urllib.request
import subprocess
import requests
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "temp"

import youtube_quota  # noqa: E402  (same folder, no side effects)
OUTPUT_DIR = BASE_DIR / "output"
CACHE_IMG_DIR = BASE_DIR / "cache" / "topic_images"
ASSETS_DIR = BASE_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
LOGO_FILE = ASSETS_DIR / "logo.jpg"
DB_FILE = BASE_DIR / "published_database.json"

for d in [TEMP_DIR, OUTPUT_DIR, CACHE_IMG_DIR, FONTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env", override=True)

# Motion engine import
sys.path.insert(0, str(BASE_DIR))
from motion_engine import ParallaxMotionEngine

# Google API client for YouTube
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials


def _err_text(response) -> str:
    """One short line that says why an API call failed.

    Stored in the publish ledger, so the review note can name the cause (an
    unlinked Instagram account, an expired token) instead of only a count.
    """
    if isinstance(response, dict):
        err = response.get("error")
        if isinstance(err, dict):
            code = err.get("code")
            msg = err.get("error_user_msg") or err.get("message") or err.get("type") or ""
            return f"({code}) {msg}".strip() if code else str(msg)
        if response.get("description"):
            return str(response["description"])
    return str(response)


def _stamp() -> str:
    """UTC timestamp in the shape the queue files use."""
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


IG_ERROR_LOG = BASE_DIR / "logs" / "ig_upload_errors.log"


def _ig_detail(resp, status=None) -> str:
    """Full Meta error body on one line, for the log and the ledger.

    The old code cut the body at 120 characters, so the reason kept for the
    failed Reel on 2026-12-12 was `{"debug_info":{"retriable":false,"type":"Proces…`
    and the cause was gone. The code, the type and the debug data are what say
    whether a retry can work, so keep all of them.
    """
    body = None
    try:
        body = resp.json() if hasattr(resp, "json") else resp
    except Exception:
        body = None
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        err = body["error"]
        bits = [f"code {err.get('code')}", f"subcode {err.get('error_subcode')}",
                str(err.get("type") or ""), str(err.get("message") or "")]
        if err.get("error_user_msg"):
            bits.append(f"user: {err['error_user_msg']}")
        dbg = err.get("error_data") or err.get("debug_info")
        if dbg:
            bits.append(f"data: {str(dbg)[:250]}")
        text = " | ".join(b for b in bits if b and b != "None")
    else:
        text = str(getattr(resp, "text", body if body is not None else resp) or "")
    if status is not None:
        text = f"HTTP {status}: {text}"
    return " ".join(text.split())[:800]


def _log_ig_error(channel: str, detail: str) -> None:
    """Append one Meta upload error to logs/ig_upload_errors.log.

    The run log is cleared by the hub; this file is not, so a repeat failure can
    be read after the fact. It rotates at 1 MB and never raises.
    """
    try:
        IG_ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
        if IG_ERROR_LOG.exists() and IG_ERROR_LOG.stat().st_size > 1024 * 1024:
            IG_ERROR_LOG.replace(IG_ERROR_LOG.with_suffix(".log.old"))
        with open(IG_ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{channel or '?'}] {detail}\n")
    except Exception:
        pass


from google.auth.transport.requests import Request


class KidsShortsPipeline:
    def __init__(self, env_file=None, token_file=None):
        self.env_file = env_file or (BASE_DIR / ".env")
        self.token_file = token_file or (BASE_DIR / "token.json")
        self._load_env()
        self.motion_engine = ParallaxMotionEngine(width=1080, height=1920, fps=30)

    def _load_env(self):
        env_path = Path(getattr(self, "env_file", BASE_DIR / ".env"))
        self.env = {}
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    self.env[k.strip()] = v.strip().strip('"')

        # Which channel file is this? A channel .env must name its own accounts.
        # The defaults below point at tinytunes, so a channel file with a missing
        # key used to post that channel's video to tinytunes' Page and Instagram.
        # That is a cross-channel post, so it never falls back now: an empty id
        # means "not configured", and the publish step says so and stops.
        parts = env_path.parts
        self.channel_dir = ""
        if "channels" in parts:
            i = len(parts) - 1 - list(reversed(parts)).index("channels")
            if i + 1 < len(parts) - 1:
                self.channel_dir = parts[i + 1]

        self.replicate_token = self.env.get("REPLICATE_API_TOKEN", "")
        self.meta_token = (self.env.get("META_ACCESS_TOKEN")
                           or self.env.get("META_PAGE_ACCESS_TOKEN", ""))
        if self.channel_dir:
            self.fb_page_id = self.env.get("FACEBOOK_PAGE_ID", "")
            self.ig_account_id = self.env.get("INSTAGRAM_ACCOUNT_ID", "")
            missing = [k for k in ("FACEBOOK_PAGE_ID", "INSTAGRAM_ACCOUNT_ID")
                       if not self.env.get(k)]
            if missing:
                print(f"    ⚠️ channels/{self.channel_dir}/.env has no "
                      f"{', '.join(missing)}: that account is not configured")
        else:
            # No channel folder means no channel, so there is no default Page.
            # The old fallback posted a root run to tinytunes' Page with the root
            # token, and that token expired on 2026-11-28 (P1 in the auth report).
            # A missing id now means "not configured", and publish says so.
            self.fb_page_id = self.env.get("FACEBOOK_PAGE_ID", "")
            self.ig_account_id = self.env.get("INSTAGRAM_ACCOUNT_ID", "")
        self.telegram_bot_token = self.env.get("TELEGRAM_BOT_TOKEN", "")
        self.telegram_chat_id = self.env.get("TELEGRAM_CHAT_ID", "")
        self.channel_name = self.env.get("CHANNEL_NAME", "AI Shorts Studio")
        self.channel_handle = self.env.get("CHANNEL_HANDLE", "")

    def get_youtube_service(self):
        token_path = getattr(self, "token_file", BASE_DIR / "token.json")
        if not Path(token_path).exists():
            token_path = BASE_DIR / "token.json"
        if not Path(token_path).exists():
            return None
        creds = Credentials.from_authorized_user_file(str(token_path))
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_path, "w", encoding="utf-8") as f:
                f.write(creds.to_json())
        return build("youtube", "v3", credentials=creds)

    # =========================================================================
    # STEP 1: AI SCENE IMAGE GENERATION (FLUX SCHNELL 9:16 WITH RATE LIMITING)
    # =========================================================================
    def generate_scene_image(self, prompt: str, out_path: Path, max_retries: int = 3) -> bool:
        if out_path.exists() and out_path.stat().st_size > 50000:
            print(f"    ✓ Image already exists: {out_path.name}")
            return True

        import replicate
        client = replicate.Client(api_token=self.replicate_token)
        model_str = "black-forest-labs/flux-schnell:c846a69991daf4c0e5d016514849d14ee5b2e6846ce6b9d6f21369e564cfe51e"

        full_prompt = (
            f"Pixar Disney 3D animation style, {prompt}, "
            "vibrant colors, clean background, cute and friendly for toddlers aged 2-5, "
            "vertical 9:16 aspect ratio, studio quality, smooth lighting, NO text in image, "
            "flawless Disney Pixar aesthetic, 3D character design"
        )

        for attempt in range(max_retries):
            try:
                # 12-second safe rate-limiting sleep before Replicate call
                time.sleep(12)
                output = client.run(
                    model_str,
                    input={
                        "prompt": full_prompt,
                        "aspect_ratio": "9:16",
                        "output_format": "jpg",
                        "output_quality": 95
                    }
                )
                url = output[0].url if hasattr(output[0], "url") else str(output[0])
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req) as resp:
                    with open(out_path, "wb") as f:
                        f.write(resp.read())
                print(f"    ✅ Scene image created: {out_path.name}")
                return True
            except Exception as e:
                print(f"    ⚠️ Flux attempt {attempt+1} failed: {e}. Cooling down 20s...")
                time.sleep(20)

        # Fallback to existing topic image if generation fails
        fallbacks = list(CACHE_IMG_DIR.glob("*.jpg"))
        if fallbacks:
            import shutil
            shutil.copy(fallbacks[0], out_path)
            print(f"    ⚠️ Fallback copied for {out_path.name}")
            return True
        return False

    # =========================================================================
    # STEP 2: AI SUNG MUSIC GENERATION (MINIMAX MUSIC-01)
    # =========================================================================
    def generate_ai_song(self, lyrics: str, out_mp3: Path, max_wait_sec: int = 300) -> bool:
        if out_mp3.exists() and out_mp3.stat().st_size > 50000:
            print(f"    ✓ Song already exists: {out_mp3.name}")
            return True

        ref_file = BASE_DIR / "assets" / "audio_reference.mp3"
        if not ref_file.exists():
            ref_file = TEMP_DIR / "minimax_sung_vehicles_full.mp3"
        if not ref_file.exists():
            ref_file = BASE_DIR.parent / "baa_snippet.mp3"

        headers = {"Authorization": f"Token {self.replicate_token}", "Content-Type": "application/json"}

        # Upload reference song
        with open(ref_file, "rb") as f:
            up_r = requests.post(
                "https://api.replicate.com/v1/files",
                headers={"Authorization": f"Token {self.replicate_token}"},
                files={"content": (ref_file.name, f, "audio/mpeg")}
            ).json()
        ref_url = up_r.get("urls", {}).get("get") or up_r.get("url")
        print(f"    Style reference uploaded: {ref_url[:50]}...")

        # Start Minimax prediction
        pred_r = requests.post(
            "https://api.replicate.com/v1/models/minimax/music-01/predictions",
            headers=headers,
            json={"input": {"lyrics": lyrics, "song_file": ref_url}}
        ).json()
        pred_id = pred_r.get("id")
        print(f"    Minimax Music-01 Job: {pred_id}")

        start_time = time.time()
        while time.time() - start_time < max_wait_sec:
            time.sleep(6)
            st_r = requests.get(f"https://api.replicate.com/v1/predictions/{pred_id}", headers=headers).json()
            status = st_r.get("status")
            print(f"    Song status: {status} ({int(time.time() - start_time)}s)")
            if status == "succeeded":
                audio_url = st_r["output"]
                if isinstance(audio_url, list):
                    audio_url = audio_url[0]
                audio_bytes = requests.get(audio_url, timeout=60).content
                with open(out_mp3, "wb") as f:
                    f.write(audio_bytes)
                print(f"    ✅ Sung Song Downloaded: {out_mp3.name} ({len(audio_bytes)} bytes)")
                return True
            if status in ["failed", "canceled"]:
                print(f"    ✗ Song generation failed: {st_r.get('error')}")
                return False

        print("    ✗ Minimax timed out!")
        return False

    def align_scenes_to_audio(self, audio_path: Path, scenes: list, song_duration: float) -> tuple:
        """
        Uses Replicate WhisperX (forced wav2vec2 word-level alignment) to find
        exact singing start/end timestamps for each scene's verse.
        Returns (scene_starts, durations, verse_windows) where:
        - scene_starts[0] = 0.0 (covers intro + verse 1), scene_starts[i] = verse_windows[i][0]
        - durations = visual duration of each scene
        - verse_windows = [(v_start, v_end), ...] exact singing window per verse
        """
        n = len(scenes)
        default_starts = [0.0, 7.5, 14.5, 18.5][:n]
        default_windows = [(default_starts[i], default_starts[i] + 4.0) for i in range(n)]
        try:
            headers = {"Authorization": f"Token {self.replicate_token}"}
            with open(audio_path, "rb") as f:
                up = requests.post(
                    "https://api.replicate.com/v1/files",
                    headers=headers,
                    files={"content": (audio_path.name, f, "audio/mpeg")}
                ).json()
            audio_url = up.get("urls", {}).get("get") or up.get("url")
            if not audio_url:
                raise RuntimeError("Upload failed")

            pred = requests.post(
                "https://api.replicate.com/v1/predictions",
                headers={**headers, "Content-Type": "application/json"},
                json={
                    "version": "655845d6190ef70573c669245f245892cd039df4b880a1e3a65852c09252f5cc",
                    "input": {"audio_file": audio_url, "align_output": True, "language": "en"}
                }
            ).json()
            pid = pred.get("id")
            segments = []
            for _ in range(45):
                time.sleep(2)
                r = requests.get(f"https://api.replicate.com/v1/predictions/{pid}", headers=headers).json()
                st = r.get("status")
                if st == "succeeded":
                    segments = r.get("output", {}).get("segments", [])
                    break
                if st in ("failed", "canceled"):
                    break

            if not segments:
                raise RuntimeError("No WhisperX segments returned")

            timeline = []
            for seg in segments:
                for w_obj in seg.get("words", []):
                    w_txt = w_obj.get("word", "").strip(".,!?\"'").lower()
                    if not w_txt or "start" not in w_obj:
                        continue
                    timeline.append((float(w_obj["start"]), float(w_obj.get("end", w_obj["start"] + 0.3)), w_txt))

            if not timeline:
                raise RuntimeError("No word timestamps in WhisperX output")

            verse_starts = []
            cursor = 0
            for i in range(n):
                kw = scenes[i]["name"].lower()
                alts = [kw]
                if kw == "aeroplane":
                    alts.append("airplane")
                found_t = None
                for j in range(cursor, len(timeline)):
                    w = timeline[j][2]
                    if any(a in w or (w in a and len(w) >= 4) for a in alts):
                        back = max(cursor, j - 2)
                        if back < j and timeline[back][2] in ("a", "is", "for", "four"):
                            found_t = timeline[back][0]
                        elif j - 1 >= cursor and timeline[j - 1][2] in ("for", "four", "is"):
                            found_t = timeline[j - 1][0]
                        else:
                            found_t = timeline[j][0]
                        cursor = j + 1
                        break
                if found_t is None:
                    prev = verse_starts[-1] if verse_starts else 2.0
                    found_t = prev + max(3.5, (song_duration * 0.65 - prev) / max(1, n - i))
                if verse_starts:
                    found_t = max(verse_starts[-1] + 2.5, min(found_t, song_duration - (n - i) * 2.5))
                verse_starts.append(round(found_t, 2))

            scene_starts = [0.0] + verse_starts[1:]
            durations = [round(scene_starts[i + 1] - scene_starts[i], 2) for i in range(n - 1)]
            durations.append(round(max(3.0, song_duration - scene_starts[-1]), 2))

            verse_windows = []
            for i in range(n):
                v_start = verse_starts[i]
                v_end = scene_starts[i + 1] - 0.1 if i < n - 1 else min(v_start + 5.5, song_duration - 1.0)
                verse_windows.append((v_start, max(v_start + 2.0, round(v_end, 2))))

            print(f"    🎯 WhisperX Exact Scene Starts: {scene_starts} (Verse 1 sings at {verse_starts[0]}s)")
            return scene_starts, durations, verse_windows
        except Exception as e:
            print(f"    ⚠️ Audio sync fallback ({e})")
            durations = [round(default_starts[i + 1] - default_starts[i], 2) for i in range(n - 1)]
            durations.append(round(max(3.0, song_duration - default_starts[-1]), 2))
            return default_starts, durations, default_windows

    # =========================================================================
    # STEP 3: AUDIO MASTERING (STUDIO VOCAL CLARITY + BROADCAST -17.8 LUFS)
    # =========================================================================
    def master_audio(self, raw_audio: Path, out_aac: Path, duration: float):
        # Professional studio chain: Highpass rumble filter + warm body + vocal clarity boost (3.2kHz)
        # + sparkling air (8kHz) + radio punch compression + broadcast normalization
        audio_filter = (
            "highpass=f=60,"
            "equalizer=f=200:g=1.5:width_type=o:w=1.0,"
            "equalizer=f=3200:g=2.5:width_type=o:w=1.2,"
            "equalizer=f=8000:g=1.8:width_type=o:w=1.5,"
            "acompressor=threshold=-16dB:ratio=2.5:attack=15:release=200,"
            f"afade=t=in:ss=0:d=0.15,afade=t=out:st={duration-1.2:.2f}:d=1.2,"
            "loudnorm=I=-17.8:TP=-2.0:LRA=7.0"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(raw_audio),
            "-af", audio_filter,
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(out_aac)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"    ✅ Mastered Studio Audio: {out_aac.name} (Clear Auto-Tuned Vocals at -17.8 LUFS)")

    # =========================================================================
    # STEP 4: 2.5D PARALLAX VIDEO GENERATION
    # =========================================================================
    def render_parallax_video(self, scene_images: list, durations: list, slug: str) -> Path:
        concat_video = TEMP_DIR / f"{slug}_concat.mp4"
        if concat_video.exists() and concat_video.stat().st_size > 500000:
            print(f"    ✓ Concat video already exists: {concat_video.name}")
            return concat_video

        effects = ["zoom_in", "pan_right", "zoom_out", "beat_pulse"]
        seg_paths = []
        for i, (img_path, dur) in enumerate(zip(scene_images, durations)):
            seg_out = TEMP_DIR / f"{slug}_seg{i+1}.mp4"
            effect = effects[i % len(effects)]
            self.motion_engine.generate_single_scene_motion(
                str(img_path), duration=dur, effect=effect, output_path=str(seg_out)
            )
            seg_paths.append(seg_out)

        concat_txt = TEMP_DIR / f"concat_{slug}.txt"
        with open(concat_txt, "w", encoding="utf-8") as f:
            for s in seg_paths:
                f.write(f"file '{s.as_posix()}'\n")

        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_txt),
            "-c", "copy", str(concat_video)
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"    ✅ Parallax Video Stitched: {concat_video.name}")
        return concat_video

    # =========================================================================
    # STEP 5: SAFE-ZONE ASS SUBTITLE GENERATION (POPPINS BOLD + YELLOW KARAOKE)
    # =========================================================================
    def generate_safe_zone_subtitles(self, hook: str, lyric_events: list, ass_path: Path, letter: str = None):
        """
        Safe-zone layout rules:
        - TopHook at y=160px (MarginV: 160, Alignment: 8)
        - Subtitles at y~1640px (MarginV: 280, Alignment: 2)
        - Middle screen (210px - 1600px) 100% BLANK of text
        - Active word glows in Golden Yellow #FFD300 (&H0000D3FF&)
        - Persistent Letter Badge at top-left (x=130, y=270) if letter provided
        """
        header = """[Script Info]
Title: Tiny Tunes World Safe Zone Master
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHook,Poppins,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,8,30,30,160,1
Style: Subtitle,Poppins,58,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,2,2,40,40,280,1
Style: SideLetter,Poppins,120,&H0000F5FF,&H000000FF,&H00180B5C,&H60000000,-1,0,0,0,100,100,0,0,1,8,5,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        total_dur = max(ev[1] for ev in lyric_events) if lyric_events else 30.0

        def fmt_time(sec):
            h = int(sec // 3600)
            m = int((sec % 3600) // 60)
            s = sec % 60
            return f"{h}:{m:02d}:{s:05.2f}"

        lines = [f"Dialogue: 0,{fmt_time(0)},{fmt_time(total_dur)},TopHook,,0,0,0,,{hook}\n"]

        if letter:
            let_str = str(letter).strip().upper()
            badge_text = r"{\pos(210,360)\an5\b1\fs420\c&H0000F5FF&\3c&H00150A52&\bord18\shad8}" + let_str
            lines.append(f"Dialogue: 0,{fmt_time(0)},{fmt_time(total_dur)},SideLetter,,0,0,0,,{badge_text}\n")

        for start, end, text, hl_idx in lyric_events:
            words = text.split()
            formatted = []
            for idx, w in enumerate(words):
                if idx == hl_idx:
                    formatted.append(r"{\c&H0000D3FF&}" + w + r"{\c&H00FFFFFF&}")
                else:
                    formatted.append(w)
            sub_text = " ".join(formatted)
            lines.append(f"Dialogue: 0,{fmt_time(start)},{fmt_time(end)},Subtitle,,0,0,0,,{sub_text}\n")

        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(header)
            f.writelines(lines)
        print(f"    ✅ Safe-Zone ASS Subtitles: {ass_path.name}")

    # =========================================================================
    # STEP 6: ENCODE FINAL BRANDED MASTER
    # =========================================================================
    def encode_master(self, raw_video: Path, audio: Path, ass_file: Path, out_master: Path, duration: float):
        fonts_posix = (FONTS_DIR).as_posix().replace(":", "\\:")
        ass_posix = ass_file.as_posix().replace(":", "\\:")

        filter_complex = (
            f"[2:v]scale=130:130,format=yuva420p,"
            f"geq=lum='p(X,Y)':a='if(lte((X-65)*(X-65)+(Y-65)*(Y-65),65*65),255,0)'[logo];"
            f"[0:v][logo]overlay=W-w-50:60[vbranded];"
            f"[vbranded]subtitles='{ass_posix}':fontsdir='{fonts_posix}'[vfinal]"
        )

        cmd = [
            "ffmpeg", "-y",
            "-i", str(raw_video),
            "-i", str(audio),
            "-i", str(LOGO_FILE),
            "-filter_complex", filter_complex,
            "-map", "[vfinal]",
            "-map", "1:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17",
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p",
            "-t", f"{duration:.2f}",
            str(out_master)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"    ✅ Final Branded Master Built: {out_master.name} ({out_master.stat().st_size/1024/1024:.2f} MB)")

    # =========================================================================
    # STEP 7: AUTO-PUBLISHING (YOUTUBE SHORTS, FACEBOOK REELS, INSTAGRAM REELS)
    # =========================================================================
    def publish_video(
        self,
        video_path: Path,
        title: str,
        description: str,
        tags: list,
        platforms: dict = None,
        made_for_kids: bool = None,
        ig_caption: str = None,
        fb_caption: str = None,
        fb_title: str = None,
        thumbnail_path: Path = None,
        thumb_offset_ms: int = 2500,
        pinned_comment: str = None,
        first_comment: dict = None,
        channel_id: str = None,
    ) -> dict:
        self._load_env()
        env_str = str(getattr(self, "env_file", "")).lower()
        explicit_channel = bool(channel_id)
        # An explicit channel wins over the path guess. A copied token file made
        # the guess pick the wrong channel (B14); the argument is optional, so
        # every existing caller keeps the old behaviour.
        channel_id = channel_id or (
            "sharper_daily" if "sharper_daily" in env_str else
            ("gta6_central" if "gta6" in env_str else
            ("mansi_wanders" if "mansi" in env_str else "tinytunes"))
        )
        if channel_id not in ("tinytunes", "sharper_daily", "gta6_central",
                              "mansi_wanders"):
            raise ValueError(f"Unknown channel_id {channel_id!r}")
        # Made-for-kids is a channel rule, not a caller option. Only tinytunes
        # is a kids channel. Every other channel is forced to False even when a
        # caller passes True, so one wrong call cannot mislabel a video.
        if channel_id != "tinytunes":
            made_for_kids = False
        elif made_for_kids is None:
            # The channel file wins. Reading only os.environ let the root .env
            # (YOUTUBE_MADE_FOR_KIDS=false) override channels/tinytunes/.env
            # (true), so a kids video went live marked "not made for kids".
            mfk_env = (self.env.get("YOUTUBE_MADE_FOR_KIDS")
                       or os.getenv("YOUTUBE_MADE_FOR_KIDS") or "").strip().lower()
            if mfk_env in ("false", "0", "no"):
                made_for_kids = False
            else:
                made_for_kids = True
        yt_cat = "24" if channel_id == "sharper_daily" else ("20" if channel_id == "gta6_central" else ("22" if channel_id == "mansi_wanders" else "27"))
        fb_desc_final = fb_caption or description
        ig_cap_final = ig_caption or description
        results = {"youtube": None, "facebook": None, "instagram": None, "telegram": None}
        # Why each platform refused this attempt, for the publish ledger.
        self.last_errors = {}
        # What the first-comment step posted, so the caller can record it and a
        # retry can skip it. Reset here: a stale value would hide a new comment.
        self.last_comment_state = {}
        if platforms is None:
            platforms = {"youtube": True, "facebook": True, "instagram": True, "telegram": True}

        # Fail closed for Meta when this run names no channel. A job must say which
        # account it uses; there is no default Page to borrow.
        try:
            from reliability import gate as _gate
            _no_channel = _gate.meta_without_channel(self.channel_dir, explicit_channel,
                                                     platforms)
        except Exception:
            _no_channel = {}
            if ((platforms.get("facebook") or platforms.get("instagram"))
                    and not self.channel_dir and not explicit_channel):
                _no_channel = {p: "no channel" for p in ("facebook", "instagram")
                               if platforms.get(p)}
        if _no_channel:
            print("    ⛔ Meta publish refused: no channel folder and no channel_id. "
                  "There is no default Page.")
            platforms = dict(platforms, facebook=False, instagram=False)
            self.last_errors.update(_no_channel)

        # The reliability layer (reliability/gate.py). Off by default. In shadow
        # mode it only records. In enforce mode it also holds one platform back
        # while that platform waits for a login, a permission or its retry time.
        # It never changes a platform result.
        try:
            from reliability import gate as reliability_gate
            for _held, _why in reliability_gate.blocked_platforms(channel_id, platforms).items():
                platforms[_held] = False
                self.last_errors[_held] = f"held: {_why}"
                print(f"    ⏸️  {_held} held by the reliability layer: {_why}")
        except Exception as _re:
            print(f"    ⚠️ reliability gate skipped: {str(_re)[:100]}")

        # One stop for every pipeline route (hub, autopilot, standalone scripts):
        # a dead Meta token must not spend a YouTube upload and write failure records.
        if platforms.get("facebook") or platforms.get("instagram"):
            from preflight import require_meta
            require_meta(channel_id, where="publish")

        # Unified 3-platform eye-catching thumbnail + t=0 cover enforcement
        video_path = Path(video_path)
        # Pre-upload media validation (general gate for every channel/platform)
        try:
            from reliability import media as _rel_media, gate as _rel_gate
            _m_res = _rel_media.validate(video_path)
            _m_ok = bool(_m_res.get("ok")) if isinstance(_m_res, dict) else bool(_m_res[0])
            _m_problems = (_m_res.get("problems") or []) if isinstance(_m_res, dict) else (_m_res[1] or [])
            if not _m_ok:
                _err_str = "INVALID_MEDIA: " + "; ".join(_m_problems or ["corrupt or unreadable media"])
                for _p, _on in (platforms or {}).items():
                    if _on:
                        self.last_errors[_p] = _err_str
                try:
                    _rel_gate.record_publish(
                        channel=channel_id, results=results,
                        errors=self.last_errors, platforms=platforms,
                        video_path=video_path)
                except Exception:
                    pass
                raise ValueError(f"Media validation failed for {video_path.name}: {_err_str}")
        except ImportError:
            pass
        upload_video_path = video_path
        final_thumb = Path(thumbnail_path) if thumbnail_path else None
        try:
            from growth_optimizer import generate_high_ctr_thumbnail, bake_cover_into_video
            if not final_thumb or not final_thumb.exists():
                auto_thumb = video_path.with_name(f"{video_path.stem}_unified_cover.jpg")
                final_thumb = generate_high_ctr_thumbnail(video_path, title, channel_id, auto_thumb)
                print(f"    🎨 Auto-generated unified thumbnail: {final_thumb.name}")
            # Always ensure t=0.0s has the 0.20s cover baked for FB & IG Reels (thumb_offset=0)
            if final_thumb and final_thumb.exists() and int(thumb_offset_ms) != 0:
                import shutil
                baked_copy = video_path.with_name(f"{video_path.stem}_3plat_cover.mp4")
                shutil.copy2(video_path, baked_copy)
                if bake_cover_into_video(baked_copy, final_thumb):
                    upload_video_path = baked_copy
                    thumb_offset_ms = 0
                    print(f"    🖼️ Baked unified cover at t=0.0s for YT/FB/IG!")
                else:
                    baked_copy.unlink(missing_ok=True)
        except Exception as te:
            print(f"    ⚠️ Unified thumbnail prep note: {te}")

        thumbnail_path = final_thumb
        thumb_offset_ms = 0 if (thumbnail_path and Path(thumbnail_path).exists()) else thumb_offset_ms

        # 1. YouTube Shorts
        if platforms.get("youtube", True):
            # The four channels share one project's daily units: count this upload
            # and stop before it when the budget cannot carry it.
            try:
                youtube_quota.require(f"{channel_id}/{Path(video_path).name}")
            except Exception:
                # A quota stop leaves the function before the normal cleanup.
                # Remove the temporary baked copy now (B16).
                if upload_video_path != video_path and Path(upload_video_path).name.endswith("_3plat_cover.mp4"):
                    try:
                        Path(upload_video_path).unlink(missing_ok=True)
                    except Exception:
                        pass
                raise
            print(f"\n  📤 [1/3] Uploading to YouTube Shorts (madeForKids={made_for_kids}, cat={yt_cat})...")
            try:
                yt = self.get_youtube_service()
                if yt:
                    body = {
                        "snippet": {
                            "title": title[:100],
                            "description": description,
                            "tags": tags,
                            "categoryId": yt_cat
                        },
                        "status": {
                            "privacyStatus": "public",
                            "selfDeclaredMadeForKids": made_for_kids
                        }
                    }
                    media = MediaFileUpload(str(upload_video_path), chunksize=-1, resumable=True, mimetype="video/mp4")
                    req = yt.videos().insert(part=",".join(body.keys()), body=body, media_body=media)
                    res = None
                    try:
                        while res is None:
                            _, res = req.next_chunk()
                    finally:
                        try:
                            if getattr(media, "_fd", None) is not None:
                                media._fd.close()
                        except Exception:
                            pass
                    vid_id = res["id"]
                    url = f"https://youtube.com/shorts/{vid_id}"
                    results["youtube"] = {"id": vid_id, "url": url}
                    print(f"    ✅ YouTube Shorts Published: {url}")
                    if thumbnail_path and Path(thumbnail_path).exists():
                        try:
                            yt.thumbnails().set(
                                videoId=vid_id,
                                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")
                            ).execute()
                            print(f"    🖼️ YouTube Custom Thumbnail Set: {Path(thumbnail_path).name}")
                        except Exception as te:
                            print(f"    ⚠️ YouTube thumbnail note: {te}")
                else:
                    print("    ⚠️ YouTube token not found. Skipping YT.")
                    self.last_errors["youtube"] = "YouTube token not found"
            except Exception as e:
                print(f"    ✗ YouTube upload failed: {e}")
                self.last_errors["youtube"] = _err_text(e)
                # If the API says the quota is gone, no later upload can work today.
                if youtube_quota.note_failure(str(e)):
                    print("    ⛔ YouTube quota is used up for today (Pacific time).")
        else:
            print("  ⏭️ YouTube skipped per platform setting.")

        # 2. Facebook Reels
        if platforms.get("facebook", True):
            print(f"\n  📤 [2/3] Uploading to Facebook Reels...")
            try:
                # Get Page access token
                page_r = requests.get(
                    f"https://graph.facebook.com/v21.0/{self.fb_page_id}",
                    params={"access_token": self.meta_token, "fields": "access_token"}
                ).json()
                page_token = page_r.get("access_token", self.meta_token)

                # Start upload
                init_r = requests.post(
                    f"https://graph.facebook.com/v21.0/{self.fb_page_id}/video_reels",
                    data={"upload_phase": "start", "access_token": page_token}, timeout=30
                ).json()
                vid_id = init_r.get("video_id")
                upload_url = init_r.get("upload_url")

                if upload_url:
                    with open(upload_video_path, "rb") as f:
                        requests.post(
                            upload_url, data=f,
                            headers={"Authorization": f"OAuth {page_token}", "offset": "0", "file_size": str(upload_video_path.stat().st_size), "Content-Type": "video/mp4"},
                            timeout=180
                        )
                    time.sleep(5)
                    pub_r = requests.post(
                        f"https://graph.facebook.com/v21.0/{self.fb_page_id}/video_reels",
                        data={
                            "upload_phase": "finish",
                            "video_id": vid_id,
                            "video_state": "PUBLISHED",
                            "title": (fb_title or title)[:80],
                            "description": fb_desc_final,
                            "access_token": page_token
                        }, timeout=30
                    ).json()
                    if pub_r.get("success"):
                        results["facebook"] = {"id": vid_id, "url": f"https://facebook.com/watch/?v={vid_id}"}
                        print(f"    ✅ Facebook Reel Published: {results['facebook']['url']}")
                    else:
                        print(f"    ✗ FB publish finish failed: {pub_r}")
                        self.last_errors["facebook"] = _err_text(pub_r)
                else:
                    print(f"    ✗ FB init failed: {init_r}")
                    self.last_errors["facebook"] = _err_text(init_r)
            except Exception as e:
                print(f"    ✗ Facebook upload failed: {e}")
                self.last_errors["facebook"] = _err_text(e)
        else:
            print("  ⏭️ Facebook skipped per platform setting.")

        # 3. Instagram Reels
        if platforms.get("instagram", True):
            print(f"\n  📤 [3/3] Uploading to Instagram Reels...")
            try:
                ig = self._publish_instagram_reel(
                    Path(upload_video_path), ig_cap_final, thumb_offset_ms)
                if ig:
                    results["instagram"] = ig
                    print(f"    ✅ Instagram Reel Published: ID {ig['id']}")
            except Exception as e:
                print(f"    ✗ Instagram upload failed: {e}")
                self.last_errors["instagram"] = _err_text(e)
        else:
            print("  ⏭️ Instagram skipped per platform setting.")

        # First comment: free engagement on every upload. YouTube comments are
        # off on made-for-kids videos, so tinytunes skips YouTube only. The item's
        # record (`first_comment`) stops a retry from posting it twice.
        self.last_comment_state = self._first_comments_safe(
            results, made_for_kids, channel_id, pinned_comment, first_comment)

        # 4. Telegram Channel
        if platforms.get("telegram", True):
            print(f"\n  📤 [4/4] Uploading to Telegram...")
            try:
                if self.telegram_bot_token and self.telegram_chat_id:
                    yt_link = (results.get("youtube") or {}).get("url", "")
                    fb_link = (results.get("facebook") or {}).get("url", "")
                    
                    tg_caption_lines = [
                        f"🎬 <b>{title}</b>\n",
                        f"{description.splitlines()[0] if description else ''}\n",
                    ]
                    if yt_link:
                        tg_caption_lines.append(f"▶️ <a href='{yt_link}'>Watch on YouTube Shorts</a>")
                    if fb_link:
                        tg_caption_lines.append(f"📘 <a href='{fb_link}'>Watch on Facebook Reels</a>")
                    
                    # Keywords and tags
                    tag_str = " ".join([f"#{t.replace(' ', '')}" for t in (tags or [])[:6]])
                    tg_caption_lines.append(f"\n<b>Tags:</b> {tag_str}")
                    tg_caption = "\n".join(tg_caption_lines)[:1024]

                    with open(video_path, "rb") as f:
                        r_tg = requests.post(
                            f"https://api.telegram.org/bot{self.telegram_bot_token}/sendVideo",
                            data={
                                "chat_id": self.telegram_chat_id,
                                "caption": tg_caption,
                                "parse_mode": "HTML",
                                "supports_streaming": "true"
                            },
                            files={"video": (video_path.name, f, "video/mp4")},
                            timeout=180
                        ).json()
                    
                    if r_tg.get("ok"):
                        msg_id = r_tg["result"]["message_id"]
                        results["telegram"] = {"message_id": msg_id}
                        print(f"    ✅ Telegram Video Delivered! Message ID: {msg_id}")
                    else:
                        print(f"    ✗ Telegram send failed: {r_tg}")
                        self.last_errors["telegram"] = _err_text(r_tg)
                else:
                    print("    ⚠️ Telegram credentials missing. Skipping Telegram.")
                    self.last_errors["telegram"] = "Telegram credentials missing"
            except Exception as e:
                print(f"    ✗ Telegram upload error: {e}")
                self.last_errors["telegram"] = _err_text(e)
        else:
            print("  ⏭️ Telegram skipped per platform setting.")

        # Check for any failed platforms and alert user on Telegram with all required manual posting details
        active_target_platforms = [p for p in ["youtube", "facebook", "instagram"] if platforms.get(p, True)]
        failed_platforms = [p for p in active_target_platforms if not results.get(p)]
        if failed_platforms and self.telegram_bot_token and self.telegram_chat_id:
            self._send_manual_posting_alert(video_path, title, description, tags, failed_platforms, results)

        # Save to database
        self._record_publication(video_path.name, title, results)

        # Clean up temporary t=0.0s baked cover copy (B16)
        if upload_video_path != video_path and upload_video_path.name.endswith("_3plat_cover.mp4"):
            import gc, time as _t
            gc.collect()
            _last_ue = None
            for _wait in (0.5, 1.5, 3.0):
                try:
                    upload_video_path.unlink(missing_ok=True)
                    _last_ue = None
                    break
                except Exception as _ue:
                    _last_ue = _ue
                    _t.sleep(_wait)
            if _last_ue is not None:
                print(f"    ⚠️ Temp cover cleanup warning ({upload_video_path.name}): {_last_ue}")

        # One record for the reliability layer: one job per platform, so a
        # Facebook success stays a success when Instagram fails. Never raises.
        try:
            from reliability import gate as reliability_gate
            reliability_gate.record_publish(
                channel=channel_id, results=results,
                errors=getattr(self, "last_errors", None), platforms=platforms,
                video_path=video_path)
        except Exception as _re:
            print(f"    ⚠️ reliability record skipped: {str(_re)[:100]}")
        return results

    # ------------------------------------------------------------------
    # Instagram Reels: container upload with recovery
    # ------------------------------------------------------------------
    # A container that never encodes answers 9007 ("Media ID is not
    # available") on every publish call. Waiting longer does not fix it:
    # only a fresh container does. Each step has a time budget, and the
    # whole step has a total budget, so a stuck upload cannot hang a run.

    def _ig_seconds(self, name, default):
        """Read a seconds budget from .env, else the default."""
        raw = (getattr(self, "env", {}) or {}).get(name) or os.environ.get(name, "")
        try:
            value = int(float(str(raw).strip()))
        except (TypeError, ValueError):
            return default
        return value if value > 0 else default

    @staticmethod
    def _ig_err(resp):
        """(code, subcode, short text) for a Graph error body."""
        err = (resp or {}).get("error") if isinstance(resp, dict) else None
        err = err if isinstance(err, dict) else {}
        return err.get("code"), err.get("error_subcode"), _err_text(resp)

    @staticmethod
    def _ig_not_ready(code, subcode, text):
        """True while Meta says the container is not ready yet."""
        return code == 9007 or subcode == 2207027 or "not ready" in str(text).lower()

    def _ig_account_problem(self) -> str:
        """A reason to stop before an Instagram upload, or '' when it is safe.

        Two checks, both read-only. A channel id that belongs to another channel
        is a hard stop: that post would land on the wrong account. A Page that
        links a different Instagram account is a warning only, because Meta can
        allow a creator account that the Page does not list.
        """
        if getattr(self, "_ig_problem", None) is not None:
            return self._ig_problem
        self._ig_problem = ""
        if not self.ig_account_id:
            self._ig_problem = (f"no INSTAGRAM_ACCOUNT_ID in "
                                f"{Path(getattr(self, 'env_file', '')).name or '.env'}")
            return self._ig_problem
        if self.channel_dir:
            for other in sorted((BASE_DIR / "channels").glob("*/.env")):
                name = other.parent.name
                if name == self.channel_dir or name.startswith("_"):
                    continue
                try:
                    lines = other.read_text(encoding="utf-8").splitlines()
                except OSError:
                    continue
                ids = [ln.split("=", 1)[1].strip().strip('"').strip("'")
                       for ln in lines
                       if ln.strip().startswith("INSTAGRAM_ACCOUNT_ID=")]
                if str(self.ig_account_id) in ids:
                    self._ig_problem = (f"Instagram account {self.ig_account_id} "
                                        f"belongs to channel {name}, not {self.channel_dir}")
                    return self._ig_problem
        if not (self.fb_page_id and self.meta_token):
            return ""
        try:
            page = requests.get(
                f"https://graph.facebook.com/v21.0/{self.fb_page_id}",
                params={"fields": "instagram_business_account",
                        "access_token": self.meta_token}, timeout=20
            ).json()
        except Exception as e:
            print(f"    ⚠️ Instagram account check skipped (no answer): {str(e)[:80]}")
            return ""
        linked = str(((page.get("instagram_business_account") or {}).get("id")) or "")
        if linked and linked != str(self.ig_account_id):
            print(f"    ⚠️ Page {self.fb_page_id} links Instagram {linked}, "
                  f"not {self.ig_account_id}; publishing to the configured id")
        elif page.get("error"):
            print(f"    ⚠️ Instagram account check skipped: {_err_text(page)[:100]}")
        return ""

    def _ig_upload_container(self, video_path: Path, caption: str, thumb_offset_ms: int):
        """Start one container and put the file in it.

        Returns (container_id, None) when the file landed. Returns
        (container_id or None, reason) when this container is dead.
        """
        try:
            size = video_path.stat().st_size
        except OSError as e:
            return None, f"video file not readable: {e}"

        try:
            init_r = requests.post(
                f"https://graph.facebook.com/v21.0/{self.ig_account_id}/media",
                data={
                    "upload_type": "resumable",
                    "media_type": "REELS",
                    "caption": caption,
                    "thumb_offset": str(int(thumb_offset_ms)),
                    "share_to_feed": "true",
                    "access_token": self.meta_token
                }, timeout=30
            ).json()
        except Exception as e:
            return None, f"container start failed: {e}"

        cid = init_r.get("id")
        uri = init_r.get("uri")
        if not uri:
            return cid, _err_text(init_r) if init_r.get("error") else "container start gave no upload uri"

        # This upload used to be unchecked. When the file does not land, the
        # container never encodes and every publish call says 9007.
        try:
            with open(video_path, "rb") as f:
                up = requests.post(
                    uri, data=f,
                    headers={"Authorization": f"OAuth {self.meta_token}", "offset": "0",
                             "file_size": str(size), "Content-Type": "video/mp4"},
                    timeout=600
                )
        except Exception as e:
            return cid, f"file upload failed: {e}"

        if up.status_code != 200:
            detail = _ig_detail(up, up.status_code)
            _log_ig_error(self.channel_dir, detail)
            return cid, detail[:240]
        body = {}
        try:
            body = up.json() or {}
        except Exception:
            pass
        if isinstance(body, dict) and body.get("success") is False:
            detail = f"file upload refused: {_ig_detail(up, up.status_code)}"
            _log_ig_error(self.channel_dir, detail)
            return cid, detail[:240]
        print(f"    ✅ Instagram container {cid}: file uploaded ({size / 1e6:.1f} MB)")
        return cid, None

    def _ig_wait_ready(self, cid: str, deadline: float):
        """Poll status_code until FINISHED. Returns (ok, reason)."""
        started = time.time()
        poll = 3
        last = None
        while time.time() < deadline:
            time.sleep(max(1, min(poll, deadline - time.time())))
            try:
                st = requests.get(
                    f"https://graph.facebook.com/v21.0/{cid}",
                    params={"fields": "status_code,status", "access_token": self.meta_token},
                    timeout=30
                ).json()
            except Exception as e:
                print(f"    ⚠️ Instagram status check failed: {e}")
                continue
            code = st.get("status_code")
            if code != last:
                print(f"    ⏳ Instagram container {cid}: {code or _err_text(st)}"
                      f" after {int(time.time() - started)}s")
                last = code
            if code == "FINISHED":
                return True, ""
            if code == "ERROR":
                return False, _err_text(st) or "processing error"
            poll = min(poll * 2, 15)
        return False, f"not encoded after {int(time.time() - started)}s"

    def _ig_publish(self, cid: str, deadline: float):
        """Ask media_publish for an id.

        Returns (post_id, reason, safe_to_rebuild). Only a clean "not ready"
        answer allows a rebuild, because a lost answer may have published.
        """
        wait = 2
        reason = "no answer"
        while True:
            try:
                pub_r = requests.post(
                    f"https://graph.facebook.com/v21.0/{self.ig_account_id}/media_publish",
                    data={"creation_id": cid, "access_token": self.meta_token}, timeout=30
                ).json()
            except Exception as e:
                # A lost answer may still have published, so a new container
                # could post the Reel twice. Stop instead.
                return None, f"publish call failed: {e}", False
            post_id = pub_r.get("id")
            if post_id:
                return post_id, "", False
            code, subcode, text = self._ig_err(pub_r)
            reason = text or str(pub_r)
            if not self._ig_not_ready(code, subcode, text):
                return None, reason, False
            if time.time() + wait >= deadline:
                return None, reason, True
            print(f"    ⏳ Instagram container {cid} not ready ({code}), retry in {wait}s")
            time.sleep(wait)
            wait = min(wait * 2, 20)

    def _publish_instagram_reel(self, video_path: Path, caption: str, thumb_offset_ms: int):
        """Upload and publish one Reel, with a fresh container after a stuck one.

        Returns {"id": post_id} on success. On failure returns None and sets
        last_errors["instagram"]. A new container is built only after a clean
        9007 answer, so a Reel that already published is never posted twice.
        """
        if not hasattr(self, "last_errors") or self.last_errors is None:
            self.last_errors = {}
        problem = self._ig_account_problem()
        if problem:
            self.last_errors["instagram"] = problem
            print(f"    ✗ Instagram Reel stopped before upload: {problem}")
            return None

        total = self._ig_seconds("IG_TOTAL_BUDGET", 900)
        ready_budget = self._ig_seconds("IG_READY_BUDGET", 300)
        publish_budget = self._ig_seconds("IG_PUBLISH_BUDGET", 150)
        tries = max(1, min(self._ig_seconds("IG_CONTAINERS", 2), 3))
        deadline = time.time() + total
        reason = "not started"

        for attempt in range(1, tries + 1):
            if time.time() >= deadline:
                reason = f"time budget of {total}s used up"
                break
            cid, bad = self._ig_upload_container(video_path, caption, thumb_offset_ms)
            if not cid:
                reason = bad or "container start failed"
                print(f"    ⚠️ Instagram attempt {attempt}/{tries}: {reason}")
                continue
            if not bad:
                ok, why = self._ig_wait_ready(cid, min(time.time() + ready_budget, deadline))
                if not ok:
                    bad = why
            if bad:
                reason = bad
                print(f"    ⚠️ Instagram container {cid} is dead: {bad}")
            else:
                post_id, why, rebuild = self._ig_publish(
                    cid, min(time.time() + publish_budget, deadline))
                if post_id:
                    return {"id": post_id}
                reason = why
                print(f"    ⚠️ Instagram publish failed: {why}")
                if not rebuild:
                    break
            if attempt < tries and time.time() < deadline:
                print(f"    🔁 Instagram: fresh container {attempt + 1}/{tries}")

        self.last_errors["instagram"] = reason
        print(f"    ✗ Instagram Reel not published: {reason}")
        return None

    def publish_photo(self, photo_path: Path, caption: str, tags: list = None, platforms: dict = None,
                      channel_id: str = None) -> dict:
        self._load_env()
        photo_path = Path(photo_path)
        results = {"facebook": None, "instagram": None, "telegram": None}
        self.last_errors = {}
        if platforms is None:
            platforms = {"facebook": True, "instagram": True, "telegram": True}

        explicit_channel = bool(channel_id)
        env_str = str(getattr(self, "env_file", "")).lower()
        channel_id = channel_id or (
            "sharper_daily" if "sharper_daily" in env_str else
            ("gta6_central" if "gta6" in env_str else
            ("mansi_wanders" if "mansi" in env_str else "tinytunes"))
        )
        if channel_id not in ("tinytunes", "sharper_daily", "gta6_central", "mansi_wanders"):
            raise ValueError(f"Unknown channel_id {channel_id!r}")
        # Fail closed for Meta when this run names no channel.
        if (platforms.get("facebook") or platforms.get("instagram")) and not self.channel_dir and not explicit_channel:
            print("    ⛔ Meta photo publish refused: no channel folder and no channel_id.")
            platforms = dict(platforms, facebook=False, instagram=False)
            self.last_errors["facebook"] = "no channel"
            self.last_errors["instagram"] = "no channel"
        if platforms.get("facebook") or platforms.get("instagram"):
            from preflight import require_meta
            require_meta(channel_id, where="publish photo")

        print(f"\n🖼️ PUBLISHING PHOTO: {photo_path.name}")
        tag_str = " ".join([f"#{t.replace(' ', '')}" for t in (tags or [])])
        full_caption = f"{caption}\n\n{tag_str}".strip()

        # 1. Facebook Photo
        if platforms.get("facebook", True):
            print(f"  📤 [1/3] Uploading Photo to Facebook...")
            try:
                page_r = requests.get(
                    f"https://graph.facebook.com/v21.0/{self.fb_page_id}",
                    params={"access_token": self.meta_token, "fields": "access_token"}
                ).json()
                page_token = page_r.get("access_token", self.meta_token)

                url = f"https://graph.facebook.com/v21.0/{self.fb_page_id}/photos"
                with open(photo_path, "rb") as f:
                    r = requests.post(url, data={"caption": full_caption, "access_token": page_token}, files={"source": f}, timeout=60)
                res = r.json()
                if "id" in res:
                    results["facebook"] = {"id": res["id"], "url": f"https://facebook.com/{res['id']}"}
                    print(f"    ✅ Facebook Photo Published! ID: {res['id']}")
                else:
                    print(f"    ✗ Facebook Photo failed: {res}")
                    self.last_errors["facebook"] = _err_text(res)
            except Exception as e:
                print(f"    ✗ Facebook Photo error: {e}")
                self.last_errors["facebook"] = _err_text(e)

        # 2. Telegram Photo
        if platforms.get("telegram", True):
            print(f"  📤 [2/3] Uploading Photo to Telegram...")
            try:
                if self.telegram_bot_token and self.telegram_chat_id:
                    with open(photo_path, "rb") as f:
                        r_tg = requests.post(
                            f"https://api.telegram.org/bot{self.telegram_bot_token}/sendPhoto",
                            data={
                                "chat_id": self.telegram_chat_id,
                                "caption": full_caption[:1024]
                            },
                            files={"photo": (photo_path.name, f, "image/jpeg")},
                            timeout=60
                        ).json()
                    if r_tg.get("ok"):
                        msg_id = r_tg["result"]["message_id"]
                        results["telegram"] = {"message_id": msg_id}
                        print(f"    ✅ Telegram Photo Delivered! Message ID: {msg_id}")
                    else:
                        print(f"    ✗ Telegram send failed: {r_tg}")
                        self.last_errors["telegram"] = _err_text(r_tg)
                else:
                    print("    ⚠️ Telegram credentials missing.")
                    self.last_errors["telegram"] = "Telegram credentials missing"
            except Exception as e:
                print(f"    ✗ Telegram Photo error: {e}")
                self.last_errors["telegram"] = _err_text(e)

        # 3. Instagram
        if platforms.get("instagram", True):
            print(f"  📤 [3/3] Note: Instagram photo upload via API requires hosted public URL or browser upload.")
            self.last_errors["instagram"] = "photo upload needs a public URL"

        # Save to database
        self._record_publication(photo_path.name, caption[:50], results)
        try:
            from reliability import gate as reliability_gate
            reliability_gate.record_publish(
                channel=channel_id, results=results,
                errors=getattr(self, "last_errors", None), platforms=platforms,
                video_path=photo_path)
        except Exception as _re:
            print(f"    ⚠️ reliability record skipped: {str(_re)[:100]}")
        return results

    def _first_comments_safe(self, results: dict, made_for_kids: bool,
                             channel_id: str, text: str = None,
                             done: dict = None) -> dict:
        """Run the comment step. A failure here must never change the publish result.

        The uploads are already live when this runs. An exception would make the
        caller record every platform as failed, so a retry could upload the same
        video again. Returns {} on any error.
        """
        try:
            return self._post_first_comments(results, made_for_kids, channel_id,
                                             text, done)
        except Exception as e:
            print(f"    ⚠️ First comment skipped: {str(e)[:120]}")
            return {}

    def _post_first_comments(self, results: dict, made_for_kids: bool,
                             channel_id: str, text: str = None,
                             done: dict = None) -> dict:
        """Post one comment on each new upload. Never raises, never stops a run.

        A YouTube comment costs 50 quota units; a Meta comment costs nothing.
        The comment gives viewers a place to answer, which is the engagement the
        ranking systems count.

        A retried or PARTIAL publish must not post the same comment twice, so the
        caller passes the record it keeps on the queue item (`done`). A comment is
        skipped only when it already sits on the same upload id: a re-upload gets a
        new id, and that video needs its own comment.

        Returns {platform: {"post_id", "comment_id", "at"}} for what went out now.
        """
        state: dict = {}
        try:
            from growth_optimizer import cta_for
        except Exception:
            def cta_for(_c, _k, default=""):
                return default

        recorded = done if isinstance(done, dict) else {}
        yt_text = text or cta_for(channel_id, "first_comment")
        # A stored solution must not go live with the video: it removes the reason
        # to answer the puzzle. Fall back to the neutral question.
        if "solution" in (yt_text or "").lower():
            yt_text = cta_for(channel_id, "first_comment")
        meta_text = yt_text or cta_for(channel_id, "instagram")

        def already(platform: str, post_id: str) -> bool:
            return ((recorded.get(platform) or {}).get("post_id") or "") == post_id

        yt = results.get("youtube") or {}
        if yt.get("id") and made_for_kids:
            print("    💬 YouTube comment skipped: comments are off on made-for-kids videos")
        elif yt.get("id") and yt_text:
            if already("youtube", yt["id"]):
                print("    💬 YouTube comment skipped: already posted on this video")
            else:
                try:
                    svc = self.get_youtube_service()
                    if svc:
                        resp = svc.commentThreads().insert(
                            part="snippet",
                            body={"snippet": {
                                "videoId": yt["id"],
                                "topLevelComment": {"snippet": {"textOriginal": yt_text[:9000]}},
                            }},
                        ).execute()
                        state["youtube"] = {"post_id": yt["id"],
                                            "comment_id": (resp or {}).get("id", ""),
                                            "at": _stamp()}
                        print("    💬 YouTube first comment posted")
                        try:   # a comment costs 50 units of the same budget
                            youtube_quota.note_spend("first_comment", 50)
                        except Exception:
                            pass
                except Exception as e:
                    print(f"    ⚠️ YouTube comment note: {str(e)[:120]}")

        fb = results.get("facebook") or {}
        if fb.get("id") and meta_text:
            if already("facebook", fb["id"]):
                print("    💬 Facebook comment skipped: already posted on this Reel")
            else:
                try:
                    page_r = requests.get(
                        f"https://graph.facebook.com/v21.0/{self.fb_page_id}",
                        params={"access_token": self.meta_token, "fields": "access_token"},
                        timeout=20,
                    ).json()
                    page_token = page_r.get("access_token", self.meta_token)
                    r = requests.post(
                        f"https://graph.facebook.com/v21.0/{fb['id']}/comments",
                        data={"message": meta_text[:500], "access_token": page_token},
                        timeout=30,
                    ).json()
                    if r.get("id"):
                        state["facebook"] = {"post_id": fb["id"], "comment_id": r["id"],
                                             "at": _stamp()}
                        print("    💬 Facebook first comment posted")
                    else:
                        print(f"    ⚠️ Facebook comment note: {str(r)[:120]}")
                except Exception as e:
                    print(f"    ⚠️ Facebook comment note: {str(e)[:120]}")

        ig = results.get("instagram") or {}
        if ig.get("id") and meta_text:
            if already("instagram", ig["id"]):
                print("    💬 Instagram comment skipped: already posted on this Reel")
            else:
                try:
                    r = requests.post(
                        f"https://graph.facebook.com/v21.0/{ig['id']}/comments",
                        data={"message": meta_text[:500], "access_token": self.meta_token},
                        timeout=30,
                    ).json()
                    if r.get("id"):
                        state["instagram"] = {"post_id": ig["id"], "comment_id": r["id"],
                                              "at": _stamp()}
                        print("    💬 Instagram first comment posted")
                    else:
                        print(f"    ⚠️ Instagram comment note: {str(r)[:120]}")
                except Exception as e:
                    print(f"    ⚠️ Instagram comment note: {str(e)[:120]}")

        return state

    def _send_manual_posting_alert(self, video_path: Path, title: str, description: str, tags: list, failed_platforms: list, results: dict):
        """
        Sends an alert on Telegram containing all details (title, description, tags, video file path)
        so the user can post manually if any platform failed (e.g. token expired, network error).
        """
        print(f"\n  ⚠️ Sending manual posting alert to Telegram for failed platform(s): {', '.join(failed_platforms)}...")
        try:
            plat_names = ", ".join([p.upper() for p in failed_platforms])
            tag_str = " ".join([f"#{t.replace(' ', '')}" for t in tags])
            
            alert_text = (
                f"🚨 <b>MANUAL POSTING REQUIRED FOR: {plat_names}</b>\n\n"
                f"The automated pipeline couldn't complete upload to {plat_names}. Here are all the details to post it yourself:\n\n"
                f"📌 <b>Title:</b>\n<code>{title}</code>\n\n"
                f"📝 <b>Description / Caption:</b>\n<code>{description}</code>\n\n"
                f"🏷️ <b>Tags & Keywords:</b>\n<code>{', '.join(tags)}</code>\n\n"
                f"🔑 <b>Hashtags:</b>\n<code>{tag_str}</code>\n\n"
                f"📁 <b>Video File Location:</b>\n<code>{video_path.as_posix()}</code>\n\n"
                f"💡 <i>Tip: The master MP4 file was also sent above directly in this chat!</i>"
            )
            
            requests.post(
                f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage",
                data={
                    "chat_id": self.telegram_chat_id,
                    "text": alert_text,
                    "parse_mode": "HTML"
                },
                timeout=30
            )
            print("  ✅ Manual posting instructions sent to Telegram successfully!")
        except Exception as e:
            print(f"  ✗ Failed to send manual posting alert: {e}")

    def _record_publication(self, filename: str, title: str, results: dict):
        db = []
        if DB_FILE.exists():
            try:
                db = json.loads(DB_FILE.read_text(encoding="utf-8"))
            except Exception:
                db = []
        from datetime import datetime, timezone
        db.append({
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "file": filename,
            "title": title,
            "results": results
        })
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, indent=2)

    # =========================================================================
    # MASTER RUNNER FOR A SINGLE COMPLETE TOPIC
    # =========================================================================
    def produce_and_publish_topic(self, topic: dict) -> Path:
        slug = topic["slug"]
        print(f"\n{'='*70}")
        print(f"🎬 AUTONOMOUS PIPELINE: {topic['title'].upper()}")
        print(f"{'='*70}")

        # 1. Images
        print("\n[Phase 1] Generating 4 3D Pixar Scene Visuals...")
        scene_images = []
        for i, sc in enumerate(topic["scenes"]):
            img_path = CACHE_IMG_DIR / f"{slug}_scene{i+1}.jpg"
            self.generate_scene_image(sc["prompt"], img_path)
            scene_images.append(img_path)

        # 2. Song
        print("\n[Phase 2] Generating Melodic AI Sung Song...")
        raw_song_mp3 = TEMP_DIR / f"{slug}_sung_raw.mp3"
        self.generate_ai_song(topic["song_lyrics"], raw_song_mp3)

        # Get duration
        dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(raw_song_mp3)]
        dur_out = subprocess.run(dur_cmd, capture_output=True, text=True).stdout.strip()
        song_duration = float(dur_out) if dur_out else 30.0
        print(f"    Song Duration: {song_duration:.2f}s")

        # 3. Master Audio
        print("\n[Phase 3] Studio Mastering (-17.8 LUFS)...")
        mastered_aac = TEMP_DIR / f"{slug}_mastered.aac"
        self.master_audio(raw_song_mp3, mastered_aac, song_duration)

        # 4. Parallax (Beat-Synchronized Scene Durations)
        print("\n[Phase 4] 2.5D Parallax Motion Video (Beat-Synchronized)...")
        n_scenes = len(scene_images)
        if "scene_durations" in topic and len(topic["scene_durations"]) == n_scenes:
            durations = topic["scene_durations"]
            print(f"    ✓ Using explicit beat-synced durations: {durations}")
        elif song_duration >= 25.0 and n_scenes == 4:
            # Match musical verse cadence: Verse 1 (~5.5s), Verse 2 (~6.0s), Verse 3 (~6.0s), Verse 4 + Grand Chorus (~13.3s)
            d1 = 5.5
            d2 = 6.0
            d3 = 6.0
            d4 = max(6.0, round(song_duration - (d1 + d2 + d3), 2))
            durations = [d1, d2, d3, d4]
            print(f"    ✓ Applied intelligent verse beat alignment: {durations} (Total: {sum(durations):.2f}s)")
        else:
            per_dur = song_duration / n_scenes
            durations = [per_dur] * (n_scenes - 1) + [song_duration - per_dur * (n_scenes - 1)]

        raw_video = self.render_parallax_video(scene_images, durations, slug)

        # 5. Subtitles (Directly Synced with Scene & Vocal Changes)
        print("\n[Phase 5] Safe-Zone Subtitle Layout & Word-by-Word Karaoke...")
        ass_path = TEMP_DIR / f"{slug}_safe_zone.ass"
        lyric_events = topic.get("lyric_events", [])
        if not lyric_events:
            t = 0.5
            for i, sc in enumerate(topic["scenes"]):
                dur = durations[i]
                verse_text = sc["text"]
                words = verse_text.split()
                half = len(words) // 2
                
                # Part 1 of verse
                w1 = " ".join(words[:half]) if half > 0 else verse_text
                w2 = " ".join(words[half:]) if half > 0 else ""
                
                part1_dur = min(dur * 0.45, 2.5)
                lyric_events.append((t, t + part1_dur, w1, len(w1.split()) - 1))
                if w2:
                    part2_dur = min(dur - part1_dur - 0.2, 3.0)
                    lyric_events.append((t + part1_dur, t + part1_dur + part2_dur, w2, len(w2.split()) - 1))
                t += dur

            # Chorus outro lines
            if song_duration > t + 2.0:
                chorus_start = t + 0.3
                c_dur = (song_duration - chorus_start) / 2
                lyric_events.append((chorus_start, chorus_start + c_dur, "SING ALONG WITH US!", 2))
                lyric_events.append((chorus_start + c_dur, song_duration - 0.5, "TINY TUNES WORLD!", 1))

        self.generate_safe_zone_subtitles(topic["hook"], lyric_events, ass_path, letter=topic.get("letter"))

        # 6. Encode
        print("\n[Phase 6] Final Branded Master Encode...")
        out_master = OUTPUT_DIR / f"{slug}_safe_zone_master.mp4"
        self.encode_master(raw_video, mastered_aac, ass_path, out_master, song_duration)

        # 7. Auto-Publish
        print("\n[Phase 7] Multi-Platform Auto-Publishing...")
        self.publish_video(
            out_master,
            topic["yt_title"],
            topic["description"],
            topic["tags"]
        )

        print(f"\n🎉 TOPIC {topic['title'].upper()} COMPLETE & PUBLISHED!\n")
        return out_master


if __name__ == "__main__":
    pipeline = KidsShortsPipeline()
    print("KidsShortsPipeline initialized successfully!")
