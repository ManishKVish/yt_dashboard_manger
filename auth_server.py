import os
import sys
import json
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from google_auth_oauthlib.flow import InstalledAppFlow

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
CLIENT_SECRET_FILE = BASE_DIR / "client_secret.json"
TOKEN_FILE = BASE_DIR / "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

flow = InstalledAppFlow.from_client_secrets_file(
    str(CLIENT_SECRET_FILE),
    SCOPES,
    redirect_uri="http://localhost:8080/"
)

auth_url, _ = flow.authorization_url(prompt='consent', access_type='offline')

# Save URL to file so it's easily read
url_file = BASE_DIR / "auth_url.txt"
with open(url_file, "w", encoding="utf-8") as f:
    f.write(auth_url)

print("=" * 70, flush=True)
print("AUTH_URL_START", flush=True)
print(auth_url, flush=True)
print("AUTH_URL_END", flush=True)
print("=" * 70, flush=True)

class OAuthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        query = urlparse(self.path).query
        params = parse_qs(query)
        if "code" in params:
            code = params["code"][0]
            try:
                flow.fetch_token(code=code)
                creds = flow.credentials
                with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                    f.write(creds.to_json())
                
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<h1>Success! Authentication complete.</h1><p>You can close this tab now. The video upload will now proceed.</p>")
                print("[+] Authorization successful! token.json written.", flush=True)
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(f"Error fetching token: {e}".encode())
                print(f"[-] Error fetching token: {e}", flush=True)
        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Missing authorization code.")
            print("[-] Missing code in callback.", flush=True)

server = HTTPServer(("localhost", 8080), OAuthHandler)
print("[*] Waiting for OAuth callback on http://localhost:8080/ ...", flush=True)

# Launch the default browser on the VPS
try:
    os.system(f'start "" "{auth_url}"')
except Exception as e:
    print(f"[-] Could not auto-launch browser: {e}", flush=True)

# Handle single callback request
server.handle_request()
server.server_close()
print("[*] OAuth server finished.", flush=True)
