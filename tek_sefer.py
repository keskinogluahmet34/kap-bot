import json,x_bot as x,requests
from common import env
hac=env("FX_EXTRA").split(",")[0].strip().rpartition(":")[0]
T=f"https://api.telegram.org/bot{env('TELEGRAM_TOKEN')}/"
me=requests.get(T+"getMe",timeout=30).json()["result"]["id"]
m=requests.get(T+"getChatMember",params={"chat_id":hac,"user_id":me},timeout=30).json()["result"]
print("SONUC yetki",m["status"],{k:v for k,v in m.items() if k.startswith("can_") and v})
st={}; codes=x.all_codes(st); print("SONUC kod",len(codes),[c for c in ("ASELS","THYAO","SEKUR","BIGTK","KGYO","KARTN","YAPRK","ISVEA","TUPRS","PRDGS","MAGEN") if c not in codes],sorted(codes)[:5])
for t in ("#ASELS hedef","THYAO güçlü duruyor","Asels iyi","mavi gökyüzü","MAVI","HERKESE GÜNAYDIN MAVI BİR GÜN","HERKESE GÜNAYDIN #MAVI BİR GÜN","KGYO ve ASELS","bugün metro ile geldim","#SEKUR"): print("SONUC",t,"→",x.route(t)[0],"| yeni:",x.new_stock(t,codes,x.STOCKS))
