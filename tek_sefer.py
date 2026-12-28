"""Tek seferlik: 28.12 09:01'deki yazılı ASELS haberini tabloyla yeniden gönderir, eskisini siler."""
import time
import requests
import card, kap_bot as k
from common import env, extra_destinations, load_state
from weekly_fx import render

api = "https://api.telegram.org/bot" + env("TELEGRAM_TOKEN", required=True) + "/"
def call(method, files=None, **data):
    try:
        for _ in range(3):
            r = requests.post(api + method, data=data, files=files, timeout=60).json()
            wait = r.get("parameters", {}).get("retry_after")
            if not wait:
                return r
            time.sleep(wait + 1)
        return r
    except Exception as exc:
        return {"ok": False, "description": type(exc).__name__}

cache = load_state(k.STATE).get("revenue", {})
items = []
for row in sorted(k.fetch_disclosures(), key=lambda r: int(r["disclosureIndex"])):
    if 1717526 < int(row["disclosureIndex"]) <= 1717531 and "ASELS" in k.codes_of(row):
        kind, label = k.classify(row)
        if kind == "instant":
            items.append((row, label, ""))
        elif kind == "newbiz":
            ok, extra = k.new_business_check(row, "ASELS", cache)
            if ok:
                items.append((row, label, extra))
print("bulunan bildirim:", len(items))
if not items:
    raise SystemExit(1)
old = (k.header("ASELS", items[0][0]) + "\n\n" + "\n\n".join(k.block(*i) for i in items))[:4000]
page, caption = k.instant_card("ASELS", items)
png = render(page)
open("onizleme_asels.png", "wb").write(png)
for n, (chat, thread) in enumerate([(env("CHAT_ID"), env("THREAD_ID"))] + extra_destinations()):
    r = call("sendPhoto", files={"photo": ("kap.png", png, "image/png")}, chat_id=chat, message_thread_id=thread,
             caption=caption, parse_mode="HTML")
    print("grup", n, "tablo gönderildi:", r.get("ok"), r.get("description", ""))
    if not r.get("ok"):
        continue
    new, result = r["result"]["message_id"], "bulunamadı"
    for mid in range(new - 1, new - 150, -1):
        # Yalnız botun kendi yazılı mesajı düzenlenebilir; aynı metin "not modified" döner, bir şey değişmez
        e = call("editMessageText", chat_id=chat, message_id=mid, text=old, parse_mode="HTML", disable_web_page_preview=True)
        why = e.get("description", "").lower()
        if "there is no text" in why:
            result = "botun görseline ulaşıldı, durduruldu"
            break
        if e.get("ok") or "not modified" in why:
            d = call("deleteMessage", chat_id=chat, message_id=mid)
            result = f"eşleşme {'birebir' if not e.get('ok') else 'yakın'}, silindi: {d.get('ok')} {d.get('description', '')}"
            break
        time.sleep(0.35)
    print("grup", n, "eski mesaj:", result)
