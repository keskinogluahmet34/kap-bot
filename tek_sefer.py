import json,requests,official_fx as o
from datetime import datetime,timedelta
from common import ISTANBUL
j=json.loads(o.get("https://www.federalreserve.gov/json/calendar.json"))["events"]
for e in j:
    if e.get("title") in("FOMC Meeting","FOMC Press Conference") or (e.get("title") or "").startswith("FOMC Minutes"):
        if e.get("month","")>="2026-12": print("SONUC",e.get("month"),repr(e.get("days")),e.get("time"),e.get("title"))
for a in range(0,6):
    s=datetime(2026,12,28,tzinfo=ISTANBUL)+timedelta(days=7*a)
    ev,f=o.fetch(s,s+timedelta(days=5)); print("SONUC HAFTA",s.date(),len(ev),"okunamayan",f,"yıldızlı",sum(e["stars"]>=3 for e in ev),"önceki boş:",[e["title"] for e in ev if e["ref"] and not e["period"]])
    k=[(e["time"].date(),e["title"]) for e in ev]; 
    for x in set(k):
        if k.count(x)>1: print("SONUC   ÇİFT",x)
    for e in ev:
        if e["source"] in("Fed","ECB","BoE","TCMB"): print("SONUC   ",e["time"].astimezone(ISTANBUL),e["title"],e["previous"],e["forecast"])
r=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",headers=o.UA); print("SONUC FF",r.status_code,r.headers.get("Last-Modified"),sorted({e["date"][:10] for e in r.json()}) if r.ok else "")
