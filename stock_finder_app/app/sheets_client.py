
from __future__ import annotations
import os, io, time, json
from pathlib import Path
import pandas as pd
import requests
from google.oauth2.service_account import Credentials
from google.auth.transport.requests import AuthorizedSession

from .config import SPREADSHEET_ID, TARGET_GID, CACHE_DIR, CACHE_TTL, SERVICE_JSON_PATH

# Try to import embedded key (generated in app/embedded_key.py)
EMBEDDED_INFO = None
try:
    from .embedded_key import SERVICE_ACCOUNT_INFO as EMBEDDED_INFO
except Exception:
    EMBEDDED_INFO = None

def _get_credentials():
    # Priority: env/file -> embedded -> error
    info = None
    if SERVICE_JSON_PATH and Path(SERVICE_JSON_PATH).exists():
        info = json.loads(Path(SERVICE_JSON_PATH).read_text(encoding="utf-8"))
    elif EMBEDDED_INFO:
        info = EMBEDDED_INFO
    if not info:
        raise RuntimeError("Не найден ключ сервис-аккаунта (ни переменная окружения, ни embedded_key).")
    scopes = ["https://www.googleapis.com/auth/drive.readonly"]
    return Credentials.from_service_account_info(info, scopes=scopes)

def _authorized_session() -> AuthorizedSession:
    creds = _get_credentials()
    return AuthorizedSession(creds)

def _cache_path() -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"sheet_{TARGET_GID}.csv"

def download_target_csv() -> pd.DataFrame:
    cache = _cache_path()
    if cache.exists():
        age = time.time() - cache.stat().st_mtime
        if age < CACHE_TTL:
            return pd.read_csv(cache, dtype=str, header=None)

    url = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid={TARGET_GID}"
    sess = _authorized_session()
    resp = sess.get(url, timeout=60)
    if resp.status_code != 200:
        raise RuntimeError(f"Ошибка загрузки CSV: HTTP {resp.status_code} — проверь доступ сервис-аккаунта к таблице.")
    cache.write_bytes(resp.content)
    return pd.read_csv(io.BytesIO(resp.content), dtype=str, header=None)
