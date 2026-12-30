import requests,re
import official_fx as o
from urllib.parse import urljoin
def out(*a):
    for l in " ".join(map(str,a)).split("\n"): print("SONUC",l[:700])
b="https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_12_23/wpsr_2026_12_23.php"
p=requests.get(b,headers=o.UA,timeout=40).text
L=sorted({urljoin(b,h) for h in re.findall(r'(?:href|value)="([^"]*(?:csv|json|xls|overview)[^"]*)"',p)}); out("\n".join(L[:20]))
c=[h for h in L if re.search(r"(psw00|table1|psw01)\.csv|psw00\.json|overview",h)][:4]
for h in c+["https://ir.eia.gov/wpsr/psw00.csv","https://ir.eia.gov/wpsr/overview.pdf"]:
    try:
        r=requests.get(h,headers=o.UA,timeout=40); out("--",h,r.status_code,len(r.content),r.headers.get("Content-Type"))
        if r.ok and "pdf" not in h: x=r.content.decode("latin-1"); out("\n".join(x.split("\n")[:12])); out("\n".join(l for l in x.split("\n") if "Commercial" in l or "SPR" in l)[:1500])
    except Exception as e: out(type(e).__name__)
