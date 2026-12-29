"""Ekonomik takvim: tarih ve rakamlar doğrudan resmi kurumlardan.

ABD: BLS, BEA, Census, Fed, Çalışma Bakanlığı (DOL) · Avrupa: Eurostat, ECB
İngiltere: ONS, BoE · Türkiye: TÜİK, TCMB
Kurumlar piyasa beklentisi yayımlamaz; yalnız Türkiye için TCMB'nin Piyasa Katılımcıları Anketi kullanılır. Bir kaynak okunamazsa
yalnızca onun satırları eksik olur ve kaynağın adı yazdırılır.
"""

from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

import requests

from common import ISTANBUL

UA = {"User-Agent": "Mozilla/5.0 (compatible; kap-bot)"}
NY, LONDON, FRANKFURT = ZoneInfo("America/New_York"), ZoneInfo("Europe/London"), ZoneInfo("Europe/Berlin")
EN_MONTHS = {m: i for i, m in enumerate(
    "January February March April May June July August September October November December".split(), 1)}
TR_MONTHS = {m: i for i, m in enumerate(
    "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split(), 1)}
TCMB = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/"


@lru_cache(maxsize=None)
def get(url: str) -> str:
    r = requests.get(url, headers=UA, timeout=40)
    r.raise_for_status()
    return r.content.decode("utf-8-sig", "replace")


def text(page: str) -> str:
    page = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(page))


@lru_cache(maxsize=None)
def pdf_text(url: str, pages: int = 99) -> str:
    import io
    try:
        import pypdf
    except ImportError:
        import subprocess, sys
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf"], check=True)
        import pypdf
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    return re.sub(r"\s+", " ", " ".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(r.content)).pages[:pages]))


def pct(value: float, digits: int = 1) -> str:
    return f"%{value:.{digits}f}".replace(".", ",").replace("%-", "-%")


def at(day: date, hour: int, minute: int, zone) -> datetime:
    return datetime.combine(day, time(hour, minute), zone)


def row(when, currency, title, stars, previous, period, source, ref=None, forecast="") -> dict:
    """ref: açıklanınca yeni değeri okuyacak fonksiyonun adı ve girdileri (latest() kullanır)."""
    return {"time": when, "currency": currency, "title": title, "stars": stars, "forecast": forecast,
            "previous": previous or "", "period": period or "", "source": source, "ref": ref}


# ------------------------------------------------------------------ ABD: BLS

BLS_SERIES = {"nfp": "CES0000000001", "unemp": "LNS14000000", "wage": "CES0500000003", "jolts": "JTS000000000000000JOL",
              "cpi": "CUSR0000SA0", "cpi_nsa": "CUUR0000SA0", "core": "CUSR0000SA0L1E", "core_nsa": "CUUR0000SA0L1E",
              "ppi": "WPSFD4", "core_ppi": "WPSFD49104"}


@lru_cache(maxsize=None)
def bls_data() -> dict:
    """Seri kodu -> [(yıl, ay, değer)], yeniden eskiye."""
    r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", json={"seriesid": list(BLS_SERIES.values())},
                      headers=UA, timeout=40)
    r.raise_for_status()
    j = r.json()
    if j.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError("BLS: " + "; ".join(j.get("message", []))[:120])
    out = {}
    for s in j["Results"]["series"]:
        out[s["seriesID"]] = [(int(d["year"]), int(d["period"][1:]), float(d["value"])) for d in s["data"]
                              if d["period"][1:] != "13" and re.fullmatch(r"[\d.]+", d["value"])]
    return out


def bls(key: str, how: str) -> tuple[str, str]:
    """(gösterim, dönem) — how: level, diff, mom, yoy"""
    data = bls_data()[BLS_SERIES[key]]
    y, m, v = data[0]
    values = {(a, b): c for a, b, c in data}
    period = f"{m:02d}/{y}"
    if how == "yoy":
        base = values.get((y - 1, m))
        return (pct((v / base - 1) * 100) if base else ""), period
    base = values.get((y, m - 1) if m > 1 else (y - 1, 12))
    if how == "level":
        return pct(v), period
    if how == "million":
        return f"{v / 1000:.2f} mn".replace(".", ","), period
    if base is None:                       # aradaki ay hiç yayımlanmamış
        return "", period
    if how == "diff":
        return f"{v - base:.0f} bin", period
    return pct((v / base - 1) * 100), period


BLS_RELEASES = {
    "Employment Situation": [("Tarım Dışı İstihdam", 3, "nfp", "diff"), ("İşsizlik Oranı", 3, "unemp", "level"),
                             ("Ortalama Saatlik Kazançlar (aylık)", 3, "wage", "mom")],
    "Consumer Price Index": [("TÜFE (aylık)", 3, "cpi", "mom"), ("TÜFE (yıllık)", 3, "cpi_nsa", "yoy"),
                             ("Çekirdek TÜFE (aylık)", 3, "core", "mom"), ("Çekirdek TÜFE (yıllık)", 2, "core_nsa", "yoy")],
    "Producer Price Index": [("ÜFE (aylık)", 3, "ppi", "mom"), ("Çekirdek ÜFE (aylık)", 2, "core_ppi", "mom")],
    "Job Openings and Labor Turnover Survey": [("JOLTS Açık İş Sayısı", 3, "jolts", "million")],
}


def us_bls(start, end):
    for ev in get("https://www.bls.gov/schedule/news_release/bls.ics").split("BEGIN:VEVENT")[1:]:
        d = re.search(r"DTSTART[^:]*:(\d{8}T\d{4})", ev)
        name = re.search(r"SUMMARY[^:]*:(.*)", ev).group(1).strip()
        if not d or name not in BLS_RELEASES:
            continue
        when = datetime.strptime(d.group(1), "%Y%m%dT%H%M").replace(tzinfo=NY)
        if start <= when < end:
            for title, stars, key, how in BLS_RELEASES[name]:
                value, period = safe(bls, key, how)
                yield row(when, "USD", title, stars, value, period, "BLS", ["bls", key, how])


# ------------------------------------------------------- ABD: DOL, BEA, Census, Fed

def us_holidays(year: int) -> set[date]:
    def nth(month, weekday, n):
        d = date(year, month, 1)
        return d + timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))
    fixed = [date(year, 1, 1), date(year, 6, 19), date(year, 7, 4), date(year, 11, 11), date(year, 12, 25)]
    return {nth(11, 3, 4), *(d - timedelta(days=1) if d.weekday() == 5 else d for d in fixed)}


def us_claims(start, end):
    """Haftalık işsizlik başvuruları: perşembe 08:30 (ABD); perşembe tatilse çarşamba."""
    day = start.date()
    while day < end.date():
        if day.weekday() == 3:
            closed = day in us_holidays(day.year) or (day.month, day.day) == (12, 24)
            when = at(day - timedelta(days=1) if closed else day, 8, 30, NY)
            value, period = safe(claims_value)
            yield row(when, "USD", "Haftalık İşsizlik Başvuruları", 3, value, period, "DOL", ["claims_value"])
        day += timedelta(days=1)


@lru_cache(maxsize=None)
def claims_value() -> tuple[str, str]:
    """Son haftalık bültenin ilk sayfası (PDF)."""
    page = pdf_text("https://www.dol.gov/ui/data.pdf", 1)
    m = re.search(r"week ending ([A-Z][a-z]+ \d{1,2}), the advance figure for seasonally adjusted initial claims was ([\d,]+)", page)
    return f"{int(m.group(2).replace(',', '')) // 1000} bin", m.group(1)


@lru_cache(maxsize=None)
def bea_items() -> dict:
    out = {}
    for item in re.findall(r"(?s)<item\b.*?</item>", get("https://apps.bea.gov/rss/rss.xml")):
        title = html.unescape(re.search(r"<title>(.*?)</title>", item).group(1))
        out.setdefault(title.split(",")[0].split(" (")[0], (title, item))
    return out


def bea_value(name: str) -> tuple[str, str]:
    name = {"Gross Domestic Product": "GDP"}.get(name, name)
    title, item = bea_items()[name]
    period = title.rsplit(", ", 1)[-1]
    body = text(re.search(r"(?s)<description>(.*?)</description>", item).group(1).replace("<![CDATA[", "").replace("]]>", ""))
    if name == "Personal Income and Outlays":
        page = text(get(re.search(r"<link>(.*?)</link>", item).group(1)))
        m = re.search(r"[Ee]xcluding food and energy, the PCE price index (increased|decreased|rose|fell) (\d+\.\d+) percent", page)
    elif name == "GDP":
        m = re.search(r"\(?GDP\)? (increased|decreased) at an annual rate of (\d+\.\d+) percent", body)
    else:
        m = re.search(r"\$(\d+\.\d+) billion in " + period.split()[0], body)     # ilk geçen, son ay
        return (f"-{m.group(1).replace('.', ',')} mr $" if m else ""), period
    if not m:
        return "", period
    return pct(float(m.group(2)) * (-1 if m.group(1) in ("decreased", "fell") else 1)), period


BEA_RELEASES = {"Gross Domestic Product": ("GSYİH (çeyreklik, yıllıklandırılmış)", 3),
                "Personal Income and Outlays": ("Çekirdek PCE Fiyat Endeksi (aylık)", 3),
                "U.S. International Trade in Goods and Services": ("Dış Ticaret Dengesi", 2)}


def us_bea(start, end):
    data = json.loads(get("https://apps.bea.gov/API/signup/release_dates.json"))
    for name, (title, stars) in BEA_RELEASES.items():
        for d in data[name]["release_dates"]:
            when = datetime.fromisoformat(d)
            if start <= when < end:
                value, period = safe(bea_value, name)
                yield row(when, "USD", title, stars, value, period, "BEA", ["bea_value", name])


CENSUS_RELEASES = {
    "Advance Monthly Sales for Retail and Food Services": ("Perakende Satışlar (aylık)", 3, "Advance Monthly Sales for Retail"),
    "Advance Report on Durable Goods": ("Dayanıklı Mal Siparişleri (aylık)", 2, "Advance Monthly Manufacturers"),
    "Full Report - Manufacturers": ("Fabrika Siparişleri (aylık)", 2, "Manufacturers' Shipments"),
    "New Residential Sales": ("Yeni Konut Satışları (aylık)", 2, "New Home Sales"),
}


def census_value(feed_title: str) -> tuple[str, str]:
    for item in re.findall(r"(?s)<item>.*?</item>", get("https://www.census.gov/economic-indicators/indicator.xml")):
        title = html.unescape(re.search(r"<title>(.*?)</title>", item).group(1)).replace("’", "'").strip()
        if title.startswith(feed_title):
            m = re.search(r"<br>\s*([A-Z][a-z]+ \d{4})[^:]*: ([+-]?\d+\.\d+)\D*%", item)
            return (pct(float(m.group(2))), m.group(1)) if m else ("", "")
    return "", ""


def us_census(start, end):
    page = get("https://www.census.gov/economic-indicators/calendar-listview.html")
    for tr in re.findall(r"(?s)<tr.*?</tr>", page):
        line = text(tr).strip()
        m = re.search(r"([A-Z][a-z]+) (\d{1,2}), (\d{4}) (\d{1,2}):(\d{2}) (AM|PM)", line)
        if not m or m.group(1) not in EN_MONTHS:
            continue
        hour = int(m.group(4)) % 12 + (12 if m.group(6) == "PM" else 0)
        when = at(date(int(m.group(3)), EN_MONTHS[m.group(1)], int(m.group(2))), hour, int(m.group(5)), NY)
        for name, (title, stars, feed) in CENSUS_RELEASES.items():
            if line.startswith(name) and start <= when < end:
                value, period = safe(census_value, feed)
                yield row(when, "USD", title, stars, value, period, "Census", ["census_value", feed])


def fed_rate() -> tuple[str, str]:
    for link in re.findall(r"<link>(?:<!\[CDATA\[)?(https?://[^<\]]*monetary\d{8}a\.htm)", get("https://www.federalreserve.gov/feeds/press_monetary.xml")):
        m = re.search(r"target range for the federal funds rate (?:at|to|by[^.]*?to) ([\d\-–/‑ ]+?) to ([\d\-–/‑ ]+?) percent", text(get(link)))
        if m:
            def number(s):
                whole, _, frac = re.sub(r"[–‑ ]", "-", s.strip()).partition("-")
                a, _, b = frac.partition("/")
                return int(whole) + (int(a) / int(b) if b else 0)
            return pct(number(m.group(2)), 2), re.search(r"(\d{8})a", link).group(1)
    return "", ""


def fed_ip() -> tuple[str, str]:
    page = text(get("https://www.federalreserve.gov/releases/g17/current/default.htm"))
    m = re.search(r"Industrial production (?:\(IP\) )?(.{0,40}?)(\d+\.\d+) percent in ([A-Z][a-z]+)", page)
    down = re.search(r"declin|decreas|fell|down|slipp|dropp|contract", m.group(1))
    return pct(float(m.group(2)) * (-1 if down else 1)), m.group(3)


def us_fed(start, end):
    for e in json.loads(get("https://www.federalreserve.gov/json/calendar.json"))["events"]:
        title, clock = html.unescape(e.get("title") or ""), re.match(r"(\d{1,2}):(\d{2}) ([ap])", e.get("time") or "")
        if not clock or not e.get("month"):
            continue
        name = None
        if title == "FOMC Meeting":
            name = ("Fed Faiz Kararı", 3)
        elif title == "FOMC Press Conference":
            name = ("Fed Basın Toplantısı", 3)
        elif title.startswith("FOMC Minutes"):
            name = ("FOMC Toplantı Tutanakları", 3)
        elif e.get("type") in ("Speeches", "Testimony"):
            who = re.search(r" - (Chair(?:man|woman)?) (.+)$", title)
            if who:
                name = (f"Fed Başkanı {who.group(2).split()[-1]} Konuşması", 3)
        elif title.startswith("G.17"):
            name = ("Sanayi Üretimi (aylık)", 2)
        if not name:
            continue
        year, month = map(int, e["month"].split("-"))
        hour = int(clock.group(1)) % 12 + (12 if clock.group(3) == "p" else 0)
        for d in re.findall(r"\d+", str(e.get("days", ""))):
            when = at(date(year, month, int(d)), hour, int(clock.group(2)), NY)
            if start <= when < end:
                fn = {"Fed Faiz Kararı": fed_rate, "Sanayi Üretimi (aylık)": fed_ip}.get(name[0])
                value, period = safe(fn) if fn else ("", "")
                yield row(when, "USD", *name, value, period, "Fed", [fn.__name__] if fn else None)


# ------------------------------------------------------------------ Euro Bölgesi

def eurostat_value(dataset: str, query: str) -> tuple[str, str]:
    j = json.loads(get("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
                       f"{dataset}?format=JSON&geo=EA&lastTimePeriod=3&{query}"))
    if not j["value"]:
        j = json.loads(get("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
                           f"{dataset}?format=JSON&geo=EA21&lastTimePeriod=3&{query}"))
    if [n for n, k in zip(j["size"], j["id"]) if k != "time" and n != 1]:
        raise RuntimeError(f"{dataset}: tek seri dönmedi")
    times = {i: t for t, i in j["dimension"]["time"]["category"]["index"].items()}
    last = max(int(i) for i in j["value"])
    return pct(j["value"][str(last)]), times[last]


EUROSTAT = {
    "Flash estimate inflation euro area": [("Öncü TÜFE (yıllık)", 3, "prc_hicp_minr", "unit=RCH_A&coicop18=TOTAL"),
                                           ("Öncü Çekirdek TÜFE (yıllık)", 3, "prc_hicp_minr", "unit=RCH_A&coicop18=TOT_X_NRG_FOOD")],
    "Unemployment": [("İşsizlik Oranı", 2, "une_rt_m", "s_adj=SA&age=TOTAL&sex=T&unit=PC_ACT")],
    "Retail trade": [("Perakende Satışlar (aylık)", 2, "sts_trtu_m", "indic_bt=VOL_SLS&nace_r2=G47&s_adj=SCA&unit=PCH_PRE")],
    "Industrial production": [("Sanayi Üretimi (aylık)", 2, "sts_inpr_m", "indic_bt=PRD&nace_r2=B-D&s_adj=SCA&unit=PCH_PRE")],
}


def eur_eurostat(start, end):
    a, b = (d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") for d in (start, end))
    for e in json.loads(get("https://ec.europa.eu/eurostat/o/calendars/eventsJson"
                            f"?start={a}&end={b}&timeZone=UTC&theme=0&category=0")):
        if not e.get("euroind") or e.get("title") not in EUROSTAT:
            continue
        when = at(date.fromisoformat(e["start"][:10]), 11, 0, FRANKFURT)     # bültenler 11:00 CET
        if start <= when < end:
            for title, stars, dataset, query in EUROSTAT[e["title"]]:
                value, period = safe(eurostat_value, dataset, query)
                yield row(when, "EUR", title, stars, value, period, "Eurostat", ["eurostat_value", dataset, query])


def ecb_rate() -> tuple[str, str]:
    """Son para politikası kararındaki mevduat faizi ve karar tarihi."""
    root, year = "https://www.ecb.europa.eu", datetime.now(FRANKFURT).year
    for y in (year, year - 1):                   # yılın ilk kararına kadar yeni yılın sayfası boş ya da yok
        try:
            links = re.findall(r'href="([^"]*ecb\.mp(\d{6})[^"]*\.en\.html)"', get(f"{root}/press/govcdec/mopo/{y}/html/index_include.en.html"))
        except requests.HTTPError:
            links = []
        if links:
            link, day = max(links, key=lambda x: x[1])
            m = re.search(r"interest rates? on the deposit facility.{0,160}?(\d+\.\d+)%", text(get(root + link if link.startswith("/") else link)))
            return pct(float(m.group(1)), 2), day
    return "", ""


def eur_ecb(start, end):
    page = text(get("https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html"))
    for d, m, y in re.findall(r"(\d\d)/(\d\d)/(\d{4}) Governing Council of the ECB: monetary policy meeting(?:(?!\d\d/\d\d/\d{4}).)*?followed by press conference", page):
        day = date(int(y), int(m), int(d))
        when = at(day, 14, 15, FRANKFURT)
        if start <= when < end:
            yield row(when, "EUR", "ECB Faiz Kararı", 3, *safe(ecb_rate), "ECB", ["ecb_rate"])
            yield row(at(day, 14, 45, FRANKFURT), "EUR", "ECB Basın Toplantısı", 3, "", "", "ECB")


# ------------------------------------------------------------------ İngiltere

ONS = {"TÜFE (yıllık)": (3, "economy/inflationandpriceindices/timeseries/d7g7/mm23"),
       "İşsizlik Oranı": (2, "employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/mgsx/lms"),
       "GSYİH (aylık)": (3, "economy/grossdomesticproductgdp/timeseries/ecyx/mgdp")}


def ons_value(path: str) -> tuple[str, str]:
    last = json.loads(get(f"https://www.ons.gov.uk/{path}/data"))["months"][-1]
    return pct(float(last["value"])), last["date"]


def gbp_ons(start, end):
    for title, (stars, path) in ONS.items():
        j = json.loads(get(f"https://www.ons.gov.uk/{path}/data"))
        d = re.match(r"(\d{1,2}) ([A-Z][a-z]+) (\d{4})", j["description"].get("nextRelease", ""))
        if not d:
            continue
        when = at(date(int(d.group(3)), EN_MONTHS[d.group(2)], int(d.group(1))), 7, 0, LONDON)
        if start <= when < end:
            yield row(when, "GBP", title, stars, *ons_value(path), "ONS", ["ons_value", path])


def boe_rate() -> tuple[str, str]:
    page = text(get("https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates"))
    m = re.search(r"(\d{1,2} [A-Z][a-z]+ \d{4}) Bank [Rr]ate (?:\w+ ){1,3}(?:at|to) (\d+(?:\.\d+)?)%", page)
    return pct(float(m.group(2)), 2), m.group(1)


def gbp_boe(start, end):
    page = text(get("https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates"))
    for year, block in re.findall(r"(\d{4}) (?:confirmed|provisional) dates (.*?)(?=\d{4} (?:confirmed|provisional) dates|Monetary Policy Committee Reports|$)", page):
        for d, m in re.findall(r"Thursday (\d{1,2}) ([A-Z][a-z]+)", block):
            when = at(date(int(year), EN_MONTHS[m], int(d)), 12, 0, LONDON)
            if start <= when < end:
                yield row(when, "GBP", "BoE Faiz Kararı", 3, *safe(boe_rate), "BoE", ["boe_rate"])


# ------------------------------------------------------------------ Türkiye

def cpi_tr(which: int) -> tuple[str, str]:
    """TCMB'nin yayımladığı TÜİK tablosu; which: 0 yıllık, 1 aylık."""
    page = text(get(TCMB + "Istatistikler/Enflasyon+Verileri/Tuketici+Fiyatlari"))
    m = re.search(r"\b(\d\d-\d{4}) (\d+\.\d+) (-?\d+\.\d+)", page)
    return pct(float(m.group(2 + which)), 2), m.group(1)


def tuik_cpi_day(year: int, month: int) -> tuple[date, bool]:
    """TÜFE günü: TÜİK takvimi; okunamazsa ayın 3'ü, hafta sonuysa pazartesi. (gün, takvimden mi)"""
    try:
        page = text(get("https://www.tuik.gov.tr/Kurumsal/Veri_Takvimi"))
        for d, m, y in re.findall(r"Tüketici Fiyat Endeksi(?:(?!Endeksi|İstatistik).)*?Tarih ?: ?(\d\d)-(\d\d)-(\d{4})", page):
            if (int(y), int(m)) == (year, month):
                return date(year, month, int(d)), True
    except Exception as exc:
        print(f"TÜİK takvimi okunamadı ({type(exc).__name__}), ayın 3'ü kuralı kullanılıyor.")
    day = date(year, month, 3)
    return day + timedelta(days=max(0, 7 - day.weekday()) if day.weekday() >= 5 else 0), False


def try_tuik(start, end):
    days = range((end - start).days + 1)
    for y, m in sorted({((start + timedelta(days=n)).year, (start + timedelta(days=n)).month) for n in days}):
        when = at(tuik_cpi_day(y, m)[0], 10, 0, ISTANBUL)
        if start <= when < end:
            annual, monthly = cpi_forecast(when.date())
            yield row(when, "TRY", "TÜFE (yıllık)", 3, *safe(cpi_tr, 0), "TÜİK", ["cpi_tr", 0], annual)
            yield row(when, "TRY", "TÜFE (aylık)", 3, *safe(cpi_tr, 1), "TÜİK", ["cpi_tr", 1], monthly)


def tcmb_rate() -> tuple[str, str]:
    """Son 'Faiz Oranlarına İlişkin Basın Duyurusu'ndaki politika faizi ve duyuru tarihi."""
    year = datetime.now(ISTANBUL).year
    for y in (year, year - 1):
        try:
            links = re.findall(r'(?s)<a[^>]+href="([^"]*DUY\d{4}-(\d+))"[^>]*>((?:(?!</a>).)*?Faiz Oranlarına İlişkin.*?)</a>',
                               get(TCMB + f"Duyurular/Basin/{y}"))
        except requests.HTTPError:
            links = []
        if links:
            page = text(get("https://www.tcmb.gov.tr" + max(links, key=lambda x: int(x[1]))[0]))
            day = re.search(r"Sayı: \S+ (\d{1,2} \w+ \d{4})", page).group(1)
            decision = re.search(r"repo ihale faiz oranını?n? (.{0,120}?)karar verm", page).group(1)
            return pct(float(re.findall(r"yüzde (\d+(?:,\d+)?)", decision)[-1].replace(",", ".")), 2), day   # 'X'ten Y'ye' ise Y
    return "", ""


@lru_cache(maxsize=None)
def tcmb_survey() -> dict:
    """TCMB Piyasa Katılımcıları Anketi: aylık TÜFE (3 ay), yıl sonu TÜFE, sonraki 3 toplantı için politika faizi."""
    page = get(TCMB + "Istatistikler/Egilim+Anketleri/Piyasa+Katilimcilari+Anketi")
    link = html.unescape(re.search(r'href="([^"]*PKA_Rapor\.pdf[^"]*)"', page).group(1))
    body = pdf_text("https://www.tcmb.gov.tr" + link if link.startswith("/") else link)
    number = r"(-?\d+,\d+)"
    month, year = re.search(r"(\d{4}) yılı (\w+) ayı Piyasa Katılımcıları Anketi", body).group(2, 1)
    d, m, y = re.search(r"(\d{1,2}) (\w+) (\d{4}) tarihleri arasında uygulan", body).groups()
    cpi = re.search(r"Tüketici enflasyonu beklentiniz nedir\? \(%\) " + " ".join([number] * 4), body).groups()
    rate = re.search(r"İlk Toplantı İkinci Toplantı Üçüncü Toplantı .*?" + " ".join([number] * 3), body).groups()
    return {"month": (int(year), TR_MONTHS[month]), "end": date(int(y), TR_MONTHS[m], int(d)), "cpi": cpi, "rate": rate}


def cpi_forecast(release: date) -> tuple[str, str]:
    """(yıllık, aylık) beklenti; veri bir önceki aya aittir. Yıllık beklenti yalnız aralık verisi için var."""
    try:
        survey = tcmb_survey()
        last = release.replace(day=1) - timedelta(days=1)
        ahead = (last.year - survey["month"][0]) * 12 + last.month - survey["month"][1]
        monthly = "%" + survey["cpi"][ahead] if 0 <= ahead <= 2 else ""
        return ("%" + survey["cpi"][3] if last.month == 12 and last.year == survey["month"][0] else ""), monthly.replace("%-", "-%")
    except Exception as exc:
        print(f"TCMB anketi okunamadı ({type(exc).__name__}: {str(exc)[:80]})")
        return "", ""


def rate_forecast(day: date, meetings: list[date]) -> str:
    try:
        survey = tcmb_survey()
        order = [m for m in sorted(meetings) if m >= survey["end"]].index(day)
        return "%" + survey["rate"][order] if order <= 2 else ""
    except Exception as exc:
        print(f"TCMB anketi (faiz) kullanılamadı ({type(exc).__name__}: {str(exc)[:80]})")
        return ""


def try_tcmb(start, end):
    meetings = []
    for y in sorted({start.year - 1, start.year, end.year}):
        block = text(get(TCMB + f"Temel+Faaliyetler/Para+Politikasi/PPK/{y}")).split("Toplantı Özeti", 1)[-1]
        found = [date(int(c), TR_MONTHS[b], int(a)) for a, b, c in re.findall(r"(\d{1,2}) (\w+) (\d{4})", block) if b in TR_MONTHS]
        meetings += found[::2]                          # tarihler çift gelir: karar, özet
    for day in meetings:
        when = at(day, 14, 0, ISTANBUL)
        if start <= when < end:
            yield row(when, "TRY", "TCMB Faiz Kararı", 3, *safe(tcmb_rate), "TCMB", ["tcmb_rate"], rate_forecast(day, meetings))


# ------------------------------------------------------------------ Toplama

def safe(fn, *args) -> tuple[str, str]:
    try:
        return fn(*args)
    except Exception as exc:
        print(f"{fn.__name__}{args}: önceki değer okunamadı ({type(exc).__name__}: {str(exc)[:80]})")
        return "", ""


def latest(ref: list) -> tuple[str, str]:
    """Bir verinin şu an yayımlı olan son değeri ve dönemi."""
    allowed = {f.__name__: f for f in (bls, claims_value, bea_value, census_value, fed_rate, fed_ip, eurostat_value, ons_value, cpi_tr,
                                         ecb_rate, boe_rate, tcmb_rate)}
    return safe(allowed[ref[0]], *ref[1:])


PROVIDERS = [us_bls, us_claims, us_bea, us_census, us_fed, eur_eurostat, eur_ecb, gbp_ons, gbp_boe, try_tuik, try_tcmb]


def fetch(start: datetime, end: datetime) -> tuple[list[dict], list[str]]:
    """[start, end) aralığındaki veriler ve okunamayan kaynakların adları."""
    rows, failed = [], []
    for provider in PROVIDERS:
        try:
            rows += provider(start, end)
        except Exception as exc:
            failed.append(provider.__name__)
            print(f"{provider.__name__}: okunamadı ({type(exc).__name__}: {str(exc)[:120]})")
    return sorted(rows, key=lambda e: (e["time"], e["currency"], -e["stars"])), failed
