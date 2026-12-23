"""Yılbaşı işlem saatleri görselini FX konularına bir kez gönderir (24.12.2026 08:00 TSİ).

Mevcut iş akışının (5 dakikada bir çalışan) içine eklenir; saat gelince tek sefer
sendPhoto yapar ve state_holiday.json'a işaretler. Zamanı geçerse tekrar göndermez.

Hedefler:
  - CHAT_ID (Tarama) · FX_THREAD_ID  (sizin FX Haber konusu)
  - FX_EXTRA içindeki "chat:konu" hedefleri (HACİM STRATEJİ > FX)
"""

from __future__ import annotations

from datetime import datetime

import requests

from common import ISTANBUL, env, load_state, save_state

STATE = "state_holiday.json"
PHOTO = "https://raw.githubusercontent.com/keskinogluahmet34/kap-bot/main/image.png"
CAPTION = "📅 <b>Yılbaşı İşlem Saatleri</b> · 24 Aralık – 1 Ocak"
SEND_AFTER = datetime(2026, 12, 24, 8, 0, tzinfo=ISTANBUL)   # bu saatte/sonrasında gönder
CUTOFF = datetime(2026, 12, 24, 23, 59, tzinfo=ISTANBUL)     # aynı gün göndermezse iptal


def send_photo(token: str, chat_id: str, thread_id: str) -> bool:
    payload = {"chat_id": chat_id, "photo": PHOTO, "caption": CAPTION, "parse_mode": "HTML"}
    if thread_id:
        payload["message_thread_id"] = int(thread_id)
    r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto", json=payload, timeout=30)
    print(f"sendPhoto {chat_id}:{thread_id} -> {r.status_code} {r.text[:150]}")
    return r.status_code == 200


def main() -> None:
    token = env("TELEGRAM_TOKEN", required=True)
    chat_id = env("CHAT_ID", required=True)
    state = load_state(STATE)
    if state.get("sent"):
        return
    now = datetime.now(ISTANBUL)
    if not (SEND_AFTER <= now <= CUTOFF):
        return

    dests = [(chat_id, env("FX_THREAD_ID"))]
    for part in env("FX_EXTRA").split(","):
        if part.strip():
            c, _, t = part.strip().rpartition(":")
            dests.append((c, t))

    ok = True
    for c, t in dests:
        ok = send_photo(token, c, t) and ok
    if ok:
        save_state(STATE, {"sent": True})
        print("Yılbaşı görseli gönderildi.")


if __name__ == "__main__":
    main()
