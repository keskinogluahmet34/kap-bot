import requests,re
import official_fx as o
def out(*a):
    for l in " ".join(map(str,a)).split("\n"): print("SONUC",l[:900])
q="series=TP.DK.USD.A&startDate=18-12-2026&endDate=24-12-2026&type=json"
for u in ("https://evds3.tcmb.gov.tr/igmevdsms-dis/"+q,"https://evds2.tcmb.gov.tr/service/evds/"+q):
    try: r=requests.get(u,headers=o.UA,timeout=40); out(u,r.status_code,r.headers.get("Content-Type"),r.text[:300].replace("\n"," "))
    except Exception as e: out(u,type(e).__name__,str(e)[:150])
