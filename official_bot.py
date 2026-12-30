"""DENEME: resmi kurumlardan ekonomik takvim. Yalnızca kendi grubumuzun FX konusuna gönderir.

- Pazar 21:00 gelecek haftanın tablosu, her sabah 08:00 günün önemli verileri (veri yoksa mesaj yok)
- Önemli veriden 1 saat önce hatırlatma, açıklanınca sonuç
Mevcut fx_bot.py ve weekly_fx.py'den bağımsızdır; onların gönderdiği gruplara dokunmaz.
"""

from __future__ import annotations

import html
import os
from datetime import datetime, timedelta

os.environ.pop("EXTRA_DESTINATIONS", None)      # deneme başka gruba gitmesin

import card
import official_fx
import weekly_fx
from common import ISTANBUL, env, load_state, save_state

STATE = "state_official.json"
FORECASTS = "beklenti.json"           # elle girilen beklentiler: {"2027-01-08|USD|İşsizlik Oranı": "%4,1"}
TAG = " · <i>deneme, resmi kaynak</i>"
REFRESH = timedelta(hours=6)          # BLS günlük sorgu sınırı düşük
GIVE_UP = timedelta(hours=6)          # sonuç bu kadar süre beklenir


def add_forecasts(events: list[dict]) -> list[dict]:
    """Beklentisi boş verilere, haftalık olarak elle girilen beklentiyi ekler."""
    manual = load_state(FORECASTS)
    for e in events:
        if not e["forecast"]:
            e["forecast"] = manual.get(f"{e['time'].astimezone(ISTANBUL):%Y-%m-%d}|{e['currency']}|{e['title']}", "")
    return events


def survey_note(events: list[dict]) -> str:
    kinds = {e["currency"] == "TRY" for e in events if e["forecast"]}
    return "Beklenti: " + " · ".join((["TCMB anketi"] if True in kinds else []) + (["piyasa ortalaması"] if False in kinds else []))


def cell(value: str) -> str:
    return html.escape(value) or "—"


def table_row(e: dict, star: bool, forecast: bool) -> str:
    esc = html.escape
    return (f"<tr class={'imp' if star else 'std'}><td><b>{e['time'].astimezone(ISTANBUL):%H:%M}</b></td>"
            f"<td><b>{esc(e['currency'])}</b></td><td class=n>{esc(e['title'])}{'&nbsp;<i>★</i>' if star else ''}</td>"
            + (f"<td class=c><b>{cell(e['forecast'])}</b></td>" if forecast else "")
            + f"<td class=c><b>{cell(e['previous'])}</b></td><td class='c g'>{esc(e['source'])}</td></tr>")


def draw(builder, day, events: list[dict]) -> str:
    """Haftalık/günlük tablo; beklentisi olan veri varsa Beklenti sütunu da eklenir."""
    has = any(e["forecast"] for e in events)
    page = builder(day, events, lambda e, star: table_row(e, star, has),
                   ("Beklenti<th class=c>Önceki" if has else "Önceki", "Kaynak"))
    if has:
        page = page.replace("</style>", "td,th{padding-left:11px!important;padding-right:11px!important}</style>", 1)
        page = page.replace("colspan=5", "colspan=6").replace("Saatler TSİ’dir", f"Saatler TSİ’dir &nbsp;·&nbsp; {survey_note(events)}")
    return page


def key(e: dict) -> str:
    return f"{e['time'].astimezone(ISTANBUL):%Y-%m-%d %H:%M}|{e['currency']}|{e['title']}"


def pack(e: dict) -> dict:
    return {**e, "time": e["time"].isoformat()}


def unpack(e: dict) -> dict:
    return {**e, "time": datetime.fromisoformat(e["time"])}


def photo(page: str, caption: str) -> bool:
    return weekly_fx.send_photo(weekly_fx.render(page), caption, env("CHAT_ID", required=True), env("FX_THREAD_ID"))


def pick(events: list[dict]) -> list[dict]:
    """Yıldızlılar hep girer, kalan yer diğerleriyle dolar."""
    top = [e for e in events if e["stars"] >= 3]
    rest = [e for e in events if e["stars"] < 3][:max(0, weekly_fx.MAX_ROWS - len(top))]
    return sorted(top + rest, key=lambda e: e["time"])


def weekly(now: datetime, state: dict) -> None:
    if now.weekday() != 6 or now.hour < 21:
        return
    monday = now.date() + timedelta(days=1)
    if state.get("week") == str(monday):
        return
    start = datetime(monday.year, monday.month, monday.day, tzinfo=ISTANBUL)
    events, failed = official_fx.fetch(start, start + timedelta(days=5))
    if not events or (failed and now.hour == 21 and now.minute < 30):
        print(f"Haftalık tablo bekletiliyor, okunamayan: {failed}")
        return
    add_forecasts(events)
    friday = monday + timedelta(days=4)
    caption = (f"📅 <b>Haftalık Veri Takvimi</b> · {monday.day} {weekly_fx.MONTHS[monday.month]}"
               f" – {friday.day} {weekly_fx.MONTHS[friday.month]}{TAG}")
    if failed:
        caption += f"\nOkunamayan kaynak: {', '.join(failed)}"
    if photo(draw(weekly_fx.build_html, monday, pick(events)), caption):
        state["week"] = str(monday)


def refresh(now: datetime, state: dict) -> None:
    """Bugün ve sonraki 2 günün verileri. Saati geçmiş kayıtların eski değeri korunur ki sonuç anlaşılsın."""
    last = state.get("fetched")
    if last and now - datetime.fromisoformat(last) < REFRESH:
        return
    start = datetime(now.year, now.month, now.day, tzinfo=ISTANBUL)
    events, failed = official_fx.fetch(start, start + timedelta(days=3))
    old = {k: unpack(v) for k, v in state.get("events", {}).items()}
    merged = {k: e for k, e in old.items() if e["time"] <= now and e["time"] > now - timedelta(days=2)}
    for e in events:
        if e["time"] > now:
            merged[key(e)] = e
    if failed:                                   # okunamayan kaynağın önceki kayıtları kaybolmasın
        for k, e in old.items():
            if e["time"] > now:
                merged.setdefault(k, e)
    state["events"] = {k: pack(e) for k, e in merged.items()}
    state["fetched"] = now.isoformat()
    print(f"Resmi takvim: {len(events)} veri, okunamayan: {failed or 'yok'}")


def groups(events: list[dict]) -> list[list[dict]]:
    """Aynı anda açıklanan aynı ülke verileri tek mesajda toplanır."""
    out: dict = {}
    for e in events:
        out.setdefault((e["time"], e["currency"]), []).append(e)
    return list(out.values())


def values_card(kicker: str, title: str, group: list[dict], cols: list[str], cells) -> str:
    when = group[0]["time"].astimezone(ISTANBUL)
    rows = [[f"<b>{card.esc(e['title'])}</b>", *cells(e)] for e in group]
    note = f"Kaynak: {', '.join(dict.fromkeys(e['source'] for e in group))}"
    if any(e["forecast"] for e in group):
        note += f" · {survey_note(group)}"
    return card.page(kicker, title, group[0]["currency"], f"{when:%d.%m.%Y} · {when:%H:%M} TSİ",
                     card.table(["Veri", *cols], rows, first_bold=False), note=note)


def send_reminder(group: list[dict]) -> bool:
    when = group[0]["time"].astimezone(ISTANBUL)
    names = ", ".join(e["title"] for e in group)
    has = any(e["forecast"] for e in group)
    page = values_card("FX · HATIRLATMA", "Yaklaşan Veri", group, (["Beklenti"] if has else []) + ["Önceki"],
                       lambda e: ([f"<b>{cell(e['forecast'])}</b>"] if has else []) + [f"<b>{cell(e['previous'])}</b>"])
    caption = f"⏰ <b>{when:%H:%M}</b> <b>{group[0]['currency']}</b> {html.escape(names)}{TAG}"
    return card.send_card(page, caption, caption, env("FX_THREAD_ID"))


def move(e: dict) -> str:
    """Faiz kararlarında: sabit / artırıldı / indirildi."""
    if "Faiz Kararı" not in e["title"] or not e["previous"]:
        return ""
    new, old = (float(x.replace("%", "").replace(",", ".")) for x in (e["actual"], e["previous"]))
    return " (sabit)" if new == old else " (artırıldı)" if new > old else " (indirildi)"


def send_result(group: list[dict]) -> bool:
    has = any(e["forecast"] for e in group)
    page = values_card("FX · SONUÇ", "Veri Açıklandı", group, ["Açıklanan", *(["Beklenti"] if has else []), "Önceki"],
                       lambda e: [f"<b>{card.esc(e['actual'])}</b>" + move(e), *([cell(e["forecast"])] if has else []), cell(e["previous"])])
    caption = f"📊 <b>{group[0]['currency']}</b> " + " · ".join(
        f"{html.escape(e['title'])}: <b>{html.escape(e['actual'])}</b>{move(e)}" for e in group) + TAG
    return card.send_card(page, caption, caption, env("FX_THREAD_ID"))


def daily(now: datetime, state: dict, events: list[dict]) -> None:
    today = now.date()
    if not 8 <= now.hour < 12 or state.get("digest") == str(today):
        return
    todays = [e for e in events if e["time"].astimezone(ISTANBUL).date() == today]
    if not todays or photo(draw(weekly_fx.build_day_html, today, todays),
                           f"📅 <b>Günün Önemli Verileri</b> · {today:%d.%m.%Y}{TAG}"):
        state["digest"] = str(today)


def main(now: datetime | None = None) -> None:
    if not env("FX_THREAD_ID"):
        return
    now = now or datetime.now(ISTANBUL)
    state = load_state(STATE)
    try:
        weekly(now, state)
    except Exception as exc:
        print(f"Haftalık tablo hatası: {type(exc).__name__}: {exc}")
    refresh(now, state)
    save_state(STATE, state)
    events = sorted((unpack(e) for e in state["events"].values()), key=lambda e: e["time"])
    events = add_forecasts([e for e in events if e["stars"] >= 3])
    daily(now, state, events)
    save_state(STATE, state)                     # sonraki adım çökerse aynı mesaj tekrar gitmesin

    reminded, reported = state.setdefault("reminded", {}), state.setdefault("reported", {})
    for group in groups([e for e in events if e["time"] - timedelta(hours=1) <= now < e["time"] and key(e) not in reminded]):
        if send_reminder(group):
            reminded.update({key(e): now.isoformat() for e in group})
            save_state(STATE, state)

    due = [e for e in events if e["ref"] and e["time"] <= now < e["time"] + GIVE_UP and key(e) not in reported]
    fresh = []
    for e in due:
        value, period = official_fx.latest(e["ref"])
        if value and e["period"] and period != e["period"]:      # yeni dönem yayımlanmış
            fresh.append({**e, "actual": value})
    for group in groups(fresh):
        if send_result(group):
            late = int((now - group[0]["time"]).total_seconds() // 60)
            print(f"SONUÇ {group[0]['source']}: veri saatinden {late} dk sonra gönderildi.")
            reported.update({key(e): now.isoformat() for e in group})
            save_state(STATE, state)

    cutoff = (now - timedelta(days=8)).isoformat()
    for name in ("reminded", "reported"):
        state[name] = {k: v for k, v in state[name].items() if v >= cutoff}
    save_state(STATE, state)


if __name__ == "__main__":
    main()
