import os
from google import genai
from dotenv import load_dotenv

load_dotenv(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\.env")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

for m in client.models.list():
    if "flash" in m.name or "pro" in m.name:
        print(m.name)
