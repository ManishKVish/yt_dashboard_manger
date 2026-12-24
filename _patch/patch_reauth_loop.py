"""Fix reauth_youtube.py: don't abort on the first request that isn't the OAuth callback.

Before: any GET to localhost:8080 without ?code= (browser prefetch, favicon, a stale
tab, or Google's ?error= redirect) hit `if not state["authorized"]: break` and the
script exited 1 with no token written.

After:  such requests get a 204 and the callback server keeps waiting until the
        real callback arrives, the user denies access, or 10 minutes pass.
"""
import sys
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "reauth_youtube.py"
src = open(P, "r", encoding="utf-8", newline="").read()


def patch(old, new, label):
    global src
    for o, n in ((old, new), (old.replace("\n", "\r\n"), new.replace("\n", "\r\n"))):
        if src.count(o) == 1:
            src = src.replace(o, n)
            print(f"OK [{label}]")
            return
    sys.exit(f"FAIL [{label}]: {src.count(old)} LF / {src.count(old.replace(chr(10), chr(13) + chr(10)))} CRLF matches, expected 1")


patch(
    "import sys\nimport os\n",
    "import sys\nimport os\nimport time\n",
    "import time",
)

patch(
    """        def do_GET(self):
            params = parse_qs(urlparse(self.path).query)
            if "code" not in params:""",
    """        def do_GET(self):
            params = parse_qs(urlparse(self.path).query)
            if "error" in params:
                state["denied"] = True
                err = params.get("error", ["unknown"])[0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(
                    f"<h2>Google refused the request: {err}</h2>"
                    "<p>Close this tab and re-run the script.</p>".encode()
                )
                print(f"[!] Google returned an error: {err}", flush=True)
                return
            if "code" not in params:""",
    "handle ?error= redirect",
)

patch(
    """    state = {"authorized": False}""",
    """    state = {"authorized": False, "denied": False}""",
    "state flag",
)

patch(
    """    server.timeout = 600
    while not state["authorized"]:
        server.handle_request()
        if not state["authorized"]:
            break
    server.server_close()
    return 0 if state["authorized"] else 1""",
    """    server.timeout = 20
    deadline = time.time() + 600
    while not state["authorized"] and not state["denied"] and time.time() < deadline:
        server.handle_request()
    server.server_close()
    if state["authorized"]:
        return 0
    if state["denied"]:
        print("[-] Authorization was denied in the browser - nothing saved.", flush=True)
    else:
        print("[-] Timed out after 10 minutes with no callback - nothing saved.", flush=True)
    return 1""",
    "wait loop",
)

open(P, "w", encoding="utf-8", newline="").write(src)
print("written:", P)
