"""HACİM STRATEJİ grubunun Kurallar konusuna her ayın 1'inde kural bildirisini yeniden paylaşır.

Metin burada tutulmaz: gruptaki asıl mesaj biçimiyle kopyalanır, asıl mesaj düzenlenirse
yeni hali gider. Asıl mesaj silinmişse bir önceki ay gönderilen kopya kullanılır.
10:00'dan (TSİ) sonra ilk çalışmada, ayda bir kez gönderir.
"""

from __future__ import annotations

from datetime import datetime

from common import ISTANBUL, env, load_state, save_state
from greetings import call

STATE = "state_rules.json"
RULES_THREAD = "12"
SOURCE_MESSAGE = 6538      # Kurallar konusundaki asıl bildiri
HOUR = 10


def main(now: datetime | None = None) -> None:
    chat = env("FX_EXTRA").split(",")[0].strip().rpartition(":")[0]
    now = now or datetime.now(ISTANBUL)
    if not chat or now.day != 1 or now.hour < HOUR:
        return
    state, month = load_state(STATE), f"{now:%Y-%m}"
    if state.get("month") == month:
        return
    for source in dict.fromkeys([SOURCE_MESSAGE, state.get("last_copy")]):
        if not source:
            continue
        r = call("copyMessage", chat_id=chat, from_chat_id=chat, message_id=source, message_thread_id=RULES_THREAD)
        if r.get("ok"):
            save_state(STATE, {"month": month, "last_copy": r["result"]["message_id"]})
            print("Kurallar paylaşıldı.")
            return
        print("Kurallar kopyalanamadı:", r.get("description", ""))


if __name__ == "__main__":
    main()
