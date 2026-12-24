import os
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from google_auth_oauthlib.flow import InstalledAppFlow

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
CLIENT_SECRET_FILE = BASE_DIR / "client_secret.json"
TOKEN_FILE = BASE_DIR / "channels" / "sharper_daily" / "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

flow = InstalledAppFlow.from_client_secrets_file(
    str(CLIENT_SECRET_FILE),
    SCOPES,
    redirect_uri="http://localhost:8080/",
)

auth_url, expected_state = flow.authorization_url(prompt="consent", access_type="offline")
authorized = False

print("AUTH_URL_START", flush=True)
print(auth_url, flush=True)
print("AUTH_URL_END", flush=True)


class OAuthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global authorized
        query = urlparse(self.path).query
        params = parse_qs(query)
        if "code" not in params:
            self.send_response(204)
            self.end_headers()
            return

        req_state = params.get("state", [None])[0]
        if req_state != expected_state:
            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<h2>Older login tab</h2>"
                b"<p>Please close this tab and click Allow in the newest Google sign-in tab.</p>"
            )
            print(f"[!] Ignored stale OAuth callback (state={req_state})", flush=True)
            return

        code = params["code"][0]
        try:
            flow.fetch_token(code=code)
            creds = flow.credentials
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
            authorized = True
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<h1>Success! YouTube OAuth updated for sharper_daily.</h1>"
                b"<p>You can close this tab now. Automated uploads will resume.</p>"
            )
            print("[+] Authorization successful! token.json updated.", flush=True)
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(f"Error fetching token: {e}".encode())
            print(f"[-] Error fetching token: {e}", flush=True)


server = HTTPServer(("localhost", 8080), OAuthHandler)
print("[*] Waiting for OAuth callback on http://localhost:8080/ ...", flush=True)
try:
    os.system(f'start "" "{auth_url}"')
except Exception as e:
    print(f"[-] Could not auto-launch browser: {e}", flush=True)

while not authorized:
    server.handle_request()
server.server_close()
print("[*] OAuth server finished.", flush=True)
