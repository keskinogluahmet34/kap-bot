import os,requests,json,re
import official_fx as o
def out(*a): print("SONUC",*[str(x)[:600] for x in a])
print("SONUC basvuru",o.claims_value())
B="https://evds3.tcmb.gov.tr/igmevdsms-dis/"; S=requests.Session(); S.headers.update({"key":os.environ["EVDS_API_KEY"].strip(),"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"})
d=S.get(B+"datagroups/mode=0&type=json",timeout=60).json()
for x in d:
    if re.search("(?i)işgücü|issiz|işsiz|istihdam",x.get("DATAGROUP_NAME") or ""):
        out("GRUP",x["DATAGROUP_CODE"],x["DATAGROUP_NAME"],x.get("END_DATE"),x.get("DATASOURCE"))
        for y in S.get(B+"serieList/type=json&code="+x["DATAGROUP_CODE"],timeout=60).json():
            if re.search("(?i)işsiz|atıl|istihdam",y.get("SERIE_NAME","")): out("  ",y["SERIE_CODE"],y["SERIE_NAME"],y.get("FREQUENCY_STR"),y.get("END_DATE"))
