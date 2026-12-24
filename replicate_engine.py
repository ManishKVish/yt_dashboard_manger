"""
Tiny Tunes World - Replicate AI Video Engine
Ultra-budget Image-to-Video generation using Replicate's Cloud GPU models
(Stable Video Diffusion) for ~$0.004 per clip.
Includes disk caching and seamless ping-pong looping for exact scene duration.
"""

import os
import sys
import time
import hashlib
import subprocess
import urllib.request
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache" / "replicate_svd"
TEMP_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env", override=True)

def is_replicate_configured() -> bool:
    token = os.getenv("REPLICATE_API_TOKEN", "").strip()
    return bool(token and token.startswith("r8_"))

def get_image_hash(image_path: str) -> str:
    """Compute MD5 hash of image file for caching."""
    hasher = hashlib.md5()
    with open(image_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def animate_image_with_replicate(
    image_path: str,
    output_path: str = None,
    target_duration: float = None,
    motion_bucket_id: int = 25,  # Lower motion prevents facial smearing and melting
    fps: int = 10,
    target_width: int = 1080,
    target_height: int = 1920
) -> str:
    """
    Convert a 3D Pixar image into a fluid AI animated video clip
    using Replicate's Stable Video Diffusion (~$0.004 per video).
    Caches raw video and loops to target_duration if specified.
    """
    token = os.getenv("REPLICATE_API_TOKEN", "").strip()
    if not token:
        raise ValueError("REPLICATE_API_TOKEN is not set in .env")

    img_hash = get_image_hash(image_path)
    cached_raw = CACHE_DIR / f"raw_svd_{img_hash}.mp4"

    if cached_raw.exists() and cached_raw.stat().st_size > 50000:
        print(f"[+] Reusing cached Replicate clip for {Path(image_path).name} (Hash: {img_hash[:8]})")
        raw_clip_path = str(cached_raw)
    else:
        import replicate
        print(f"[*] Submitting {Path(image_path).name} to Replicate Cloud GPU...")
        client = replicate.Client(api_token=token)
        model = client.models.get("stability-ai/stable-video-diffusion")
        latest_version = model.latest_version.id

        with open(image_path, "rb") as img_file:
            prediction = client.predictions.create(
                version=latest_version,
                input={
                    "input_image": img_file,
                    "video_length": "25_frames_with_svd_xt",
                    "sizing_strategy": "maintain_aspect_ratio",
                    "motion_bucket_id": motion_bucket_id,
                    "fps": fps
                }
            )

        print(f"[*] Prediction ID: {prediction.id}. Waiting for Cloud GPU (~30s)...")
        for _ in range(60):
            time.sleep(3)
            prediction.reload()
            if prediction.status == "succeeded":
                break
            elif prediction.status in ("failed", "canceled"):
                raise RuntimeError(f"Replicate prediction failed: {prediction.error}")

        if prediction.status != "succeeded":
            raise TimeoutError("Replicate prediction timed out after 3 minutes")

        output_url = prediction.output.url if hasattr(prediction.output, "url") else str(prediction.output)
        print(f"[+] Replicate generation succeeded! Downloading: {output_url}")
        urllib.request.urlretrieve(output_url, str(cached_raw))
        raw_clip_path = str(cached_raw)

    if not output_path:
        output_path = str(TEMP_DIR / f"ai_scene_{img_hash[:8]}_{int(time.time())}.mp4")

    # Step 1: Upscale raw SVD to 1080x1920 30FPS with lanczos filter
    upscaled_tmp = str(TEMP_DIR / f"upscaled_{img_hash[:8]}_{os.urandom(2).hex()}.mp4")
    cmd_scale = [
        "ffmpeg", "-y",
        "-i", raw_clip_path,
        "-vf", f"scale={target_width}:{target_height}:flags=lanczos,fps=30",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast",
        upscaled_tmp
    ]
    subprocess.run(cmd_scale, capture_output=True, check=True)

    # Step 2: Loop / trim to target_duration if specified
    if target_duration and target_duration > 0:
        # Get raw duration
        probe_cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", upscaled_tmp
        ]
        res = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
        clip_dur = float(res.stdout.strip())

        if clip_dur < target_duration:
            # Seamless pingpong loop (forward + reverse) extended to target_duration
            cmd_loop = [
                "ffmpeg", "-y",
                "-i", upscaled_tmp,
                "-filter_complex",
                f"[0:v]reverse[r];[0:v][r]concat=n=2:v=1[loop];[loop]loop=loop=-1:size=500:start=0,trim=duration={target_duration:.2f},fps=30[vout]",
                "-map", "[vout]",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast",
                str(output_path)
            ]
            subprocess.run(cmd_loop, capture_output=True, check=True)
            try:
                os.remove(upscaled_tmp)
            except Exception:
                pass
        else:
            # Trim to exact duration
            cmd_trim = [
                "ffmpeg", "-y",
                "-i", upscaled_tmp,
                "-t", f"{target_duration:.2f}",
                "-c", "copy",
                str(output_path)
            ]
            subprocess.run(cmd_trim, capture_output=True, check=True)
            try:
                os.remove(upscaled_tmp)
            except Exception:
                pass
    else:
        # Just use upscaled file
        if os.path.exists(output_path):
            os.remove(output_path)
        os.rename(upscaled_tmp, output_path)

    print(f"✅ AI Scene Video Ready: {output_path} ({os.path.getsize(output_path)/(1024*1024):.2f} MB)")
    return output_path

if __name__ == "__main__":
    configured = is_replicate_configured()
    print("Replicate configured:", configured)
