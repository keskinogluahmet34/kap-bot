import os,sys,copy
from datetime import datetime,date
import hacim_veri as h, official_fx as fx
def out(*a): print("SONUC",*[str(x).replace("\n"," / ") for x in a])
for d in (date(2026,12,4),date(2026,12,11),date(2026,12,18),date(2026,12,25)): out(d,h.net_reserves(d))
sent=[]; mem={"petrol":"2026-12-25","rezerv":"2026-12-11","faiz":"10 Aralık 2026"}
h.send=lambda c,t,m: sent.append((t,m[1])) or True
h.load_state=lambda n: mem if n==h.STATE else {}
h.save_state=lambda n,s: None
T=lambda *a: datetime(*a,tzinfo=fx.ISTANBUL)
real=h.net_reserves
h.net_reserves=lambda d: None
h.main(T(2026,12,24,14,35)); out("net yok 14:35:",len(sent))
h.net_reserves=real
h.main(T(2026,12,24,14,40)); out("net var:",sent)
mem["rezerv"]="2026-12-11"; os.environ["EVDS_API_KEY"]="yanlis"; h.main(T(2026,12,24,15,1)); out("hatalı anahtar 15:01:",sent[-1])
