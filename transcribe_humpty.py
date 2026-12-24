import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

audio_file = BASE_DIR / "temp" / "humpty_mastered_audio.aac"

print("Uploading audio to Gemini...")
uploaded = client.files.upload(file=str(audio_file))

prompt = (
    "Provide a detailed timestamped transcription of this audio song. "
    "For every sung line or phrase, give the exact start timestamp [MM:SS.SS] and end timestamp [MM:SS.SS], "
    "and the exact words sung. Format as a clean list."
)

response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=[uploaded, prompt]
)
print("Transcription result:")
print(response.text)
