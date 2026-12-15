"""Kripto borsalarının delist (işlemden kaldırma) duyurularını Telegram'a gönderir.

Borsalar: Binance, Bybit, OKX, Bitget, KuCoin (resmi duyuru servisleri).
Bir borsaya ulaşılamazsa o borsa atlanır, diğerleri çalışmaya devam eder.

Ayarlar:
  DELIST_THREAD_ID  Mesajların gideceği konunun numarası (zorunlu, yoksa adım atlanır)
"""

from __future__ import annotations

import html
from datetime import datetime, timezone

import requests

from common import ISTANBUL, env, load_state, save_state, send_telegram, to_turkish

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


# Sadece Binance takip ediliyor. Diğer borsaları eklemek için buraya yazın, örn. "OKX": okx
EXCHANGES = {"Binance": binance}


def format_item(exchange: str, item: dict) -> str:
    title = item["title"].strip()
    when = ""
    if item.get("time"):
        when = datetime.fromtimestamp(int(item["time"]) / 1000, timezone.utc) \
            .astimezone(ISTANBUL).strftime("%d.%m %H:%M")
    lines = [
        f"⚠️ <b>{exchange} delist duyurusu</b>",
        f"<b>{html.escape(to_turkish(title))}</b>",
        f"<i>{html.escape(title)}</i>",
    ]
    if when:
        lines.append(f"🕒 {when}")
    if item.get("url"):
        lines.append(f'<a href="{html.escape(item["url"], quote=True)}">Duyuruyu aç</a>')
    return "\n".join(lines)


def main() -> None:
    thread_id = env("DELIST_THREAD_ID")
    if not thread_id:
        print("DELIST_THREAD_ID ayarlanmamış, delist adımı atlandı.")
        return

    state = load_state(STATE)
    seen = list(state.get("seen", []))
    seen_set = set(seen)
    # Eski sürümde yalnızca Binance vardı; onun kayıtları önek olmadan tutuluyordu.
    started = set(state.get("started", ["Binance"] if seen else []))

    for exchange, fetch in EXCHANGES.items():
        try:
            items = [i for i in fetch() if i.get("id")]
        except Exception as exc:
            print(f"{exchange} okunamadı: {exc}")
            continue
        items.sort(key=lambda i: int(i.get("time") or 0))
        keys = [(i, f"{exchange}:{i['id']}") for i in items]
        print(f"{exchange}: {len(items)} delist duyurusu alındı.")

        if exchange not in started:
            seen.extend(k for _, k in keys)
            started.add(exchange)
            print(f"{exchange}: ilk çalıştırma, mevcut duyurular işaretlendi.")
            continue

        sent = 0
        for item, key in keys:
            legacy = item["id"] if exchange == "Binance" else None
            if key in seen_set or (legacy and legacy in seen_set):
                continue
            if not send_telegram(format_item(exchange, item), thread_id):
                break
            seen.append(key)
            seen_set.add(key)
            sent += 1
        print(f"{exchange}: {sent} yeni duyuru gönderildi.")

    save_state(STATE, {"started": sorted(started), "seen": seen[-KEEP_SEEN:]})


if __name__ == "__main__":
    main()
