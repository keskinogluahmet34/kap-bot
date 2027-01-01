import json,re,requests,x_bot as x
st=json.load(open("state_x.json"))
d=x.api(f"users/{st['user_id']}/tweets",exclude="replies,retweets",max_results=5,start_time="2026-12-31T22:00:00Z",**{"tweet.fields":"note_tweet,entities,referenced_tweets,in_reply_to_user_id,created_at","expansions":"referenced_tweets.id"})
inc={t["id"]:t.get("author_id") for t in d.get("includes",{}).get("tweets",[])}
for p in d["data"]:
    print("SONUC",json.dumps({"id":p["id"],"t":p["created_at"],"text":p["text"][:160],"ref":p.get("referenced_tweets"),"urls":[u.get("expanded_url") for u in (p.get("entities") or {}).get("urls",[])],"others":x.to_others(p),"benim":[inc.get(r["id"]) for r in p.get("referenced_tweets") or []]},ensure_ascii=False))
print("SONUC errors",str(d.get("errors"))[:300], "id",st["user_id"])
codes=set(st["codes"])
for u in ("https://www.kap.org.tr/tr/bist-sirketler","https://www.kap.org.tr/tr/Pazarlar"):
    try:
        t=requests.get(u,headers={"User-Agent":"Mozilla/5.0"},timeout=40).text.replace('\\"','"')
        c=set()
        for m in re.findall(r'"stockCode":"([A-Z0-9, ]+)"',t): c|={y.strip() for y in m.split(",") if 4<=len(y.strip())<=6}
        print("SONUC",u,len(t),len(c),"PRZMA" in c,sorted(c-codes)[:150],"eksik",sorted(codes-c)[:30])
    except Exception as e: print("SONUC",u,type(e).__name__)
