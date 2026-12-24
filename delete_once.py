"""Tek seferlik: HACİM STRATEJİ grubunda botun gönderdiği iki FX mesajını siler.

Silinecekler (içerikten doğrulanmış message_id'ler):
  6484 → "Yaklaşan veri — 24.12 07:35 · BOJ Gov Ueda Speaks" (mükerrer hatırlatma)
  6485 → "Bugünün önemli verileri — 24.12.2026" (sabah listesi)
Kalanlar: 6483 (03:05 hatırlatma) ve 6486 (Yılbaşı görseli) — dokunulmaz.

Bot bu grupta admin olduğu için kendi mesajlarını silebilir (deleteMessage, <48s).
Token ortam değişkeninden okunur ve hiçbir yere yazdırılmaz.
"""
import os
import requests

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = -1004455482823          # HACİM STRATEJİ EĞİTİM DAN. A.Ş.
MESSAGE_IDS = [6484, 6485]
API = f"https://api.telegram.org/bot{TOKEN}/deleteMessage"

for mid in MESSAGE_IDS:
    try:
        r = requests.post(API, data={"chat_id": CHAT_ID, "message_id": mid}, timeout=30)
        body = r.json()           # {"ok": true, "result": true} — token içermez
        print(f"message_id {mid}: HTTP {r.status_code} · {body}")
    except Exception:
        print(f"message_id {mid}: istek hatası (ayrıntı gizlendi)")
