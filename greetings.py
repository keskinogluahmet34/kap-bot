"""HACİM STRATEJİ grubunun Sohbet konusuna haftalık iki sabit mesaj gönderir (Tarama'ya gitmez).

Pazartesi 08:00 ve cuma 18:00 (TSİ). Her mesaj günde bir kez gider; bot o saatte
çalışamazsa 3 saat içinde ilk fırsatta gönderir, sonrasında o haftayı atlar.
"""

from __future__ import annotations

from datetime import datetime

import requests

from common import ISTANBUL, env, load_state, save_state

STATE = "state_greetings.json"
SOHBET_THREAD = "14"      # Sohbet konusunun numarası; boşken hiçbir şey gönderilmez
LATE_HOURS = 3

# haftanın günü (0 = pazartesi), saat, mesaj
MESSAGES = [
    (0, 8, "Merhaba Hacim Strateji ailesi 🌸 huzurlu ve bol kazançlı bir hafta olsun ⚡"),
    (4, 18, "Sevdiklerinizle geçireceğiniz huzurlu bir hafta sonu olsun 💫🧚"),
]

# yalnız o güne özel mesaj; aynı günün sabit mesajının yerine gider
SPECIAL = {"2027-01-01": "Yeni yılın ilk hafta sonu sevdiklerinizle huzurlu geçsin 💫🧚"}


def call(method: str, **data) -> dict:
    url = f"https://api.telegram.org/bot{env('TELEGRAM_TOKEN', required=True)}/{method}"
    try:
        return requests.post(url, data=data, timeout=30).json()
    except (requests.RequestException, ValueError) as exc:
        return {"ok": False, "description": type(exc).__name__}


def send(text: str, chat: str) -> str:
    """'sent', 'wrong' (konu Sohbet değil, mesaj geri silindi) ya da 'failed' döner."""
    r = call("sendMessage", chat_id=chat, message_thread_id=SOHBET_THREAD, text=text)
    if not r.get("ok"):
        print("Selamlama gönderilemedi:", r.get("description", ""))
        return "failed"
    topic = r["result"].get("reply_to_message", {}).get("forum_topic_created", {}).get("name", "")
    if topic and "sohbet" not in topic.lower():
        call("deleteMessage", chat_id=chat, message_id=r["result"]["message_id"])
        print("Konu Sohbet değil, mesaj geri silindi.")
        return "wrong"
    return "sent"


def main() -> None:
    chat = env("FX_EXTRA").split(",")[0].strip().rpartition(":")[0]
    if not SOHBET_THREAD or not chat:
        print("Sohbet konusu ayarlanmamış, selamlama atlandı.")
        return
    now = datetime.now(ISTANBUL)
    state = load_state(STATE)
    for weekday, hour, text in MESSAGES:
        if now.weekday() != weekday or not hour <= now.hour < hour + LATE_HOURS:
            continue
        if state.get(str(weekday)) == str(now.date()):
            continue
        result = send(SPECIAL.get(str(now.date()), text), chat)
        if result != "failed":            # yanlış konuysa da aynı gün tekrar deneme
            state[str(weekday)] = str(now.date())
            save_state(STATE, state)
            print("Selamlama:", result)


if __name__ == "__main__":
    main()
