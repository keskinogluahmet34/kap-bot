import os,json,rules_bot as rb, greetings as g
from datetime import datetime
from common import ISTANBUL,env
hac=env("FX_EXTRA").split(",")[0].strip().rpartition(":")[0]
r=g.call("copyMessage",chat_id=env("CHAT_ID"),from_chat_id=hac,message_id=rb.SOURCE_MESSAGE,message_thread_id=env("FX_THREAD_ID"),disable_notification="true")
print("SONUC kopya:",r.get("ok"),r.get("description",""))
if r.get("ok"): print("SONUC silme:",g.call("deleteMessage",chat_id=env("CHAT_ID"),message_id=r["result"]["message_id"]).get("ok"))
# zaman benzetimi (gönderim yok)
calls=[]
def fake(m,**k): calls.append((m,k["message_id"],k["message_thread_id"])); return {"ok":k["message_id"]!=bad,"result":{"message_id":7000+len(calls)},"description":"silinmiş"}
rb.call=fake; bad=None
for d in ((2026,12,31,12),(2027,1,1,9),(2027,1,1,10),(2027,1,1,11),(2027,1,2,10)):
    n=len(calls); rb.main(datetime(*d,tzinfo=ISTANBUL)); print("SONUC",d,calls[n:])
bad=6538; n=len(calls); rb.main(datetime(2027,2,1,10,tzinfo=ISTANBUL)); print("SONUC asıl silinmişse:",calls[n:])
