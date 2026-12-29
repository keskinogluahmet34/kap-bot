import requests,re,json,html
UA={"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"}
def g(u,**k): return requests.get(u,headers=UA,timeout=40,**k)
def out(*a):
    s=" ".join(str(x) for x in a)
    for l in s.split("\n"):
        for i in range(0,max(1,len(l)),850): print("SONUC",l[i:i+850])
def txt(h): return re.sub(r"\s+"," ",html.unescape(re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>"," ",h)))
def around(x,pat,b,a,n=1):
    for m in list(re.finditer(pat,x))[:n]: out("…",x[max(0,m.start()-b):m.start()+a])
def ecb():
    for u in ("weekly","mgcgc"):
        t=g(f"https://www.ecb.europa.eu/press/calendars/{u}/html/index.en.html").text
        m=re.search(r"(?s)<main.*?</main>",t); out(u,txt(m.group(0) if m else t)[:3000])
def eurostat():
    j=g("https://ec.europa.eu/eurostat/o/calendars/eventsJson?start=2026-12-28T00:00:00Z&end=2027-01-23T00:00:00Z&timeZone=UTC&theme=0&category=0").json()
    for e in sorted(j,key=lambda e:e["start"]):
        if e.get("euroind"): out(e["start"],e["allDay"],e["period"],e["title"],e.get("datasetCodes"),e.get("preliminary"))
    for ds,q in (("prc_hicp_manr","coicop=CP00&geo=EA&lastTimePeriod=3"),("prc_hicp_minr","lastTimePeriod=2&geo=EA21&coicop18=TOTAL"),("une_rt_m","geo=EA21&s_adj=SA&age=TOTAL&sex=T&unit=PC_ACT&lastTimePeriod=2")):
        r=g(f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{ds}?format=JSON&{q}"); out(ds,r.status_code,r.text[:200],r.text[-900:])
def ons():
    r=g("https://www.ons.gov.uk/releasecalendar?rss&limit=100&release-type=type-upcoming&query=consumer+price+inflation"); out(re.findall(r"<title>(.*?)</title>",r.text)[:12],re.findall(r"<pubDate>(.*?)</pubDate>",r.text)[:12])
    r=g("https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7g7/mm23/data"); out(r.status_code, r.text[:300]); 
    if r.ok: out(json.dumps(r.json().get("months",[])[-2:])[:600], json.dumps(r.json().get("description",{}))[:700])
def boe(): x=txt(re.search(r"(?s)<main.*?</main>",g("https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates").text).group(0)); out(x[:2500])
def tcmb():
    B="https://www.tcmb.gov.tr"
    x=txt(g(B+"/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/PPK/2027").text); around(x,r"2027",150,700,4)
    t=g(B+"/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Takvim").text; x=txt(t); around(x,r"PPK|Para Politikası Kurulu Topl|Ocak 2027",100,700,3); out(re.findall(r'(?:href|src)="([^"]*(?:pdf|xls|ics|akvim)[^"]*)"',t)[:20])
    for u in ("/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Enflasyon+Verileri/Tuketici+Fiyatlari","/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Veri+Yayimlama+Takvimi","/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/1+Hafta+Repo"):
        r=g(B+u); x=txt(r.text); out(u[-40:],r.status_code,len(x)); around(x,r"Yıllık % Değişim|\b1[0-2]-2026|Borç Verme|Yayımlama Tarihi",100,700,1)
def dol():
    t=g("https://oui.doleta.gov/unemploy/claims.asp").text; out(re.findall(r"<form.*?</form>",t,re.S)[:1])
    r=requests.post("https://oui.doleta.gov/unemploy/wkclaims/report.asp",headers=UA,timeout=40,data={"level":"us","strtdate":"2026","enddate":"2026","filetype":"xml","final_yr":"2026","submit":"Submit"}); out(r.status_code,r.text[:400],r.text[-900:])
    subprocess=__import__("subprocess"); open("d.pdf","wb").write(g("https://www.dol.gov/ui/data.pdf").content)
    subprocess.run("sudo apt-get install -y -q poppler-utils >/dev/null 2>&1; pdftotext -l 1 -layout d.pdf d.txt",shell=True); out(open("d.txt").read()[:1800])
def tuik():
    B="https://veriportali.tuik.gov.tr"; js=g(B+"/assets/index-SETwwOjD.js"); 
    h=g(B+"/tr/calendar").text; out(h[-1500:])
    names=set(re.findall(r'[\w./-]+\.js',js.text+h)); out(len(names),sorted(names)[:80]); done=0
    for n in names:
        if done>25: break
        u=B+"/assets/"+n.split("/")[-1]
        try: b=g(u).text
        except Exception: continue
        done+=1
        hits=set(re.findall(r'["\'`]([^"\'`\s]{0,120}(?:/api/|calendar|akvim|bulten)[^"\'`\s]{0,120})["\'`]',b))
        if hits: out(n,len(b),sorted(hits)[:40])
for n in("ecb","eurostat","ons","boe","tcmb","dol","tuik"):
    out("=====",n)
    try: globals()[n]()
    except Exception as e: out("HATA",type(e).__name__,str(e)[:200])
