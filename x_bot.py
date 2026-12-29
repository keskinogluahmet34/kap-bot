"""Bobo'nun X paylaşımlarının bağlantısını ilgili konuya gönderir (resmi X API, okunan gönderi başına ücretli).

Yeni paylaşımlar HACİM STRATEJİ grubundaki ilgili konuya gider. İlk çalışmada eski gönderiler
paylaşılmaz; yalnızca konu ayrımı listesi kendi grubumuza gelir.
Konusu olmayan bir hisse yazılırsa o hissenin konusu açılır ve numarası state dosyasında saklanır.
Yalnızca bağlantı paylaşılır, metin kopyalanmaz. Yanıtlar ve yeniden paylaşımlar alınmaz.

Ayarlar:
  X_BEARER_TOKEN  X geliştirici anahtarı (yoksa adım atlanır, ücret oluşmaz)
"""

from __future__ import annotations

import html
import re
import time
from datetime import datetime

import requests

from common import ISTANBUL, SEND_DELAY, env, load_state, save_state

STATE = "state_x.json"
LIVE = True                   # False: yalnız kendi grubumuza, konu adını yazarak
ACCOUNT = "kanali2263"
TRIAL_THREAD = "3"            # kendi grubumuzdaki deneme konusu
FIRST_COUNT = 50              # ilk çalışmada konu ayrımını görmek için okunacak gönderi
DAILY_LIMIT = 100             # bir günde okunacak en çok gönderi (yaklaşık 0,50 dolar)

STOCKS = {"SEKUR": 165, "KARTN": 6393, "YAPRK": 6424, "ISVEA": 6431,
          "KGYO": 612, "MARMR": 834, "RTALB": 1590, "FONET": 2684, "RODRG": 3601, "ODINE": 5031, "CRDFA": 6291,
          "PRDGS": 6414, "GUNDG": 6463, "HURGZ": 6470, "MAGEN": 6494, "BIGTK": 6548}      # 29.12.2026 listesi
# (konu adı, numara, kelimeler) — ilk uyan kazanır; hiçbiri uymazsa Sohbet
TOPICS = [
    ("XU100", 193, ["xu100", "xu030", "bist", "bist100", "bist30", "endeks", "endekste", "endeksi"]),
    ("Crypto", 115, ["bitcoin", "btc", "ethereum", "eth", "kripto", "altcoin", "coin", "solana"]),
    ("FX", 91, ["dolar", "euro", "usdtry", "eurusd", "dxy", "parite", "ons", "altın", "gümüş", "petrol", "brent",
                "fed", "faiz", "enflasyon", "tüfe", "tcmb"]),
    ("Haber Akışı", 2, ["son dakika", "savaş", "trump", "saldırı", "ateşkes"]),
]
DEFAULT = ("Sohbet", 14)
NEW_TOPICS_PER_DAY = 3        # yanlış anlaşılan bir paylaşım grubu konuyla doldurmasın


def all_codes(state: dict) -> set[str]:
    """Borsadaki tüm hisse kodları (KAP endeks sayfası, haftada bir yenilenir)."""
    week = f"{datetime.now(ISTANBUL):%G-%V}"
    if state.get("codes_week") != week:
        try:
            r = requests.get("https://www.kap.org.tr/tr/Endeksler", headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            r.raise_for_status()
            codes = sorted(set(re.findall(r'"stockCode":"([A-Z0-9]{4,6})"', r.text.replace('\\"', '"'))))
            if len(codes) > 300:
                state.update(codes=codes, codes_week=week)
        except Exception as exc:
            print(f"Hisse listesi alınamadı: {type(exc).__name__}")
    return set(state.get("codes", [])) | {"SEKUR"}      # endeks sayfasında olmayan, daha önce konusu açılmış hisse


def new_stock(text: str, codes: set[str], known: dict) -> str:
    """Konusu olmayan hisse kodu. Yanlışlıkla konu açmamak için kod # / $ ile ya da büyük harfle yazılmış olmalı."""
    clean = re.sub(r"https?://\S+", " ", text)
    letters = [c for c in re.sub(r"[#$]\w+", "", clean) if c.isalpha()]
    shouting = len(letters) > 12 and sum(c.isupper() for c in letters) > 0.6 * len(letters)   # hepsi büyük yazılmış cümle
    for m in re.finditer(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9#$])([#$]?)([A-Za-z0-9]{4,6})(?![A-Za-zÇĞİÖŞÜçğıöşü0-9])", clean):
        mark, code = m.groups()
        if code.upper() in codes and code.upper() not in known and (mark or (code.isupper() and not shouting)):
            return code.upper()
    return ""


def create_topic(chat: str, code: str) -> int:
    r = requests.post(f"https://api.telegram.org/bot{env('TELEGRAM_TOKEN', required=True)}/createForumTopic",
                      json={"chat_id": chat, "name": code}, timeout=30).json()
    if not r.get("ok"):
        print(f"{code} konusu açılamadı:", r.get("description", ""))
        return 0
    print(f"{code} konusu açıldı.")
    return r["result"]["message_thread_id"]


def low(text: str) -> str:
    """Küçük harf; ı/i ayrımı kaldırılır (BIST, BITCOIN, FAIZ gibi yazımlar da tutsun)."""
    return text.replace("İ", "i").lower().replace("ı", "i")


def route(text: str, stocks: dict = STOCKS) -> tuple[str, int, str]:
    """(konu, numara, eşleşen kelime)"""
    clean = re.sub(r"https?://\S+", " ", text)
    found = [(m.start(), m.group(1)) for m in re.finditer(r"(?<![A-Za-z0-9])[#$]?([A-Za-z0-9]{4,6})(?![A-Za-z0-9])", clean)
             if m.group(1).upper() in stocks]
    if found:
        code = min(found)[1].upper()
        return code, stocks[code], code
    words = low(clean)
    for name, thread, keys in TOPICS:
        for k in keys:
            if re.search(rf"(?<![a-zçğıöşü]){re.escape(low(k))}(?:['’][a-zçğıöşü]+)?(?![a-zçğıöşü])", words):
                return name, thread, k
    return (*DEFAULT, "")


def api(path: str, **params) -> dict:
    r = requests.get(f"https://api.x.com/2/{path}", params=params, timeout=30,
                     headers={"Authorization": f"Bearer {env('X_BEARER_TOKEN')}"})
    if r.status_code != 200:
        raise RuntimeError(f"X HTTP {r.status_code} {r.json().get('title', '') if 'json' in r.headers.get('content-type', '') else ''}")
    return r.json()


def send(chat: str, thread: str, text: str, preview: str = "") -> bool:
    body = {"chat_id": chat, "message_thread_id": int(thread), "text": text, "parse_mode": "HTML",
            "link_preview_options": {"url": preview} if preview else {"is_disabled": True}}
    for _ in range(3):
        r = requests.post(f"https://api.telegram.org/bot{env('TELEGRAM_TOKEN', required=True)}/sendMessage", json=body, timeout=30)
        if r.status_code != 429:
            break
        time.sleep(r.json().get("parameters", {}).get("retry_after", 10) + 1)
    time.sleep(SEND_DELAY)
    if not r.ok:
        print("Telegram:", r.status_code, r.json().get("description", ""))
    return r.ok


def main() -> None:
    if not env("X_BEARER_TOKEN"):
        print("X_BEARER_TOKEN yok, X adımı atlandı.")
        return
    state, today = load_state(STATE), str(datetime.now(ISTANBUL).date())
    if state.get("day") != today:
        state.update(day=today, read=0)
    if state["read"] >= DAILY_LIMIT:
        print("X: günlük okuma sınırı doldu.")
        return
    if not state.get("user_id"):
        state["user_id"] = api(f"users/by/username/{ACCOUNT}")["data"]["id"]
        save_state(STATE, state)
    first = "since_id" not in state
    params = {"exclude": "replies,retweets", "tweet.fields": "note_tweet", "max_results": FIRST_COUNT if first else 20}
    if not first:
        params["since_id"] = state["since_id"]
    posts = api(f"users/{state['user_id']}/tweets", **params).get("data", [])
    state["read"] += len(posts)
    posts.sort(key=lambda p: int(p["id"]))
    if first:                       # eski gönderiler paylaşılmaz; yalnız konu ayrımı listesi gelir
        state["since_id"] = posts[-1]["id"] if posts else "1"
    save_state(STATE, state)        # sonraki adım çökerse aynı gönderilere yeniden ücret ödenmesin
    print(f"X: {len(posts)} gönderi okundu (bugün {state['read']}).")
    url = lambda p: f"https://x.com/{ACCOUNT}/status/{p['id']}"
    full = lambda p: (p.get("note_tweet") or {}).get("text") or p.get("text", "")

    stocks = {**STOCKS, **state.get("topics", {})}
    codes = all_codes(state)
    save_state(STATE, state)

    if first:
        lines = []
        for p in reversed(posts):
            name, _, word = route(full(p), stocks)
            if name not in stocks and (code := new_stock(full(p), codes, stocks)):
                name, word = f"{code} (yeni konu açılır)", ""
            lines.append(f'<a href="{url(p)}">Gönderi</a> → <b>{name}</b>' + (f" ({html.escape(word)})" if word else ""))
        for n in range(0, len(lines), 25):
            send(env("CHAT_ID", required=True), TRIAL_THREAD, "🧪 <b>X konu ayrımı denemesi</b>\n" + "\n".join(lines[n:n + 25]))
        return
    chat = env("FX_EXTRA").split(",")[0].strip().rpartition(":")[0] if LIVE else env("CHAT_ID", required=True)
    if not chat:
        print("FX_EXTRA yok, X paylaşımı gönderilemedi.")
        return
    for p in posts:
        name, thread, _ = route(full(p), stocks)
        code = "" if name in stocks else new_stock(full(p), codes, stocks)
        if code and LIVE and state.get("new_day") != today:
            state.update(new_day=today, new_count=0)
        if code and LIVE and state["new_count"] < NEW_TOPICS_PER_DAY and (made := create_topic(chat, code)):
            name, thread = code, made
            stocks[code] = made
            state.setdefault("topics", {})[code] = made
            state["new_count"] += 1
            save_state(STATE, state)
        text = f'<a href="{url(p)}">Bobo X’te paylaştı</a>'
        ok = send(chat, str(thread), text, url(p)) if LIVE else \
            send(chat, TRIAL_THREAD, f"{text}\n<i>deneme: Hacim’de <b>{name}</b> konusuna gidecek</i>", url(p))
        if not ok and LIVE and thread != DEFAULT[1]:      # konu kapanmış/silinmiş olabilir
            print(f"{name} konusuna gönderilemedi, {DEFAULT[0]} konusu deneniyor.")
            ok = send(chat, str(DEFAULT[1]), text, url(p))
        if not ok:
            break
        state["since_id"] = p["id"]
        save_state(STATE, state)


if __name__ == "__main__":
    main()
