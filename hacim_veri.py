"""Hacim Strateji grubuna resmi kaynaktan veri: yalnızca yeni veri yayımlanınca tek mesaj.

- ABD ham petrol stokları (EIA)             -> FX konusu
- TCMB rezervleri, faiz kararı, enflasyon ve aylık işsizlik (TÜİK, EVDS üzerinden) -> Piyasa Yorumu konusu (tek büyük rakamlı kart)
- Her hafta ABD haftalık işsizlik başvuruları: 09:00 duyuru, 1 saat önce hatırlatma, sonuç (DOL) -> FX konusu
- Enflasyondan bir gün önce 19:00: beklenti kartı (TCMB anketi) -> Piyasa Yorumu konusu
- Gün sonu kapanışı: rakamlar elle kapanis.json'a yazılır  -> Piyasa Yorumu konusu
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
from official_bot import FORECASTS, add_forecasts, cell, move, unpack, values_card
from weekly_fx import render, send_photo

STATE = "state_hacim_veri.json"
FX_THREAD, COMMENT_THREAD = "91", "5949"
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


def tr_date(day: date, year: bool = False) -> str:
    months = {i: m for m, i in fx.TR_MONTHS.items()}
    return f"{day.day} {months[day.month]}" + (f" {day.year}" if year else "")


def upper(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def poster(day: date, title: str, big: str, sentence: str, boxes: list[tuple[str, str, str]], source: str, upcoming: str = "") -> str:
    """Ekonomi gündemi kartı: tek büyük rakam, altında küçük kutular. boxes: (başlık, değer, alt yazı)"""
    esc, assets = card.esc, (card.BASE_DIR / "assets").resolve().as_uri()
    fonts = "".join(f"@font-face{{font-family:Inter;font-weight:{w};src:url({assets}/Inter-{f}.otf)}}"
                    for w, f in ((500, "Medium"), (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold")))
    size = min(250, int(1390 / max(len(big), 1)))
    cells = "".join(f"<div class=b><span>{esc(upper(a))}</span><b>{esc(b.replace(' milyar $', ' mlr $'))}</b><i>{esc(c)}</i></div>" for a, b, c in boxes if b)
    weekday = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")[day.weekday()]
    return f"""<!doctype html><html lang=tr><meta charset=utf-8><style>{fonts}
html{{background:#fff}}*{{box-sizing:border-box}}body{{margin:0;width:1080px;font-family:Inter,sans-serif;font-weight:500;color:#fff;background:#0a111d}}
.p{{padding:48px 54px 44px}}.h{{display:flex;justify-content:space-between;align-items:flex-start}}.h img{{width:300px;mix-blend-mode:lighten}}
.h div{{text-align:right;font-size:25px;font-weight:700;letter-spacing:1px;color:#c3c8d2}}.h small{{display:block;font-size:22px;font-weight:500;color:#8b93a3;margin-top:8px}}
.k{{color:#c9973f;font-weight:700;font-size:28px;letter-spacing:3px;margin-top:40px}}.k:before{{content:"";display:inline-block;width:42px;height:5px;background:#c9973f;margin-right:18px;vertical-align:middle}}
h1{{font-size:44px;font-weight:700;margin:26px 0 0;line-height:1.2}}.n{{font-size:{size}px;line-height:1.12;font-weight:800;letter-spacing:-4px;margin:14px 0 10px;white-space:nowrap}}
.t{{font-size:33px;line-height:1.4;color:#a6adba;margin:0}}.g{{display:flex;gap:22px;margin-top:38px}}
.b{{flex:1;min-width:0;background:#121b2d;border:2px solid #2a3650;border-top:5px solid #c9973f;padding:24px 24px 22px}}.b span{{display:block;font-size:21px;font-weight:700;letter-spacing:1px;color:#c9973f}}
.b b{{display:block;font-size:44px;font-weight:800;margin:10px 0 6px;white-space:nowrap}}.b i{{font-style:normal;font-size:23px;color:#8b93a3}}
.u{{font-size:28px;color:#fff;font-weight:600;margin:34px 0 0}}.u em{{font-style:normal;color:#c9973f}}
.f{{background:#060b14;border-top:5px solid #c9973f;padding:34px 54px 28px;font-size:42px;font-weight:700;line-height:1.3}}.f em{{font-style:normal;color:#c9973f}}
.f p{{display:flex;justify-content:space-between;gap:30px;font-size:20px;font-weight:500;color:#8b93a3;margin:24px 0 0}}</style>
<div class=p><div class=h><img src="{assets}/logo.png"><div>{esc(upper(tr_date(day, True)))}<small>{esc(upper(weekday))}</small></div></div>
<div class=k>EKONOMİ GÜNDEMİ</div><h1>{esc(title)}</h1><div class=n>{esc(big)}</div><p class=t>{esc(sentence)}</p>
<div class=g>{cells}</div>{f"<p class=u><em>Sıradaki gündem:</em> {esc(upcoming)}</p>" if upcoming else ""}</div>
<div class=f>Hacim güzeldir,<br><em>Hacimde bizimle güzeldir.</em> 💫<p><span>Yatırım tavsiyesi değildir.</span><span>Kaynak: {esc(source)}</span></p></div></html>"""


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
    day, net, (total, change) = date.fromisoformat(d["period"]), d.get("net"), d["total"]
    page = poster(datetime.now(ISTANBUL).date(), "TCMB toplam rezervi (altın dahil)", total,
                  f"{tr_date(day)} haftasında toplam rezerv, bir önceki haftaya göre {change[1:]} {'arttı' if change[0] == '+' else 'azaldı'}.",
                  [("Döviz", d["fx"][0], f"haftalık {d['fx'][1]}"), ("Altın", d["gold"][0], f"haftalık {d['gold'][1]}")]
                  + ([("Net rezerv", net[0], f"haftalık {net[1]}" if net[1] else "")] if net else []),
                  "TCMB" + (" · net rezerv TCMB verisinden hesaplanmıştır" if net else ""))
    return page, (f"🏦 <b>TCMB Rezervleri</b> ({day:%d.%m.%Y} haftası)\nToplam: <b>{d['total'][0]}</b> ({d['total'][1]})"
                  f" · Döviz: {d['fx'][0]} ({d['fx'][1]}) · Altın: {d['gold'][0]} ({d['gold'][1]})"
                  + (f"\nNet rezerv: <b>{net[0]}</b>" + (f" ({net[1]})" if net[1] else "") if net else ""))


# ------------------------------------------------------------------ Enflasyon (TÜİK)

def period_name(period: str) -> str:
    """'11-2026' -> 'Kasım'"""
    return {i: m for m, i in fx.TR_MONTHS.items()}[int(period[:2])]


def inflation() -> dict:
    """TCMB'nin yayımladığı TÜİK tabloları; ÜFE aynı aya ait değilse boş kalır."""
    root = fx.TCMB + "Istatistikler/Enflasyon+Verileri/"
    cpi = re.findall(r"\b(\d\d-\d{4}) (-?\d+\.\d+) (-?\d+\.\d+)", fx.text(fx.get(root + "Tuketici+Fiyatlari")))
    ppi = {}
    try:
        ppi = {p: v for p, v, _ in re.findall(r"\b(\d\d-\d{4}) (-?\d+\.\d+) (-?\d+\.\d+)", fx.text(fx.get(root + "Uretici+Fiyatlari")))}
    except Exception as exc:
        print(f"ÜFE okunamadı: {type(exc).__name__}")
    period, annual, monthly = cpi[0]
    show = lambda v: fx.pct(float(v), 2)
    return {"period": period, "annual": show(annual), "monthly": show(monthly), "ppi": show(ppi[period]) if period in ppi else "",
            "old": show(cpi[1][1]), "old_period": cpi[1][0], "up": float(annual) - float(cpi[1][1])}


JOBS = {"rate": "TP.MEA.TOPLAM.TIG08", "count": "TP.MEA.TOPLAM.TIG04", "young": "TP.MEA.TOPLAM.08",
        "women": "TP.MEA.KADIN.TIG08", "men": "TP.MEA.ERKEK.TIG08"}      # mevsim etkisinden arındırılmış


def jobs_ready(last: str, now: datetime) -> bool:
    """Veri izleyen ayın sonuna doğru 10:00'da çıkar; o günden itibaren bakılır (öğlene kadar sık, sonra saatte bir)."""
    y, m = map(int, last.split("-"))
    first = date(y + (m + 1) // 12, (m + 1) % 12 + 1, 25)      # sıradaki ayın verisinin çıktığı ay
    return now.date() >= first and 10 <= now.hour < 22 and (now.hour < 12 or now.minute < 6 or last == "2026-10")


def jobs(now: datetime) -> dict | None:
    """Son iki ayın işgücü verisi; serilerden biri henüz güncellenmediyse None."""
    start = now.date() - timedelta(days=150)
    r = requests.get(f"https://evds3.tcmb.gov.tr/igmevdsms-dis/series={'-'.join(JOBS.values())}&startDate={start:%d-%m-%Y}&endDate={now:%d-%m-%Y}&type=json",
                     headers={**fx.UA, "key": env("EVDS_API_KEY")}, timeout=40)
    r.raise_for_status()
    rows = {}
    for x in r.json()["items"]:
        y, m = map(int, x["Tarih"].split("-")[:2])
        values = {k: x.get(s.replace(".", "_")) for k, s in JOBS.items()}
        if values["rate"]:
            rows[f"{y}-{m:02d}"] = values
    last, old = sorted(rows)[-1], sorted(rows)[-2]
    if not all(rows[last].values()) or not all(rows[old].values()):
        return None
    return {"period": last, "old_period": old, "new": {k: float(v) for k, v in rows[last].items()}, "old": {k: float(v) for k, v in rows[old].items()}}


def people(thousands: float) -> str:
    n = round(thousands)
    return (f"{n // 1000} milyon " if n >= 1000 else "") + (f"{n % 1000} bin" if n % 1000 else "")


def jobs_message(d: dict, today: date) -> tuple[str, str]:
    name = {i: m for m, i in fx.TR_MONTHS.items()}
    month, old_month = (name[int(d[k][5:])] for k in ("period", "old_period"))
    new, old = d["new"], d["old"]
    show = lambda src, k: "%" + number(src[k])
    diff, people_diff = round(new["rate"] - old["rate"], 1), round(new["count"]) - round(old["count"])
    rate = (f"{old_month} ayında {show(old, 'rate')} olan oran {show(new, 'rate')} seviyesine {'yükseldi' if diff > 0 else 'geriledi'}."
            if diff else f"Oran {old_month} ayına göre değişmedi.")
    count = f"İşsiz sayısı bir ayda {people(abs(people_diff)).strip()} {'artarak' if people_diff > 0 else 'azalarak'} {people(new['count']).strip()} oldu." if people_diff else ""
    page = poster(today, f"{month} ayı işsizlik oranı", show(new, "rate"), f"{rate} {count}".strip(),
                  [(t, show(new, k), f"{old_month}: {show(old, k)}") for t, k in (("Genç (15-24)", "young"), ("Kadın", "women"), ("Erkek", "men"))],
                  "TÜİK · mevsim etkisinden arındırılmış")
    return page, (f"📊 <b>Türkiye İşsizlik Oranı · {month}</b>\n<b>{show(new, 'rate')}</b> (önceki {show(old, 'rate')})"
                  f" · Genç: {show(new, 'young')} · Kadın: {show(new, 'women')} · Erkek: {show(new, 'men')}")


def next_meeting(now: datetime) -> str:
    try:
        start = datetime(now.year, now.month, now.day, tzinfo=ISTANBUL)
        days = [e["time"] for e in fx.try_tcmb(start, start + timedelta(days=70))]
        return f"TCMB faiz kararı, {tr_date(min(days).astimezone(ISTANBUL).date())}" if days else ""
    except Exception as exc:
        print(f"Sıradaki toplantı okunamadı: {type(exc).__name__}")
        return ""


def inflation_message(d: dict, now: datetime, forecast: str = "") -> tuple[str, str]:
    month, old = period_name(d["period"]), period_name(d["old_period"])
    change = f"{d['old']} seviyesinden {d['annual']} seviyesine {'yükseldi' if d['up'] > 0 else 'geriledi'}" if d["up"] else f"{d['annual']} ile değişmedi"
    page = poster(now.date(), f"{month} ayı yıllık enflasyon (TÜFE)", d["annual"], f"TÜİK verisine göre yıllık enflasyon {old} ayındaki {change}."
                  if d["up"] else f"TÜİK verisine göre yıllık enflasyon {change}.",
                  [("Aylık TÜFE", d["monthly"], month), ("Aylık beklenti", forecast, "TCMB anketi"), ("Yıllık Yİ-ÜFE", d["ppi"], month)],
                  "TÜİK, TCMB", next_meeting(now))
    return page, (f"📊 <b>Enflasyon · {month}</b>\nYıllık TÜFE: <b>{d['annual']}</b> (önceki {d['old']}) · Aylık: <b>{d['monthly']}</b>"
                  + (f" (beklenti {html.escape(forecast)})" if forecast else "") + (f" · Yıllık Yİ-ÜFE: {d['ppi']}" if d["ppi"] else ""))


def inflation_preview(annual: dict, monthly: dict, now: datetime, survey: bool = True) -> tuple[str, str]:
    """Açıklamadan bir gün önceki kart; rakamlar resmi takvimdeki TCMB anketi beklentisi ve önceki veri."""
    day = annual["time"].astimezone(ISTANBUL)
    name = {i: m for m, i in fx.TR_MONTHS.items()}
    month = (day.date().replace(day=1) - timedelta(days=1))
    new, old = name[month.month], name[(month.replace(day=1) - timedelta(days=1)).month]
    page = poster(now.date(), f"Yarın {day:%H:%M}'da {new} enflasyonu açıklanıyor", annual["forecast"],
                  f"Yıllık enflasyon beklentisi. {old} ayında {annual['previous']} olarak açıklanmıştı.",
                  [("Önceki yıllık", annual["previous"], old), ("Aylık beklenti", monthly["forecast"], new), ("Önceki aylık", monthly["previous"], old)],
                  "TÜİK · beklenti: " + ("TCMB anketi" if survey else "piyasa ortalaması"), next_meeting(now))
    return page, (f"📅 <b>Yarın {day:%H:%M} · {new} enflasyonu</b>\nYıllık beklenti: <b>{html.escape(annual['forecast'])}</b> (önceki {html.escape(annual['previous'])})"
                  + (f" · Aylık beklenti: <b>{html.escape(monthly['forecast'])}</b> (önceki {html.escape(monthly['previous'])})" if monthly["forecast"] else ""))


# ------------------------------------------------------------------ TCMB faiz kararı

def today_event(now: datetime, title: str = "TCMB Faiz Kararı", hours: int = 6) -> dict | None:
    """Resmi takvimdeki Türkiye verisi; saati gelmişse."""
    for e in map(unpack, load_state("state_official.json").get("events", {}).values()):
        if e["title"] == title and e["currency"] == "TRY" and e["time"] <= now < e["time"] + timedelta(hours=hours):
            return e
    return None


def rate_message(e: dict) -> tuple[str, str]:
    verb = {" (sabit)": "sabit tuttu", " (artırıldı)": "artırdı", " (indirildi)": "indirdi"}.get(move(e), "açıkladı")
    annual, month = fx.safe(fx.cpi_tr, 0)
    page = poster(e["time"].astimezone(ISTANBUL).date(), "TCMB politika faizi", e["actual"], f"Merkez Bankası politika faizini {verb}.",
                  [("Önceki", e["previous"], "politika faizi"), ("Beklenti", e["forecast"], "TCMB anketi"),
                   ("Yıllık enflasyon", annual, "TÜFE · " + period_name(month) if annual else "")], "TCMB, TÜİK" if annual else "TCMB")
    return page, (f"🏦 <b>TCMB Faiz Kararı</b>: <b>{e['actual']}</b>{move(e)}"
                  + (f" · Beklenti {html.escape(e['forecast'])}" if e["forecast"] else "") + f" · Önceki {html.escape(e['previous'])}")


# ------------------------------------------------------------------ Gün sonu kapanışı (rakamlar elle girilir)

CLOSING = "kapanis.json"   # {"tarih": "2026-12-31", "puan": "11.475,92", "degisim": "3,92", "dolar": "51,68", "cikan": 98, "dusen": 2}


def closing_message(d: dict) -> tuple[str, str]:
    day, change = date.fromisoformat(d["tarih"]), str(d["degisim"]).strip().lstrip("+")
    value = float(change.replace(",", "."))
    title = "BIST 100 günü " + ("yükselişle" if value > 0 else "düşüşle" if value < 0 else "yatay") + " tamamladı"
    shown = ("-" if value < 0 else "") + "%" + change.lstrip("-")
    count = f"; borsa genelinde {d['cikan']} hisse yükseldi, {d['dusen']} hisse düştü" if d.get("cikan") is not None and d.get("dusen") is not None else ""
    rate, rate_day = fx.safe(fx.tcmb_rate)
    page = poster(day, title, shown, f"Endeks {d['puan']} puandan kapandı{count}.",
                  [("BIST 100", d["puan"], f"puan · {tr_date(day)}"), ("Dolar/TL", d.get("dolar", ""), tr_date(day)),
                   ("Politika faizi", rate, "TCMB · " + rate_day.rsplit(" ", 1)[0] if rate else "")], "Borsa İstanbul, TCMB")
    return page, f"📈 <b>Gün sonu · {tr_date(day)}</b>\nBIST 100: <b>{html.escape(d['puan'])}</b> ({shown})" + (f" · Dolar/TL: {html.escape(d['dolar'])}" if d.get("dolar") else "")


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
            if not d["net"] and env("EVDS_API_KEY") and now < fx.at(day + timedelta(days=6), 15, 0, ISTANBUL):
                print("Net rezerv henüz yok, 15:00'e kadar bekleniyor.")
                return
            handle("rezerv", d["period"], COMMENT_THREAD, lambda: reserves_message(d))

    def do_rate():
        e = today_event(now)
        if "faiz" in state and not e:
            return
        value, period = fx.tcmb_rate()
        if value and period:
            handle("faiz", period, COMMENT_THREAD, lambda: rate_message({**e, "actual": value}))

    def do_inflation():
        if "enflasyon" in state and not today_event(now, "TÜFE (yıllık)", 12):
            return
        d, monthly = inflation(), today_event(now, "TÜFE (aylık)", 12)
        handle("enflasyon", d["period"], COMMENT_THREAD, lambda: inflation_message(d, now, monthly["forecast"] if monthly else ""))

    def do_preview():
        if now.hour < 19:
            return
        tomorrow = {e["title"]: e for e in map(unpack, load_state("state_official.json").get("events", {}).values())
                    if e["currency"] == "TRY" and e["time"].astimezone(ISTANBUL).date() == now.date() + timedelta(days=1)}
        survey = bool(tomorrow.get("TÜFE (yıllık)", {}).get("forecast"))      # yoksa onaylanan rakam beklenti.json'dan gelir
        tomorrow = {e["title"]: e for e in add_forecasts(list(tomorrow.values()))}
        annual, monthly = tomorrow.get("TÜFE (yıllık)"), tomorrow.get("TÜFE (aylık)")
        if annual and monthly and annual["forecast"]:
            state.setdefault("enflasyon_on", "")
            handle("enflasyon_on", str(annual["time"].astimezone(ISTANBUL).date()), COMMENT_THREAD, lambda: inflation_preview(annual, monthly, now, survey))

    def do_jobs():
        state.setdefault("issizlik", "2026-10")
        if env("EVDS_API_KEY") and jobs_ready(state["issizlik"], now) and (d := jobs(now)) and d["period"] > state["issizlik"]:
            handle("issizlik", d["period"], COMMENT_THREAD, lambda: jobs_message(d, now.date()))

    def do_closing():
        d = load_state(CLOSING)
        if d.get("tarih") == str(now.date()):                  # yalnız bugünün kapanışı, günde bir kez
            state.setdefault("kapanis", "")
            handle("kapanis", d["tarih"], COMMENT_THREAD, lambda: closing_message(d))

    def do_claims():
        if any("Unemployment Claims" in e["title"] and datetime.fromisoformat(e["time"]).astimezone(ISTANBUL).date() == now.date()
               for e in load_state("state_fx.json").get("ff_high", [])):
            return                                             # bu hafta fx_bot.py gönderiyor, ikinci kez gitmesin
        for e in add_forecasts([unpack(x) for x in load_state("state_official.json").get("events", {}).values()]):
            if e["title"] != "Haftalık İşsizlik Başvuruları" or e["time"].astimezone(ISTANBUL).date() != now.date():
                continue
            day, cols, vals = str(now.date()), ["Beklenti", "Önceki"], [f"<b>{cell(e['forecast'])}</b>", f"<b>{cell(e['previous'])}</b>"]
            if not e["forecast"]:
                cols, vals = cols[1:], vals[1:]
            tail = f"Beklenti {html.escape(e['forecast'])} · " * bool(e["forecast"]) + f"Önceki {html.escape(e['previous'])}"
            name = "<b>ABD Haftalık İşsizlik Başvuruları</b>"
            if 9 <= now.hour and now < e["time"] - timedelta(hours=1):
                state.setdefault("basvuru_duyuru", "")
                handle("basvuru_duyuru", day, FX_THREAD, lambda: (
                    values_card("FX · BUGÜN", "Günün Verisi", [e], cols, lambda _: vals),
                    f"📅 Bugün <b>{e['time'].astimezone(ISTANBUL):%H:%M}</b> {name}\n{tail}"))
            elif e["time"] - timedelta(hours=1) <= now < e["time"]:
                state.setdefault("basvuru_hatirlatma", "")
                handle("basvuru_hatirlatma", day, FX_THREAD, lambda: (
                    values_card("FX · HATIRLATMA", "Yaklaşan Veri", [e], cols, lambda _: vals),
                    f"⏰ <b>{e['time'].astimezone(ISTANBUL):%H:%M}</b> {name}\n{tail}"))
            elif e["time"] <= now < e["time"] + timedelta(hours=6) and state.get("basvuru_sonuc") != day:
                value, period = fx.claims_value()
                if value and e["period"] and period != e["period"]:
                    state.setdefault("basvuru_sonuc", "")
                    handle("basvuru_sonuc", day, FX_THREAD, lambda: (
                        values_card("FX · SONUÇ", "Veri Açıklandı", [e], ["Açıklanan", *cols], lambda _: [f"<b>{card.esc(value)}</b>", *vals]),
                        f"📊 {name}: <b>{html.escape(value)}</b>\n{tail}"))

    for job in (do_oil, do_reserves, do_rate, do_inflation, do_preview, do_jobs, do_closing, do_claims):
        try:
            job()
        except Exception as exc:
            print(f"{job.__name__}: {type(exc).__name__}: {str(exc)[:150]}")


if __name__ == "__main__":
    main()
