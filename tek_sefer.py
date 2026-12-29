import os,io,contextlib,json
os.environ.update(CHAT_ID="-1",FX_THREAD_ID="1",TELEGRAM_TOKEN="x")
import weekly_fx,common,card
sent=[]
weekly_fx.send_photo=lambda png,cap,chat,th: sent.append((chat,th,len(png),cap)) or True
def no(*a,**k): raise SystemExit("TELEGRAM CAGRISI")
card._send=no; card.send_telegram=no; card.SEND_DELAY=0
import official_bot as b, official_fx as o
if os.path.exists(b.STATE): os.remove(b.STATE)
from datetime import datetime,date,timedelta
from common import ISTANBUL
def T(*a): return datetime(*a,tzinfo=ISTANBUL)
P=lambda *a: print("SONUC",*a)
for f in (o.tcmb_rate,o.ecb_rate,o.boe_rate,o.fed_rate,o.claims_value,o.tcmb_survey): 
    try: P(f.__name__,f())
    except Exception as e: P(f.__name__,"HATA",type(e).__name__,e)
P("beklenti",o.cpi_forecast(date(2027,1,4)),o.cpi_forecast(date(2027,2,3)),o.cpi_forecast(date(2027,4,5)))
def run(label,now):
    sent.clear(); buf=io.StringIO()
    with contextlib.redirect_stdout(buf): b.main(now)
    P("==",label,now.strftime("%d.%m %H:%M"))
    for s in sent: P("  GÖNDERİ",s)
    for l in buf.getvalue().split("\n"):
        if l: P("  log:",l[:250])
def tweak(src,**k):
    st=common.load_state(b.STATE)
    for e in st["events"].values():
        if e["source"]==src and e["ref"]: e.update(k)
    common.save_state(b.STATE,st)
run("TÜFE günü",T(2027,1,4,8,2)); run("TÜFE -1s",T(2027,1,4,9,3)); run("henüz yok",T(2027,1,4,10,2)); tweak("TÜİK",period="10-2026"); run("TÜFE sonuç (benzetim)",T(2027,1,4,10,7))
run("PPK günü",T(2027,1,21,8,2)); run("PPK -1s",T(2027,1,21,13,3)); run("karar henüz yok",T(2027,1,21,14,2)); tweak("TCMB",period="22 Ekim 2026",previous="%37,00"); run("PPK sonuç (benzetim)",T(2027,1,21,14,7))
run("4 Şubat",T(2027,2,4,8,2)); run("BoE -1s",T(2027,2,4,14,3)); tweak("BoE",period="x"); tweak("ECB",period="x"); run("BoE sonuç (benzetim)",T(2027,2,4,15,3)); run("ECB -1s",T(2027,2,4,15,20)); run("ECB sonuç (benzetim)",T(2027,2,4,16,18))
s=T(2027,1,4); ev,f=o.fetch(s,s+timedelta(days=5)); P("okunamayan",f)
for e in ev: P("ROW",json.dumps({**e,"time":e["time"].astimezone(ISTANBUL).isoformat()},ensure_ascii=False))
