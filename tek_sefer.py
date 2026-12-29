import json,io,contextlib
from datetime import datetime,timedelta
import official_fx as o
from common import ISTANBUL
buf=io.StringIO()
with contextlib.redirect_stdout(buf):
    s=datetime(2026,12,28,tzinfo=ISTANBUL); rows,f=o.fetch(s,s+timedelta(days=40))
    extra={k:fn() for k,fn in (("fed",lambda:o.safe(o.fed_rate)),("ip",lambda:o.safe(o.fed_ip)),("tcmb",lambda:o.safe(o.tcmb_rate)))}
print("SONUC",buf.getvalue().replace("\n"," / ")[:900]); print("SONUC okunamayan",f,extra)
for e in rows: print("SONUC ROW",json.dumps({**e,"time":e["time"].astimezone(ISTANBUL).isoformat()},ensure_ascii=False))
