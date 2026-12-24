#!/usr/bin/env python3
"""Serve the hub on port 5051 for a visual check. Does not touch port 5050."""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import channel_hub_web as hub  # noqa: E402

if __name__ == "__main__":
    hub.app.run(host="127.0.0.1", port=5051, debug=False, use_reloader=False)
