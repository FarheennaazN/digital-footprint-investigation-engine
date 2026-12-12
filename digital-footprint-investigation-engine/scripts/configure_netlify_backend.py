#!/usr/bin/env python3
"""Set the Render/Flask backend hostname in Netlify proxy redirects."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "netlify.toml"


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/configure_netlify_backend.py <backend-hostname>")
        print("Example: python scripts/configure_netlify_backend.py dfie-api.onrender.com")
        return 2

    host = sys.argv[1].strip().lower()
    host = re.sub(r"^https?://", "", host).rstrip("/")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) or ".." in host or "/" in host:
        print("Invalid hostname. Enter only a hostname, without scheme or path.")
        return 2
    if host in {"your-backend.onrender.com", "localhost", "127.0.0.1"}:
        print("Enter the actual publicly deployed backend hostname.")
        return 2

    text = CONFIG.read_text(encoding="utf-8")
    text = text.replace("YOUR-BACKEND.onrender.com", host)
    CONFIG.write_text(text, encoding="utf-8")
    print(f"Updated {CONFIG.name} to proxy /api/* and /health to https://{host}")
    print("Commit and redeploy the Netlify site to apply the change.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
