
from __future__ import annotations
import os, sys
from pathlib import Path

# Google Sheet
SPREADSHEET_ID: str = "1IR4DzjX_8v9wtTRz-GnmLAsxv8HHO7snmnCeYM8BMAw"
TARGET_GID: str = "1662940720"  # возвращаемся к нужному листу

# App info / dirs
APP_NAME = "StockFinder"
APP_VERSION: str = os.getenv("STOCK_FINDER_APP_VERSION", "1.0.0")

def _user_data_dir() -> Path:
    home = Path.home()
    if os.name == "nt":
        base = Path(os.getenv("LOCALAPPDATA", home / "AppData" / "Local"))
    else:
        base = Path(os.getenv("XDG_DATA_HOME", home / ".local" / "share"))
    return base / APP_NAME

APP_DIR = _user_data_dir()
CACHE_DIR = APP_DIR / "cache_csv"
LOG_DIR = APP_DIR / "logs"
UPDATES_DIR = APP_DIR / "updates"
FEEDBACK_STATE_PATH = APP_DIR / "feedback_state.json"
for p in (APP_DIR, CACHE_DIR, LOG_DIR, UPDATES_DIR):
    p.mkdir(parents=True, exist_ok=True)

CACHE_TTL: int = int(os.getenv("STOCK_FINDER_CACHE_TTL", "600"))

# Remote update metadata
UPDATE_INFO_URL: str | None = os.getenv("STOCK_FINDER_UPDATE_URL")

# Credentials: env var first, then service_key.json near exe
SERVICE_JSON_PATH: str | None = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
if not SERVICE_JSON_PATH:
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    local_key = Path(base) / "service_key.json"
    if local_key.exists():
        SERVICE_JSON_PATH = str(local_key)
