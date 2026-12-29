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
    r=pypdf.PdfReader(io.BytesIO(requests.get(urljoin(B,u),headers=o.UA,timeout=60).content)); out("=====",n,len(r.pages))
    for pg in r.pages[:3]: out(pg.extract_text()[:3800]); out("--sayfa--")
q=o.get(o.TCMB+"Duyurular/Basin/2026"); x=o.text(q); i=x.find("Faiz Oranlarına İlişkin"); out("===== liste",x[max(0,i-500):i+500])
L=[(h,re.sub(r"\s+"," ",re.sub("<[^>]+>"," ",t)).strip()) for h,t in re.findall(r'(?s)<a[^>]+href="([^"]*DUY2026-\d+)"[^>]*>(.*?)</a>',q)]; out(L[:8])
d=[h for h,t in L if "Faiz Oran" in t] or [h for h,t in [(h,t) for h,t in re.findall(r'(?s)<a[^>]+href="([^"]*DUY2026-\d+)"[^>]*>(.*?)</a>',o.get(B+"/wps/wcm/connect/tr/tcmb+tr"))] if "Faiz Oran" in t]
out(d[:3]); 
if d: y=o.text(o.get(urljoin(B,d[0]))); i=y.rfind("Faiz Oranlarına İlişkin"); out(y[i-100:i+1500])
