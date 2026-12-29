import os,io,contextlib,json
os.environ.update(CHAT_ID="-1",FX_THREAD_ID="1",TELEGRAM_TOKEN="x",EXTRA_DESTINATIONS="-999:5")
import weekly_fx,common,requests
sent=[]
weekly_fx.send_photo=lambda png,cap,chat,th: sent.append((chat,th,len(png),cap)) or True
common.SEND_DELAY=0
def no(*a,**k): raise SystemExit("TELEGRAM CAGRISI")
import card; card._send=no; card.send_telegram=no; card.SEND_DELAY=0
import official_bot as b, official_fx as o
from datetime import datetime
from common import ISTANBUL
def T(*a): return datetime(*a,tzinfo=ISTANBUL)
def run(label,now):
    sent.clear(); buf=io.StringIO()
    with contextlib.redirect_stdout(buf): b.main(now)
    print("SONUC ==",label,now.strftime("%d.%m %H:%M"))
    for s in sent: print("SONUC   GÖNDERİ",s)
    for l in buf.getvalue().split("\n"):
        if l: print("SONUC   log:",l[:250])
run("bugün 08:05 (yıldızlı yok)",T(2026,12,29,8,5))
run("çarş 08:05",T(2026,12,30,8,5)); run("tekrar",T(2026,12,30,8,10))
run("tutanak -1s",T(2026,12,30,21,3)); run("tutanak sonrası",T(2026,12,30,22,5))
run("perş 08:03",T(2026,12,31,8,3)); run("başvuru -1s",T(2026,12,31,15,32)); run("açıklandı ama yeni veri yok",T(2026,12,31,16,35))
st=common.load_state(b.STATE); k=[k for k in st["events"] if "Başvuru" in k][0]; st["events"][k].update(previous="150 bin",period="December 12"); common.save_state(b.STATE,st)
run("yeni veri geldi (benzetim)",T(2026,12,31,16,40)); run("tekrar gitmemeli",T(2026,12,31,16,45))
run("pazar 20:55",T(2027,1,3,20,55)); run("pazar 21:02",T(2027,1,3,21,2)); run("pazar 21:07",T(2027,1,3,21,7))
run("NFP günü 08:01",T(2027,1,8,8,1)); run("NFP -1s",T(2027,1,8,15,31))
st=common.load_state(b.STATE)
for k,e in st["events"].items():
    if e["source"]=="BLS": e.update(period="10/2026",previous="%9,9")
common.save_state(b.STATE,st); run("NFP sonuç (benzetim)",T(2027,1,8,16,36))
