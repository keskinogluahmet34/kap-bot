import os,requests,json
def out(*a): print("SONUC",*[str(x)[:1500] for x in a])
k=os.environ.get("EVDS_API_KEY","").strip(); out("anahtar var:",bool(k))
B="https://evds3.tcmb.gov.tr/igmevdsms-dis/"; S=requests.Session(); S.headers.update({"key":k,"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"})
def g(p):
    r=S.get(B+p,timeout=60); 
    try: return r.status_code,r.json()
    except Exception: return r.status_code,r.text[:200]
s,j=g("series=TP.AB.A02-TP.AB.A10-TP.DK.USD.A.YTL&startDate=09-12-2026&endDate=29-12-2026&type=json"); out(s,json.dumps(j,ensure_ascii=False) if not isinstance(j,str) else j)
import re
s,c=g("categories/type=json"); out("kategori",s,len(c))
s,d=g("datagroups/mode=0&type=json"); out("gruplar",s,len(d))
if isinstance(d,list):
    G=[x for x in d if re.search("(?i)rezerv|hpbitablo|analitik|merkez bankası",json.dumps(x,ensure_ascii=False))]
    for x in G[:60]: out(x.get("DATAGROUP_CODE"),"|",x.get("DATAGROUP_NAME"))
    for x in G[:60]:
        s,l=g("serieList/type=json&code="+x["DATAGROUP_CODE"])
        if isinstance(l,list):
            for y in l:
                n=y.get("SERIE_NAME","")
                if re.search("(?i)net.{0,20}rezerv|net d[ıi]ş varl|net uluslararas",n): out("SERİ",x["DATAGROUP_CODE"],y.get("SERIE_CODE"),n,y.get("FREQUENCY_STR"),y.get("END_DATE"))
