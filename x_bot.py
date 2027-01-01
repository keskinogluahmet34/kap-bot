"""Bobo'nun X paylaşımlarının bağlantısını ilgili konuya gönderir (resmi X API, okunan gönderi başına ücretli).

Yeni paylaşımlar HACİM STRATEJİ grubundaki ilgili konuya gider. İlk çalışmada eski gönderiler
paylaşılmaz; yalnızca konu ayrımı listesi kendi grubumuza gelir.
Konusu olmayan bir hisse yazılırsa o hissenin konusu açılır ve numarası state dosyasında saklanır.
Yalnızca bağlantı paylaşılır, metin kopyalanmaz. Gruba yalnızca hisse kodu ya da MARKETS'teki
piyasalardan biri (BIST 100, altın, gümüş, dolar, kripto) geçen paylaşımlar gider. Hisse kodu geçen paylaşım,
başkasının gönderisini alıntılasa da gider; piyasa paylaşımlarında başkasına yazılanlar gönderilmez.
Yanıtlar ve yeniden paylaşımlar hiç okunmaz.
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
ONLY_STOCKS = True            # False: hisse / piyasa geçmeyenler de TOPICS / Sohbet konularına gider
TRIAL_THREAD = "3"            # kendi grubumuzdaki deneme konusu
FIRST_COUNT = 50              # ilk çalışmada konu ayrımını görmek için okunacak gönderi
DAILY_LIMIT = 100             # bir günde okunacak en çok gönderi (yaklaşık 0,50 dolar)

# 29.12.2026 konu listesi; aynı hissenin iki konusu varsa son yazışılan
STOCKS = {"FONET": 2684, "PRDGS": 6414, "MARMR": 834, "BIGTK": 6548, "RTALB": 1590, "KGYO": 612, "RODRG": 3601,
          "ODINE": 5031, "MAGEN": 6494, "GUNDG": 6463, "CRDFA": 6291, "HURGZ": 6470, "KARTN": 6393, "ISVEA": 6431,
          "SEKUR": 165, "YAPRK": 6424, "FLAP": 3666, "OFSYM": 5722, "BIENY": 957, "GENTS": 5615, "KONKA": 2537,
          "EKGYO": 6369, "BAKAB": 6358, "AKBNK": 5957, "EUHOL": 6334, "PENTA": 6338, "KMPUR": 6340, "PNLSN": 6321,
          "ADGYO": 6307, "VESBE": 6303, "GLRMK": 6252, "HEKTS": 5749, "SARAE": 5707, "TUPRS": 6199, "CANTE": 535,
          "PRKAB": 1418, "ETILR": 2910, "CWENE": 3459, "SOKM": 5991, "KUVVA": 5666, "BFREN": 5964, "HUNER": 52,
          "YKBNK": 5878, "SVGYO": 617, "IEYHO": 4057, "ANELE": 5817, "TRHOL": 5363, "ARMGD": 5805, "PEKGY": 2057,
          "GOLTS": 5700, "YIGIT": 2500, "OZATD": 5362, "PCILT": 5688, "SASA": 545, "KUTPO": 641, "BERA": 122,
          "KONTR": 79, "LYDYE": 3692, "UFUK": 3658, "MANAS": 253, "RALYH": 5372, "DUNYH": 5632, "BSOKE": 2588,
          "ESCAR": 4524, "BALSU": 246, "ZOREN": 4882, "EUPWR": 1449, "PAMEL": 4700, "ALKLC": 4227, "AKSA": 1414,
          "PGSUS": 3545, "VKING": 5491, "PKENT": 630, "LYDHO": 5368, "MERCN": 3392, "LRSHO": 1649, "HOROZ": 854,
          "TERA": 4608, "HEDEF": 2894, "HALKB": 4485, "GRTHO": 3212, "DSTKF": 873, "ISSEN": 3157, "KBORU": 3832,
          "GEDIK": 4164, "NUGYO": 290, "AKYHO": 4094, "PASEU": 3029, "OZRDN": 76, "EUYO": 192, "KTLEV": 3187,
          "YUNSA": 345, "SKYMD": 2807, "ASTOR": 3493, "DOGUB": 3533, "GMTAS": 3210, "BURVA": 2915, "KOCMT": 621,
          "TTRAK": 3422, "IHAAS": 525, "KZBGY": 1942, "DOKTA": 2768, "SOKE": 2599, "NIBAS": 1420, "GRSEL": 205,
          "ESEN": 2738, "TSPOR": 445, "BJKAS": 1212, "KUYAS": 725, "CELHA": 3207, "ELITE": 2783, "SAFKR": 2786,
          "ARDYZ": 2790, "BINHO": 40, "CGCAM": 2852, "BKRGY": 2979, "DARDL": 3192, "OTTO": 3190, "ESCOM": 2780,
          "BULGS": 2999, "TEKTU": 2994, "KCAER": 2817, "PETKM": 2968, "TATEN": 1650, "CLEBI": 634, "YYAPI": 227,
          "REEDR": 1781, "IZENR": 1595, "PSDTC": 1374, "ULUSE": 519, "BARMA": 1016, "ZGYO": 1933, "KFEIN": 1648,
          "GOKNR": 138, "BINBN": 1910, "DOAS": 417, "OZSUB": 1148, "CRFSA": 1168, "FORTE": 1194, "BORLS": 663,
          "SKBNK": 1082, "DERHL": 464, "TRILC": 84, "ATEKS": 1048, "ALCTL": 1039, "DOFRB": 835, "AKSEN": 541,
          "GUBRF": 471, "MIATK": 536, "AVHOL": 529, "DURKN": 408, "KOPOL": 160, "ARTMS": 108}
AMBIGUOUS = {"HEDEF", "UFUK", "ESEN", "ELITE", "GEDIK", "TERA", "MANAS"}   # günlük kelime de olabilir: yalnız # / $ ile
MARKETS = {"DXY", "XU100", "Crypto", "FX"}   # hisse dışında gruba gidenler; altın ve gümüş FX'e düşer
# (konu adı, numara, kelimeler) — ilk uyan kazanır; hiçbiri uymazsa Sohbet
TOPICS = [
    ("Halka Arz", 276, ["halka arz"]),
    ("DXY", 5077, ["dxy", "dolar endeksi"]),
    ("XU100", 193, ["xu100", "xu030", "bist", "bist100", "bist30", "endeks", "endekste", "endeksi"]),
    ("Crypto", 115, ["bitcoin", "btc", "ethereum", "eth", "kripto", "altcoin", "coin", "solana"]),
    ("FX", 91, ["dolar", "euro", "usdtry", "eurusd", "parite", "petrol", "brent",
                "altın", "ons", "xauusd", "gümüş", "gümüşte", "xagusd"]),
    ("Haber Akışı", 2, ["son dakika", "savaş", "trump", "saldırı", "ateşkes"]),
]
DEFAULT = ("Sohbet", 14)


def all_codes(state: dict) -> set[str]:
    """Hisse kodları (KAP, haftada bir). state["codes"]: endekstekiler; state["codes_marked"]: KAP'taki diğer şirketler,
    içlerinde günlük kelimeler (DENIZ, KENT) ve borsada olmayanlar da var, yalnız # / $ ile yazılırsa sayılır."""
    week = f"{datetime.now(ISTANBUL):%G-%V}"
    if state.get("codes_week") != week or not state.get("codes_marked"):
        try:
            found = []
            for page in ("Endeksler", "bist-sirketler"):
                r = requests.get(f"https://www.kap.org.tr/tr/{page}", headers={"User-Agent": "Mozilla/5.0"}, timeout=40)
                r.raise_for_status()
                lists = re.findall(r'"stockCode":"([A-Z0-9, ]+)"', r.text.replace('\\"', '"'))
                found.append({c.strip() for x in lists for c in x.split(",") if 4 <= len(c.strip()) <= 6})
            if all(len(c) > 300 for c in found):
                state.update(codes=sorted(found[0]), codes_marked=sorted(found[1] - found[0]), codes_week=week)
        except Exception as exc:
            print(f"Hisse listesi alınamadı: {type(exc).__name__}")
    return set(state.get("codes", [])) | {"SEKUR"}      # endeks sayfasında olmayan, daha önce konusu açılmış hisse


def new_stock(text: str, codes: set[str], known: dict, marked: set[str] = frozenset()) -> str:
    """Konusu olmayan hisse kodu. Yanlışlıkla konu açmamak için kod # / $ ile ya da büyük harfle yazılmış olmalı."""
    clean = re.sub(r"https?://\S+", " ", text)
    letters = [c for c in re.sub(r"[#$]\w+", "", clean) if c.isalpha()]
    shouting = len(letters) > 12 and sum(c.isupper() for c in letters) > 0.6 * len(letters)   # hepsi büyük yazılmış cümle
    for m in re.finditer(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9#$])([#$]?)([A-Za-z0-9]{4,6})(?![A-Za-zÇĞİÖŞÜçğıöşü0-9])", clean):
        mark, code = m.groups()
        if mark and code.upper() in marked and code.upper() not in known:
            return code.upper()
        if code.upper() in codes and code.upper() not in known and code.upper() not in ("ALTIN", *MARKETS) and (mark or (code.isupper() and not shouting)):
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
    found = []
    for m in re.finditer(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9#$])([#$]?)([A-Za-z0-9]{4,6})(?![A-Za-zÇĞİÖŞÜçğıöşü0-9])", clean):
        mark, code = m.groups()
        if code.upper() in stocks and (mark or (code.isupper() and code not in AMBIGUOUS)):
            found.append((m.start(), code))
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


LAST_ERROR = ""


def send(chat: str, thread: str, text: str, preview: str = "") -> bool:
    global LAST_ERROR
    body = {"chat_id": chat, "message_thread_id": int(thread), "text": text, "parse_mode": "HTML",
            "link_preview_options": {"url": preview} if preview else {"is_disabled": True}}
    for _ in range(3):
        r = requests.post(f"https://api.telegram.org/bot{env('TELEGRAM_TOKEN', required=True)}/sendMessage", json=body, timeout=30)
        if r.status_code != 429:
            break
        time.sleep(r.json().get("parameters", {}).get("retry_after", 10) + 1)
    time.sleep(SEND_DELAY)
    LAST_ERROR = "" if r.ok else r.json().get("description", "")
    if not r.ok:
        print("Telegram:", r.status_code, LAST_ERROR)
    return r.ok


def to_others(p: dict, state: dict) -> bool:
    """Başkasına yazılmış mı: @ ile başlayan ya da başkasının gönderisini alıntılayan paylaşım. Kendi alıntıları sayılmaz."""
    if (p.get("text") or "").lstrip().startswith("@") or p.get("in_reply_to_user_id"):
        return True
    for ref in p.get("referenced_tweets") or []:
        if ref.get("type") == "quoted":               # sahibi gönderide yazmaz, ayrıca sorulur (1 okuma ücreti)
            state["read"] += 1
            quoted = api(f"tweets/{ref['id']}", **{"tweet.fields": "author_id"}).get("data") or {}
            return quoted.get("author_id") != state["user_id"]
    return False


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
    params = {"exclude": "replies,retweets", "tweet.fields": "note_tweet,entities,referenced_tweets,in_reply_to_user_id", "max_results": FIRST_COUNT if first else 20}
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
        if p["id"] in state.get("sent", []):
            state["since_id"] = p["id"]
            save_state(STATE, state)
            continue
        name, thread, _ = route(full(p), stocks)
        code = "" if name in stocks else new_stock(full(p), codes, stocks, set(state.get("codes_marked", [])))
        if code and LIVE and (made := create_topic(chat, code)):
            name, thread = code, made
            stocks[code] = made
            state.setdefault("topics", {})[code] = made
            save_state(STATE, state)
        if ONLY_STOCKS and name not in stocks and name not in MARKETS:
            print(f"X: hisse geçmiyor ya da {code} konusu açılamadı, gönderilmedi." if code else "X: hisse ya da piyasa geçmiyor, gönderilmedi.")
            state["since_id"] = p["id"]
            save_state(STATE, state)
            continue
        if name not in stocks and to_others(p, state):
            print("X: başkasına yazılmış, gönderilmedi.")
            state["since_id"] = p["id"]
            save_state(STATE, state)
            continue
        text = url(p)                                 # yalnız bağlantı; önizlemeyi Telegram gösterir
        ok = send(chat, str(thread), text, url(p)) if LIVE else \
            send(chat, TRIAL_THREAD, f"{text}\n<i>deneme: Hacim’de <b>{name}</b> konusuna gidecek</i>", url(p))
        if not ok and LIVE and ONLY_STOCKS:               # konu silinmişse yenisi açılır; Sohbet'e düşmez
            print(f"{name} konusuna gönderilemedi.")
            if name in stocks and "thread not found" in LAST_ERROR and (made := create_topic(chat, name)):
                stocks[name] = made
                state.setdefault("topics", {})[name] = made
                save_state(STATE, state)
                ok = send(chat, str(made), text, url(p))
        elif not ok and LIVE and thread != DEFAULT[1]:      # konu kapanmış/silinmiş olabilir
            print(f"{name} konusuna gönderilemedi, {DEFAULT[0]} konusu deneniyor.")
            ok = send(chat, str(DEFAULT[1]), text, url(p))
        if not ok:
            break
        state["since_id"] = p["id"]
        state["sent"] = [*state.get("sent", []), p["id"]][-50:]
        save_state(STATE, state)


if __name__ == "__main__":
    main()
