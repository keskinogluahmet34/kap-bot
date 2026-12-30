import os,requests,json,re
def out(*a): print("SONUC",*[str(x)[:700] for x in a])
B="https://evds3.tcmb.gov.tr/igmevdsms-dis/"; S=requests.Session(); S.headers.update({"key":os.environ["EVDS_API_KEY"].strip(),"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"})
d=S.get(B+"datagroups/mode=0&type=json",timeout=60).json()
G=[x for x in d if re.search("(?i)borsa|bist|hisse sen|tüketici fiyat|üretici fiyat",x.get("DATAGROUP_NAME") or "")]
for x in G:
    out(x["DATAGROUP_CODE"],x["DATAGROUP_NAME"],x.get("FREQUENCY_STR"),x.get("END_DATE"),x.get("DATASOURCE"),x.get("NOTE"))
    if re.search("(?i)borsa|bist|hisse",x["DATAGROUP_NAME"]):
        for y in S.get(B+"serieList/type=json&code="+x["DATAGROUP_CODE"],timeout=60).json():
            if re.search(r"(?i)100",y.get("SERIE_NAME","")): out("  SERİ",y["SERIE_CODE"],y["SERIE_NAME"],y.get("FREQUENCY_STR"),y.get("END_DATE"),y.get("DATASOURCE"))
for c in ("TP.MK.F.BILESIK","TP.DK.USD.A.YTL-TP.DK.USD.S.YTL"):
    r=S.get(B+f"series={c}&startDate=23-12-2026&endDate=31-12-2026&type=json",timeout=60); out(c,r.status_code,[{k:v for k,v in x.items() if k!="UNIXTIME"} for x in r.json().get("items",[])] if r.ok else r.text[:150])
