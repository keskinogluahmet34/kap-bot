"""Haftalık veri takvimi görselini FX konularına haftada bir kez gönderir.

Her pazar 21:00'den (TSİ) sonra gelecek haftanın tablosunu kendisi hazırlar:
Forex Factory'nin kırmızı verileri ve haftalık işsizlik başvuruları ★ ile işaretlenir,
bilinen diğer veriler yer kaldıkça eklenir. Türkiye verileri TradingView'den gelir.
Veriler 20:00'den itibaren toplanıp saklanır. Günlük FX listesinin tablosu da buradan çizilir.
weekly/<pazartesi tarihi>.png elle konmuşsa o hafta için hazır görsel gönderilir.
Gönderilenler state_weekly.json içinde tutulur (grup numaraları yazılmaz).
"""

from __future__ import annotations

import html
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

from common import BASE_DIR, ISTANBUL, env, load_state, save_state, to_turkish

STATE = "state_weekly.json"
MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
          "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

DAYS = ["PAZARTESİ", "SALI", "ÇARŞAMBA", "PERŞEMBE", "CUMA"]
MAIN = ["USD", "EUR", "TRY", "GBP", "JPY", "CNY", "CHF", "CAD", "AUD", "NZD"]
MAX_ROWS = 18          # tablo telefonda okunur kalsın; 3 yıldızlılar her zaman girer


def upper_tr(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


TITLES = {
    "Non-Farm Employment Change": "Tarım Dışı İstihdam", "Unemployment Rate": "İşsizlik Oranı",
    "Average Hourly Earnings m/m": "Ortalama Saatlik Kazançlar (aylık)", "ADP Non-Farm Employment Change": "ADP Özel Sektör İstihdamı",
    "Unemployment Claims": "Haftalık İşsizlik Başvuruları", "JOLTS Job Openings": "JOLTS Açık İş Sayısı",
    "Employment Change": "İstihdam Değişimi", "Claimant Count Change": "İşsizlik Maaşı Başvuru Değişimi",
    "CPI m/m": "TÜFE (aylık)", "CPI y/y": "TÜFE (yıllık)", "Core CPI m/m": "Çekirdek TÜFE (aylık)", "Core CPI y/y": "Çekirdek TÜFE (yıllık)",
    "CPI Flash Estimate y/y": "Öncü TÜFE (yıllık)", "Core CPI Flash Estimate y/y": "Öncü Çekirdek TÜFE (yıllık)",
    "German Prelim CPI m/m": "Almanya Öncü TÜFE (aylık)", "Trimmed Mean CPI q/q": "Kırpılmış Ortalama TÜFE (çeyreklik)", "CPI q/q": "TÜFE (çeyreklik)",
    "Median CPI y/y": "Medyan TÜFE (yıllık)", "Trimmed CPI y/y": "Kırpılmış TÜFE (yıllık)", "Tokyo Core CPI y/y": "Tokyo Çekirdek TÜFE (yıllık)",
    "PPI m/m": "ÜFE (aylık)", "Core PPI m/m": "Çekirdek ÜFE (aylık)", "Core PCE Price Index m/m": "Çekirdek PCE Fiyat Endeksi (aylık)",
    "GDP m/m": "GSYİH (aylık)", "GDP q/q": "GSYİH (çeyreklik)", "Advance GDP q/q": "Öncü GSYİH (çeyreklik)", "Prelim GDP q/q": "GSYİH 2. Tahmin (çeyreklik)",
    "Final GDP q/q": "Nihai GSYİH (çeyreklik)", "Retail Sales m/m": "Perakende Satışlar (aylık)", "Core Retail Sales m/m": "Çekirdek Perakende Satışlar (aylık)",
    "ISM Manufacturing PMI": "ISM İmalat PMI", "ISM Services PMI": "ISM Hizmet PMI", "ISM Manufacturing Prices": "ISM İmalat Fiyatları",
    "Flash Manufacturing PMI": "Öncü İmalat PMI", "Flash Services PMI": "Öncü Hizmet PMI", "Final Manufacturing PMI": "Nihai İmalat PMI", "Final Services PMI": "Nihai Hizmet PMI",
    "Manufacturing PMI": "İmalat PMI", "Non-Manufacturing PMI": "Hizmet PMI", "Chicago PMI": "Chicago PMI", "Ivey PMI": "Ivey PMI",
    "CB Consumer Confidence": "CB Tüketici Güveni", "Prelim UoM Consumer Sentiment": "Michigan Tüketici Güveni (öncü)", "Revised UoM Consumer Sentiment": "Michigan Tüketici Güveni (nihai)",
    "Prelim UoM Inflation Expectations": "Michigan Enflasyon Beklentisi (öncü)", "Empire State Manufacturing Index": "New York Fed İmalat Endeksi",
    "Philly Fed Manufacturing Index": "Philadelphia Fed İmalat Endeksi", "Richmond Manufacturing Index": "Richmond Fed İmalat Endeksi",
    "Durable Goods Orders m/m": "Dayanıklı Mal Siparişleri (aylık)", "Core Durable Goods Orders m/m": "Çekirdek Dayanıklı Mal Siparişleri (aylık)",
    "Existing Home Sales": "Mevcut Konut Satışları", "New Home Sales": "Yeni Konut Satışları", "Pending Home Sales m/m": "Bekleyen Konut Satışları (aylık)",
    "Building Permits": "İnşaat İzinleri", "S&P/CS Composite-20 HPI y/y": "Case-Shiller Konut Fiyat Endeksi (yıllık)",
    "Goods Trade Balance": "Mal Ticaret Dengesi", "Trade Balance": "Dış Ticaret Dengesi", "Prelim Wholesale Inventories m/m": "Toptan Stoklar (aylık, öncü)",
    "Crude Oil Inventories": "Ham Petrol Stokları", "Natural Gas Storage": "Doğal Gaz Stokları", "Industrial Production m/m": "Sanayi Üretimi (aylık)",
    "Federal Funds Rate": "Fed Faiz Kararı", "FOMC Statement": "FOMC Açıklaması", "FOMC Press Conference": "FOMC Basın Toplantısı",
    "FOMC Economic Projections": "FOMC Ekonomik Projeksiyonları", "FOMC Meeting Minutes": "FOMC Toplantı Tutanakları",
    "Main Refinancing Rate": "ECB Faiz Kararı", "ECB Press Conference": "ECB Basın Toplantısı", "Monetary Policy Statement": "Para Politikası Açıklaması",
    "Official Bank Rate": "BoE Faiz Kararı", "MPC Official Bank Rate Votes": "BoE Faiz Oylaması", "Monetary Policy Summary": "BoE Para Politikası Özeti",
    "BOJ Policy Rate": "BoJ Faiz Kararı", "BOJ Press Conference": "BoJ Basın Toplantısı", "BOJ Outlook Report": "BoJ Görünüm Raporu", "BOJ Summary of Opinions": "BoJ Görüş Özeti",
    "SNB Policy Rate": "SNB Faiz Kararı", "SNB Press Conference": "SNB Basın Toplantısı", "Overnight Rate": "BoC Faiz Kararı", "BOC Rate Statement": "BoC Faiz Açıklaması",
    "Cash Rate": "RBA Faiz Kararı", "RBA Rate Statement": "RBA Faiz Açıklaması", "RBA Press Conference": "RBA Basın Toplantısı",
    "Official Cash Rate": "RBNZ Faiz Kararı", "RBNZ Rate Statement": "RBNZ Faiz Açıklaması", "KOF Economic Barometer": "KOF Öncü Göstergesi",
    "HPI m/m": "FHFA Konut Fiyat Endeksi (aylık)", "Nationwide HPI m/m": "Nationwide Konut Fiyatları (aylık)",
    "Spanish Flash CPI y/y": "İspanya Öncü TÜFE (yıllık)", "French Prelim CPI m/m": "Fransa Öncü TÜFE (aylık)",
    "Prelim Industrial Production m/m": "Sanayi Üretimi (aylık, öncü)", "Retail Sales y/y": "Perakende Satışlar (yıllık)",
    "BOJ Summary of Opinions": "BoJ Görüş Özeti", "Factory Orders m/m": "Fabrika Siparişleri (aylık)",
    "German Factory Orders m/m": "Almanya Fabrika Siparişleri (aylık)", "German Industrial Production m/m": "Almanya Sanayi Üretimi (aylık)",
    "German ZEW Economic Sentiment": "Almanya ZEW Endeksi", "German ifo Business Climate": "Almanya ifo Endeksi",
    "German Unemployment Change": "Almanya İşsizlik Değişimi", "Sentix Investor Confidence": "Sentix Yatırımcı Güveni",
}
TR_TITLES = {   # TradingView'deki Türkiye verileri: ad, yıldız
    "Inflation Rate YoY": ("TÜFE (yıllık)", 3), "Inflation Rate MoM": ("TÜFE (aylık)", 3),
    "TCMB Interest Rate Decision": ("TCMB Faiz Kararı", 3), "Interest Rate Decision": ("TCMB Faiz Kararı", 3),
    "Unemployment Rate": ("İşsizlik Oranı", 2), "Economic Confidence Index": ("Ekonomik Güven Endeksi", 2),
    "Consumer Confidence": ("Tüketici Güven Endeksi", 2), "Balance of Trade Final": ("Dış Ticaret Dengesi", 2),
    "Current Account": ("Cari İşlemler Dengesi", 2), "GDP Growth Rate YoY": ("GSYİH Büyümesi (yıllık)", 2),
    "Industrial Production YoY": ("Sanayi Üretimi (yıllık)", 2),
}
TR_NAMES = {name for name, _ in TR_TITLES.values()}
COUNTRY = {"USD": "ABD", "EUR": "Euro Bölgesi", "TRY": "Türkiye", "GBP": "İngiltere", "JPY": "Japonya", "CNY": "Çin",
           "CHF": "İsviçre", "CAD": "Kanada", "AUD": "Avustralya", "NZD": "Yeni Zelanda"}
# Forex Factory'nin "orta/düşük" saydığı ama grupta önemli kabul edilenler
ALSO_IMPORTANT = {"Unemployment Claims"}


def title_tr(title: str) -> str:
    if title in TITLES:
        return TITLES[title]
    if title in TR_NAMES:
        return title
    m = re.match(r"(.+?) Speaks$", title)
    if m:                                     # çevirici "BOJ Gov"u bozuyor; kısaltmalara dokunma
        name = m.group(1)
        for en, tr in (("President", "Başkan"), ("Fed Chair", "Fed Başkanı"), ("Gov", "Başkanı"), ("FOMC Member", "FOMC Üyesi")):
            name = re.sub(rf"\b{en}\b", tr, name)
        return f"{name} Konuşması"
    return to_turkish(title)


def fetch_week(monday: date) -> list[dict]:
    """Forex Factory haftalık takvimi + Türkiye verileri (TradingView)."""
    from fx_bot import FF_URL, UA, fetch_tradingview
    start = datetime(monday.year, monday.month, monday.day, tzinfo=ISTANBUL)
    end = start + timedelta(days=5)
    r = requests.get(FF_URL, headers={"User-Agent": UA}, timeout=30)
    if r.status_code != 200:
        print(f"Forex Factory HTTP {r.status_code}, sonraki turda yeniden denenecek.")
        return []
    rows, seen = [], set()

    def add(when, cur, title, stars, forecast, previous):
        if not stars:                          # tatil kaydını yerel gününe oturt
            when = (when.astimezone(timezone.utc) + timedelta(hours=10)).replace(hour=0, minute=0)
        key = (when.astimezone(ISTANBUL).date(), cur, title)
        if start <= when < end and cur in MAIN and key not in seen:
            seen.add(key)
            rows.append({"time": when, "currency": cur, "title": title, "stars": stars,
                         "forecast": forecast or "", "previous": previous or ""})

    for e in sorted(r.json(), key=lambda e: e.get("date") or ""):
        stars = {"High": 3, "Medium": 2, "Low": 1, "Holiday": 0}.get(e.get("impact"))
        if stars is None or not e.get("date"):
            continue
        title = e.get("title", "")
        if stars in (1, 2) and title not in TITLES:
            continue
        add(datetime.fromisoformat(e["date"]), e.get("country", ""), title,
            3 if title in ALSO_IMPORTANT else stars, e.get("forecast"), e.get("previous"))
    if not any(e["stars"] for e in rows):     # liste henüz yeni haftaya geçmemiş
        print("Forex Factory listesi yeni haftaya geçmemiş.")
        return []
    try:
        for e in fetch_tradingview(datetime.now(ISTANBUL), 2, start.astimezone(timezone.utc), end.astimezone(timezone.utc)):
            if e["currency"] == "TRY":
                title = re.sub(r" \([^()]*\)$", "", e["title"])
                if title in TR_TITLES:
                    name, stars = TR_TITLES[title]
                    add(e["time"], "TRY", name, stars, e["forecast"], e["previous"])
    except Exception as exc:
        print(f"Türkiye verileri okunamadı: {type(exc).__name__}")
    print(f"Hafta: {len(rows)} kayıt, {sum(e['stars'] == 3 for e in rows)} önemli")
    return rows


def choose(events: list[dict]) -> list[dict]:
    top = [e for e in events if e["stars"] >= 3]
    rest = sorted((e for e in events if e["stars"] in (1, 2)), key=lambda e: (-e["stars"], MAIN.index(e["currency"]), e["time"]))
    out = top + rest[:max(0, MAX_ROWS - len(top))]
    for e in out:
        e["title"] = title_tr(e["title"])
    out += [e for e in events if e["stars"] == 0]
    return sorted(out, key=lambda e: (e["time"], MAIN.index(e["currency"])))


def event_row(e: dict, star: bool) -> str:
    esc = html.escape
    return (f"<tr class={'imp' if star else 'std'}><td><b>{e['time'].astimezone(ISTANBUL):%H:%M}</b></td>"
            f"<td><b>{esc(e['currency'])}</b></td><td class=n>{esc(e['title'])}{' <i>★</i>' if star else ''}</td>"
            f"<td class=c><b>{esc(e['forecast']) or '—'}</b></td><td class='c g'>{esc(e['previous']) or '—'}</td></tr>")


def holiday_names(events: list[dict]) -> str:
    local = {"German": "Almanya", "French": "Fransa", "Italian": "İtalya"}
    names = [local.get(e["title"].split()[0], COUNTRY[e["currency"]]) for e in events]
    return ", ".join(dict.fromkeys(names))


def build_html(monday: date, events: list[dict], row=event_row, cols=("Beklenti", "Önceki")) -> str:
    friday = monday + timedelta(days=4)
    rows = ""
    for n in range(5):
        day = monday + timedelta(days=n)
        rows += f"<tr class=day><td colspan=5>{day.day} {upper_tr(MONTHS[day.month])} <span>{DAYS[n]}</span></td></tr>"
        todays = [e for e in events if e["time"].astimezone(ISTANBUL).date() == day]
        off = [e for e in todays if not e["stars"]]
        todays = [e for e in todays if e["stars"]]
        if (day.month, day.day) == (1, 1):    # yılbaşı: her yer kapalı, ülke saymaya gerek yok
            rows += "<tr><td colspan=5 class=n>Resmi tatil</td></tr>"
        elif off:
            rows += f"<tr><td colspan=5 class=none>Resmi tatil: {holiday_names(off)}</td></tr>"
        if not todays and not off and (day.month, day.day) != (1, 1):
            rows += "<tr><td colspan=5 class=none>Öne çıkan veri yok</td></tr>"
        for e in todays:
            rows += row(e, e["stars"] >= 3)
    year = str(monday.year) if monday.year == friday.year else f"{monday.year}–{friday.year}"
    if monday.month == friday.month:
        span = f"{monday.day} – {friday.day} {upper_tr(MONTHS[friday.month])}"
    else:
        span = f"{monday.day} {upper_tr(MONTHS[monday.month])} – {friday.day} {upper_tr(MONTHS[friday.month])}"
    return page_html("Haftalık Veri Takvimi", span, year, rows, "<i>★</i>&nbsp; Önemli veri &nbsp;·&nbsp; Saatler TSİ’dir", cols)


def build_day_html(day: date, events: list[dict], row=event_row, cols=("Beklenti", "Önceki")) -> str:
    """Sabah 08:00'deki günlük önemli veriler tablosu."""
    rows = "".join(row(e, True) for e in sorted(events, key=lambda e: e["time"]))
    span = f"{day.day} {upper_tr(MONTHS[day.month])} {day.year}"
    name = (DAYS + ["CUMARTESİ", "PAZAR"])[day.weekday()]
    return page_html("Günün Önemli Verileri", span, name, rows, "<i>★</i>&nbsp; Önemli veri &nbsp;·&nbsp; Saatler TSİ’dir", cols)


def page_html(title: str, span: str, right: str, rows: str, note: str, cols=("Beklenti", "Önceki")) -> str:
    from card import DISCLAIMER
    assets = (BASE_DIR / "assets").resolve().as_uri()
    fonts = "".join(f"@font-face{{font-family:Inter;font-weight:{w};src:url({assets}/Inter-{f}.otf)}}"
                    for w, f in ((500, "Medium"), (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold")))
    return f"""<!doctype html><html lang=tr><meta charset=utf-8><style>{fonts}
*{{box-sizing:border-box}}body{{margin:0;width:1080px;font-family:Inter,sans-serif;font-weight:500;color:#0b111c;background:#fff}}
.p{{padding:44px 52px 40px}}.h{{display:flex;align-items:center;gap:48px}}.h img{{width:340px;mix-blend-mode:lighten}}
.top{{background:#0e151d;color:#fff;margin:-44px -52px 0;padding:36px 52px 36px;border-bottom:4px solid #b8923f}}
.k{{font-size:19px;letter-spacing:3px;font-weight:600}}.l{{width:60px;height:4px;background:#b8923f;margin:16px 0}}
h1{{font-size:56px;font-weight:700;margin:0;letter-spacing:-1.5px}}
.d{{color:#d9ae55;margin-top:22px;font-weight:800;font-size:42px;line-height:1.2;letter-spacing:.5px}}
.d em{{display:block;font-style:normal;color:#fff;font-size:26px;font-weight:600;letter-spacing:2px;margin-top:6px}}
table{{width:100%;border-collapse:collapse;margin-top:30px;font-size:24px}}th{{background:#0b111c;color:#fff;text-align:left;padding:18px;font-size:21px}}
td{{padding:12px 18px;border-bottom:2px solid #e8eaee}}.n{{font-weight:600}}.c{{text-align:center;white-space:nowrap}}.g{{color:#4b5361}}
.day td{{background:#eceef2;font-weight:700;font-size:21px;letter-spacing:1.5px;border:0}}.day span{{color:#8a6820;margin-left:10px}}
.none{{color:#4b5361}}.imp td{{background:#f5e9d0}}td i,.note i{{font-style:normal;color:#a97f22;font-size:27px}}
.note{{font-size:23px;line-height:1.5;margin:26px 0 0}}.f{{background:#0e151d;color:#d9ae55;text-align:center;font-weight:700;font-size:36px;padding:26px}}</style>
<div class=p><div class=top><div class=h><img src="{assets}/logo.png"><div><div class=k>FX &amp; EKONOMİ</div><div class=l></div><h1>{title}</h1><div class=d>{span}<em>{right}</em></div></div></div></div>
<table><tr><th>Saat<th>Para<th>Veri<th class=c>{cols[0]}<th class=c>{cols[1]}</tr>{rows}</table>
<p class=note>{note} &nbsp;·&nbsp; {DISCLAIMER}</p></div><div class=f>Hacim Bizimle Güzeldir 💫</div></html>"""


def render(page: str) -> bytes:
    """HTML'i Chrome ile resme çevirir, alttaki boşluğu keser."""
    try:
        from PIL import Image
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pillow"], check=True)
        from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        src, shot = Path(tmp, "t.html"), Path(tmp, "t.png")
        src.write_text(page, encoding="utf-8")
        subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--allow-file-access-from-files", "--force-device-scale-factor=1.5",
                        "--window-size=1080,4200", "--virtual-time-budget=3000",
                        f"--screenshot={shot}", src.as_uri()], check=True, timeout=40,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        img = Image.open(shot).convert("RGB")
        bottom = next(y for y in range(img.height - 1, 0, -1) if img.getpixel((5, y)) != (255, 255, 255))
        out = Path(tmp, "o.png")
        img.crop((0, 0, img.width, bottom + 1)).save(out)
        return out.read_bytes()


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


def load_rows(state: dict, monday: date) -> list[dict]:
    saved = state.get("next", {})
    if saved.get("week") != str(monday):
        return []
    return [{**e, "time": datetime.fromisoformat(e["time"])} for e in saved.get("rows", [])]


def main() -> None:
    if not env("FX_THREAD_ID"):
        return
    now = datetime.now(ISTANBUL)
    today = now.date()
    monday = today - timedelta(days=today.weekday())
    state = load_state(STATE)
    ready = BASE_DIR / "weekly" / f"{monday}.png"
    if ready.exists() and state.get("week", "") <= str(monday):   # sonraki hafta gittiyse eskiyi yollama
        share(monday, ready.read_bytes(), state)

    if now.weekday() != 6 or now.hour < 20:     # otomatik tablo: yalnız pazar akşamı
        return
    monday += timedelta(days=7)
    state = load_state(STATE)
    if state.get("week") == str(monday) and len(state.get("done", [])) >= len(destinations()):
        return
    ready = BASE_DIR / "weekly" / f"{monday}.png"
    if ready.exists():
        if now.hour >= 21:
            share(monday, ready.read_bytes(), state)
        return
    # Veriyi 20:00'den itibaren topla ve sakla, 21:00'de gönder
    events = load_rows(state, monday)
    if not events:
        events = choose(fetch_week(monday))
        if events:
            state["next"] = {"week": str(monday), "rows": [{**e, "time": e["time"].isoformat()} for e in events]}
            save_state(STATE, state)
    if events and now.hour >= 21:
        share(monday, render(build_html(monday, events)), state)


if __name__ == "__main__":
    main()
