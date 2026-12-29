import json,requests,io,contextlib
from datetime import datetime,timedelta
import official_fx as o
from common import ISTANBUL
def out(*a): 
    for l in " ".join(map(str,a)).split("\n"): print("SONUC",l[:850])
buf=io.StringIO()
with contextlib.redirect_stdout(buf):
    s=datetime(2026,12,28,tzinfo=ISTANBUL); rows,f=o.fetch(s,s+timedelta(days=12))
    s2=datetime(2027,1,11,tzinfo=ISTANBUL); rows2,f2=o.fetch(s2,s2+timedelta(days=28))
out(buf.getvalue()); out("okunamayan",f,f2)
for e in rows+rows2: out("ROW",json.dumps({**e,"time":e["time"].astimezone(ISTANBUL).isoformat()},ensure_ascii=False))
out("TUIK",o.tuik_cpi_day(2027,1),o.tuik_cpi_day(2026,12),o.tuik_cpi_day(2027,2))
for n,(st,p) in o.ONS.items():
    try: j=json.loads(o.get(f"https://www.ons.gov.uk/{p}/data")); out("ONS",n,j["description"]["title"],j["description"]["nextRelease"],j["months"][-1]["value"])
    except Exception as e: out("ONS",n,e)
r=requests.get("https://nfs.faireconomy.media/ff_calendar_thisweek.json",headers=o.UA,timeout=30)
if r.ok:
    for e in r.json():
        if e["country"] in("USD","EUR","GBP") and e["impact"] in("High","Medium"): out("KIYAS",e["date"],e["country"],e["impact"],e["title"],"| önceki",e["previous"])
