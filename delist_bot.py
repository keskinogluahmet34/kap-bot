"""Kripto borsalarının delist (işlemden kaldırma) duyurularını Telegram'a gönderir.

Borsalar: Binance, Bybit, OKX, MEXC (Bitget ve KuCoin de hazır, listede kapalı).
Bir borsaya ulaşılamazsa o borsa atlanır, diğerleri çalışmaya devam eder.

Ayarlar:
  DELIST_THREAD_ID  Mesajların gideceği konunun numarası (zorunlu, yoksa adım atlanır)
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import requests

import card
from common import ISTANBUL, env, load_state, save_state, to_turkish

STATE = "state_delist.json"
KEEP_SEEN = 1000
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept": "application/json"}


def get_json(url: str, params: dict, extra_headers: dict | None = None) -> dict:
    r = requests.get(url, params=params, headers={**UA, **(extra_headers or {})}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code} {r.text[:150]}")
    return r.json()


def binance() -> list[dict]:
    data = get_json("https://www.binance.com/bapi/composite/v1/public/cms/article/list/query",
                    {"type": 1, "catalogId": 161, "pageNo": 1, "pageSize": 20}, {"lang": "en"})
    arts = [a for c in (data.get("data") or {}).get("catalogs") or [] for a in c.get("articles") or []]
    return [{"id": a["code"], "title": a.get("title", ""), "time": a.get("releaseDate"),
             "url": f"https://www.binance.com/tr/support/announcement/detail/{a['code']}"} for a in arts]


def bybit() -> list[dict]:
    data, last_exc = None, None
    for host in ("api.bybit.com", "api.bytick.com", "api.bybit.nl", "api.byhkbit.com"):  # yedek adresler
        try:
            data = get_json(f"https://{host}/v5/announcements/index",
                            {"locale": "en-US", "type": "delistings", "limit": 20})
            break
        except Exception as exc:
            last_exc = exc
    if data is None:
        raise RuntimeError(last_exc)
    items = (data.get("result") or {}).get("list") or []
    return [{"id": i.get("url") or i.get("title"), "title": i.get("title", ""),
             "time": i.get("publishTime") or i.get("dateTimestamp"), "url": i.get("url", "")} for i in items]


def okx() -> list[dict]:
    data = get_json("https://www.okx.com/api/v5/support/announcements",
                    {"annType": "announcements-delistings"})
    items = [d for block in data.get("data") or [] for d in block.get("details") or []]
    return [{"id": i.get("url") or i.get("title"), "title": i.get("title", ""),
             "time": int(i["pTime"]) if i.get("pTime") else None, "url": i.get("url", "")} for i in items]


def bitget() -> list[dict]:
    data = get_json("https://api.bitget.com/api/v2/public/annoucements",
                    {"annType": "symbol_delisting", "language": "en_US"})
    items = data.get("data") or []
    return [{"id": str(i.get("annId") or i.get("annUrl")), "title": i.get("annTitle", ""),
             "time": int(i["cTime"]) if i.get("cTime") else None, "url": i.get("annUrl", "")} for i in items]


def kucoin() -> list[dict]:
    data = get_json("https://api.kucoin.com/api/v3/announcements",
                    {"annType": "delistings", "lang": "en_US", "pageSize": 20})
    items = (data.get("data") or {}).get("items") or []
    return [{"id": str(i.get("annId")), "title": i.get("annTitle", ""),
             "time": i.get("cTime"), "url": i.get("annUrl", "")} for i in items]


MEXC = "https://www.mexc.com"
FUTURES_WORDS = ("futures", "perpetual")   # MEXC'de günde onlarca vadeli işlem duyurusu çıkıyor; bunlar atlanır
# MEXC her ay bir "ST Warning" duyurusu açıp ay boyunca yeni coin ekliyor. Duyuru birkaç gün sonra
# listenin ilk sayfasından düştüğü için son görülen adres state'te saklanır.
MEXC_ST = {"url": "/announcements/article/mexc-announcement-on-st-warning-december-2026-17827791540061"}


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def _mexc_page(path: str) -> str:
    r = requests.get(MEXC + path, headers={**UA, "Accept": "text/html"}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    return r.text


def _mexc_list() -> list[tuple[str, str]]:
    page = _mexc_page("/en-US/announcements/delistings")
    found, out = set(), []
    for href, inner in re.findall(r'href="(/announcements/article/[^"?#]+-\d{10,})"[^>]*>([\s\S]{0,600}?)</a>', page):
        title = _clean(inner)
        if href in found or not title:
            continue
        found.add(href)
        out.append((href, title))
    return out


def mexc() -> list[dict]:
    """Spot delist duyuruları + aylık "ST Warning" tablosuna eklenen yeni coinler."""
    articles = _mexc_list()
    if not articles:
        raise RuntimeError("duyuru listesi boş")
    items = []
    for href, title in articles:
        low = title.lower()
        if "st warning" in low or any(w in low for w in FUTURES_WORDS):
            continue
        aid = href.rsplit("-", 1)[-1]
        items.append({"id": aid, "title": title, "time": None, "url": MEXC + href})
    # ST uyarı tablosu: aynı duyuru ay boyunca güncellenir, her yeni satır ayrı mesaj olur.
    # Sayfada eski aylara ait ST duyuruları da görünebiliyor; en yeni (en büyük numaralı) olan seçilir.
    def _num(h: str) -> int:
        tail = (h or "").rsplit("-", 1)[-1]
        return int(tail) if tail.isdigit() else 0
    candidates = [h for h, t in articles if "st warning" in t.lower()] + [MEXC_ST.get("url") or ""]
    MEXC_ST["url"] = max(candidates, key=_num) or None
    href = MEXC_ST.get("url")
    if href:
        page = _mexc_page("/en-US" + href)
        start = page.find("<table")
        table = page[start:page.find("</table>", start)] if start >= 0 else ""
        for row in re.findall(r"<tr[\s\S]*?</tr>", table):
            cells = [_clean(c) for c in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", row)]
            if len(cells) < 3 or cells[0].lower().startswith("token"):
                continue
            tokens = [x.strip() for x in re.split(r"[,，]", cells[0]) if x.strip()]
            if not tokens:
                continue
            title = (f"Delist uyarısı (ST): {', '.join(tokens)}\n"
                     f"Uyarı tarihi: {cells[1]} · Tahmini delist: {cells[2]}")
            items.append({"id": "ST:" + ",".join(sorted(tokens)), "title": title, "time": None,
                          "url": MEXC + href, "tr": True})
    return items


# Takip edilen borsalar. Eklemek/çıkarmak için bu listeyi düzenleyin (bitget, kucoin de hazır).
EXCHANGES = {"Binance": binance, "Bybit": bybit, "OKX": okx, "MEXC": mexc}
# İlk-çalıştırma işaretini sıfırlamak için (ör. MEXC'nin okuma şekli değişti): yeni etiket ver.
FIRST_RUN_TAG = {"MEXC": "MEXC@2"}


def format_item(exchange: str, item: dict) -> str:
    title = item["title"].strip()
    when = ""
    if item.get("time"):
        when = datetime.fromtimestamp(int(item["time"]) / 1000, timezone.utc) \
            .astimezone(ISTANBUL).strftime("%d.%m %H:%M")
    lines = [f"⚠️ <b>{exchange} delist duyurusu</b>"]
    if item.get("tr"):   # zaten Türkçe hazırlanmış (MEXC ST tablosu)
        lines.append(f"<b>{html.escape(title)}</b>")
    else:
        lines += [f"<b>{html.escape(to_turkish(title))}</b>", f"<i>{html.escape(title)}</i>"]
    if when:
        lines.append(f"🕒 {when}")
    if item.get("url"):
        lines.append(f'<a href="{html.escape(item["url"], quote=True)}">Duyuruyu aç</a>')
    return "\n".join(lines)


def delist_card(exchange: str, item: dict) -> tuple[str, str, str]:
    """(görsel, alt yazı, yazılı yedek)"""
    original = item["title"].strip()
    title = original if item.get("tr") else to_turkish(original)
    when = ""
    if item.get("time"):
        when = datetime.fromtimestamp(int(item["time"]) / 1000, timezone.utc).astimezone(ISTANBUL).strftime("%d.%m.%Y %H:%M")
    body = f"<p class=head>{card.esc(title)}</p>"
    if title != original:
        body += f"<p class=sub>{card.esc(original)}</p>"
    page = card.page("DELIST", "Delist Duyurusu", exchange, when, body, brand=False)
    caption = f"⚠️ <b>{html.escape(exchange)} delist</b> · {html.escape(title[:700])}"
    if item.get("url"):
        caption += f'\n<a href="{html.escape(item["url"], quote=True)}">Duyuruyu aç</a>'
    return page, caption, format_item(exchange, item)


def main() -> None:
    thread_id = env("DELIST_THREAD_ID")
    if not thread_id:
        print("DELIST_THREAD_ID ayarlanmamış, delist adımı atlandı.")
        return

    state = load_state(STATE)
    seen = list(state.get("seen", []))
    seen_set = set(seen)
    # "started_v2": 21.12.2026'da borsalar yeniden eklendi; Binance dışındakiler ilk turda
    # mevcut duyuruları sadece işaretler (eski duyurular gruba yığılmasın diye).
    started = set(state.get("started_v2", ["Binance"] if seen else []))
    if state.get("mexc_st") and "MEXC@2" in started:
        MEXC_ST["url"] = state["mexc_st"]

    for exchange, fetch in EXCHANGES.items():
        tag = FIRST_RUN_TAG.get(exchange, exchange)
        try:
            items = [i for i in fetch() if i.get("id")]
        except Exception as exc:
            print(f"{exchange} okunamadı: {exc}")
            continue
        items.sort(key=lambda i: int(i.get("time") or 0))
        keys = [(i, f"{exchange}:{i['id']}") for i in items]
        print(f"{exchange}: {len(items)} delist duyurusu alındı.")

        if tag not in started:
            seen.extend(k for _, k in keys)
            started.add(tag)
            print(f"{exchange}: ilk çalıştırma, mevcut duyurular işaretlendi.")
            continue

        sent = 0
        for item, key in keys:
            legacy = item["id"] if exchange == "Binance" else None
            if key in seen_set or (legacy and legacy in seen_set):
                continue
            if not card.send_card(*delist_card(exchange, item), thread_id):
                break
            seen.append(key)
            seen_set.add(key)
            sent += 1
        print(f"{exchange}: {sent} yeni duyuru gönderildi.")

    save_state(STATE, {"started_v2": sorted(started), "mexc_st": MEXC_ST.get("url"),
                       "seen": seen[-KEEP_SEEN:]})


if __name__ == "__main__":
    main()
