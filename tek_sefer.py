import os,requests
c=os.environ["FX_EXTRA"].split(",")[0].rpartition(":")[0]
for t in ("91","2"):
    r=requests.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendChatAction",data={"chat_id":c,"message_thread_id":t,"action":"typing"},timeout=30).json(); print("SONUC",t,r.get("ok"),r.get("description",""), "link ile ayni grup:", c.endswith("4455482823"[-4:]))
