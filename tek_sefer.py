import os,requests,json
def out(*a): print("SONUC",*[str(x)[:1800] for x in a])
B="https://evds3.tcmb.gov.tr/igmevdsms-dis/"; S=requests.Session(); S.headers.update({"key":os.environ["EVDS_API_KEY"].strip(),"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"})
def it(p):
    r=S.get(B+p,timeout=60); return [{k:v for k,v in x.items() if k!="UNIXTIME"} for x in r.json().get("items",[])]
for y in S.get(B+"serieList/type=json&code=bie_abstc2",timeout=60).json():
    if y["SERIE_CODE"] in ("TP.AB.N05","TP.AB.N06","TP.AB.N07","TP.AB.N08","TP.AB.N09","TP.AB.N10","TP.AB.N11"): out({k:v for k,v in y.items() if v and k in("SERIE_CODE","SERIE_NAME","DATASOURCE","METADATA_LINK","DEFAULT_AGG_METHOD","TAG","END_DATE")})
G=S.get(B+"datagroups/mode=2&code=bie_abstc2&type=json",timeout=60).json(); out(json.dumps(G,ensure_ascii=False)[:1500])
n=it("series=TP.AB.N06&startDate=01-11-2026&endDate=30-12-2026&type=json"); out(n)
fx={x["Tarih"]:x for x in it("series=TP.DK.USD.A.YTL-TP.DK.USD.S.YTL&startDate=01-11-2026&endDate=30-12-2026&type=json")}
ds=list(fx)
for x in n:
    d=x["Tarih"]; v=x.get("TP_AB_N06")
    if v and d in fx:
        i=ds.index(d)
        out(d,v,[ (e,fx[e]["TP_DK_USD_A_YTL"], round(float(v)/1e6/float(fx[e]["TP_DK_USD_A_YTL"]),3)) for e in ds[max(0,i-1):i+2] if fx[e]["TP_DK_USD_A_YTL"]])
