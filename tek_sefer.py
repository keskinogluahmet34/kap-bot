import requests,re,html,subprocess,sys
import official_fx as o
def out(*a):
    for l in " ".join(map(str,a)).split("\n"):
        for i in range(0,max(1,len(l)),850): print("SONUC",l[i:i+850])
def t(f):
    out("=====",f.__name__)
    try: f()
    except Exception as e: out("HATA",type(e).__name__,str(e)[:200])
B="https://www.tcmb.gov.tr"
def bilanco():
    p=o.get(o.TCMB+"Istatistikler/TCMB+Analitik+Bilanco"); x=o.text(p); i=x.find("Analitik Bilanço",2500); out(len(x),x[-2500:])
    out("\n".join(sorted({html.unescape(h) for h in re.findall(r'href="([^"]+)"',p) if re.search(r"(?i)bilanco|\.pdf|\.xls|\.htm|evds",h)})[:30]))
    for u in ("Istatistikler/TCMB+Analitik+Bilanco/Veri+(Tablo)","Istatistikler/TCMB+Analitik+Bilanco/Veri+Tablo"):
        r=requests.get(o.TCMB+u,headers=o.UA,timeout=40); x=o.text(r.text); j=x.find("Dış Varlık"); out("--",u,r.status_code,len(x),j,x[max(0,j-500):j+3500] if j>0 else x[-1200:])
def para():
    p=o.get(o.TCMB+"Istatistikler/Parasal+ve+Finansal+Istatistikler/Haftalik+Para+ve+Banka+Istatistikleri")
    h=html.unescape(re.search(r'href="([^"]*Para_Banka\.pdf[^"]*)"',p).group(1)); b=o.pdf_text(B+h); out(len(b))
    for m in re.finditer(r"(?i)rezerv",b): out("…",b[max(0,m.start()-200):m.start()+400])
def evds():
    for u in ("https://evds3.tcmb.gov.tr/tumSeriler/4502/bie_hpbitablo1","https://evds3.tcmb.gov.tr/","https://evds2.tcmb.gov.tr/"):
        r=requests.get(u,headers=o.UA,timeout=40); out(u,r.status_code,o.text(r.text)[:400])
for f in(bilanco,para,evds): t(f)
