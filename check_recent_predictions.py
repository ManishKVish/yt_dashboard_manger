import os
from pathlib import Path
from dotenv import load_dotenv
import replicate

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env")

client = replicate.Client(api_token=os.getenv("REPLICATE_API_TOKEN"))
preds = client.predictions.list()
for p in preds[:5]:
    print(f"ID: {p.id}, Model: {p.model}, Status: {p.status}, Created: {p.created_at}")
    if p.status == "succeeded":
        print(f"  Output: {p.output}")
