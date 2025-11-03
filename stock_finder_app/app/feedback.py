
from __future__ import annotations
import requests

def send_feedback(bot_token: str, chat_id: str | int, text: str) -> tuple[bool, str]:
    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": str(chat_id), "text": text}
        r = requests.post(url, json=payload, timeout=15)
        if r.ok and r.json().get("ok"):
            return True, ""
        return False, f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, str(e)
