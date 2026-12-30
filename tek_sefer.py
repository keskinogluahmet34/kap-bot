import os,sys
from collections import Counter
from datetime import datetime,date
import kap_bot as k, hacim_veri as h, official_fx as fx
def out(*a): print("SONUC",*[str(x).replace("\n"," / ")[:900] for x in a])
# KAP: son iki günün bildirimleri, gönderim taklit
rows=sorted(k.fetch_disclosures(),key=lambda r:int(r["disclosureIndex"])); out("bildirim",len(rows))
import json
st=json.load(open("state.json")); st["last_index"]=int(rows[0]["disclosureIndex"]); st["digest"]=[]; st.pop("digest_date",None)
st["fin_queue"]=[{"code":"THYAO","title":"x","year":2026,"month":9,"index":1,"since":k.now().isoformat()}]
sent=[]
k.load_state=lambda n:st; k.save_state=lambda n,s:None
k.card.send_card=lambda p,c,t,th: sent.append((c,t)) or True
os.environ["KAP_DIGEST_TIME"]="00:01"
k.main()
for c,t in sent: out("MESAJ",c.split("\n")[0],"##",t)
C=Counter()
for r in rows:
    m=[c for c in k.codes_of(r) if c in set(st["bist100"])]
    if m:
        a,b=k.classify(r); C[(a,b, "ATILDI" if b in k.DROPPED else "")]+=1
out(dict(C))
# Türkiye verileri
s=[]; mem={"petrol":"2026-12-25","rezerv":"2026-12-11","faiz":"22 Ekim 2026","enflasyon":"10-2026"}
E=lambda t,d,f,p:{"title":t,"time":d.isoformat(),"forecast":f,"previous":p,"currency":"TRY"}
T=lambda *a: datetime(*a,tzinfo=fx.ISTANBUL)
ev={"a":E("TÜFE (yıllık)",T(2027,1,4,10,0),"",""),"b":E("TÜFE (aylık)",T(2027,1,4,10,0),"%1,13",""),"c":E("TCMB Faiz Kararı",T(2027,1,21,14,0),"%36,00","%37,00")}
h.load_state=lambda n: mem if n==h.STATE else {"events":ev} if n=="state_official.json" else {}
h.save_state=lambda n,x: None
h.send=lambda c,t,m: s.append((t,m[1])) or True
for t in (T(2027,1,4,9,59),T(2027,1,4,10,3),T(2027,1,4,10,8),T(2027,1,21,14,2)):
    h.main(t); out(t,len(s),s[-1] if s else "")
out(h.next_meeting(T(2027,1,4,10,0)))
