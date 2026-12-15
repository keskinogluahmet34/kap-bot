"""Binance'in delist (işlemden kaldırma) duyurularını Telegram'a gönderir.

Kaynak: Binance duyurular sayfasının "Delisting" bölümü (catalogId 161).

Ayarlar:
  DELIST_THREAD_ID  Mesajların gideceği konunun numarası (zorunlu, yoksa adım atlanır)
"""

from __future__ import annotations

import html
from datetime import datetime, timezone

import requests

from common import ISTANBUL, env, load_state, save_state, send_telegram, to_turkish

STATE = "state_delist.json"
URL = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
KEEP_SEEN = 300


def fetch_articles() -> list[dict]:
    r = requests.get(
        URL,
        params={"type": 1, "catalogId": 161, "pageNo": 1, "pageSize": 20},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "lang": "en",
        },
        timeout=30,
    )
    if r.status_code != 200:
        raise SystemExit(f"HATA: Binance duyuruları alınamadı: HTTP {r.status_code} {r.text[:200]}")
    catalogs = (r.json().get("data") or {}).get("catalogs") or []
    articles = [a for c in catalogs for a in c.get("articles") or []]
    return sorted(articles, key=lambda a: a.get("releaseDate") or 0)


def format_article(a: dict) -> str:
    title = a.get("title", "").strip()
    when = ""
    if a.get("releaseDate"):
        when = datetime.fromtimestamp(a["releaseDate"] / 1000, timezone.utc) \
            .astimezone(ISTANBUL).strftime("%d.%m %H:%M")
    link = f"https://www.binance.com/tr/support/announcement/detail/{a.get('code')}"
    return "\n".join(x for x in [
        "⚠️ <b>Binance delist duyurusu</b>",
        f"<b>{html.escape(to_turkish(title))}</b>",
        f"<i>{html.escape(title)}</i>",
        f"🕒 {when}" if when else "",
        f'<a href="{link}">Duyuruyu aç</a>',
    ] if x)


def main() -> None:
    thread_id = env("DELIST_THREAD_ID")
    if not thread_id:
        print("DELIST_THREAD_ID ayarlanmamış, delist adımı atlandı.")
        return
    articles = fetch_articles()
    print(f"Binance'ten {len(articles)} delist duyurusu alındı.")

    state = load_state(STATE)
    first_run = "seen" not in state
    seen = list(state.get("seen", []))
    seen_set = set(seen)

    if first_run:
        seen = [a["code"] for a in articles]
        print("İlk çalıştırma: mevcut duyurular işaretlendi, bundan sonrakiler gönderilecek.")
    else:
        sent = 0
        for a in articles:
            if a.get("code") in seen_set:
                continue
            if not send_telegram(format_article(a), thread_id):
                break
            seen.append(a["code"])
            sent += 1
        print(f"{sent} yeni delist duyurusu gönderildi.")
    save_state(STATE, {"seen": seen[-KEEP_SEEN:]})


if __name__ == "__main__":
    main()
