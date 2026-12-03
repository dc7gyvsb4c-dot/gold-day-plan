# Research only (not part of the page). Long-history test on Dukascopy XAU/USD SPOT 1h candles (bid), 2012 -> now.
# Dukascopy monthly hour-candle files: datafeed/XAUUSD/YYYY/MM(0-based)/BID_candles_hour_1.bi5 (LZMA, 24-byte big-endian rows:
# seconds offset from file start, open, close, low, high as int / 1000, volume float). The running month is built from daily files.
import sys, json, lzma, struct, datetime as dt, urllib.request, time
import pandas as pd, numpy as np
from bt import stats
from bt2 import prep, run
import ict

BASE="https://datafeed.dukascopy.com/datafeed/XAUUSD"
def fetch(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=30) as r: return r.read()
        except Exception as e:
            if getattr(e,"code",0)==404: return b""
            time.sleep(2*(k+1))
    return b""

def decode(raw, start, div=1000.0):
    if not raw: return []
    try: b=lzma.decompress(raw)
    except Exception: return []
    out=[]
    for i in range(0,len(b)//24*24,24):
        t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
        out.append((start+dt.timedelta(seconds=t),o/div,h/div,l/div,c/div,v))
    return out

def minutes_month(y, m, now):
    from concurrent.futures import ThreadPoolExecutor
    days=[]
    for dday in range(1,32):
        try: ds=dt.datetime(y,m+1,dday)
        except ValueError: break
        if ds<=now: days.append(ds)
    with ThreadPoolExecutor(16) as ex:
        raws=list(ex.map(lambda ds: fetch(f"{BASE}/{ds.year}/{ds.month-1:02d}/{ds.day:02d}/BID_candles_min_1.bi5",tries=6),days))
    rows=[]
    for ds,raw in zip(days,raws): rows+=decode(raw,ds)
    if not rows: return []
    x=pd.DataFrame(rows,columns=["t","o","h","l","c","v"]).set_index("t")
    x=x[(x.v>0)|(x.h>x.l)]
    r=x.resample("1h").agg({"o":"first","h":"max","l":"min","c":"last","v":"sum"}).dropna()
    return [(t,*row) for t,row in zip(r.index.to_pydatetime(),r.values.tolist())]

def load(y0=2012):
    from concurrent.futures import ThreadPoolExecutor
    now=dt.datetime.utcnow(); src={"month_files":0,"minute_months":0}
    months=[(y,m) for y in range(y0,now.year+1) for m in range(12) if dt.datetime(y,m+1,1)<=now]
    with ThreadPoolExecutor(24) as ex:     # each Dukascopy request takes ~15 s from GitHub, so fetch in parallel
        raws=list(ex.map(lambda ym: fetch(f"{BASE}/{ym[0]}/{ym[1]:02d}/BID_candles_hour_1.bi5"),months))
    rows=[]; missing=[]
    for (y,m),raw in zip(months,raws):
        got=decode(raw,dt.datetime(y,m+1,1))
        if got: rows+=got; src["month_files"]+=1
        else: missing.append((y,m))
    for y,m in missing:                     # usually only the running month
        rows+=minutes_month(y,m,now); src["minute_months"]+=1
    h=pd.DataFrame(rows,columns=["t","o","h","l","c","v"]).drop_duplicates("t").set_index("t").sort_index()
    h.index=pd.to_datetime(h.index,utc=True)
    h=h[(h.v>0)|(h.h>h.l)]          # drop flat closed-market hours
    h.attrs["src"]=src
    return h

if __name__=="__main__":
    h=load(); out={"src":h.attrs.get("src"),"bars":len(h),"from":str(h.index[0]),"to":str(h.index[-1]),
                   "sample":{str(k):[round(x,2) for x in v] for k,v in h[["o","h","l","c"]].iloc[[0,len(h)//2,-1]].iterrows()}}
    h,d=prep(h)
    live=run(h,d,{"setups":"ABC","ext":1.5}); ev=ict.events(h)
    F1=ict.fills(h,ict.zones(h,ev,1)); F3=ict.fills(h,ict.zones(h,ev,3))
    C={"LIVE page plan":live,
       "FVG 50% 2R":ict.run_f(h,d,F1,{"tgt":2}),"FVG 50% 2R + trend":ict.run_f(h,d,F1,{"tgt":2,"trend":1}),
       "OB 50% 2R":ict.run_f(h,d,F3,{"tgt":2}),"OB 50% 2R + trend":ict.run_f(h,d,F3,{"tgt":2,"trend":1})}
    for k in ["FVG 50% 2R + trend","OB 50% 2R + trend","FVG 50% 2R","OB 50% 2R"]:
        C["LIVE + "+k+" side by side"]=sorted(live+C[k],key=lambda t:t["d"])
    yrs=sorted({t["d"][:4] for t in live})
    res={}
    for k,tr in C.items():
        res[k]={"all":stats(tr),"years":{y:stats([t for t in tr if t["d"][:4]==y]) for y in yrs},
                "last2y":stats([t for t in tr if t["d"]>="2024-07-15"])}
        ys=[res[k]["years"][y].get("totR",0) for y in yrs]; res[k]["losing_years"]=sum(1 for x in ys if x<0)
    out["res"]=res
    json.dump(out,open("research/result.json","w"),indent=1)
    print(json.dumps(out,indent=1)[:3000])
