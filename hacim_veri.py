"""Hacim Strateji grubuna resmi kaynaktan veri: yalnızca yeni veri yayımlanınca tek mesaj.

- ABD ham petrol stokları (EIA)             -> FX konusu
- TCMB rezervleri ve TCMB faiz kararı       -> Haber Akışı konusu
Net rezerv TCMB EVDS'den okunur (EVDS_API_KEY; yoksa ya da okunamazsa kart net rezerv satırı olmadan gider).
Grup numarası FX_EXTRA'dan okunur. İlk çalışmada yayındaki son veri "gönderilmiş" sayılır.
"""

from __future__ import annotations

import csv
import html
import re
from datetime import date, datetime, timedelta

import requests

import card
import official_fx as fx
from common import ISTANBUL, _send, env, load_state, save_state
from official_bot import FORECASTS, move, unpack
from weekly_fx import render, send_photo

STATE = "state_hacim_veri.json"
FX_THREAD, NEWS_THREAD = "91", "2"
OIL_URL = "https://ir.eia.gov/wpsr/psw00.csv"
RESERVES_URL = fx.TCMB + "Istatistikler/Odemeler+Dengesi+ve+Ilgili+Istatistikler/Uluslararasi+Rezervler+ve+Doviz+Likiditesi"


def number(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def signed(value: float) -> str:
    return ("+" if value > 0 else "") + number(value, 2) + " mn varil"


def short(value: str) -> str:
    return value.replace(" varil", "")


def tr_day(text: str) -> date:
    d, m, y = text.split()
    return date(int(y), fx.TR_MONTHS[m], int(d))


# ------------------------------------------------------------------ Petrol stokları (EIA)

def oil_ready(last: str, now: datetime) -> bool:
    """Veri cuma haftasına aittir, çarşamba 10:30'da (ABD) çıkar; tatilde gecikirse beklemeye devam eder."""
    return not last or now >= fx.at(date.fromisoformat(last) + timedelta(days=12), 10, 30, fx.NY)


def oil() -> dict:
    rows = [r for r in csv.DictReader(fx.get(OIL_URL).splitlines()) if r["Sourcekey"] == "WCESTUS1"]
    rows.sort(key=lambda r: r["Date"])
    a, b, c = (float(r["Value"]) / 1000 for r in rows[-3:])
    return {"period": rows[-1]["Date"], "released": rows[-1]["Release_Date"], "stock": c, "change": c - b, "previous": b - a}


def oil_message(d: dict) -> tuple[str, str]:
    when, week = date.fromisoformat(d["released"]), date.fromisoformat(d["period"])
    forecast = load_state(FORECASTS).get(f"{when}|USD|Ham Petrol Stokları", "")
    head, cells = ["Haftalık değişim"], [f"<span class=big>{short(signed(d['change']))}</span>"]
    if forecast:
        head, cells = head + ["Beklenti"], cells + [card.esc(short(forecast))]
    body = card.table(head + ["Önceki", "Toplam stok"], [cells + [short(signed(d["previous"])), f"{number(d['stock'])} mn"]], first_bold=False)
    page = card.page("FX · SONUÇ", "ABD Ham Petrol Stokları", signed(d["change"]), f"{when:%d.%m.%Y}", body,
                     note=f"mn: milyon varil · {week:%d.%m.%Y} haftası · Kaynak: EIA ({when:%d.%m.%Y})" + (" · Beklenti: piyasa ortalaması" if forecast else ""))
    return page, (f"🛢 <b>ABD Ham Petrol Stokları</b>: <b>{signed(d['change'])}</b>"
                  + (f" · Beklenti {html.escape(forecast)}" if forecast else "") + f" · Önceki {signed(d['previous'])}")


# ------------------------------------------------------------------ TCMB rezervleri

def reserves_ready(last: str, now: datetime) -> bool:
    """Cuma haftasının verisi izleyen perşembe 14:30'da çıkar."""
    return not last or now >= fx.at(date.fromisoformat(last) + timedelta(days=13), 14, 30, ISTANBUL)


def reserves(last: str = "") -> dict | None:
    page = fx.get(RESERVES_URL)
    day = tr_day(re.search(r"Döviz Likiditesi Gelişmeleri\W+(\d{1,2} \w+ \d{4})", fx.text(page)).group(1))
    if last and str(day) <= last:
        return None
    link = html.unescape(re.search(r'href="([^"]*URDL_Geli[^"]*)"', page).group(1))
    body = fx.pdf_text("https://www.tcmb.gov.tr" + link if link.startswith("/") else link, 3)
    if tr_day(re.search(r"Gelişmeleri, (\d{1,2} \w+ \d{4})", body).group(1)) != day:
        raise RuntimeError("rezerv raporu ile sayfanın tarihi farklı")

    def item(start: str) -> tuple[str, str]:
        m = re.search(start + r"[^%]{0,45}?%(\d+,\d+) (artarak|azalarak) (\d+,\d+) milyar", body)
        return m.group(3) + " milyar $", ("+" if m.group(2) == "artarak" else "-") + "%" + m.group(1)

    return {"period": str(day), "total": item("Resmi rezerv varlıkları,"), "fx": item("döviz varlıkları,"),
            "gold": item("altın cinsinden rezerv varlıkları")}


def evds(series: str, start: date, end: date) -> dict[date, float]:
    r = requests.get(f"https://evds3.tcmb.gov.tr/igmevdsms-dis/series={series}&startDate={start:%d-%m-%Y}&endDate={end:%d-%m-%Y}&type=json",
                     headers={**fx.UA, "key": env("EVDS_API_KEY")}, timeout=40)
    r.raise_for_status()
    name = series.replace(".", "_")
    return {datetime.strptime(x["Tarih"], "%d-%m-%Y").date(): float(x[name]) for x in r.json()["items"] if x.get(name)}


def net_reserves(day: date) -> tuple[str, str] | None:
    """Net uluslararası rezerv: TCMB'nin haftalık serisi (bin TL) / aynı günün TCMB dolar alış kuru."""
    if not env("EVDS_API_KEY"):
        return None
    try:
        start = day - timedelta(days=14)
        net, usd = evds("TP.AB.N06", start, day), evds("TP.DK.USD.A.YTL", start, day)
        if day not in net:
            return None
        value = {d: v / 1e6 / usd[max(k for k in usd if k <= d)] for d, v in net.items() if d >= day - timedelta(days=7)}
        old = value.get(day - timedelta(days=7))
        change = (value[day] / old - 1) * 100 if old and old > 0 else None
        return number(value[day]) + " milyar $", "" if change is None else ("+" if change > 0 else "-") + "%" + number(abs(change))
    except Exception as exc:
        print(f"Net rezerv okunamadı: {type(exc).__name__}")
        return None


def reserves_message(d: dict) -> tuple[str, str]:
    day = date.fromisoformat(d["period"])
    net = d.get("net")
    rows = [[f"<b>{name}</b>", f"<b>{d[k][0]}</b>", f"<span class={'up' if d[k][1][:1] == '+' else 'down'}>{d[k][1] or '—'}</span>"]
            for name, k in (("Toplam rezerv (altın dahil)", "total"), ("Döviz", "fx"), ("Altın", "gold"), ("Net rezerv", "net")) if d.get(k)]
    page = card.page("TÜRKİYE · HAFTALIK VERİ", "TCMB Rezervleri", d["total"][0], f"{day:%d.%m.%Y} haftası",
                     card.table(["Kalem", "Tutar", "Haftalık değişim"], rows, first_bold=False),
                     note="Kaynak: TCMB" + (" · Net rezerv TCMB verisinden hesaplanmıştır" if net else ""))
    return page, (f"🏦 <b>TCMB Rezervleri</b> ({day:%d.%m.%Y} haftası)\nToplam: <b>{d['total'][0]}</b> ({d['total'][1]})"
                  f" · Döviz: {d['fx'][0]} ({d['fx'][1]}) · Altın: {d['gold'][0]} ({d['gold'][1]})"
                  + (f"\nNet rezerv: <b>{net[0]}</b>" + (f" ({net[1]})" if net[1] else "") if net else ""))


# ------------------------------------------------------------------ TCMB faiz kararı

def rate_event(now: datetime) -> dict | None:
    """Resmi takvimdeki bugünkü karar; saati gelmişse."""
    for e in map(unpack, load_state("state_official.json").get("events", {}).values()):
        if e["title"] == "TCMB Faiz Kararı" and e["time"] <= now < e["time"] + timedelta(hours=6):
            return e
    return None


def rate_message(e: dict) -> tuple[str, str]:
    has = bool(e["forecast"])
    body = card.table(["Karar", *(["Beklenti"] if has else []), "Önceki"],
                      [[f"<span class=big>{e['actual']}</span>{move(e)}", *([card.esc(e["forecast"])] if has else []), card.esc(e["previous"])]],
                      first_bold=False)
    page = card.page("TÜRKİYE · FAİZ KARARI", "TCMB Politika Faizi", e["actual"], f"{e['time'].astimezone(ISTANBUL):%d.%m.%Y · %H:%M} TSİ",
                     body, note="Kaynak: TCMB" + (" · Beklenti: TCMB anketi" if has else ""))
    return page, (f"🏦 <b>TCMB Faiz Kararı</b>: <b>{e['actual']}</b>{move(e)}"
                  + (f" · Beklenti {html.escape(e['forecast'])}" if has else "") + f" · Önceki {html.escape(e['previous'])}")


# ------------------------------------------------------------------ Gönderim

def send(chat: str, thread: str, message: tuple[str, str]) -> bool:
    page, caption = message
    try:
        if send_photo(render(page), caption, chat, thread):
            return True
    except Exception as exc:
        print(f"Görsel çizilemedi, yazıyla gönderiliyor: {type(exc).__name__}")
    return _send(caption, chat, thread)


def main(now: datetime | None = None) -> None:
    chat = env("FX_EXTRA").split(",")[0].strip().rpartition(":")[0]
    if not chat:
        return
    now = now or datetime.now(ISTANBUL)
    state = load_state(STATE)

    def handle(name: str, period: str, thread: str, build) -> None:
        if state.get(name) == period:
            return
        if name not in state:
            print(f"{name}: başlangıç {period}, gönderilmedi.")
        elif send(chat, thread, build()):
            print(f"{name}: {period} gönderildi.")
        else:
            return
        state[name] = period
        save_state(STATE, state)

    def do_oil():
        if oil_ready(state.get("petrol", ""), now):
            d = oil()
            if d["period"] > state.get("petrol", ""):
                handle("petrol", d["period"], FX_THREAD, lambda: oil_message(d))

    def do_reserves():
        if reserves_ready(state.get("rezerv", ""), now) and (d := reserves(state.get("rezerv", ""))):
            day = date.fromisoformat(d["period"])
            d["net"] = net_reserves(day)
            if not d["net"] and env("EVDS_API_KEY") and now < fx.at(day + timedelta(days=13), 15, 0, ISTANBUL):
                print("Net rezerv henüz yok, 15:00'e kadar bekleniyor.")
                return
            handle("rezerv", d["period"], NEWS_THREAD, lambda: reserves_message(d))

    def do_rate():
        e = rate_event(now)
        if "faiz" in state and not e:
            return
        value, period = fx.tcmb_rate()
        if value and period:
            handle("faiz", period, NEWS_THREAD, lambda: rate_message({**e, "actual": value}))

    for job in (do_oil, do_reserves, do_rate):
        try:
            job()
        except Exception as exc:
            print(f"{job.__name__}: {type(exc).__name__}: {str(exc)[:150]}")


if __name__ == "__main__":
    main()
