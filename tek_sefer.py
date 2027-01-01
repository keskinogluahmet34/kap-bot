import json,x_bot as x
st=json.load(open("state_x.json")); sent=[]; made=[]
x.load_state=lambda n:st; x.save_state=lambda *a:None
x.create_topic=lambda c,code: made.append(code) or 9000+len(made)
x.send=lambda c,t,txt,u="": sent.append((t,txt)) or True
x.main(); N={str(v):k for k,v in {**x.STOCKS,**st["topics"]}.items()}
for t,u in sent: print("SONUC",N.get(t,t),u)
print("SONUC",made,st["since_id"],st["read"],st["sent"],len(st["codes"]),len(st["codes_marked"]))
m=set(st["codes_marked"]); c=set(st["codes"]); k={**x.STOCKS}
for t in ("DENIZ kenarında KENT","#KENT güncel","OPET zam","THYAO","#przma"): print("SONUC",t,"->",x.new_stock(t,c,k,m))
