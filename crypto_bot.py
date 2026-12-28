"""Önemli kripto haberlerini (RSS) Telegram'daki Kripto konusuna gönderir.

Varsayılan kaynaklar (üyelik gerektirmez):
  - Cointelegraph editörlerin seçtikleri (az sayıda, öne çıkan haberler)
  - Cointelegraph düzenlemeler (SEC, yasalar, davalar)
  - Cointelegraph saldırılar (hack, çalınan fonlar)
  - BeInCrypto Türkçe: yalnızca başlığında önemli kelimeler geçenler (çevirisiz)

Ayarlar:
  CRYPTO_THREAD_ID  Kripto konusunun numarası (zorunlu, yoksa adım atlanır)
  CRYPTO_FEEDS      Farklı RSS adresleri, virgülle (isteğe bağlı)
"""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import requests

import card
from common import ISTANBUL, env, load_state, save_state, to_turkish

STATE = "state_crypto.json"
# (kaynak, adres, Türkçe mi, kelime filtresi uygulansın mı)
DEFAULT_FEEDS = [
    ("Cointelegraph", "https://cointelegraph.com/editors_pick_rss", False, False),
    ("Cointelegraph", "https://cointelegraph.com/rss/tag/regulation", False, False),
    ("Cointelegraph", "https://cointelegraph.com/rss/tag/hacks", False, False),
    ("BeInCrypto", "https://tr.beincrypto.com/feed/", True, True),
]
# BeInCrypto günde çok haber yayınlıyor; yalnızca başlığında bunlar geçenler gelir.
KEYWORDS = [
    "kuantum", "satoshi", "etf", "sec", "fed", "faiz", "powell", "hack", "saldırı", "çalın",
    "delist", "listeden çık", "iflas", "dava", "regülasyon", "düzenleme", "yasa", "spk", "vergi",
    "blackrock", "grayscale", "microstrategy", "saylor", "rezerv", "hazine", "trump", "binance",
    "coinbase", "tether", "stablecoin", "ağını kapat", "kapatıyor", "durdurdu", "yasak",
]
NOT_KEYWORDS = ["fiyat tahmini", "fiyat analizi", "teknik analiz", "airdrop", "izlenecek", "meme"]
# BeInCrypto eklendiğinde bir kez gönderilecek haber (kullanıcı istedi)
INITIAL_SEND = {"https://tr.beincrypto.com/bitcoin-kuantum-tehdidi-satoshi-nakamoto-donusu"}
MAX_PER_RUN = 15
KEEP_SEEN = 500


def norm(link: str) -> str:
    """Aynı haber farklı akışlarda farklı ?utm_... ekleriyle gelir; eki atıp tek tip yapar."""
    return link.split("#")[0].split("?")[0].rstrip("/")


def feeds() -> list[tuple[str, str, bool, bool]]:
    custom = [u.strip() for u in env("CRYPTO_FEEDS").split(",") if u.strip()]
    return [(u.split("/")[2].replace("www.", ""), u, False, False) for u in custom] or DEFAULT_FEEDS


def important(title: str) -> bool:
    t = title.replace("I", "ı").replace("İ", "i").lower()
    if any(n in t for n in NOT_KEYWORDS):
        return False
    return any(re.search(rf"(?<![a-zçğıöşü]){re.escape(k)}", t) for k in KEYWORDS)


def fetch_items() -> list[dict]:
    items, seen_links = [], set()
    for source, url, is_tr, use_filter in feeds():
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 kap-bot"})
            r.raise_for_status()
            root = ET.fromstring(r.content)
        except Exception as exc:
            print(f"{url} okunamadı: {exc}")
            continue
        for it in root.iter("item"):
            link = norm((it.findtext("link") or "").strip())
            if not link or link in seen_links:
                continue
            seen_links.add(link)
            title = (it.findtext("title") or "").strip()
            try:
                when = parsedate_to_datetime(it.findtext("pubDate") or "")
            except (TypeError, ValueError):
                when = None
            items.append({
                "title": title,
                "link": link,
                "when": when,
                "source": source,
                "tr": is_tr,
                "wanted": important(title) if use_filter else True,
            })
    items.sort(key=lambda i: i["when"].timestamp() if i["when"] else 0)
    return items


def format_item(item: dict) -> str:
    when = item["when"].astimezone(ISTANBUL).strftime("%d.%m %H:%M") if item["when"] else ""
    info = " · ".join(x for x in (item["source"], when) if x)
    return "\n".join([
        f"🪙 <b>{html.escape(item['title'] if item.get('tr') else to_turkish(item['title']))}</b>",
        info,
        f'<a href="{html.escape(item["link"], quote=True)}">Habere git</a>',
    ])


def news_card(item: dict) -> tuple[str, str, str]:
    """(görsel, alt yazı, yazılı yedek)"""
    item = {**item, "title": item["title"] if item.get("tr") else to_turkish(item["title"]), "tr": True}
    when = item["when"].astimezone(ISTANBUL).strftime("%d.%m.%Y %H:%M") if item["when"] else ""
    page = card.page("KRİPTO", "Kripto Haberi", item["source"], when,
                     f"<p class=head>{card.esc(item['title'])}</p>", brand=False)
    caption = (f"🪙 <b>{html.escape(item['title'][:700])}</b>\n"
               f'<a href="{html.escape(item["link"], quote=True)}">Habere git</a>')
    return page, caption, format_item(item)


def main() -> None:
    thread_id = env("CRYPTO_THREAD_ID")
    if not thread_id:
        print("CRYPTO_THREAD_ID ayarlanmamış, kripto adımı atlandı.")
        return
    items = fetch_items()
    print(f"RSS'ten {len(items)} haber alındı.")

    state = load_state(STATE)
    first_run = "seen" not in state
    seen = list(dict.fromkeys(norm(x) for x in state.get("seen", [])))
    seen_set = set(seen)
    # Yeni eklenen kaynakların mevcut haberleri ilk turda sadece işaretlenir
    started = set(state.get("sources", ["Cointelegraph"] if seen else []))
    for src in {i["source"] for i in items} - started:
        for i in items:
            if i["source"] == src and i["link"] not in INITIAL_SEND and i["link"] not in seen_set:
                seen.append(i["link"])
                seen_set.add(i["link"])
        started.add(src)
        print(f"{src}: yeni kaynak, mevcut haberler işaretlendi.")

    # Filtreye takılanlar gönderilmez ama tekrar bakılmasın diye işaretlenir
    for i in items:
        if not i["wanted"] and i["link"] not in seen_set:
            seen.append(i["link"])
            seen_set.add(i["link"])
    new_items = [i for i in items if i["link"] not in seen_set]
    if first_run:
        seen = [i["link"] for i in items]
        print("İlk çalıştırma: mevcut haberler işaretlendi, bundan sonrakiler gönderilecek.")
    else:
        sent = 0
        for item in new_items[-MAX_PER_RUN:]:
            if not card.send_card(*news_card(item), thread_id):
                break
            seen.append(item["link"])
            sent += 1
        # Gönderim sınırını aşan eski haberleri atla
        if sent == len(new_items[-MAX_PER_RUN:]):
            seen.extend(i["link"] for i in new_items[:-MAX_PER_RUN])
        print(f"{len(new_items)} yeni haber, {sent} tanesi gönderildi.")
    save_state(STATE, {"sources": sorted(started), "seen": seen[-KEEP_SEEN:]})


if __name__ == "__main__":
    main()
