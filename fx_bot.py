"""Önemli ekonomik verileri (2 ve 3 yıldız) Telegram'daki FX konusuna gönderir.

Her veri için iki mesaj:
  1. Açıklanmadan önce hatırlatma (varsayılan 2 saat önce)
  2. Açıklanınca sonuç (açıklanan, beklenti, önceki)
  Ayrıca her sabah 08:00'de (FX_DIGEST_HOUR) günün önemli verileri tek liste halinde gelir.

Kaynak: önce TradingView ekonomik takvimi denenir; erişilemezse Investing.com kullanılır.

Ayarlar:
  FX_THREAD_ID     FX konusunun numarası (zorunlu, yoksa adım atlanır)
  FX_MIN_STARS     En az kaç yıldız (varsayılan 2)
  FX_REMIND_HOURS  Kaç saat önce hatırlatılsın (varsayılan 1)
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone

import requests

from common import ISTANBUL, env, load_state, save_state, send_telegram, to_turkish

STATE = "state_fx.json"
MAX_PER_RUN = 40
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

CURRENCY_FLAGS = {
    "USD": "🇺🇸", "EUR": "🇪🇺", "GBP": "🇬🇧", "JPY": "🇯🇵", "CNY": "🇨🇳", "TRY": "🇹🇷",
    "CAD": "🇨🇦", "AUD": "🇦🇺", "NZD": "🇳🇿", "CHF": "🇨🇭", "SEK": "🇸🇪", "NOK": "🇳🇴",
    "DKK": "🇩🇰", "PLN": "🇵🇱", "HUF": "🇭🇺", "CZK": "🇨🇿", "RUB": "🇷🇺", "INR": "🇮🇳",
    "BRL": "🇧🇷", "MXN": "🇲🇽", "ZAR": "🇿🇦", "KRW": "🇰🇷", "SGD": "🇸🇬", "HKD": "🇭🇰",
    "IDR": "🇮🇩", "SAR": "🇸🇦", "ARS": "🇦🇷", "CLP": "🇨🇱", "COP": "🇨🇴", "ILS": "🇮🇱",
}
TV_COUNTRIES = ("US,EU,GB,JP,CN,DE,FR,IT,ES,NL,CA,AU,NZ,CH,TR,RU,IN,BR,MX,ZA,KR,SA,AR,"
                "ID,SE,NO,DK,PL,HU,CZ,HK,SG,IL,CL,CO,AT,BE,IE,PT,GR,FI")


def flag_for_country(code: str) -> str:
    if code == "EU":
        return "🇪🇺"
    if len(code) == 2 and code.isalpha():
        return "".join(chr(127397 + ord(c)) for c in code.upper())
    return "🌐"


# ---------------------------------------------------------------- Investing.com

def fetch_investing(now: datetime, min_stars: int) -> list[dict]:
    from bs4 import BeautifulSoup  # yalnızca burada gerekli

    data = [
        ("dateFrom", (now - timedelta(days=1)).strftime("%Y-%m-%d")),
        ("dateTo", (now + timedelta(days=1)).strftime("%Y-%m-%d")),
        ("timeZone", "55"),  # GMT
        ("timeFilter", "timeOnly"),
        ("currentTab", "custom"),
        ("submitFilters", "1"),
        ("limit_from", "0"),
    ] + [("importance[]", str(s)) for s in range(min_stars, 4)]
    r = None
    for host in ("https://tr.investing.com", "https://www.investing.com"):  # önce Türkçe
        r = requests.post(
            f"{host}/economic-calendar/Service/getCalendarFilteredData",
            data=data, timeout=30,
            headers={
                "User-Agent": UA,
                "X-Requested-With": "XMLHttpRequest",
                "Referer": f"{host}/economic-calendar/",
                "Accept": "application/json, text/javascript, */*; q=0.01",
            },
        )
        if r.status_code == 200:
            break
        print(f"{host}: HTTP {r.status_code}")
    if r is None or r.status_code != 200:
        raise RuntimeError("Investing erişilemedi")
    soup = BeautifulSoup(r.json()["data"], "html.parser")

    events = []
    for row in soup.select("tr.js-event-item"):
        eid = row.get("id", "").replace("eventRowId_", "")
        dt = row.get("data-event-datetime")
        if not eid or not dt:
            continue
        sentiment = row.select_one("td.sentiment")
        stars = 0
        if sentiment:
            m = re.search(r"bull(\d)", sentiment.get("data-img_key", ""))
            stars = int(m.group(1)) if m else len(sentiment.select("i.grayFullBullishIcon"))
        if stars < min_stars:
            continue
        cur_td = row.select_one("td.flagCur")
        currency = cur_td.get_text(strip=True) if cur_td else ""
        flag_span = cur_td.select_one("span[title]") if cur_td else None
        country = flag_span["title"] if flag_span else ""
        name_td = row.select_one("td.event")
        actual_td = row.select_one(f"#eventActual_{eid}")

        def cell(prefix: str) -> str:
            td = row.select_one(f"#{prefix}_{eid}")
            return td.get_text(strip=True).replace("\xa0", "") if td else ""

        verdict = ""
        if actual_td:
            cls = actual_td.get("class", [])
            verdict = "better" if "greenFont" in cls else "worse" if "redFont" in cls else ""
        events.append({
            "id": f"inv{eid}",
            "time": datetime.strptime(dt, "%Y/%m/%d %H:%M:%S").replace(tzinfo=timezone.utc),
            "title": name_td.get_text(" ", strip=True) if name_td else "",
            "flag": CURRENCY_FLAGS.get(currency, "🌐"),
            "where": " ".join(x for x in (country, currency) if x),
            "stars": stars,
            "actual": cell("eventActual"),
            "forecast": cell("eventForecast"),
            "previous": cell("eventPrevious"),
            "verdict": verdict,
        })
    return events


# ---------------------------------------------------------------- TradingView

def fetch_tradingview(now: datetime, min_stars: int) -> list[dict]:
    r = requests.get(
        "https://economic-calendar.tradingview.com/events",
        params={
            "from": (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "to": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "countries": TV_COUNTRIES,
        },
        headers={"Origin": "https://www.tradingview.com",
                 "Referer": "https://www.tradingview.com/", "User-Agent": UA},
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"TradingView HTTP {r.status_code}")
    data = r.json()
    raw = data.get("result", []) if isinstance(data, dict) else data

    def fmt(e: dict, field: str) -> str:
        v = e.get(field)
        if v is None or v == "":
            return ""
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        unit = e.get("unit") or ""
        return f"{v}{e.get('scale') or ''}{unit if unit == '%' else (' ' + unit if unit else '')}"

    events = []
    for e in raw:
        stars = {-1: 1, 0: 2, 1: 3}.get(e.get("importance"), 0)
        if stars < min_stars or not e.get("date"):
            continue
        a, f = e.get("actual"), e.get("forecast")
        verdict = ""
        if isinstance(a, (int, float)) and isinstance(f, (int, float)):
            verdict = "above" if a > f else "below" if a < f else "equal"
        code = e.get("country", "")
        events.append({
            "id": f"tv{e.get('id')}",
            "time": datetime.fromisoformat(e["date"].replace("Z", "+00:00")),
            "title": e.get("title", "") + (f" ({e['period']})" if e.get("period") else ""),
            "translate": True,
            "flag": flag_for_country(code),
            "where": " ".join(x for x in (code, e.get("currency") or "") if x),
            "stars": stars,
            "actual": fmt(e, "actual"),
            "forecast": fmt(e, "forecast"),
            "previous": fmt(e, "previous"),
            "verdict": verdict,
        })
    return events


# ---------------------------------------------------------------- Mesajlar

def header(e: dict) -> str:
    stars = "⭐" * e["stars"]
    where = f" · {html.escape(e['where'])}" if e["where"] else ""
    title = to_turkish(e["title"]) if e.get("translate") else e["title"]
    return f"{e['flag']} <b>{html.escape(title)}</b>\n{stars}{where}"


def reminder_message(e: dict) -> str:
    t = e["time"].astimezone(ISTANBUL).strftime("%d.%m %H:%M")
    return "\n".join([
        f"⏰ <b>Yaklaşan veri</b> — {t} (TSİ)",
        header(e),
        f"Beklenti: {e['forecast'] or '—'} · Önceki: {e['previous'] or '—'}",
    ])


VERDICTS = {
    "better": " ✅ beklentiden iyi", "worse": " 🔻 beklentiden kötü",
    "above": " ⬆️ beklentinin üstünde", "below": " ⬇️ beklentinin altında",
    "equal": " ➡️ beklentiye eşit",
}


def result_message(e: dict) -> str:
    return "\n".join([
        "📊 <b>Veri açıklandı</b>",
        header(e),
        f"<b>Açıklanan: {e['actual']}</b>{VERDICTS.get(e['verdict'], '')}",
        f"Beklenti: {e['forecast'] or '—'} · Önceki: {e['previous'] or '—'}",
    ])


# ---------------------------------------------------------------- Ana akış

def digest_message(events: list[dict], day) -> str:
    lines = [f"📅 <b>Bugünün önemli verileri</b> — {day:%d.%m.%Y}", ""]
    if not events:
        lines.append("Bugün önemli (3 yıldızlı) veri yok.")
    for e in events:
        t = e["time"].astimezone(ISTANBUL).strftime("%H:%M")
        title = to_turkish(e["title"]) if e.get("translate") else e["title"]
        extra = " · ".join(x for x in (
            f"Beklenti: {e['forecast']}" if e["forecast"] else "",
            f"Önceki: {e['previous']}" if e["previous"] else "",
        ) if x)
        lines.append(f"🕒 <b>{t}</b> {e['flag']} {html.escape(title)}")
        if extra:
            lines.append(f"      {extra}")
    lines.append("")
    lines.append("Saatler TSİ. Sonuçlar açıklandıkça ayrı mesajla gelecek.")
    return "\n".join(lines)


def send_daily_digest(events: list[dict], now: datetime, state: dict, thread_id: str) -> None:
    """Her sabah (varsayılan 08:00 TSİ) günün önemli verilerini tek mesajda gönderir."""
    local = now.astimezone(ISTANBUL)
    hour = int(env("FX_DIGEST_HOUR") or 8)
    today = local.date()
    if local.hour < hour or state.get("digest_date") == str(today):
        return
    todays = [e for e in events if e["time"].astimezone(ISTANBUL).date() == today]
    if not todays and today.weekday() >= 5:      # hafta sonu boşsa mesaj atma
        state["digest_date"] = str(today)
        return
    if send_telegram(digest_message(todays, today), thread_id):
        state["digest_date"] = str(today)
        print(f"Günlük liste gönderildi ({len(todays)} veri).")


def main() -> None:
    thread_id = env("FX_THREAD_ID")
    if not thread_id:
        print("FX_THREAD_ID ayarlanmamış, FX adımı atlandı.")
        return
    min_stars = int(env("FX_MIN_STARS") or 2)
    remind = timedelta(hours=float(env("FX_REMIND_HOURS") or 0))  # 0 = tek tek hatırlatma yok
    now = datetime.now(timezone.utc)

    # TradingView daha kararlı olduğu için önce o denenir; olmazsa Investing.
    events, source = None, ""
    for name, fetch in (("TradingView", fetch_tradingview), ("Investing", fetch_investing)):
        try:
            events, source = fetch(now, min_stars), name
            break
        except Exception as exc:  # bir kaynak çalışmazsa diğerine geç
            print(f"{name} kullanılamadı: {exc}")
    if events is None:
        raise SystemExit("HATA: Hiçbir ekonomik takvim kaynağına ulaşılamadı.")
    events.sort(key=lambda e: e["time"])
    print(f"{source}: {len(events)} olay alındı ({min_stars}+ yıldız).")

    state = load_state(STATE)
    first_run = not state

    def as_dict(value) -> dict:
        # Eski sürüm listeleri tutuyordu; yeni sürüm kimlik -> zaman tutar.
        if isinstance(value, dict):
            return dict(value)
        return {k: now.isoformat() for k in value or []}

    reminded = as_dict(state.get("reminded"))
    reported = as_dict(state.get("reported"))
    # Kaynak değişse bile aynı olay iki kez bildirilmesin diye "saat + ülke" bazında sayaç.
    slots_rem = dict(state.get("slots_reminded", {}))
    slots_rep = dict(state.get("slots_reported", {}))
    group_size: dict[str, int] = {}
    for e in events:
        key = f"{e['time']:%Y%m%d%H%M}|{e['flag']}"
        group_size[key] = group_size.get(key, 0) + 1

    if not first_run:
        send_daily_digest(events, now, state, thread_id)

    stamp = now.isoformat()
    sent = 0
    for e in events:
        if sent >= MAX_PER_RUN:
            break
        eid, when = e["id"], e["time"]
        slot = f"{when:%Y%m%d%H%M}|{e['flag']}"
        if first_run:
            if when <= now:
                reminded[eid] = stamp
                if e["actual"]:
                    reported[eid] = stamp
            continue

        if eid not in reminded:
            if slots_rem.get(slot, 0) >= group_size[slot]:
                reminded[eid] = stamp          # başka kaynaktan zaten hatırlatıldı
            elif not remind:
                reminded[eid] = stamp          # tek tek hatırlatma kapalı (günlük liste var)
            elif now < when <= now + remind:
                if send_telegram(reminder_message(e), thread_id):
                    reminded[eid] = stamp
                    slots_rem[slot] = slots_rem.get(slot, 0) + 1
                    sent += 1
            elif when <= now:
                reminded[eid] = stamp          # hatırlatma zamanı kaçtıysa atla

        if e["actual"] and eid not in reported and when <= now:
            if slots_rep.get(slot, 0) >= group_size[slot] or now - when >= timedelta(hours=6):
                reported[eid] = stamp
            elif send_telegram(result_message(e), thread_id):
                reported[eid] = stamp
                slots_rep[slot] = slots_rep.get(slot, 0) + 1
                sent += 1

    # 3 günden eski kayıtları temizle
    cutoff = (now - timedelta(days=3)).isoformat()
    cut_slot = (now - timedelta(days=3)).strftime("%Y%m%d%H%M")
    save_state(STATE, {
        "source": source,
        "digest_date": state.get("digest_date", ""),
        "reminded": {k: v for k, v in reminded.items() if v >= cutoff},
        "reported": {k: v for k, v in reported.items() if v >= cutoff},
        "slots_reminded": {k: v for k, v in slots_rem.items() if k[:12] >= cut_slot},
        "slots_reported": {k: v for k, v in slots_rep.items() if k[:12] >= cut_slot},
    })
    print("İlk çalıştırma: geçmiş olaylar işaretlendi." if first_run else f"{sent} mesaj gönderildi.")


if __name__ == "__main__":
    main()
