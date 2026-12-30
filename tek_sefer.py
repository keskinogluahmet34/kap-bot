import requests,re,io,zipfile,csv,os
import kap_bot as k
def out(*a): print("SONUC",*[str(x)[:900] for x in a])
H={"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"}
for d in ("20261229","20261230"):
    z=zipfile.ZipFile(io.BytesIO(requests.get(f"https://www.borsaistanbul.com/data/thb/{d[:4]}/{d[4:6]}/thb{d}1.zip",headers=H,timeout=40).content))
    R=[r for r in csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode("utf-8","replace")),delimiter=";") if r["ISLEM  KODU"].endswith(".E") and r["ENSTRUMAN GRUBU"]=="EQT"]
    def c(S):
        a=b=s=n=0
        for r in S:
            try: p,q=float(r["ONCEKI KAPANIS FIYATI"]),float(r["KAPANIS FIYATI"])
            except ValueError: continue
            if not p or not q: n+=1; continue
            ch=float(r["DEGISIM (%)"] or 0); a+=ch>0; b+=ch<0; s+=ch==0
        return dict(yukselen=a,dusen=b,sabit=s,islemsiz=n)
    out(d,"tum",len(R),c(R),"bist100",c([r for r in R if r["BIST 100 ENDEKS"]=="1"]))
p=requests.get("https://www.borsaistanbul.com/veriler/gunluk-bulten",headers=H,timeout=40).text
out([h for h in re.findall(r'href="([^"]+)"',p) if re.search(r"(?i)\.zip|\.csv|\.pdf|\.xls|endeks",h)][:30])
# KAP
import types
def row(i,sub,sm,cls="ODA",title="X A.Ş.",codes="THYAO"): return dict(disclosureIndex=i,subject=sub,summary=sm,disclosureClass=cls,kapTitle=title,stockCodes=codes,publishDate="30.12.2026 15:00:00")
rows=[row(2,"Özel Durum Açıklaması (Genel)","Konkordato Başvurusu Hakkında"),row(3,"Pay Bazında Devre Kesici Bildirimi","x","DUY","BORSA İSTANBUL A.Ş."),row(4,"Duyuru","THYAO.E payında brüt takas uygulaması","DUY","BORSA İSTANBUL A.Ş."),row(5,"Özel Durum Açıklaması (Genel)","İdari Para Cezası Hakkında"),row(6,"Kar Payı Dağıtım İşlemlerine İlişkin Bildirim","2026 kar payı"),row(7,"Pay Alım Satım Bildirimi","x")]
st={"last_index":1,"bist100":["THYAO"],"bist100_date":k.now().strftime("%Y-%m-%d"),"digest_date":k.now().strftime("%Y-%m-%d")}
sent=[]; k.fetch_disclosures=lambda:rows; k.load_state=lambda n:st; k.save_state=lambda n,s:None; k.card.send_card=lambda p,c,t,th: sent.append(t) or True
k.main(); out("anında:",sent); out("özet:",[x["text"] for x in st["digest"]])
