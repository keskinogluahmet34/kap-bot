import subprocess,re,html,json,requests
UA={"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"}
def out(*a):
    s=" ".join(str(x) for x in a)
    for l in s.split("\n"):
        for i in range(0,max(1,len(l)),850): print("SONUC",l[i:i+850])
def txt(h): return re.sub(r"\s+"," ",html.unescape(re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<noscript.*?</noscript>|<[^>]+>"," ",h)))
for h in ("veriportali.tuik.gov.tr",):
    try: r=requests.get(f"https://{h}/robots.txt",headers=UA,timeout=20); out("robots",h,r.status_code,r.text[:400])
    except Exception as e: out("robots",h,e)
for i,u in enumerate(("https://veriportali.tuik.gov.tr/tr/calendar","https://veriportali.tuik.gov.tr/tr/press/58305")):
    try:
        p=subprocess.run(["google-chrome","--headless=new","--no-sandbox","--disable-gpu","--window-size=1400,3000",f"--log-net-log=/tmp/n{i}.json","--virtual-time-budget=25000","--dump-dom",u],capture_output=True,timeout=90)
        d=p.stdout.decode("utf-8","replace"); x=txt(d); out(u,len(d)); out(x[:4500])
    except Exception as e: out("HATA",str(e)[:200])
    try:
        n=open(f"/tmp/n{i}.json",errors="replace").read(); out("istekler",sorted(u for u in set(re.findall(r'"(https://[^"]*tuik[^"]*)"',n)) if not re.search(r"\.(js|css|svg|png|woff2?|ico)",u))[:40])
    except Exception as e: out(e)
r=requests.get("https://www.ons.gov.uk/releasecalendar/data?release-type=type-upcoming&limit=50&census=false&query=inflation",headers=UA,timeout=30); out("ons",r.status_code,r.text[:700])
