import official_fx as o
from datetime import datetime
S=datetime(2027,1,4,tzinfo=o.ISTANBUL); E=datetime(2027,1,9,tzinfo=o.ISTANBUL)
r,f=o.fetch(S,E); print("SONUC hata",f)
for e in r: print("SONUC",e["time"].astimezone(o.ISTANBUL),e["currency"],e["title"],e["stars"],"bek",e["forecast"],"önc",e["previous"])
