import requests,re,json,html
from datetime import datetime
UA={"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"}
def g(u,**k): return requests.get(u,headers=UA,timeout=40,**k)
def out(*a):
    for l in " ".join(str(x) for x in a).split("\n"): print("SONUC",l[:900])
def txt(h): return re.sub(r"\s+"," ",html.unescape(re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>"," ",h)))
def tryit(n,f):
    out("=====",n)
    try: f()
    except Exception as e: out("HATA",type(e).__name__,str(e)[:200])
def bls():
    t=g("https://www.bls.gov/schedule/news_release/bls.ics").text
    out(t[:900].replace("\r","").replace("\n","¶"))
    for ev in t.split("BEGIN:VEVENT")[1:]:
        d=re.search(r"DTSTART[^:]*:(\d+T?\d*)",ev).group(1)
        if "20261227"<=d[:8]<="20270116": out(d,re.search(r"SUMMARY[^:]*:(.*)",ev).group(1).strip())
def bea():
    j=g("https://apps.bea.gov/API/signup/release_dates.json").json()
    for k,v in j.items():
        l=v.get("release_dates",v) if isinstance(v,dict) else v
        out(k,[d for d in l if "2026-12-01"<=str(d)<="2027-02-01"])
    t=g("https://apps.bea.gov/rss/rss.xml").text; out(t[:2500])
def fed():
    j=json.loads(g("https://www.federalreserve.gov/json/calendar.json").content.decode("utf-8-sig"))
    ev=j["events"]; out(list(j),len(ev)); out(json.dumps([e for e in ev if e.get("month") in("2026-12","2027-01")][:40],ensure_ascii=False)[:14000].replace("}, {","},\n{"))
def dol():
    out(txt(g("https://oui.doleta.gov/unemploy/claims.asp").text)[:1500])
    r=g("https://www.dol.gov/ui/data.pdf"); out(r.headers.get("Last-Modified"))
def census():
    t=g("https://www.census.gov/economic-indicators/calendar-listview.html").text
    for r in re.findall(r"(?s)<tr.*?</tr>",t):
        x=txt(r)
        if re.search(r"(December|January).*202[67]",x): out(x)
    out(g("https://www.census.gov/economic-indicators/indicator.xml").text[:3500])
def ecb():
    out(txt(g("https://www.ecb.europa.eu/press/calendars/weekly/html/index.en.html").text)[1200:5000])
    out("GC",txt(g("https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html").text)[1500:4000])
def eurostat():
    out(g("https://ec.europa.eu/eurostat/o/calendars/eventsJson?start=2026-12-28T00:00:00Z&end=2027-01-16T00:00:00Z&timeZone=UTC&theme=0&category=0").text[:5000])
def ons(): out(g("https://www.ons.gov.uk/releasecalendar?rss&highlight=true&limit=50&release-type=type-upcoming").text[:3500])
def boe(): out(txt(g("https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates").text)[1500:4000])
def tcmb():
    t=g("https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+menu/duyurular/takvim").text; out(txt(t)[:3000])
    t=g("https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/PPK").text; out("PPK",txt(t)[:3500]); out(re.findall(r'href="([^"]*(?:akvim|2027|calendar)[^"]*)"',t)[:20])
def tuik():
    t=g("https://www.tuik.gov.tr/").text; x=txt(t); out(x[:200]); 
    for m in re.finditer(r"(Tüketici Fiyat|Haber Bülten|Veri Takvimi)",x): out(x[max(0,m.start()-80):m.start()+200])
    out(re.findall(r'(?:href|src|url)\s*[=:]\s*["\']([^"\']*(?:akvim|alendar|ulten)[^"\']*)["\']',t)[:40])
    j=g("https://veriportali.tuik.gov.tr/assets/index-SETwwOjD.js").text; out(j[:7600])
def ny(): 
    x=txt(g("https://www.newyorkfed.org/research/calendars/nationalecon_cal.html").text); out(x[1500:7000])
for n,f in list(globals().items()):
    if n in("bls","bea","fed","dol","census","ecb","eurostat","ons","boe","tcmb","tuik","ny"): tryit(n,f)
