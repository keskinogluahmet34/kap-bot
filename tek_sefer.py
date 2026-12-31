import hacim_veri as h
from datetime import date
r=h.reserves(); r["net"]=h.net_reserves(date.fromisoformat(r["period"])); print("SONUC",r); print("SONUC",h.reserves_message(r)[1].replace("\n"," / "))
