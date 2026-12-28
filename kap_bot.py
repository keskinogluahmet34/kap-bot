"""KAP bildirimlerini önem derecesine göre Telegram'daki KAP konusuna gönderir.

Yalnızca BIST 100 şirketleri izlenir (WATCHLIST verilirse onlar da eklenir).

🔴 Anında gönderilenler
  - Bedelli / bedelsiz / tahsisli sermaye artırımı
  - Temettü (kâr payı) kararları, pay geri alım PROGRAMI (günlük işlem raporları hariç)
  - Yeni iş / sözleşme / ihale: tutarı, şirketin son yıllık cirosunun %10'u ve üzeri olanlar
    (tutar ya da ciro bulunamazsa gönderilmez)
  - Birleşme, satın alma (iştirak edinimi), varlık satışı
  - Yönetim kontrolü değişimi, pay alım teklifi
  - Konkordato, iflas, temerrüt, para cezası, üretimin/faaliyetin durması
  - İşlem sırası kapatma ve Borsa tedbirleri (brüt takas, tek fiyat vb.)
  - Bilançolar (satışlar ve net kâr, geçen yılın aynı dönemiyle karşılaştırmalı)
🟡 Gün sonunda tek mesaj (KAP_DIGEST_TIME, varsayılan 18:30)
  - Ortak / yönetici pay alım satımları, yatırım ve teşvik haberleri,
    kredi notu, borçlanma aracı ihraçları
⚪ Diğer her şey gönderilmez (devre kesici, piyasa yapıcılığı, varant, genel kurul,
  kupon ödemeleri, "fiyat hareketine ilişkin bilgimiz yoktur" açıklamaları ...)

Aynı çalıştırmada aynı şirketten gelen anlık bildirimler tek mesajda birleştirilir.

Ayarlar (ortam değişkenleri):
  TELEGRAM_TOKEN, CHAT_ID   zorunlu
  THREAD_ID                 KAP konusunun numarası
  EXTRA_DESTINATIONS        ek gruplar "chat_id:konu_no,..."
  WATCHLIST                 BIST 100'e ek olarak izlenecek hisseler, virgülle
  KAP_DIGEST_TIME           gün sonu özetinin saati, örn. 18:30
  KAP_ALL=1                 filtreyi kapatır (tüm bildirimler, tüm şirketler)
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
from datetime import datetime, timedelta
from xml.etree import ElementTree as ET

import requests

import card
from common import ISTANBUL, env, load_state, save_state

STATE = "state.json"
KAP = "https://www.kap.org.tr"
KAP_URL = f"{KAP}/tr/api/disclosure/members/byCriteria"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
KAP_HEADERS = {
    "Origin": KAP,
    "Referer": f"{KAP}/tr/bildirim-sorgu",
    "User-Agent": UA,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9",
    "Content-Type": "application/json",
}
ISY = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/MaliTablo"
MAX_PER_RUN = 40
NEW_BIZ_MIN_RATIO = 0.10        # yeni iş tutarı / yıllık ciro
FIN_WAIT_HOURS = 6              # bilanço rakamları gelmezse bu kadar bekledikten sonra rakamsız gönder
DIGEST_KEEP = 300

# Borsa İstanbul / KAP'ın 1 Aralık 2026'daki BIST 100 listesi (siteye ulaşılamazsa yedek)
BIST100_FALLBACK = (
    "BINHO,AGHOL,AHGAZ,AKBNK,AKCNS,AKFYE,AKSA,AKSEN,ALARK,ALBRK,ALTNY,ANSGR,AEFES,ANHYT,ARCLK,"
    "ASELS,ASTOR,AYGAZ,BTCIM,BERA,BIMAS,BRSAN,BRYAT,CCOLA,CVKMD,CWENE,CANTE,CIMSA,DOHOL,DOAS,"
    "ECZYT,EGEEN,EGGUB,ECILC,EKGYO,ENJSA,ENERY,ENKAI,EREGL,EUREN,FENER,FROTO,GWIND,GLYHO,GUBRF,"
    "GLRMK,GRSEL,SAHOL,HEKTS,ENTRA,ISDMR,ISMEN,KRDMD,KARSN,KATMR,TCKRC,KCAER,KCHOL,KORDS,LMKDC,"
    "MAVI,MGROS,MPARK,OBAMS,ODAS,OTKAR,OYAKC,PAHOL,PGSUS,PETKM,RYSAS,RGYAS,SASA,SNGYO,SOKM,"
    "TABGD,TAVHL,TKFEN,TOASO,TRGYO,TRMET,TRENJ,TUKAS,TCELL,TUPRS,TRALT,THYAO,GARAN,HALKB,ISCTR,"
    "TSKB,TURSG,SISE,VAKBN,TTKOM,TTRAK,ULKER,VESTL,YKBNK,ZOREN"
).split(",")


# ----------------------------------------------------------------------------- yardımcılar
def low(text) -> str:
    return str(text or "").replace("I", "ı").replace("İ", "i").lower()


def has(text: str, words) -> bool:
    return any(w in text for w in words)


def now() -> datetime:
    return datetime.now(ISTANBUL)


def esc(value) -> str:
    return html.escape(str(value or "").strip())


def link(index) -> str:
    return f"{KAP}/tr/Bildirim/{index}"


def codes_of(row: dict) -> list[str]:
    raw = f"{row.get('stockCodes') or ''},{row.get('relatedStocks') or ''}"
    return [c.strip().upper() for c in raw.split(",") if c.strip()]


# ----------------------------------------------------------------------------- veri kaynakları
def fetch_disclosures() -> list[dict]:
    today = now().date()
    body = {
        "fromDate": str(today - timedelta(days=1)), "toDate": str(today),
        "memberType": "", "mkkMemberOidList": [], "inactiveMkkMemberOidList": [],
        "disclosureClass": "", "subjectList": [], "isLate": "", "mainSector": "", "sector": "",
        "subSector": "", "marketOid": "", "index": "", "bdkReview": "", "bdkMemberOidList": [],
        "year": "", "term": "", "ruleType": "", "period": "", "fromSrc": False,
        "srcCategory": "", "disclosureIndexList": [],
    }
    for attempt in range(3):
        try:
            r = requests.post(KAP_URL, json=body, headers=KAP_HEADERS, timeout=30)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict):
                    data = data.get("data") or data.get("disclosures") or []
                return [row.get("disclosureBasic", row) for row in data]
            print(f"KAP yanıtı: HTTP {r.status_code} {r.text[:200]}")
        except (requests.RequestException, ValueError) as exc:
            print(f"KAP isteği başarısız: {exc}")
        time.sleep(2 ** (attempt + 1))
    sys.exit("HATA: KAP'tan veri alınamadı.")


def fetch_bist100() -> list[str]:
    r = requests.get(f"{KAP}/tr/Endeksler", headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    page = r.text.replace('\\"', '"')
    start = page.find('"code":"XU100"')
    if start < 0:
        raise RuntimeError("XU100 bulunamadı")
    seg = page[start:page.find('"explanation"', start)]
    codes = re.findall(r'"stockCode":"([^"]+)"', seg)
    if len(codes) < 90:
        raise RuntimeError(f"BIST 100 listesi eksik ({len(codes)})")
    return codes


def disclosure_text(index) -> str:
    """Bildirimin detay sayfasındaki metni düz yazı olarak döndürür."""
    r = requests.get(link(index), headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    t = r.text
    t = t.replace("\\u003c", "<").replace("\\u003e", ">").replace("\\u0026", "&")
    t = t.replace('\\"', '"').replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    t = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t))


_FX_CACHE: dict = {}


def fx_rates() -> dict:
    """TCMB günlük kurları (1 birim döviz = x TL)."""
    if _FX_CACHE:
        return _FX_CACHE
    r = requests.get("https://www.tcmb.gov.tr/kurlar/today.xml", headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    rates = {"TRY": 1.0}
    for cur in root.iter("Currency"):
        code = cur.get("CurrencyCode")
        val = (cur.findtext("ForexSelling") or "").strip()
        unit = float((cur.findtext("Unit") or "1").strip() or 1)
        if code and val:
            rates[code] = float(val) / unit
    _FX_CACHE.update(rates)
    return rates


def isy_table(code: str, periods: list[tuple[int, int]]) -> dict:
    """İş Yatırım mali tablosu: {(yıl, ay): {"sales": x, "profit": y}}."""
    params = {"companyCode": code, "exchange": "TRY"}
    periods = list(periods[:4])
    padded = periods + [periods[-1]] * (4 - len(periods))   # servis her zaman 4 dönem istiyor
    for i, (y, m) in enumerate(padded, start=1):
        params[f"year{i}"], params[f"period{i}"] = y, m
    for group in ("XI_29", "UFRS"):
        params["financialGroup"] = group
        r = requests.get(ISY, params=params, headers={"User-Agent": UA, "Referer": "https://www.isyatirim.com.tr/"},
                         timeout=30)
        r.raise_for_status()
        rows = (r.json() or {}).get("value") or []
        if not rows:
            continue
        items = {row.get("itemCode"): row for row in rows}
        out = {}
        for i, p in enumerate(periods[:4], start=1):
            def val(item):
                v = (items.get(item) or {}).get(f"value{i}")
                try:
                    return float(v) if v not in (None, "") else None
                except (TypeError, ValueError):
                    return None
            sales = val("3C")
            if sales is None:
                sales = val("3A")          # bankalar: faiz gelirleri
            out[p] = {"sales": sales, "profit": val("3Z")}
        return out
    return {}


def annual_revenue(code: str, year: int, cache: dict) -> float | None:
    hit = cache.get(code)
    if hit and hit[0] >= year - 2 and hit[2] == now().strftime("%Y-%m"):
        return hit[1]
    table = isy_table(code, [(year - 1, 12), (year - 2, 12)])
    for y in (year - 1, year - 2):
        s = (table.get((y, 12)) or {}).get("sales")
        if s:
            cache[code] = [y, s, now().strftime("%Y-%m")]
            return s
    return None


# ----------------------------------------------------------------------------- tutar okuma
_CUR = [
    (r"TL|TRY|Türk Lirası|Türk lirası|₺", "TRY"),
    (r"USD|ABD Doları|Amerikan Doları|Dolar|US\$|\$", "USD"),
    (r"EUR|Avro|Euro|€", "EUR"),
    (r"GBP|İngiliz Sterlini|Sterlin|£", "GBP"),
]
_SCALE = {"milyar": 1e9, "billion": 1e9, "milyon": 1e6, "million": 1e6, "bin": 1e3, "thousand": 1e3}
_NUM = r"(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
_SC = r"(?:\s*(milyar|milyon|bin|billion|million|thousand))?"


def _num(s: str) -> float:
    if "." in s and "," in s:
        dec = "." if s.rfind(".") > s.rfind(",") else ","
        s = s.replace("," if dec == "." else ".", "").replace(dec, ".")
    else:
        sep = "." if "." in s else ("," if "," in s else "")
        if sep:
            parts = s.split(sep)
            s = s.replace(sep, "") if all(len(p) == 3 for p in parts[1:]) else s.replace(sep, ".")
    return float(s)


def amounts_try(text: str) -> list[tuple[float, str]]:
    """Metindeki para tutarlarını TL'ye çevirir: [(TL, 'orijinal ifade')]."""
    found = []
    for pat, cur in _CUR:
        for m in re.finditer(rf"{_NUM}{_SC}\s*(?:{pat})(?![A-Za-zÇĞİÖŞÜçğıöşü])", text):
            found.append((m.group(1), m.group(2), cur, m.group(0)))
        for m in re.finditer(rf"(?:{pat})\s*{_NUM}{_SC}", text):
            found.append((m.group(1), m.group(2), cur, m.group(0)))
    if not found:
        return []
    rates = fx_rates() if any(c != "TRY" for _, _, c, _ in found) else {"TRY": 1.0}
    out = []
    for num, scale, cur, raw in found:
        try:
            value = _num(num) * _SCALE.get((scale or "").lower(), 1)
        except ValueError:
            continue
        if cur in rates and value >= 1000:
            out.append((value * rates[cur], raw.strip()))
    return out


def fmt_tl(v: float | None) -> str:
    if v is None:
        return "?"
    a = abs(v)
    if a >= 1e9:
        s = f"{v / 1e9:,.1f} milyar"
    elif a >= 1e6:
        s = f"{v / 1e6:,.1f} milyon"
    else:
        s = f"{v:,.0f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " TL"


# ----------------------------------------------------------------------------- sınıflandırma
NEVER_SUBJECT = [
    "devre kesici", "piyasa yapıcı", "likidite sağlayıcı", "varant", "genel kurul", "kupon",
    "itfa", "olağan dışı fiyat", "genel bilgi formu", "kurumsal yönetim", "sürdürülebilirlik",
    "faaliyet raporu", "sorumluluk beyanı", "esas sözleşme", "fon kurucusu", "yatırım fonu",
    "haftalık rapor", "değerleme raporu", "bağımsız denetim", "fonun kullanım",
]
NEVER_SUMMARY = ["fiyat hareket", "bilgimiz bulunma", "bilgimiz yok", "fon kullanım",
                 "piyasa yapıcı", "devre kesici", "kupon"]
CAPITAL = ["bedelli", "bedelsiz", "tahsisli"]
NEW_BIZ_SUBJECT = ["yeni iş ilişkisi", "ihale süreci", "ihale sonucu"]
NEW_BIZ_WORDS = [
    "iş ilişkisi", "sözleşme imza", "sözleşmesi imza", "sözleşmesinin imza", "sözleşmeleri imza",
    "sipariş", "ihaleyi kazan", "ihalesini kazan", "ihale kazan", "ihalesi sonuç", "ihale sonuc",
    "anlaşma imza", "anlaşması imza", "yeni iş", "iş alımı", "iş aldı", "satış sözleşme",
    "tedarik sözleşme", "yeni sözleşme", "kazanılan ihale", "ihale kazanıl", "ihalesi kazanıl",
]
NEW_BIZ_NOT = ["kredi sözleşme", "hisse devir", "pay devir", "kira sözleşme", "toplu iş sözleşme",
               "kredi kullan", "esas sözleşme", "küresel ilkeler"]
MA_SUBJECT = ["birleşme", "bölünme", "devralma", "finansal duran varlık edinimi",
              "finansal duran varlık satışı", "maddi duran varlık satışı"]
MA_WORDS = ["birleşme", "devral", "satın alın", "satın alma", "satın alı", "iktisap", "şirket satış",
            "iştirak satış", "pay satış sözleşme", "varlık satış"]
CONTROL_WORDS = ["pay alım teklif", "yönetim kontrol", "kontrolün devr", "hakim ortak", "hâkim ortak",
                 "kontrol değişik"]
CRISIS_WORDS = ["konkordato", "iflas", "temerrüt", "para cezası", "idari para", "üretime ara",
                "üretim faaliyetlerine ara", "faaliyetlerine ara", "üretimin durdur", "üretimi durdur",
                "faaliyetlerin durdur", "yangın", "tedbir kararı", "haciz"]
MEASURE_WORDS = ["brüt takas", "tek fiyat", "kredili işlem", "açığa satış", "tedbir", "işleme kapat",
                 "işlem sırası", "sırasının kapatıl", "işlem yasağı", "gözaltı pazar"]
CANCEL_WORDS = ["sözleşmenin fesh", "sözleşmesinin fesh", "sözleşmesi fesh", "sözleşme fesh", "fesih",
                "sözleşmenin iptal", "sözleşmesinin iptal", "sözleşmesi iptal", "sözleşme iptal",
                "sona erdiril", "ihalenin iptal", "siparişin iptal"]
MGMT_WORDS = ["genel müdür", "ceo", "icra kurulu başkan", "yönetim kurulu başkan"]
MGMT_EVENT = ["atan", "atama", "istifa", "görevden", "değişik", "ayrıl", "seçil", "yerine"]
TTK376_WORDS = ["376", "borca batık", "sermaye kaybı", "karşılıksız kal"]
AUDIT_WORDS = ["olumsuz görüş", "şartlı görüş", "görüş bildirmekten kaçın", "sınırlı olumlu"]
SPK_WORDS = ["spk", "sermaye piyasası kurulu"]
DIGEST_INSIDER = ["pay alım satım bildirimi"]
DIGEST_INVEST_WORDS = ["teşvik", "yatırım kararı", "yatırımına ilişkin", "kapasite artır", "yeni yatırım"]
LICENSE_WORDS = ["lisans", "ruhsat", "izin belgesi", "yetki belgesi"]
CREDIT_WORDS = ["kredi sözleşme", "kredi kullan", "kredi anlaşma", "sendikasyon", "finansman sözleşme"]
LAWSUIT_WORDS = ["dava", "tahkim", "mahkeme", "icra takib"]
INDEX_WORDS = ["endeks", "endeksi"]
DEBT_WORDS = ["ihraç tavan", "ihraç belgesi", "borçlanma aracı ihra", "tahvil ihra", "bono ihra",
              "sukuk", "kira sertifikası ihra", "eurobond"]


def classify(row: dict) -> tuple[str, str]:
    """('instant'|'newbiz'|'fin'|'digest'|'skip', etiket)"""
    subject = low(row.get("subject"))
    summary = low(row.get("summary"))
    both = f"{subject} | {summary}"
    cls = (row.get("disclosureClass") or "").upper()

    if cls == "FR" and "finansal rapor" in subject:
        return "fin", "📊 Bilanço"
    if has(subject, NEVER_SUBJECT) or has(summary, NEVER_SUMMARY):
        # Borsa tedbirleri "devre kesici" kelimesi içermez; burada elenmeleri doğru.
        return "skip", ""

    if has(both, TTK376_WORDS) and ("ttk" in both or "türk ticaret" in both or "batık" in both
                                    or "sermaye kaybı" in both):
        return "instant", "🚨 TTK 376 / sermaye kaybı"
    if has(both, AUDIT_WORDS):
        return "instant", "🚨 Olumsuz denetçi görüşü"
    if has(both, SPK_WORDS) and has(both, ["ceza", "işlem yasağı", "tedbir"]):
        return "instant", "⚖️ SPK cezası / tedbir"
    if "geleceğe dönük" in subject or (("özel durum" in subject) and has(summary, [
            "beklenti", "hedef revizyon", "tahmin revizyon", "geleceğe dönük", "rehberlik"])):
        return "instant", "🎯 Beklenti revizyonu"
    if "sermaye artırım" in both and has(both, CAPITAL):
        return "instant", "💰 Sermaye artırımı"
    if "kar payı" in subject or "kâr payı" in subject:
        return "instant", "💵 Temettü"
    if "geri alın" in subject or "geri alım" in both:
        if has(summary, ["program", "karar", "başlat", "sonlandır"]) and "işlemleri" not in summary:
            return "instant", "🔁 Geri alım programı"
        return "skip", ""
    if has(both, CRISIS_WORDS) or "faaliyetlerin kısmen" in subject:
        return "instant", "🚨 Önemli olay"
    if "işlem sırası" in subject or "işlem yasağı" in subject or (
            "borsa istanbul" in low(row.get("kapTitle")) and has(both, MEASURE_WORDS)):
        return "instant", "⛔ Borsa tedbiri"
    if "pay alım teklif" in both:
        if "günlük" in summary:
            return "skip", ""
        return "instant", "🤝 Pay alım teklifi"
    if has(both, CONTROL_WORDS):
        return "instant", "🤝 Yönetim kontrolü"
    if (("özel durum" in subject or "yönetim" in subject) and has(summary, MGMT_WORDS)
            and has(summary, MGMT_EVENT) and "bağımsız" not in summary and "komite" not in summary):
        return "instant", "👔 Yönetim değişikliği"
    if ("özel durum" in subject or "yeni iş" in subject or "söylenti" in subject) and has(summary, CANCEL_WORDS):
        return "instant", "❌ Sözleşme / iş iptali"
    if has(subject, MA_SUBJECT) or (("özel durum" in subject or "söylenti" in subject)
                                    and has(summary, MA_WORDS)):
        return "instant", "🏢 Birleşme / satın alma / satış"
    if has(subject, NEW_BIZ_SUBJECT) or (("özel durum" in subject or "söylenti" in subject)
                                         and has(summary, NEW_BIZ_WORDS)):
        if not has(summary, NEW_BIZ_NOT):
            return "newbiz", "📝 Yeni iş / sözleşme"

    if has(subject, DIGEST_INSIDER):
        return "digest", "insider"
    if "kredi derecelendirme" in subject:
        return "digest", "rating"
    if has(both, DEBT_WORDS) or ("pay dışında sermaye piyasası" in subject and "ihraç" in summary):
        return "digest", "debt"
    if "teşvik" in subject or (("özel durum" in subject) and has(summary, DIGEST_INVEST_WORDS)):
        return "digest", "invest"
    if "yetki ve izin" in subject or (("özel durum" in subject) and has(summary, LICENSE_WORDS)):
        return "digest", "license"
    if ("özel durum" in subject or "söylenti" in subject) and has(summary, CREDIT_WORDS):
        return "digest", "credit"
    if ("özel durum" in subject or "söylenti" in subject) and has(summary, LAWSUIT_WORDS):
        return "digest", "lawsuit"
    if "endeks" in subject or (("özel durum" in subject) and has(summary, INDEX_WORDS)):
        return "digest", "index"
    return "skip", ""


# ----------------------------------------------------------------------------- mesajlar
def block(row: dict, label: str, extra: str = "") -> str:
    lines = [f"🏷 <b>{label}</b>"]
    if row.get("modifyStatus") or "düzeltme" in low(row.get("summary")):
        lines[0] += " · 📝 düzeltme/ek"
    if row.get("subject"):
        lines.append(f"<b>Konu:</b> {esc(row['subject'])}")
    if row.get("summary"):
        lines.append(esc(row["summary"])[:500])
    if extra:
        lines.append(extra)
    when = (row.get("publishDate") or "")[-8:-3]
    lines.append(f'🕒 {esc(when)} · <a href="{link(row["disclosureIndex"])}">KAP\'ta aç</a>')
    return "\n".join(lines)


def header(code: str, row: dict) -> str:
    return f"🔴 <b>{esc(code)}</b> — {esc(row.get('kapTitle'))}"


def pct(cur, prev) -> str:
    if cur is None or prev is None or prev == 0:
        return ""
    if prev < 0 <= cur:
        return " (zarardan kâra)"
    if prev > 0 > cur:
        return " (kârdan zarara)"
    if prev < 0 and cur < 0:
        return " (zarar devam)"
    return f" (%{(cur / prev - 1) * 100:+.0f})".replace(".", ",")


def fin_message(item: dict, data: dict | None) -> str:
    y, m = item["year"], item["month"]
    names = {3: "3 Aylık", 6: "6 Aylık", 9: "9 Aylık", 12: "Yıllık"}
    lines = [f"📊 <b>{esc(item['code'])}</b> — {esc(item['title'])}",
             f"<b>{names.get(m, '')} {y} bilançosu açıklandı</b>"]
    if data:
        cur, prev = data.get((y, m)) or {}, data.get((y - 1, m)) or {}
        lines.append(f"Satışlar: {fmt_tl(cur.get('sales'))} · geçen yıl {fmt_tl(prev.get('sales'))}"
                     f"{pct(cur.get('sales'), prev.get('sales'))}")
        lines.append(f"Net kâr: {fmt_tl(cur.get('profit'))} · geçen yıl {fmt_tl(prev.get('profit'))}"
                     f"{pct(cur.get('profit'), prev.get('profit'))}")
    else:
        lines.append("<i>Rakamlar henüz veri sağlayıcıda yok.</i>")
    lines.append(f'<a href="{link(item["index"])}">KAP\'ta aç</a>')
    return "\n".join(lines)


DIGEST_TITLES = {"insider": "👤 Ortak / yönetici alım satımları", "invest": "🏭 Yatırım ve teşvik",
                 "license": "📜 Lisans / izin", "credit": "🏦 Kredi", "lawsuit": "⚖️ Dava",
                 "rating": "⭐ Kredi notu", "index": "📈 Endeks değişiklikleri",
                 "debt": "💵 Borçlanma ihraçları"}


def instant_card(code: str, items: list[tuple[dict, str, str]]) -> tuple[str, str]:
    """Anlık KAP haberinin görseli ve altındaki kısa yazı."""
    body = ""
    for row, label, extra in items:
        rows = []
        if row.get("modifyStatus") or "düzeltme" in low(row.get("summary")):
            rows.append(["Tür", "Düzeltme / ek"])
        if row.get("subject"):
            rows.append(["Konu", esc(row["subject"])])
        if row.get("summary"):
            rows.append(["Özet", esc(str(row["summary"])[:500])])
        if extra:
            rows.append(["Tutar", re.sub(r"^💡 Tutar: ", "", extra)])
        rows.append(["Saat", esc((row.get("publishDate") or "")[-8:-3])])
        body += card.section(label) + card.table([], rows)
    links = " · ".join(f'<a href="{link(r["disclosureIndex"])}">KAP\'ta aç</a>' for r, _, _ in items[:8])
    labels = ", ".join(dict.fromkeys(l for _, l, _ in items))
    page = card.page("KAP HABERİ", "Şirket Bildirimi", code, items[0][0].get("kapTitle") or "", body)
    return page, f"🔴 <b>{esc(code)}</b> · {esc(labels)[:300]}\n{links}"


def fin_card(item: dict, data: dict | None) -> tuple[str, str]:
    y, m = item["year"], item["month"]
    name = f"{ {3: '3 Aylık', 6: '6 Aylık', 9: '9 Aylık', 12: 'Yıllık'}.get(m, '')} {y}"
    if data:
        cur, prev = data.get((y, m)) or {}, data.get((y - 1, m)) or {}

        def line(title: str, key: str) -> list[str]:
            a, b = cur.get(key), prev.get(key)
            change = pct(a, b).strip(" ()").replace("%+", "+%").replace("%-", "-%")
            css = "" if a is None or b is None else "up" if a > b else "down" if a < b else ""
            return [title, f"<b>{esc(fmt_tl(a))}</b>", esc(fmt_tl(b)), f"<span class='{css}'>{esc(change) or '—'}</span>"]

        body = card.table(["", str(y), str(y - 1), "Değişim"], [line("Satışlar", "sales"), line("Net kâr", "profit")])
    else:
        body = "<p class=sub>Rakamlar henüz veri sağlayıcıda yok.</p>"
    page = card.page("KAP · BİLANÇO", f"{name} Bilançosu", item["code"], item["title"], body)
    return page, f'📊 <b>{esc(item["code"])}</b> · {name} bilançosu\n<a href="{link(item["index"])}">KAP\'ta aç</a>'


DIGEST_PER_CARD = 18     # telefonda okunur kalsın diye uzun özet birkaç görsele bölünür


def digest_cards(items: list[dict]) -> list[tuple[str, str, str]]:
    """(görsel, alt yazı, yazılı yedek) listesi."""
    ordered = [i for key in DIGEST_TITLES for i in items if i["kind"] == key]
    # Aynı şirketin aynı konulu bildirimleri tek satır olur, bağlantıların hepsi alt yazıda kalır
    merged: dict[tuple, list[dict]] = {}
    for i in ordered:
        merged.setdefault((i["kind"], i["code"], " ".join(str(i["text"]).split())), []).append(i)
    entries = list(merged.items())
    chunks = [entries[n:n + DIGEST_PER_CARD] for n in range(0, len(entries), DIGEST_PER_CARD)]
    out = []
    for n, chunk in enumerate(chunks, 1):
        body, part = "", f" ({n}/{len(chunks)})" if len(chunks) > 1 else ""
        for key, title in DIGEST_TITLES.items():
            rows = [[esc(code), esc(text[:110]) + (f" <b>×{len(group)}</b>" if len(group) > 1 else "")]
                    for (kind, code, text), group in chunk if kind == key]
            if rows:
                body += card.section(title) + card.table([], rows)
        mine = [i for _, group in chunk for i in group]
        links = " · ".join(f'<a href="{link(i["index"])}">{esc(i["code"])}</a>' for i in mine[:90])
        page = card.page("KAP", "Gün Sonu Özeti" + part, now().strftime("%d.%m.%Y"), f"{len(mine)} bildirim", body)
        out.append((page, f"🟡 <b>KAP gün sonu özeti</b>{part} · {now():%d.%m.%Y}\nKAP'ta aç: {links}",
                    "\n\n".join(digest_messages(mine))[:4000]))
    return out


def digest_messages(items: list[dict]) -> list[str]:
    head = f"🟡 <b>KAP gün sonu özeti</b> · {now().strftime('%d.%m.%Y')}"
    parts = [head]
    for key, title in DIGEST_TITLES.items():
        group = [i for i in items if i["kind"] == key]
        if not group:
            continue
        parts.append(f"\n<b>{title}</b>")
        for i in group:
            parts.append(f'• <a href="{link(i["index"])}">{esc(i["code"])}</a> — {esc(i["text"])[:110]}')
    msgs, cur = [], ""
    for p in parts:
        if len(cur) + len(p) > 3800:
            msgs.append(cur)
            cur = ""
        cur += ("\n" if cur else "") + p
    if cur:
        msgs.append(cur)
    return msgs


# ----------------------------------------------------------------------------- yeni iş eşiği
def new_business_check(row: dict, code: str, cache: dict) -> tuple[bool, str]:
    try:
        text = disclosure_text(row["disclosureIndex"])
        amounts = amounts_try(text)
    except Exception as exc:
        print(f"{code}: bildirim metni/kurlar okunamadı: {exc}")
        return False, ""
    if not amounts:
        print(f"{code}: yeni iş tutarı bulunamadı, gönderilmedi ({row['disclosureIndex']})")
        return False, ""
    value, raw = max(amounts)
    try:
        revenue = annual_revenue(code, now().year, cache)
    except Exception as exc:
        print(f"{code}: ciro okunamadı: {exc}")
        revenue = None
    if not revenue:
        print(f"{code}: ciro bulunamadı, gönderilmedi")
        return False, ""
    ratio = value / revenue
    print(f"{code}: yeni iş {fmt_tl(value)} / ciro {fmt_tl(revenue)} = %{ratio * 100:.1f}")
    if ratio < NEW_BIZ_MIN_RATIO:
        return False, ""
    return True, f"💡 Tutar: {esc(raw)} ≈ {fmt_tl(value)} · yıllık ciroya oranı <b>%{ratio * 100:.0f}</b>"


# ----------------------------------------------------------------------------- ana akış
def main() -> None:
    env("TELEGRAM_TOKEN", required=True)
    thread_id = env("THREAD_ID")
    state = load_state(STATE)
    show_all = env("KAP_ALL") == "1"
    today = now().strftime("%Y-%m-%d")

    # BIST 100 listesi günde bir kez yenilenir
    if state.get("bist100_date") != today:
        try:
            state["bist100"] = fetch_bist100()
            state["bist100_date"] = today
            print(f"BIST 100 listesi güncellendi ({len(state['bist100'])} şirket).")
        except Exception as exc:
            print(f"BIST 100 listesi alınamadı, kayıtlı/yedek liste kullanılıyor: {exc}")
        # Günde bir kez veri kaynaklarını dene (sorun olursa kayıtlarda görünsün)
        try:
            t = isy_table("THYAO", [(now().year - 1, 12)])
            print(f"İş Yatırım erişimi: {'tamam' if t else 'veri yok'}")
        except Exception as exc:
            print(f"İş Yatırım erişimi YOK: {exc}")
        try:
            print(f"TCMB kurları: USD={fx_rates().get('USD')}")
        except Exception as exc:
            print(f"TCMB erişimi YOK: {exc}")
    universe = set(state.get("bist100") or BIST100_FALLBACK)
    universe |= {c.strip().upper() for c in env("WATCHLIST").split(",") if c.strip()}

    rows = fetch_disclosures()
    rows.sort(key=lambda r: int(r["disclosureIndex"]))
    print(f"KAP'tan {len(rows)} bildirim alındı.")
    last = int(state.get("last_index", 0))
    if last == 0:
        if rows:
            state["last_index"] = int(rows[-1]["disclosureIndex"])
        save_state(STATE, state)
        print("İlk çalıştırma: başlangıç noktası kaydedildi.")
        return

    cache = state.setdefault("revenue", {})
    fin_queue = state.setdefault("fin_queue", [])
    digest = state.setdefault("digest", [])
    instant: dict[str, list[tuple[dict, str, str]]] = {}
    new_rows = [r for r in rows if int(r["disclosureIndex"]) > last][:400]

    for row in new_rows:
        codes = codes_of(row)
        mine = [c for c in codes if show_all or c in universe]
        if not mine:
            continue
        code = mine[0]
        kind, label = classify(row) if not show_all else ("instant", "📢 Bildirim")
        if kind == "skip":
            continue
        if kind == "fin":
            period = int(row.get("period") or 0)
            key = f"{code}:{row.get('year')}:{period}"
            if row.get("year") and 1 <= period <= 4 and key not in state.setdefault("fin_seen", []):
                state["fin_seen"] = (state["fin_seen"] + [key])[-500:]
                fin_queue.append({"code": code, "title": row.get("kapTitle") or "", "year": int(row["year"]),
                                  "month": period * 3, "index": row["disclosureIndex"],
                                  "since": now().isoformat()})
            continue
        if kind == "digest":
            digest.append({"kind": label, "code": code, "index": row["disclosureIndex"],
                           "text": row.get("summary") or row.get("subject") or ""})
            continue
        extra = ""
        if kind == "newbiz":
            ok, extra = new_business_check(row, code, cache)
            if not ok:
                continue
        instant.setdefault(code, []).append((row, label, extra))

    # Anlık mesajlar: aynı şirketin bildirimleri tek mesajda
    sent = 0
    for code, items in instant.items():
        if sent >= MAX_PER_RUN:
            break
        text = header(code, items[0][0]) + "\n\n" + "\n\n".join(block(r, l, e) for r, l, e in items)
        if card.send_card(*instant_card(code, items), text[:4000], thread_id):
            sent += 1

    # Bilançolar: rakamlar veri sağlayıcıya düşünce gönderilir
    remaining = []
    for item in fin_queue:
        data = None
        try:
            table = isy_table(item["code"], [(item["year"], item["month"]), (item["year"] - 1, item["month"])])
            cur = table.get((item["year"], item["month"])) or {}
            if cur.get("sales") is not None or cur.get("profit") is not None:
                data = table
        except Exception as exc:
            print(f"{item['code']}: bilanço rakamları okunamadı: {exc}")
        waited = (now() - datetime.fromisoformat(item["since"])).total_seconds() / 3600
        if data or waited >= FIN_WAIT_HOURS:
            if card.send_card(*fin_card(item, data), fin_message(item, data), thread_id):
                sent += 1
                continue
        remaining.append(item)
    state["fin_queue"] = remaining[-200:]

    # Gün sonu özeti
    hh, mm = (env("KAP_DIGEST_TIME") or "18:30").split(":")
    due = now().replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    if now() >= due and state.get("digest_date") != today:
        if digest:
            ok = True
            for page, caption, text in digest_cards(digest):
                ok = card.send_card(page, caption, text, thread_id) and ok
            if ok:
                print(f"Gün sonu özeti gönderildi ({len(digest)} bildirim).")
                digest.clear()
        state["digest_date"] = today
    state["digest"] = digest[-DIGEST_KEEP:]

    if new_rows:
        state["last_index"] = int(new_rows[-1]["disclosureIndex"])
    save_state(STATE, state)
    print(f"{len(new_rows)} yeni bildirim; {sent} mesaj gönderildi; "
          f"bekleyen bilanço {len(state['fin_queue'])}, özet listesinde {len(state['digest'])}.")


if __name__ == "__main__":
    main()
