"""Forex Factory'nin kırmızı (High) etkili verilerini Telegram'daki FX konusuna gönderir.

Her veri için:
  1. Veri saatinden FX_REMIND_HOURS saat (varsayılan 1) önce hatırlatma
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
            "currency": e.get("currency") or "",
            "stars": stars,
            "actual": fmt(e, "actual"),
            "forecast": fmt(e, "forecast"),
            "previous": fmt(e, "previous"),
            "verdict": verdict,
        })
    return events


# ---------------------------------------------------------------- Forex Factory

FF_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


def fetch_forexfactory_high() -> list[dict]:
    """Forex Factory haftalık takviminden sadece kırmızı (High) etkili olaylar."""
    r = requests.get(FF_URL, headers={"User-Agent": UA}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"Forex Factory HTTP {r.status_code}")
    out = []
    for e in r.json():
        if e.get("impact") != "High" or not e.get("date"):
            continue
        when = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
        cur = e.get("country", "")
        out.append({
            "key": f"ff{when:%Y%m%d%H%M}|{cur}|{e.get('title', '')}",
            "time": when.isoformat(),
            "title": e.get("title", ""),
            "currency": cur,
            "forecast": e.get("forecast", "") or "",
            "previous": e.get("previous", "") or "",
        })
    return out


def _num(text: str):
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(text or ""))
    return float(m.group(0).replace(",", ".")) if m else None


def match_actual(ff: dict, tv_events: list[dict]) -> dict | None:
    """Forex Factory olayını aynı saat + para birimindeki TradingView olayıyla eşleştirir."""
    when = datetime.fromisoformat(ff["time"])
    cands = [t for t in tv_events
             if t.get("currency") == ff["currency"] and abs((t["time"] - when).total_seconds()) <= 120]
    if not cands:
        return None
    if len(cands) == 1:
        return cands[0]
    f = _num(ff["forecast"])
    if f is not None:
        same = [t for t in cands if _num(t["forecast"]) == f]
        if len(same) == 1:
            return same[0]
    p = _num(ff["previous"])
    if p is not None:
        same = [t for t in cands if _num(t["previous"]) == p]
        if len(same) == 1:
            return same[0]
    return None   # emin değilsek yanlış rakam göndermeyelim


def ff_to_event(ff: dict) -> dict:
    return {
        "id": ff["key"], "time": datetime.fromisoformat(ff["time"]), "title": ff["title"],
        "translate": True, "flag": CURRENCY_FLAGS.get(ff["currency"], "🌐"),
        "where": ff["currency"], "currency": ff["currency"], "stars": 3,
        "actual": "", "forecast": ff["forecast"], "previous": ff["previous"], "verdict": "",
    }


# ---------------------------------------------------------------- Mesajlar

def header(e: dict) -> str:
    stars = "🔴" if str(e.get("id", "")).startswith("ff") else "⭐" * e["stars"]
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
        lines.append("Bugün önemli veri yok.")
    for e in events:
        t = e["time"].astimezone(ISTANBUL).strftime("%H:%M")
        title = to_turkish(e["title"]) if e.get("translate") else e["title"]
        extra = " · ".join(x for x in (
            f"Beklenti: {e['forecast']}" if e["forecast"] else "",
            f"Önceki: {e['previous']}" if e["previous"] else "",
        ) if x)
        where = f" <b>{html.escape(e['where'])}</b>" if e.get("where") else ""
        lines.append(f"🕒 <b>{t}</b> {e['flag']}{where} {html.escape(title)}")
        if extra:
            lines.append(f"      {extra}")
    return "\n".join(lines)


def send_daily_digest(events: list[dict], now: datetime, state: dict, thread_id: str) -> None:
    """Her sabah (varsayılan 08:00 TSİ) günün önemli verilerini tek mesajda gönderir."""
    local = now.astimezone(ISTANBUL)
    hour = int(env("FX_DIGEST_HOUR") or 8)
    today = local.date()
    if local.hour < hour or state.get("digest_date") == str(today):
        return
    todays = [e for e in events if e["time"].astimezone(ISTANBUL).date() == today]
    if not todays:                               # önemli veri yoksa mesaj atma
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
    now = datetime.now(timezone.utc)
    state = load_state(STATE)
    first_run = not state.get("ff_high_fetched")
    reported = dict(state.get("reported_ff", {}))
    reminded = dict(state.get("reminded_ff", {}))
    remind_hours = float(env("FX_REMIND_HOURS") or 1)

    # Forex Factory listesini saatte en fazla bir kez yenile (site istek sınırı var)
    fetched = state.get("ff_high_fetched", "")
    if not fetched or now - datetime.fromisoformat(fetched) > timedelta(minutes=55):
        try:
            state["ff_high"] = fetch_forexfactory_high()
            state["ff_high_fetched"] = now.isoformat()
            print(f"Forex Factory: {len(state['ff_high'])} kırmızı olay (bu hafta).")
        except Exception as exc:
            print(f"Forex Factory okunamadı: {exc}")
    high = [ff_to_event(f) for f in state.get("ff_high", [])]
    high.sort(key=lambda e: e["time"])

    # Sabah listesi
    if not first_run and high:
        send_daily_digest(high, now, state, thread_id)

    # Hatırlatma: veri saatinden FX_REMIND_HOURS saat önce (her veri için bir kez)
    window = timedelta(hours=remind_hours)
    if first_run:
        for e in high:                         # ilk turda yaklaşan/geçmiş olayları hatırlatma
            if now >= e["time"] - window:
                reminded[e["id"]] = now.isoformat()
    else:
        for e in high:
            if e["id"] not in reminded and e["time"] - window <= now < e["time"]:
                if send_telegram(reminder_message(e), thread_id):
                    reminded[e["id"]] = now.isoformat()

    # Açıklanan sonuçlar: rakamı TradingView takviminden al
    due = [e for e in high if e["time"] <= now and e["id"] not in reported
           and now - e["time"] < timedelta(hours=6)]
    if first_run:
        for e in high:
            if e["time"] <= now:
                reported[e["id"]] = now.isoformat()
    elif due:
        try:
            tv = fetch_tradingview(now, 1)
        except Exception as exc:
            tv = []
            print(f"TradingView okunamadı: {exc}")
        for e in due:
            m = match_actual({"time": e["time"].isoformat(), "currency": e["currency"],
                              "forecast": e["forecast"], "previous": e["previous"]}, tv)
            if not m or not m["actual"]:
                continue                      # henüz açıklanmadı / eşleşmedi, sonra tekrar dene
            e.update(actual=m["actual"], verdict=m["verdict"])
            if not e["forecast"] and m["forecast"]:
                e["forecast"] = m["forecast"]
            if send_telegram(result_message(e), thread_id):
                reported[e["id"]] = now.isoformat()
    for e in high:                             # 6 saati geçenleri bir daha deneme
        if e["time"] <= now - timedelta(hours=6):
            reported.setdefault(e["id"], now.isoformat())

    cutoff = (now - timedelta(days=8)).isoformat()
    save_state(STATE, {
        "digest_date": state.get("digest_date", ""),
        "ff_high": state.get("ff_high", []),
        "ff_high_fetched": state.get("ff_high_fetched", ""),
        "reported_ff": {k: v for k, v in reported.items() if v >= cutoff},
        "reminded_ff": {k: v for k, v in reminded.items() if v >= cutoff},
    })
    print("İlk çalıştırma: geçmiş olaylar işaretlendi." if first_run else "FX tamam.")


if __name__ == "__main__":
    main()
