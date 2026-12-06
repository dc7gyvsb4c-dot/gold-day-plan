# Research only (not part of the page). FX Mallu Trader reel (7 Dec 2026): mark the 8:00 PM (India time) 15-minute candle on XAU/USD,
# then on 5-minute candles wait for a wick that sweeps past that candle's low (high) and a close back inside -> BUY (SELL) at that close,
# stop past the wick, target 1:2. Data: Dukascopy XAU/USD minute candles (bid), 2019 -> now, built into 5m and 15m candles.
import sys, json, lzma, struct, datetime as dt, urllib.request, time, os
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, numpy as np
BASE="https://datafeed.dukascopy.com/datafeed/XAUUSD"
def fetch(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=40) as r: return r.read()
        except Exception as e:
            if getattr(e,"code",0)==404: return b""
            time.sleep(2*(k+1))
    return b""
def decode(raw, start):
    if not raw: return []
    try: b=lzma.decompress(raw)
    except Exception: return []
    return [(start+dt.timedelta(seconds=t),o/1000,h/1000,l/1000,c/1000,v) for t,o,c,l,h,v in (struct.unpack(">iiiiif",b[i:i+24]) for i in range(0,len(b)//24*24,24))]
def load(y0):
    now=dt.datetime.utcnow(); days=[]; d=dt.datetime(y0,1,1)
    while d<now:
        if d.weekday()!=5: days.append(d)
        d+=dt.timedelta(days=1)
    with ThreadPoolExecutor(32) as ex:
        raws=list(ex.map(lambda ds: fetch(f"{BASE}/{ds.year}/{ds.month-1:02d}/{ds.day:02d}/BID_candles_min_1.bi5"),days))
    rows=[]; miss=0
    for ds,raw in zip(days,raws):
        r=decode(raw,ds); rows+=r; miss+=0 if r else 1
    m=pd.DataFrame(rows,columns=["t","o","h","l","c","v"]).drop_duplicates("t").set_index("t").sort_index()
    m=m[(m.v>0)|(m.h>m.l)]; m.index=m.index.tz_localize("UTC")
    return m,len(days),miss
def bars(m,rule): return m.resample(rule).agg({"o":"first","h":"max","l":"min","c":"last"}).dropna()
def stats(tr):
    if not tr: return {"n":0}
    R=np.array([t["R"] for t in tr]); eq=np.cumsum(R); dd=float(np.max(np.maximum.accumulate(eq)-eq)) if len(eq) else 0
    yrs={}
    for t in tr: yrs[t["d"][:4]]=yrs.get(t["d"][:4],0)+t["R"]
    return {"n":len(tr),"win":round(100*float((R>0).mean()),1),"avgR":round(float(R.mean()),3),"totR":round(float(R.sum()),1),"dd":round(dd,1),
            "years":{k:round(float(v),1) for k,v in sorted(yrs.items())},"losing_years":int(sum(v<0 for v in yrs.values()))}
def run(b5,b15,anchor,tgt,cost=0.40,need_color=True,window_h=4,minrisk=0.0):
    tr=[]; ny=b5.index.tz_convert("America/New_York")
    days=sorted(set(b15.index.date))
    i5=b5.index
    for day in days:
        if anchor=="ist20": t0=pd.Timestamp(day,tz="UTC")+pd.Timedelta(hours=14,minutes=30)
        else:
            t0=pd.Timestamp(dt.datetime.combine(day,dt.time(9,30)),tz="America/New_York").tz_convert("UTC")
        if t0 not in b15.index: continue
        rg=b15.loc[t0]; hi,lo=rg.h,rg.l
        a=i5.searchsorted(t0+pd.Timedelta(minutes=15)); z=i5.searchsorted(t0+pd.Timedelta(hours=window_h)); end=t0.normalize()+pd.Timedelta(hours=20)
        for k in range(a,min(z,len(b5))):
            x=b5.iloc[k]; side=0
            if x.l<lo and x.c>lo and x.c<hi and (x.c>x.o or not need_color): side=1; e=x.c; sl=x.l-0.1; rng_t=hi
            elif x.h>hi and x.c<hi and x.c>lo and (x.c<x.o or not need_color): side=-1; e=x.c; sl=x.h+0.1; rng_t=lo
            if not side: continue
            risk=abs(e-sl)
            if risk<minrisk: break
            tp=rng_t if tgt=="range" else e+side*tgt*risk
            if side*(tp-e)<=0: break
            R=None; last=e
            for q in range(k+1,len(b5)):
                if i5[q]>=end: break
                y=b5.iloc[q]
                if (y.l<=sl) if side==1 else (y.h>=sl): R=-1.0; break
                if (y.h>=tp) if side==1 else (y.l<=tp): R=abs(tp-e)/risk; break
                last=y.c
            if R is None: R=side*(last-e)/risk
            tr.append({"d":str(day),"R":R-cost/risk,"risk":round(risk,2),"side":side}); break
    return tr
if __name__=="__main__":
    y0=int(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1] else 2019
    m,nd,miss=load(y0); b5=bars(m,"5min"); b15=bars(m,"15min")
    os.makedirs("research/out",exist_ok=True); b5.to_csv("research/out/xauusd_m5.csv.gz")
    out={"from":str(b5.index[0]),"to":str(b5.index[-1]),"days_requested":nd,"days_missing":miss,"res":{}}
    for anchor in ("ist20","nyopen"):
        for tgt in (2,1.5,"range"):
            for col in (True,False):
                for mr in (0.0,3.0):
                    tr=run(b5,b15,anchor,tgt,need_color=col,minrisk=mr)
                    h=[t for t in tr if t["d"]<"2023"]; h2=[t for t in tr if t["d"]>="2023"]
                    s=stats(tr); s["2019-22"]=stats(h).get("totR"); s["2023-26"]=stats(h2).get("totR"); s["median_risk_usd"]=float(np.median([t["risk"] for t in tr])) if tr else None
                    out["res"][f"{anchor} tgt={tgt} color={col} minrisk={mr}"]=s
    json.dump(out,open("research/result.json","w"),indent=1); print(json.dumps(out,indent=1)[:4000])
