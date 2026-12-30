import sys,os,base64; sys.path.insert(0,'.')
import hacim_veri as h, official_fx as fx
from datetime import datetime
import json
sent=[]
def out(*a): print("SONUC",*a)
d=h.oil(); out(d); out(h.oil_message({**d,"released":"2026-12-30"})[1])
r=h.reserves(); out(r); out(h.reserves_message(r)[1]); out("ayni donem:",h.reserves(r["period"]))
v,p=fx.tcmb_rate(); out(v,p)
# akış denemesi: gönderim taklit, durum bellek içinde
os.environ["FX_EXTRA"]="X:1"
h.send=lambda c,t,m: sent.append((c,t,m[1])) or True
mem={}
h.load_state=lambda n: json.load(open(n)) if n=="beklenti.json" else ({"events":ev} if n=="state_official.json" else mem)
h.save_state=lambda n,s: None
ev={}
T=lambda *a: datetime(*a,tzinfo=fx.ISTANBUL)
h.main(T(2026,12,30,12,0)); out("ilk",mem,len(sent))
h.main(T(2026,12,30,12,5)); out("tekrar",len(sent))
mem.update(petrol="2026-12-11",rezerv="2026-12-11",faiz="22 Ekim 2026")
h.main(T(2026,12,23,18,0)); out("petrol saatinden önce",[s[1] for s in sent])
h.main(T(2026,12,23,18,31)); out("petrol sonrası",[s[1] for s in sent])
h.main(T(2026,12,24,14,29)); out("rezerv öncesi",[s[1] for s in sent])
h.main(T(2026,12,24,14,31)); out("rezerv sonrası",[s[1] for s in sent])
ev["x"]={"title":"TCMB Faiz Kararı","time":T(2026,12,10,14,0).isoformat(),"forecast":"%36,00","previous":"%37,00","currency":"TRY"}
h.main(T(2026,12,10,14,3)); out("faiz",sent[-1]); h.main(T(2026,12,10,14,8)); out("son",len(sent),mem)
