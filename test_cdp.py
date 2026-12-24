import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

print("[*] Restarting Chrome with Remote Debugging enabled...")
subprocess.run(["taskkill", "/f", "/im", "chrome.exe"], capture_output=True)
time.sleep(2)

subprocess.Popen([
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "--remote-debugging-port=9222",
    "--profile-directory=Default",
    "http://localhost:5050"
])
time.sleep(4)

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://localhost:9222")
    print("✅ SUCCESS! Connected to Chrome over CDP!")
    cookies = browser.contexts[0].cookies(["https://www.youtube.com", "https://accounts.google.com"])
    print(f"✅ Extracted {len(cookies)} live cookies from user's Chrome session!")

    lines = ["# Netscape HTTP Cookie File\n"]
    for c in cookies:
        domain = c["domain"]
        sub = "TRUE" if domain.startswith(".") else "FALSE"
        path = c["path"]
        sec = "TRUE" if c["secure"] else "FALSE"
        exp = int(c["expires"]) if c.get("expires", 0) > 0 else 2147483647
        name = c["name"]
        val = c["value"]
        lines.append(f"{domain}\t{sub}\t{path}\t{sec}\t{exp}\t{name}\t{val}")

    out_file = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\cookies.txt")
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"✅ Auto-saved fresh cookies.txt ({len(cookies)} cookies)!")
