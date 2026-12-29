import json,requests,re,subprocess,sys
from datetime import datetime,timedelta,timezone
import official_fx as o
from common import ISTANBUL
def out(*a): 
    for l in " ".join(map(str,a)).split("\n"): print("SONUC",l[:1000])
def t(f):
    try: f()
    except Exception as e: out("HATA",type(e).__name__,str(e)[:300])
def claims():
    r=requests.post("https://oui.doleta.gov/unemploy/wkclaims/report.asp",headers=o.UA,timeout=40,data={"level":"us","strtdate":"2025","enddate":"2026","filetype":"xml","final_yr":"2026","submit":"Submit"})
    for w in re.findall(r"(?s)<week>.*?</week>",r.text)[-26:]:
        out(re.search(r"<weekEnded>(.*?)<",w).group(1),re.search(r"(?s)<InitialClaims>(.*?)</InitialClaims>",w).group(1).replace("\r\n","").replace("\n",""))
    subprocess.run([sys.executable,"-m","pip","install","-q","pypdf"]); import pypdf,io
    x=pypdf.PdfReader(io.BytesIO(requests.get("https://www.dol.gov/ui/data.pdf",headers=o.UA,timeout=40).content)).pages[0].extract_text(); out("PDF",repr(x[:900]))
def bea(): out([ (k,v[0]) for k,v in o.bea_items().items()]); 
def bea2():
    k=[k for k in o.bea_items() if "GDP" in k or "Gross" in k]
    for x in k[:2]: out(o.text(o.bea_items()[x][1])[:900])
def census():
    for i in re.findall(r"(?s)<item>.*?</item>",o.get("https://www.census.gov/economic-indicators/indicator.xml")): out(re.search(r"<title>(.*?)</title>",i).group(1),"|",re.search(r"(?s)<description>(.*?)</description>",i).group(1)[-190:].replace("\n"," "))
def tuik():
    r=requests.get("https://www.tuik.gov.tr/Kurumsal/Veri_Takvimi",headers=o.UA,timeout=60); x=o.text(r.text); out(r.status_code,len(x))
    for m in list(re.finditer("Tüketici Fiyat Endeksi",x))[:4]: out("…",x[max(0,m.start()-200):m.start()+250])
    out(re.findall(r'(?:url|action|href)\s*[:=]\s*["\']([^"\']*(?:akvim|Takvim)[^"\']*)["\']',r.text)[:20])
def fed():
    out("fed faiz",o.fed_rate()); x=o.text(o.get("https://www.federalreserve.gov/releases/g17/current/default.htm")); m=re.search(r"Industrial production (?:\(IP\) )?.{0,300}",x); out(m and m.group(0))
def ff():
    r=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",headers=o.UA,timeout=30); out(r.status_code)
    for e in r.json(): out("FF",e["date"],e["country"],e["impact"],e["title"],"|",e["previous"])
def tv():
    from fx_bot import fetch_tradingview
    s=datetime(2027,1,4,tzinfo=timezone.utc)
    for e in fetch_tradingview(s,2,s,s+timedelta(days=12)):
        if e["currency"] in("USD","EUR","TRY","GBP"): out("TV",e["time"].astimezone(ISTANBUL).strftime("%d.%m %H:%M"),e["currency"],e["title"],"|",e["previous"])
for f in(claims,bea,bea2,census,tuik,fed,ff,tv): out("==",f.__name__); t(f)
