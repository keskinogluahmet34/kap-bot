import re,requests,sys
sys.path.insert(0,'.')
import official_fx as o
from urllib.parse import urljoin
def out(*a):
    s=" ".join(str(x) for x in a)
    for l in s.split("\n"):
        for i in range(0,max(1,len(l)),850): print("SONUC",l[i:i+850])
def t(f):
    out("=====",f.__name__)
    try: f()
    except Exception as e: out("HATA",type(e).__name__,str(e)[:200])
B="https://www.tcmb.gov.tr"
def ppk():
    p=o.get(o.TCMB+"Temel+Faaliyetler/Para+Politikasi/PPK/2026")
    ls=re.findall(r'<a[^>]+href="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*([^<]*)',p)
    ls=[(h,x.strip()) for h,x in ls if re.search(r"DUY20|ANO20|PPK/2026|Duyuru",h)]; out(len(ls),*ls[:30],sep:="") if False else out("\n".join(map(str,ls[:30])))
    x=o.text(p); i=x.find("Toplantı Özeti"); out(x[i-200:i+900])
    c=[h for h,_ in ls if "DUY" in h]
    if c: q=o.text(o.get(urljoin(B,c[-1]))); i=q.find("politika faizi"); out(c[-1],q[max(0,i-600):i+500])
def home():
    p=o.get(B+"/wps/wcm/connect/tr/tcmb+tr"); x=o.text(p); 
    for m in list(re.finditer("Faiz Oranlarına İlişkin|Piyasa Katılımcıları",x))[:5]: out("…",x[max(0,m.start()-150):m.start()+200])
    out("\n".join(sorted(set(re.findall(r'href="([^"]*(?:DUY2026|DUY2027|rss|RSS|Piyasa)[^"]*)"',p)))[:30]))
def anket():
    for u in ("Istatistikler/Egilim+Anketleri/Piyasa+Katilimcilari+Anketi","Istatistikler/Egilim+Anketleri/Piyasa+Katilimcilari+Anketi/"):
        r=requests.get(o.TCMB+u,headers=o.UA,timeout=40); out(u,r.status_code,len(r.text)); x=o.text(r.text)
        for m in list(re.finditer("Piyasa Katılımcıları Anketi",x))[:0]: pass
        i=x.rfind("Piyasa Katılımcıları Anketi"); out(x[i:i+1200])
        out("\n".join(sorted(set(re.findall(r'href="([^"]*(?:nket|pdf|xls)[^"]*)"',r.text)))[:40])); break
def ecb():
    r=o.get("https://www.ecb.europa.eu/rss/press.html")
    out(re.findall(r"<title>(.*?)</title>|<pubDate>(.*?)</pubDate>",r,re.S)[:30])
    p=o.get("https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html"); ls=re.findall(r'href="([^"]*ecb\.mp\d{6}[^"]*)"',p); out(ls[:5])
    for u in ("https://www.ecb.europa.eu/press/govcdec/mopo/2026/html/index_include.en.html",):
        r=requests.get(u,headers=o.UA,timeout=40); l=re.findall(r'href="([^"]*ecb\.mp\d{6}[^"]*en\.html)"',r.text); out(u,r.status_code,l[:4])
        if l: x=o.text(o.get(urljoin(u,l[0]))); i=x.find("deposit facility"); out(x[max(0,i-900):i+500])
def boe():
    x=o.text(o.get("https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates")); i=x.find("Monetary Policy Committee Reports"); out(x[i:i+900])
for f in(ppk,home,anket,ecb,boe): t(f)
