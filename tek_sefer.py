import requests,re,io,zipfile,html
def out(*a):
    for l in " ".join(map(str,a)).split("\n"): print("SONUC",l[:900])
H={"User-Agent":"Mozilla/5.0 (compatible; kap-bot)"}
def T(p): return re.sub(r"\s+"," ",html.unescape(re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>"," ",p)))
for d in ("20261230","20261229"):
    for u in (f"https://www.borsaistanbul.com/data/thb/{d[:4]}/{d[4:6]}/thb{d}1.zip",f"https://borsaistanbul.com/data/thb/{d[:4]}/{d[4:6]}/thb{d}1.zip"):
        try:
            r=requests.get(u,headers=H,timeout=40); out(u,r.status_code,r.headers.get("Last-Modified"),len(r.content))
            if r.ok and r.content[:2]==b"PK":
                z=zipfile.ZipFile(io.BytesIO(r.content)); n=z.namelist()[0]; L=z.read(n).decode("utf-8","replace").split("\n"); out(n,len(L)); out("\n".join(L[:4])); break
        except Exception as e: out(u,type(e).__name__,str(e)[:100])
for u in ("https://www.borsaistanbul.com/robots.txt","https://www.borsaistanbul.com/tr/sayfa/29/kullanim-kosullari","https://www.borsaistanbul.com/kullanim-sartlari","https://www.borsaistanbul.com/tr/"):
    try:
        r=requests.get(u,headers=H,timeout=40); out("--",u,r.status_code,r.url); x=r.text
        if "robots" in u: out(x[:900])
        else:
            for h,t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',x):
                t=T(t).strip()
                if re.search("(?i)yasal|kullanım|gizlilik|bülten|günlük|sonu",t): out(t[:70],"|",h[:150])
            if "kullan" in u: out(T(x)[:1500])
    except Exception as e: out(u,type(e).__name__)
