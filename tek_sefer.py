import re,requests,sys,io,subprocess,html
subprocess.run([sys.executable,"-m","pip","install","-q","pypdf"])
import pypdf, official_fx as o
from urllib.parse import urljoin
def out(*a):
    s=" ".join(str(x) for x in a)
    for l in s.split("\n"):
        for i in range(0,max(1,len(l)),850): print("SONUC",l[i:i+850])
B="https://www.tcmb.gov.tr"
p=o.get(o.TCMB+"Istatistikler/Egilim+Anketleri/Piyasa+Katilimcilari+Anketi")
for n in ("PKA_Rapor.pdf","PKA-Rapor-Tablo-Int.pdf"):
    u=html.unescape(re.search(r'href="([^"]*'+re.escape(n)+r'[^"]*)"',p).group(1))
    r=pypdf.PdfReader(io.BytesIO(requests.get(urljoin(B,u),headers=o.UA,timeout=60).content))
    for k,pg in enumerate(r.pages):
        if n=="PKA_Rapor.pdf" and k>2:
            t=pg.extract_text(); out("== sayfa",k); out("\n".join(l for l in t.split("\n") if len(l)>25 or re.search("aiz|TÜFE|Toplant",l))[:4500])
        for a in pg.get("/Annots") or []:
            a=a.get_object(); 
            if "/A" in a and "/URI" in a["/A"]: out(n,a["/A"]["/URI"])
y=o.text(o.get(B+"/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Basin/2026/DUY2026-53")); i=y.find("politika faizi"); 
for m in list(re.finditer("(?i)politika faizi|repo ihale",y))[:3]: out("KARAR",y[max(0,m.start()-500):m.start()+350])
