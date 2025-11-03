from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import requests

from .config import APP_NAME


def _parse_version(value: str) -> tuple[int, ...]:
    parts = []
    for chunk in value.split('.'):
        num = ''.join(ch for ch in chunk if ch.isdigit())
        if num == '':
            break
        parts.append(int(num))
    return tuple(parts)


def _is_newer_version(latest: str, current: str) -> bool:
    return _parse_version(latest) > _parse_version(current)


def check_for_update(current_version: str, info_url: str | None) -> Dict[str, Any]:
    """Check remote metadata and return structured update information."""
    if not info_url:
        return {
            "status": "error",
            "message": "URL источника обновлений не настроен.",
            "info": None,
        }

    try:
        response = requests.get(info_url, timeout=15)
    except Exception as exc:
        return {"status": "error", "message": str(exc), "info": None}

    if not response.ok:
        return {
            "status": "error",
            "message": f"HTTP {response.status_code}: {response.text[:200]}",
            "info": None,
        }

    try:
        payload = response.json()
    except json.JSONDecodeError as exc:
        return {
            "status": "error",
            "message": f"Некорректный JSON: {exc}",
            "info": None,
        }

    latest_version = str(payload.get("version", "")).strip()
    download_url = str(payload.get("download_url", "")).strip()
    notes = str(payload.get("notes", "")).strip()
    filename = payload.get("filename")

    if not latest_version or not download_url:
        return {
            "status": "error",
            "message": "В ответе отсутствуют данные об обновлении.",
            "info": None,
        }

    if not _is_newer_version(latest_version, current_version):
        return {
            "status": "up_to_date",
            "message": "Установлена актуальная версия приложения.",
            "info": None,
        }

    return {
        "status": "available",
        "message": f"Доступна новая версия {latest_version}.",
        "info": {
            "version": latest_version,
            "download_url": download_url,
            "notes": notes,
            "filename": filename,
        },
    }


def download_update(download_url: str, dest_dir: Path, filename: str | None = None) -> Dict[str, Any]:
    dest_dir.mkdir(parents=True, exist_ok=True)

    try:
        response = requests.get(download_url, timeout=30, stream=True)
    except Exception as exc:
        return {"status": "error", "message": str(exc), "path": None}

    if not response.ok:
        return {
            "status": "error",
            "message": f"HTTP {response.status_code}: {response.text[:200]}",
            "path": None,
        }

    if filename:
        name = filename
    else:
        name = download_url.rstrip('/').split('/')[-1] or f"{APP_NAME}.update"

    destination = dest_dir / name

    try:
        with open(destination, "wb") as fh:
            for chunk in response.iter_content(chunk_size=65536):
                if chunk:
                    fh.write(chunk)
    except Exception as exc:
        return {"status": "error", "message": str(exc), "path": None}

    return {
        "status": "success",
        "message": "Обновление скачано",
        "path": str(destination),
    }
