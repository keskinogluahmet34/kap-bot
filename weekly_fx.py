"""Haftalık veri takvimi görselini FX konularına haftada bir kez gönderir.

Her pazar 21:00'den (TSİ) sonra gelecek haftanın tablosunu kendisi hazırlar:
Investing.com'un 3 yıldızlı verileri ★ ile işaretlenir, yer kalırsa 2 yıldızlılar eklenir.
Investing 21:20'ye kadar açılmazsa TradingView takvimi kullanılır.
weekly/<pazartesi tarihi>.png elle konmuşsa o hafta için hazır görsel gönderilir.
Gönderilenler state_weekly.json içinde tutulur (grup numaraları yazılmaz).
"""

from __future__ import annotations

import html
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
MAX_ROWS = 24          # tablo telefonda okunur kalsın; 3 yıldızlılar her zaman girer


def upper_tr(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def fetch_week(monday: date, allow_fallback: bool) -> list[dict]:
    """Haftanın verileri. Investing okunamazsa boş liste döner (sonraki tur yeniden dener)."""
    from fx_bot import fetch_investing, fetch_tradingview
    start = datetime(monday.year, monday.month, monday.day, tzinfo=ISTANBUL)
    end = start + timedelta(days=5)
    now = datetime.now(ISTANBUL)
    events = []
    try:
        events = fetch_investing(now, 2, start - timedelta(days=1), end)
    except Exception as exc:
        print(f"Investing okunamadı: {type(exc).__name__}")
    if not events and allow_fallback:
        events = fetch_tradingview(now, 2, start.astimezone(timezone.utc), end.astimezone(timezone.utc))
        print("TradingView takvimi kullanıldı.")
    seen, rows = set(), []
    for e in events:
        key = (e["time"], e["currency"], e["title"])
        if e["currency"] in MAIN and start <= e["time"] < end and key not in seen:
            seen.add(key)
            rows.append(e)
    print(f"Hafta: {len(rows)} veri, {sum(e['stars'] >= 3 for e in rows)} önemli")
    return rows


def choose(events: list[dict]) -> list[dict]:
    top = [e for e in events if e["stars"] >= 3]
    rest = [e for e in events if e["stars"] < 3]
    rest.sort(key=lambda e: (MAIN.index(e["currency"]), e["time"]))
    out = top + rest[:max(0, MAX_ROWS - len(top))]
    for e in out:
        if e.get("translate"):
            e["title"] = to_turkish(e["title"])
    return sorted(out, key=lambda e: (e["time"], MAIN.index(e["currency"])))


def build_html(monday: date, events: list[dict]) -> str:
    friday = monday + timedelta(days=4)
    esc = html.escape
    rows = ""
    for n in range(5):
        day = monday + timedelta(days=n)
        rows += f"<tr class=day><td colspan=5>{day.day} {upper_tr(MONTHS[day.month])} <span>{DAYS[n]}</span></td></tr>"
        todays = [e for e in events if e["time"].astimezone(ISTANBUL).date() == day]
        if not todays:
            rows += "<tr><td colspan=5 class=none>Öne çıkan veri yok</td></tr>"
        for e in todays:
            star = " <i>★</i>" if e["stars"] >= 3 else ""
            rows += (f"<tr class={'imp' if star else 'std'}><td><b>{e['time'].astimezone(ISTANBUL):%H:%M}</b></td>"
                     f"<td><b>{esc(e['currency'])}</b></td><td class=n>{esc(e['title'])}{star}</td>"
                     f"<td class=c><b>{esc(e['forecast']) or '—'}</b></td><td class='c g'>{esc(e['previous']) or '—'}</td></tr>")
    year = str(monday.year) if monday.year == friday.year else f"{monday.year}–{friday.year}"
    if monday.month == friday.month:
        span = f"<b>{monday.day}–{friday.day}</b><span>{upper_tr(MONTHS[friday.month])}</span>"
    else:
        span = (f"<b>{monday.day}</b><span>{upper_tr(MONTHS[monday.month])}</span><b>–</b>"
                f"<b>{friday.day}</b><span>{upper_tr(MONTHS[friday.month])}</span>")
    assets = (BASE_DIR / "assets").resolve().as_uri()
    fonts = "".join(f"@font-face{{font-family:Inter;font-weight:{w};src:url({assets}/Inter-{f}.otf)}}"
                    for w, f in ((500, "Medium"), (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold")))
    return f"""<!doctype html><html lang=tr><meta charset=utf-8><style>{fonts}
*{{box-sizing:border-box}}body{{margin:0;width:1080px;font-family:Inter,sans-serif;font-weight:500;color:#0b111c;background:#fff}}
.p{{padding:44px 52px 40px}}.h{{display:flex;align-items:center;gap:48px}}.h img{{width:250px}}
.k{{font-size:19px;letter-spacing:3px;font-weight:600}}.l{{width:60px;height:4px;background:#b8923f;margin:16px 0}}
h1{{font-size:56px;font-weight:700;margin:0;letter-spacing:-1.5px}}
.d{{background:#0b111c;color:#fff;margin-top:22px;padding:18px 30px;display:flex;align-items:baseline;gap:22px;font-weight:700}}
.d b{{font-size:84px;line-height:1.05;color:#b8923f;font-weight:800}}.d span{{font-size:38px;letter-spacing:5px}}
.d em{{margin-left:auto;font-style:normal;color:#c9a04a;font-size:26px;letter-spacing:2px}}
table{{width:100%;border-collapse:collapse;margin-top:30px;font-size:24px}}th{{background:#0b111c;color:#fff;text-align:left;padding:18px;font-size:21px}}
td{{padding:12px 18px;border-bottom:2px solid #e8eaee}}.n{{font-weight:600}}.c{{text-align:center;white-space:nowrap}}.g{{color:#4b5361}}
.day td{{background:#eceef2;font-weight:700;font-size:21px;letter-spacing:1.5px;border:0}}.day span{{color:#8a6820;margin-left:10px}}
.none{{color:#4b5361}}.imp td{{background:#f5e9d0}}td i,.note i{{font-style:normal;color:#a97f22;font-size:27px}}
.note{{font-size:22px;margin:26px 0 0}}.f{{background:#b8923f;text-align:center;font-weight:700;font-size:36px;padding:26px}}</style>
<div class=p><div class=h><img src="{assets}/logo.png"><div><div class=k>FX &amp; EKONOMİ</div><div class=l></div><h1>Haftalık Veri Takvimi</h1></div></div>
<div class=d>{span}<em>{year}</em></div>
<table><tr><th>Saat<th>Para<th>Veri<th class=c>Beklenti<th class=c>Önceki</tr>{rows}</table>
<p class=note><i>★</i>&nbsp; Önemli veri &nbsp;·&nbsp; Saatler TSİ’dir</p></div><div class=f>Hacim Bizimle Güzeldir 💫</div></html>"""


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
                        f"--screenshot={shot}", src.as_uri()], check=True, timeout=90,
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


def main() -> None:
    if not env("FX_THREAD_ID"):
        return
    now = datetime.now(ISTANBUL)
    today = now.date()
    monday = today - timedelta(days=today.weekday())
    state = load_state(STATE)
    ready = BASE_DIR / "weekly" / f"{monday}.png"
    if ready.exists():
        share(monday, ready.read_bytes(), state)

    if now.weekday() != 6 or now.hour < 21:     # otomatik tablo: yalnız pazar 21:00–23:59
        return
    monday += timedelta(days=7)
    state = load_state(STATE)
    if state.get("week") == str(monday) and len(state.get("done", [])) >= len(destinations()):
        return
    ready = BASE_DIR / "weekly" / f"{monday}.png"
    if ready.exists():
        share(monday, ready.read_bytes(), state)
        return
    events = choose(fetch_week(monday, allow_fallback=now.hour > 21 or now.minute >= 20))
    if events:
        share(monday, render(build_html(monday, events)), state)


if __name__ == "__main__":
    main()
