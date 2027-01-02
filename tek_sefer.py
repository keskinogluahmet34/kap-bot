import subprocess,hacim_veri as h,io
from datetime import date
print("SONUC",subprocess.run("fc-list | grep -i emoji",shell=True,capture_output=True,text=True).stdout.strip().replace("\n"," ; "))
subprocess.run(["pip","install","-q","pillow"])
from PIL import Image
im=Image.open(io.BytesIO(h.render(h.poster(date(2027,1,3),"x","%1","y",[],"z")))).convert("RGB"); w,H=im.size
b=im.crop((860,H-300,1100,H-60)); print("SONUC",im.size,"sarı pikseller",sum(1 for p in b.getdata() if p[0]>200 and p[1]>140 and p[2]<120), "renk",len(set(b.getdata())))
