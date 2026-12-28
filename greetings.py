"""HACİM STRATEJİ grubunun Sohbet konusuna haftalık iki sabit mesaj gönderir (Tarama'ya gitmez).

Pazartesi 08:00 ve cuma 18:00 (TSİ). Her mesaj günde bir kez gider; bot o saatte
çalışamazsa 3 saat içinde ilk fırsatta gönderir, sonrasında o haftayı atlar.
"""

from __future__ import annotations

from datetime import datetime

from common import ISTANBUL, _send, env, load_state, save_state

STATE = "state_greetings.json"
SOHBET_THREAD = ""        # Sohbet konusunun numarası; boşken hiçbir şey gönderilmez
LATE_HOURS = 3

# haftanın günü (0 = pazartesi), saat, mesaj
MESSAGES = [
    (0, 8, "Merhaba Hacim Strateji ailesi 🌸 huzurlu ve bol kazançlı bir hafta olsun ⚡"),
    (4, 18, "Sevdiklerinizle geçireceğiniz huzurlu bir haftasonu olsun 💫🧚"),
]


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
        if _send(text, chat, SOHBET_THREAD):
            state[str(weekday)] = str(now.date())
            save_state(STATE, state)
            print("Selamlama gönderildi.")


if __name__ == "__main__":
    main()
