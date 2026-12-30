import re
import official_fx as o
def out(*a): print("SONUC",*[str(x)[:900] for x in a])
for u in ("Tuketici+Fiyatlari","Uretici+Fiyatlari"):
    try:
        x=o.text(o.get(o.TCMB+"Istatistikler/Enflasyon+Verileri/"+u)); i=x.find("Yıllık"); i=x.find("%",max(i-200,0)); m=re.search(r"\b\d\d-\d{4}",x); out(u,x[max(0,m.start()-500):m.start()+300])
    except Exception as e: out(u,type(e).__name__,e)
