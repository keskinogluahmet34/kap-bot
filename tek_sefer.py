import os,requests
c=os.environ["FX_EXTRA"].split(",")[0].strip().rpartition(":")[0]; u="https://www.sozcu.com.tr/son-dakika-abd-ve-israil-iran-i-vurdu-p395571#post-1621"
r=requests.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",json={"chat_id":c,"message_thread_id":2,"text":u,"link_preview_options":{"url":u}},timeout=30).json()
m=r.get("result",{})
print("SONUC",r.get("ok"),r.get("description",""),m.get("message_id"),m.get("reply_to_message",{}).get("forum_topic_created",{}).get("name"))
