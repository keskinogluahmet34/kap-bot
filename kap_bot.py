"""KAP bildirimlerini Telegram grubundaki bir konuya (topic) gönderen bot.

Her çalıştığında KAP'taki bugünkü bildirimleri çeker, daha önce
gönderilmemiş olanları Telegram'a yollar ve en son gönderilen bildirim
numarasını state.json dosyasına yazar.

Ayarlar ortam değişkenleriyle verilir:
  TELEGRAM_TOKEN   BotFather'ın verdiği token (zorunlu)
  CHAT_ID          Grubun chat_id'si, örn. -5444024396 (zorunlu)
  THREAD_ID        KAP konusunun (topic) numarası (isteğe bağlı)
  WATCHLIST        Sadece bu hisseler, virgülle: "THYAO,ASELS" (isteğe bağlı)
  ONLY_ODA         "1" ise sadece Özel Durum Açıklamaları (isteğe bağlı)
"""

from __future__ import annotations

import html
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

KAP_URL = "https://www.kap.org.tr/tr/api/disclosure/members/byCriteria"
KAP_HEADERS = {
    "Origin": "https://www.kap.org.tr",
    "Referer": "https://www.kap.org.tr/tr/bildirim-sorgu",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9",
    "Content-Type": "application/json",
}
STATE_FILE = Path(__file__).with_name("state.json")
ISTANBUL = timezone(timedelta(hours=3))
MAX_PER_RUN = 40          # bir çalıştırmada en fazla bu kadar mesaj
SEND_DELAY = 3.2          # saniye; Telegram grup sınırı dakikada ~20 mesaj


def env(name: str, required: bool = False) -> str:
    value = os.environ.get(name, "").strip()
    if required and not value:
        sys.exit(f"HATA: {name} ayarlanmamış.")
    return value


def fetch_disclosures() -> list[dict]:
    today = datetime.now(ISTANBUL).date()
    body = {
        "fromDate": str(today - timedelta(days=1)),
        "toDate": str(today),
        "memberType": "",
        "mkkMemberOidList": [],
        "inactiveMkkMemberOidList": [],
        "disclosureClass": "ODA" if env("ONLY_ODA") == "1" else "",
        "subjectList": [],
        "isLate": "",
        "mainSector": "",
        "sector": "",
        "subSector": "",
        "marketOid": "",
        "index": "",
        "bdkReview": "",
        "bdkMemberOidList": [],
        "year": "",
        "term": "",
        "ruleType": "",
        "period": "",
        "fromSrc": False,
        "srcCategory": "",
        "disclosureIndexList": [],
    }
    for attempt in range(3):
        try:
            r = requests.post(KAP_URL, json=body, headers=KAP_HEADERS, timeout=30)
            if r.status_code == 200:
                data = r.json()
                # Yanıt bazen doğrudan liste, bazen {"data": [...]} olabiliyor
                if isinstance(data, dict):
                    data = data.get("data") or data.get("disclosures") or []
                return [row.get("disclosureBasic", row) for row in data]
            print(f"KAP yanıtı: HTTP {r.status_code} {r.text[:200]}")
        except (requests.RequestException, ValueError) as exc:
            print(f"KAP isteği başarısız: {exc}")
        time.sleep(2 ** (attempt + 1))
    sys.exit("HATA: KAP'tan veri alınamadı.")


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def format_message(row: dict) -> str:
    def esc(value) -> str:
        return html.escape(str(value or "").strip())

    codes = esc(row.get("stockCodes"))
    company = esc(row.get("memberTitle") or row.get("kapTitle"))
    subject = esc(row.get("subject"))
    summary = esc(row.get("summary"))
    when = esc(row.get("publishDate"))
    link = f"https://www.kap.org.tr/tr/Bildirim/{row['disclosureIndex']}"

    lines = [f"📢 <b>{codes}</b> — {company}" if codes else f"📢 <b>{company}</b>"]
    if subject:
        lines.append(f"<b>Konu:</b> {subject}")
    if summary:
        lines.append(summary[:600])
    if when:
        lines.append(f"🕒 {when}")
    lines.append(f'<a href="{link}">Bildirimi KAP\'ta aç</a>')
    return "\n".join(lines)


def send_telegram(token: str, chat_id: str, thread_id: str, text: str) -> bool:
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if thread_id:
        payload["message_thread_id"] = int(thread_id)
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for _ in range(3):
        r = requests.post(url, json=payload, timeout=30)
        if r.status_code == 200:
            return True
        if r.status_code == 429:  # çok hızlı gönderim: Telegram'ın istediği kadar bekle
            wait = r.json().get("parameters", {}).get("retry_after", 10)
            time.sleep(wait + 1)
            continue
        print(f"Telegram hatası: HTTP {r.status_code} {r.text[:300]}")
        return False
    return False


# --- Önemli bildirim filtresi -------------------------------------------------
# Konu (subject) bu ifadelerden birini içeriyorsa bildirim önemli sayılır.
IMPORTANT_SUBJECTS = [
    "yeni iş ilişkisi", "sermaye artırımı", "kar payı", "kâr payı",
    "pay alım satım bildirimi", "finansal rapor",
    "duran varlık", "birleşme", "bölünme", "devralma", "önemli nitelikte",
    "ortaklık yapısı", "pay satış", "halka arz",
    "ihale", "sözleşme", "yatırım", "işlem yasağı", "tedbir", "iflas", "konkordato",
]
# Bu ifadeleri içeren konular her zaman elenir.
NOISE_SUBJECTS = [
    "genel bilgi formu", "esas sözleşme", "varant", "borçlanma aracı", "kira sertifika",
    "fon kurucusu", "yatırım fonu", "sorumluluk beyanı", "genel kurul", "kurumsal yönetim",
    "sürdürülebilirlik", "faaliyet raporu", "yatırım kuruluşu",
    "payların geri alınması", "geri alım", "kredi derecelendirme",
]
# Özetinde bunlar geçen bildirimler de elenir (yönetici atamaları, şube açılışları vb.)
NOISE_SUMMARY = [
    "yatırımcı ilişkileri", "şube", "bağımsız denetim", "toplu iş sözleşmesi",
    "sürdürülebilirlik", "fon kullanım raporu", "görevlendirilmesi", "atanması",
    "atamasına", "kurumsal yönetim", "genel kurul toplantı",
]
# "Özel Durum Açıklaması (Genel)" gibi genel bildirimlerde özete bakılır.
IMPORTANT_WORDS = [
    "iş ilişkisi", "sözleşme", "ihale", "sipariş", "yatırımı", "kapasite", "satın al",
    "satış", "birleşme", "dava", "ceza", "iflas", "konkordato", "temettü", "kar payı",
    "kâr payı", "bedelli", "bedelsiz", "teşvik", "ruhsat", "lisans", "para cezası",
    "anlaşma", "ihracat", "fabrika", "tesis", "maden", "keşif", "santral",
]


def _low(text) -> str:
    return str(text or "").replace("I", "ı").replace("İ", "i").lower()


def is_important(row: dict) -> bool:
    if os.environ.get("KAP_ALL", "").strip() == "1":   # filtreyi kapatmak için
        return True
    subject = _low(row.get("subject"))
    if any(n in subject for n in NOISE_SUBJECTS):
        return False
    if any(n in _low(row.get("summary")) for n in NOISE_SUMMARY):
        return False
    if any(k in subject for k in IMPORTANT_SUBJECTS):
        return True
    if "özel durum" in subject:
        summary = _low(row.get("summary"))
        return any(w in summary for w in IMPORTANT_WORDS)
    return False


def main() -> None:
    token = env("TELEGRAM_TOKEN", required=True)
    chat_id = env("CHAT_ID", required=True)
    thread_id = env("THREAD_ID")
    watchlist = {c.strip().upper() for c in env("WATCHLIST").split(",") if c.strip()}

    rows = fetch_disclosures()
    rows.sort(key=lambda r: int(r["disclosureIndex"]))
    print(f"KAP'tan {len(rows)} bildirim alındı.")

    state = load_state()
    last = int(state.get("last_index", 0))

    if last == 0:
        # İlk çalıştırma: eski bildirimlerle grubu doldurmamak için sadece başlangıç noktasını kaydet.
        if rows:
            state["last_index"] = int(rows[-1]["disclosureIndex"])
            save_state(state)
        print("İlk çalıştırma: başlangıç noktası kaydedildi, bundan sonraki bildirimler gönderilecek.")
        return

    new_rows = [r for r in rows if int(r["disclosureIndex"]) > last]

    def wanted(row: dict) -> bool:
        codes = {c.strip().upper() for c in str(row.get("stockCodes") or "").split(",") if c.strip()}
        if not codes:          # borsada işlem görmeyen kurumların bildirimlerini atla
            return False
        if watchlist and not (codes & watchlist):
            return False
        return is_important(row)

    sent = 0
    for row in new_rows:
        if sent >= MAX_PER_RUN:
            break
        index = int(row["disclosureIndex"])
        if wanted(row):
            text = format_message(row)
            if not send_telegram(token, chat_id, thread_id, text):
                break  # gönderilemeyeni bir sonraki çalıştırmada tekrar dene
            # Ek gruplar: EXTRA_DESTINATIONS="chat_id:konu_no,chat_id:konu_no"
            for part in env("EXTRA_DESTINATIONS").split(","):
                if part.strip():
                    extra_chat, _, extra_thread = part.strip().rpartition(":")
                    send_telegram(token, extra_chat, extra_thread, text)
                    time.sleep(SEND_DELAY)
            sent += 1
            time.sleep(SEND_DELAY)
        state["last_index"] = index
        save_state(state)

    print(f"{len(new_rows)} yeni bildirim, {sent} tanesi Telegram'a gönderildi.")


if __name__ == "__main__":
    main()
