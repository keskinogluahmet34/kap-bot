import json,hacim_veri as h, official_fx as fx
from datetime import datetime
def out(*a): print("SONUC",*[str(x).replace("\n"," / ") for x in a])
n=datetime.now(fx.ISTANBUL); d=h.jobs(n); out(d); m=h.jobs_message(d,n.date()); out(m[1])
import re; out(re.search(r"<p class=t>(.*?)</p>",m[0]).group(1))
mem=json.load(open("state_hacim_veri.json")); s=[]
rl=h.load_state; h.load_state=lambda x: mem if x==h.STATE else rl(x); h.save_state=lambda *a:None; h.send=lambda c,t,m:s.append((t,m[1])) or True
h.main(); h.main(); out(len(s),[x[0] for x in s],mem)
out([h.jobs_ready("2026-11",datetime(2027,1,*x,tzinfo=fx.ISTANBUL)) for x in ((4,10,0),(24,10,5),(25,9,59),(25,10,1),(29,13,30),(29,14,2))], h.jobs_ready("2026-12",datetime(2027,1,31,10,0,tzinfo=fx.ISTANBUL)))
