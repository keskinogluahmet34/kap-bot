import requests,re
import official_fx as o
def out(*a):
    for l in " ".join(map(str,a)).split("\n"): print("SONUC",l[:800])
p=requests.get("https://www.eia.gov/petroleum/supply/weekly/",headers=o.UA,timeout=40).text
out("\n".join(sorted(set(re.findall(r'(?:href|value)="([^"]*(?:table1|archive|wpsr)[^"]*)"',p)))[:25]))
for u in ("https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_12_23/csv/table1.csv","https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_12_16/csv/table1.csv","https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_12_23/wpsr_2026_12_23.php"):
    r=requests.get(u,headers=o.UA,timeout=40); out("--",u,r.status_code,len(r.content)); 
    if u.endswith("csv") and r.ok: out("\n".join(r.content.decode("latin-1").split("\n")[:8]))
print("SONUC", [ (e['time'],e['title'],e['previous'],e['forecast']) for e in o.try_tcmb(__import__('datetime').datetime(2026,12,1,tzinfo=o.ISTANBUL),__import__('datetime').datetime(2027,3,1,tzinfo=o.ISTANBUL))])
