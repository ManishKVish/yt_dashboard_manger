import os
import time
import urllib.request
from pathlib import Path
from dotenv import load_dotenv
import replicate

load_dotenv(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\.env")
token = os.getenv("REPLICATE_API_TOKEN", "")
client = replicate.Client(api_token=token)

pred_id = "451p4mfswnrmy0d1z9ksypw6sw"
dest = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\temp\minimax_humpty_hook.mp4")

print(f"Polling Minimax prediction {pred_id}...")
for attempt in range(25): # wait up to 4 minutes
    pred = client.predictions.get(pred_id)
    print(f"[{attempt+1}] Status: {pred.status}")
    if pred.status == "succeeded":
        out_url = pred.output
        print(f"✅ Succeeded! Downloading from: {out_url}")
        urllib.request.urlretrieve(out_url, str(dest))
        print(f"Downloaded: {dest} ({dest.stat().st_size} bytes)")
        break
    elif pred.status in ("failed", "canceled"):
        print(f"❌ Failed: {pred.error}")
        break
    time.sleep(10)
