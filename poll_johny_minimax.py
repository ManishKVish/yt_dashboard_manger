import os
import time
import urllib.request
from pathlib import Path
from dotenv import load_dotenv
import replicate

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env")
token = os.getenv("REPLICATE_API_TOKEN", "")
client = replicate.Client(api_token=token)

pred_id = "whpab98v8hrmt0d1za5r3hmbxc"
dest = BASE_DIR / "temp" / "minimax_johny_hook.mp4"

print(f"Polling Minimax prediction {pred_id}...")
for attempt in range(30): # up to 5 mins
    pred = client.predictions.get(pred_id)
    print(f"[{attempt+1}] Status: {pred.status}")
    if pred.status == "succeeded":
        out = pred.output
        url = out[0] if isinstance(out, list) else str(out)
        print(f"✅ Succeeded! Downloading from: {url}")
        urllib.request.urlretrieve(url, str(dest))
        print(f"Downloaded: {dest} ({dest.stat().st_size} bytes)")
        break
    elif pred.status in ("failed", "canceled"):
        print(f"❌ Failed: {pred.error}")
        break
    time.sleep(10)
