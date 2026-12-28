"""Haftalık veri takvimi görselini FX konularına haftada bir kez gönderir.

weekly/<pazartesi tarihi>.png dosyası varsa ve o hafta için henüz gönderilmediyse gönderir.
Gönderilenler state_weekly.json içinde tutulur (grup numaraları yazılmaz).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import requests

from common import BASE_DIR, ISTANBUL, env, load_state, save_state

STATE = "state_weekly.json"
MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
          "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def destinations() -> list[tuple[str, str]]:
    out = [(env("CHAT_ID", required=True), env("FX_THREAD_ID"))]
    for part in env("FX_EXTRA").split(","):
        if part.strip():
            chat, _, thread = part.strip().rpartition(":")
            out.append((chat, thread))
    return out


def send_photo(png: bytes, caption: str, chat: str, thread: str) -> bool:
    data = {"chat_id": chat, "caption": caption, "parse_mode": "HTML"}
    if thread:
        data["message_thread_id"] = thread
    try:
        r = requests.post(f"https://api.telegram.org/bot{env('TELEGRAM_TOKEN', required=True)}/sendPhoto",
                          data=data, files={"photo": ("takvim.png", png, "image/png")}, timeout=60)
    except requests.RequestException as exc:
        print(f"Gönderim hatası: {type(exc).__name__}")
        return False
    print("sendPhoto:", r.status_code, "" if r.ok else r.json().get("description", ""))
    return r.status_code == 200


def share(monday: date, png: bytes, state: dict) -> None:
    """Her hedefe bir kez gönderir; biri başarısız olursa sonraki turda yalnız o denenir."""
    friday = monday + timedelta(days=4)
    caption = (f"📅 <b>Haftalık Veri Takvimi</b> · {monday.day} {MONTHS[monday.month]}"
               f" – {friday.day} {MONTHS[friday.month]}")
    done = state.get("done", []) if state.get("week") == str(monday) else []
    for i, (chat, thread) in enumerate(destinations()):
        if i not in done and send_photo(png, caption, chat, thread):
            done.append(i)
            save_state(STATE, {"week": str(monday), "done": done})


def main() -> None:
    if not env("FX_THREAD_ID"):
        return
    today = datetime.now(ISTANBUL).date()
    monday = today - timedelta(days=today.weekday())
    state = load_state(STATE)
    ready = BASE_DIR / "weekly" / f"{monday}.png"
    if ready.exists():
        share(monday, ready.read_bytes(), state)


if __name__ == "__main__":
    main()
