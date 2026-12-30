import requests,re,io,html
import official_fx as o
import subprocess,sys
subprocess.run([sys.executable,'-m','pip','install','-q','pypdf'],check=True)
from pypdf import PdfReader
def out(*a):
    for l in " ".join(map(str,a)).split("\n"):
        for i in range(0,max(1,len(l)),850): print("SONUC",l[i:i+850])
def t(f):
    out("=====",f.__name__)
    try: f()
    except Exception as e: out("HATA",type(e).__name__,str(e)[:200])
def eia():
    for u in ("https://ir.eia.gov/wpsr/table1.csv","https://ir.eia.gov/wpsr/wpsrsummary.txt","https://ir.eia.gov/wpsr/table4.csv","https://www.eia.gov/petroleum/supply/weekly/csv/table1.csv","https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WCESTUS1&f=W","https://www.eia.gov/petroleum/supply/weekly/"):
        r=requests.get(u,headers=o.UA,timeout=40); x=r.content.decode("latin-1"); out("--",u,r.status_code,r.headers.get("Last-Modified"),len(x))
        if u.endswith("weekly/"): x=o.text(x); i=x.find("Release Date"); out(x[max(0,i-200):i+500])
        elif "Leaf" in u: x=o.text(x); out(x[-1500:])
        elif r.status_code==200: out(x[:1500])
    x=o.text(requests.get("https://www.eia.gov/petroleum/supply/weekly/schedule.php",headers=o.UA,timeout=40).text); i=x.find("Release Schedule The"); out(x[i:i+2200])
def tcmb():
    p=o.get(o.TCMB+"Istatistikler/Odemeler+Dengesi+ve+Ilgili+Istatistikler/Uluslararasi+Rezervler+ve+Doviz+Likiditesi")
    for k in ("URDL_Geli","/RT2026\\d{4}TR"):
        h=[html.unescape(h) for h in re.findall(r'href="([^"]+)"',p) if re.search(k,h)]; out(k,h)
        r=requests.get("https://www.tcmb.gov.tr"+h[0],headers=o.UA,timeout=60); pdf=PdfReader(io.BytesIO(r.content)); out(r.status_code,len(pdf.pages),r.headers.get("Last-Modified"))
        for q in pdf.pages[:3]: out((q.extract_text() or "")[:3500]); out("--sayfa--")
for f in(eia,tcmb): t(f)
