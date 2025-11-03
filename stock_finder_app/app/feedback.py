
from __future__ import annotations

import json
from typing import Any, Dict, List

import requests

from .config import FEEDBACK_STATE_PATH


def _load_state() -> Dict[str, Any]:
    try:
        if FEEDBACK_STATE_PATH.exists():
            return json.loads(FEEDBACK_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_state(state: Dict[str, Any]) -> None:
    try:
        FEEDBACK_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FEEDBACK_STATE_PATH.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def send_feedback(bot_token: str, chat_id: str | int, text: str) -> tuple[bool, str, int | None]:
    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": str(chat_id), "text": text}
        response = requests.post(url, json=payload, timeout=15)
        if not response.ok:
            return False, f"HTTP {response.status_code}: {response.text[:200]}", None

        data = response.json()
        if not data.get("ok"):
            return False, "Ошибка Telegram API", None

        message_id = data.get("result", {}).get("message_id")
        return True, "", message_id
    except Exception as exc:
        return False, str(exc), None


def get_feedback_replies(
    bot_token: str,
    chat_id: str | int,
    original_message_id: int,
) -> Dict[str, Any]:
    state = _load_state()
    params: Dict[str, Any] = {"timeout": 0}
    offset = state.get("offset")
    if isinstance(offset, int):
        params["offset"] = offset

    try:
        url = f"https://api.telegram.org/bot{bot_token}/getUpdates"
        response = requests.get(url, params=params, timeout=20)
    except Exception as exc:
        return {"status": "error", "message": str(exc), "replies": []}

    if not response.ok:
        return {
            "status": "error",
            "message": f"HTTP {response.status_code}: {response.text[:200]}",
            "replies": [],
        }

    try:
        payload = response.json()
    except json.JSONDecodeError as exc:
        return {"status": "error", "message": f"Некорректный JSON: {exc}", "replies": []}

    if not payload.get("ok"):
        return {"status": "error", "message": "Ошибка Telegram API", "replies": []}

    updates: List[Dict[str, Any]] = payload.get("result", [])
    if updates:
        last_update_id = updates[-1]["update_id"] + 1
        state["offset"] = last_update_id
        _save_state(state)

    replies: List[str] = []
    chat_id_str = str(chat_id)

    for update in updates:
        message = update.get("message") or update.get("edited_message")
        if not message:
            continue
        if str(message.get("chat", {}).get("id")) != chat_id_str:
            continue
        reply_to = message.get("reply_to_message")
        if reply_to and reply_to.get("message_id") == original_message_id:
            text = message.get("text") or ""
            if text:
                replies.append(text)

    if replies:
        return {"status": "success", "message": "Получен ответ.", "replies": replies}
    return {"status": "success", "message": "Ответов пока нет.", "replies": []}
