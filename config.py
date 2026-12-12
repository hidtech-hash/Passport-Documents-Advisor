"""Settings. Put overrides in a .env file next to this file (KEY=VALUE per line)."""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent


def _load_env():
    f = BASE / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
HOST = os.getenv("PSK_HOST", "127.0.0.1")           # only this PC can open the screen
PORT = int(os.getenv("PSK_PORT", "2910"))
OFFICE_NAME = os.getenv("OFFICE_NAME", "UK Services")
SHEET_WEBHOOK_URL = os.getenv("SHEET_WEBHOOK_URL", "")
SHEET_TOKEN = os.getenv("SHEET_TOKEN", "")
DRAFT_MAX_AGE_DAYS = int(os.getenv("DRAFT_MAX_AGE_DAYS", "3"))
