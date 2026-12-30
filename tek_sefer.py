import requests,re,html,sys
import official_fx as o
from urllib.parse import urljoin
def out(*a):
    for l in " ".join(map(str,a)).split("\n"):
        for i in range(0,max(1,len(l)),850): print("SONUC",l[i:i+850])
def t(f):
    out("=====",f.__name__)
    try: f()
    except Exception as e: out("HATA",type(e).__name__,str(e)[:200])
def eia():
    r=requests.get("https://ir.eia.gov/wpsr/table1.csv",headers=o.UA,timeout=40); out(r.status_code,r.headers.get("Last-Modified")); out("\n".join(r.content.decode("latin-1").split("\n")[:14]))
    r=requests.get("https://www.eia.gov/petroleum/supply/weekly/schedule.php",headers=o.UA,timeout=40); x=o.text(r.text); i=x.find("holiday"); out(r.status_code,x[max(0,i-300):i+1500])
B="https://www.tcmb.gov.tr"
def ana():
    p=o.get(B+"/wps/wcm/connect/tr/tcmb+tr"); L=re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',p)
    for h,x in L:
        x=o.text(x).strip()
        if re.search("(?i)rezerv|likidite|haftalık|analitik|para ve banka",x+h): out(x[:90],"|",h[:230])
def sayfa():
    for u in ("Istatistikler/Odemeler+Dengesi+ve+Ilgili+Istatistikler/Uluslararasi+Rezervler+ve+Doviz+Likiditesi","Istatistikler/Parasal+ve+Finansal+Istatistikler/Haftalik+Para+ve+Banka+Istatistikleri","Istatistikler/Odemeler+Dengesi+ve+Ilgili+Istatistikler/Uluslararasi+Rezervler+ve+Doviz+Likiditesi/","Istatistikler/Parasal+ve+Finansal+Istatistikler"):
        r=requests.get(o.TCMB+u,headers=o.UA,timeout=40); x=o.text(r.text); out("--",u,r.status_code,len(x))
        for m in list(re.finditer("(?i)rezerv",x))[-3:]: out("…",x[max(0,m.start()-100):m.start()+300])
        out("\n".join(sorted({h for h in re.findall(r'href="([^"]+)"',r.text) if re.search(r"(?i)rezerv|likidite|\.pdf|\.xls|haftalik|HPBITABLO|BULTEN",h)})[:25]))
for f in(eia,ana,sayfa): t(f)
