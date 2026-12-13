"""Botların ortak yardımcıları: ayarlar, durum dosyası ve Telegram'a gönderim."""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import timedelta, timezone
from pathlib import Path

import requests

ISTANBUL = timezone(timedelta(hours=3))
SEND_DELAY = 3.2  # saniye; Telegram grup sınırı dakikada ~20 mesaj
BASE_DIR = Path(__file__).parent


def env(name: str, required: bool = False) -> str:
    value = os.environ.get(name, "").strip()
    if required and not value:
        sys.exit(f"HATA: {name} ayarlanmamış.")
    return value


def load_state(name: str) -> dict:
    path = BASE_DIR / name
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_state(name: str, state: dict) -> None:
    (BASE_DIR / name).write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def send_telegram(text: str, thread_id: str = "") -> bool:
    token = env("TELEGRAM_TOKEN", required=True)
    payload = {
        "chat_id": env("CHAT_ID", required=True),
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if thread_id:
        payload["message_thread_id"] = int(thread_id)
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for _ in range(3):
        r = requests.post(url, json=payload, timeout=30)
        if r.status_code == 200:
            time.sleep(SEND_DELAY)
            return True
        if r.status_code == 429:  # çok hızlı gönderim: Telegram'ın istediği kadar bekle
            wait = r.json().get("parameters", {}).get("retry_after", 10)
            time.sleep(wait + 1)
            continue
        print(f"Telegram hatası: HTTP {r.status_code} {r.text[:300]}")
        return False
    return False
