import os
from google import genai
from dotenv import load_dotenv

load_dotenv(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\.env")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

for m in ["gemini-2.0-flash", "gemini-2.0-flash-exp", "gemini-1.5-flash"]:
    try:
        r = client.models.generate_content(model=m, contents="hello")
        print(f"Model {m}: SUCCESS")
        break
    except Exception as e:
        print(f"Model {m}: {e}")
