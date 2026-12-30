import os,requests
c=os.environ["FX_EXTRA"].split(",")[0].rpartition(":")[0]
r=requests.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendChatAction",data={"chat_id":c,"message_thread_id":"5949","action":"typing"},timeout=30).json(); print("SONUC",r.get("ok"),r.get("description",""))
