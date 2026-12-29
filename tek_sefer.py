import requests,official_fx as o
from datetime import datetime,timezone,timedelta
from common import ISTANBUL
r=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",headers=o.UA,timeout=30); print("SONUC FF",r.status_code)
for e in (r.json() if r.ok else []):
    t=datetime.fromisoformat(e["date"]).astimezone(ISTANBUL)
    if t.date().isoformat() in("2026-12-29","2026-12-30","2026-12-31"): print("SONUC",t.strftime("%d.%m %H:%M"),e["country"],e["impact"],e["title"],"| b:",e["forecast"],"| ö:",e["previous"])
s=datetime(2026,12,29,tzinfo=ISTANBUL); ev,f=o.fetch(s,s+timedelta(days=1)); print("SONUC resmi bugün",len(ev),f)
from fx_bot import fetch_tradingview
for e in fetch_tradingview(datetime.now(timezone.utc),2,s.astimezone(timezone.utc),(s+timedelta(days=1)).astimezone(timezone.utc)):
    print("SONUC TV",e["time"].astimezone(ISTANBUL).strftime("%H:%M"),e["currency"],e["stars"],e["title"],e["forecast"],e["previous"],e["actual"])
