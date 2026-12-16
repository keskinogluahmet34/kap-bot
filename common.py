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


def to_turkish(text: str) -> str:
    """Metni Google Çeviri'nin ücretsiz servisiyle Türkçeye çevirir; olmazsa aslını döndürür."""
    if not text.strip():
        return text
    try:
        r = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto", "tl": "tr", "dt": "t", "q": text},
            timeout=15,
        )
        r.raise_for_status()
        translated = "".join(part[0] for part in r.json()[0] if part and part[0])
        return translated or text
    except Exception as exc:
        print(f"Çeviri yapılamadı: {exc}")
        return text


def extra_destinations() -> list[tuple[str, str]]:
    """EXTRA_DESTINATIONS: ek gruplar, "chat_id:konu_no" biçiminde, virgülle ayrılmış."""
    out = []
    for part in env("EXTRA_DESTINATIONS").split(","):
        part = part.strip()
        if not part:
            continue
        chat, _, thread = part.rpartition(":") if part.count(":") else (part, "", "")
        out.append((chat or part, thread))
    return out


def send_telegram(text: str, thread_id: str = "") -> bool:
    ok = _send(text, env("CHAT_ID", required=True), thread_id)
    if ok:
        for chat, thread in extra_destinations():  # ek gruplara da gönder (hata ana akışı durdurmaz)
            _send(text, chat, thread)
    return ok


def _send(text: str, chat_id: str, thread_id: str = "") -> bool:
    token = env("TELEGRAM_TOKEN", required=True)
    payload = {
        "chat_id": chat_id,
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
