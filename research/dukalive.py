# Research only: how fresh is Dukascopy XAU/USD data intraday (hour tick files, today's minute file),
# and what were the real 3 Dec high/low, to compare with the page chart.
import json, lzma, struct, datetime as dt, urllib.request, time
B="https://datafeed.dukascopy.com/datafeed/XAUUSD"
def get(u):
    t=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=40) as r: b=r.read(); return r.status,b,round(time.time()-t,1)
    except Exception as e: return getattr(e,"code",0),b"",round(time.time()-t,1)
now=dt.datetime.utcnow(); out={"now_utc":str(now)}
def ticks(d,h):
    st,b,s=get(f"{B}/{d.year}/{d.month-1:02d}/{d.day:02d}/{h:02d}h_ticks.bi5")
    if not b: return st,s,None
    x=lzma.decompress(b); rows=[struct.unpack(">iiiff",x[i:i+20]) for i in range(0,len(x)//20*20,20)]
    bids=[r[2]/1000 for r in rows]; asks=[r[1]/1000 for r in rows]
    return st,s,{"n":len(rows),"hi_bid":max(bids),"lo_bid":min(bids),"last_mid":round((asks[-1]+bids[-1])/2,2),"last_ms":rows[-1][0]}
d=now.date(); out["today_hours"]={h:ticks(d,h) for h in range(max(0,now.hour-3),now.hour+1)}
st,b,s=get(f"{B}/{d.year}/{d.month-1:02d}/{d.day:02d}/BID_candles_min_1.bi5"); out["today_min_file"]=[st,len(b),s]
y=d-dt.timedelta(days=1); st,b,s=get(f"{B}/{y.year}/{y.month-1:02d}/{y.day:02d}/BID_candles_min_1.bi5"); out["yday_min_file"]=[st,len(b),s]
if b:
    x=lzma.decompress(b); r=[struct.unpack(">iiiiif",x[i:i+24]) for i in range(0,len(x)//24*24,24)]
    r=[q for q in r if q[5]>0]; out["dec3_bid"]={"open":r[0][1]/1000,"high":max(q[4] for q in r)/1000,"low":min(q[3] for q in r)/1000,"close":r[-1][2]/1000,"bars":len(r)}
out["gold_api"]=json.loads(get("https://api.gold-api.com/price/XAU")[1] or b"{}")
out["paxg"]=json.loads(get("https://data-api.binance.vision/api/v3/ticker/price?symbol=PAXGUSDT")[1] or b"{}")
json.dump(out,open("research/result.json","w"),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
