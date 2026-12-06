# Research only (not part of the page). Makes a clean, checked copy of Dukascopy XAU/USD spot 1h candles 2012 -> now
# and saves it as research/out/xauusd_h1.csv.gz (+ a check report in research/result.json).
# Checks: every OHLC row sane, no 1h jumps > 4% (each one looked at), months with too few bars flagged,
# daily closes rebuilt from 1h vs Dukascopy's own day candles, and daily moves vs Yahoo GC=F (a second source).
import sys, json, lzma, struct, datetime as dt, urllib.request, time, os
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, numpy as np
BASE="https://datafeed.dukascopy.com/datafeed/XAUUSD"; T0=time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]",*a,flush=True)
def fetch(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=40) as r: return r.status,r.read()
        except Exception as e:
            c=getattr(e,"code",0)
            if c==404: return 404,b""
            time.sleep(3*(k+1))
    return 0,b""
def decode(raw, start, div=1000.0):
    if not raw: return []
    b=lzma.decompress(raw); out=[]
    for i in range(0,len(b)//24*24,24):
        t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24]); out.append((start+dt.timedelta(seconds=t),o/div,h/div,l/div,c/div,v))
    return out
now=dt.datetime.utcnow()
months=[(y,m) for y in range(2012,now.year+1) for m in range(12) if dt.datetime(y,m+1,1)<=now]
cur=(now.year,now.month-1)
def get_month(ym):
    y,m=ym
    if ym!=cur:
        st,raw=fetch(f"{BASE}/{y}/{m:02d}/BID_candles_hour_1.bi5")
        if raw: return ym,"month",decode(raw,dt.datetime(y,m+1,1))
    rows=[]   # running month (or missing month file): build from daily minute files
    for dday in range(1,32):
        try: ds=dt.datetime(y,m+1,dday)
        except ValueError: break
        if ds>now or ds.weekday()==5: continue
        st,raw=fetch(f"{BASE}/{y}/{m:02d}/{dday:02d}/BID_candles_min_1.bi5")
        rows+=decode(raw,ds)
    if not rows: return ym,"none",[]
    x=pd.DataFrame(rows,columns=["t","o","h","l","c","v"]).set_index("t")
    r=x.resample("1h").agg({"o":"first","h":"max","l":"min","c":"last","v":"sum"}).dropna()
    return ym,"minutes",[(t,*row) for t,row in zip(r.index.to_pydatetime(),r.values.tolist())]
log("months",len(months))
res={}
with ThreadPoolExecutor(32) as ex:
    for k,(ym,kind,rows) in enumerate(ex.map(get_month,months)):
        res[ym]=(kind,rows)
        if k%12==0: log("got",ym,kind,len(rows))
rows=[r for ym in months for r in res[ym][1]]
h=pd.DataFrame(rows,columns=["t","o","h","l","c","v"]).drop_duplicates("t").set_index("t").sort_index()
h.index=pd.to_datetime(h.index,utc=True)
rep={"source":"Dukascopy XAU/USD bid 1h","months":len(months),
     "month_kinds":pd.Series([res[m][0] for m in months]).value_counts().to_dict(),
     "missing_months":[f"{y}-{m+1:02d}" for (y,m) in months if res[(y,m)][0]=="none"],"raw_bars":len(h)}
# 1) drop closed-market flat hours (Dukascopy writes flat candles with 0 volume over weekends/holidays)
flat=(h.v<=0)&(h.h==h.l); rep["flat_hours_dropped"]=int(flat.sum()); h=h[~flat]
# 2) OHLC sanity
bad=(h.h<h[["o","c"]].max(axis=1))|(h.l>h[["o","c"]].min(axis=1))|(h.l<=0)|(h.h<h.l)
rep["bad_ohlc_rows"]=int(bad.sum()); h=h[~bad]
# 3) big 1h jumps: list them; drop only isolated spikes that reverse next bar (bad ticks)
ch=h.c.pct_change(); big=ch.abs()>0.04
spk=[]
for t in h.index[big]:
    i=h.index.get_loc(t); 
    rev=i+1<len(h) and abs(h.c.iloc[i+1]/h.c.iloc[i-1]-1)<0.01
    spk.append({"t":str(t),"move%":round(ch.loc[t]*100,2),"reversed_next_bar":bool(rev)})
rep["jumps_over_4pct"]=spk
drop=[pd.Timestamp(s["t"]) for s in spk if s["reversed_next_bar"]]; h=h.drop(drop); rep["spikes_dropped"]=len(drop)
# 4) wick spikes: high/low far outside the body vs ATR
rng=(h.h-h.l); med=rng.rolling(200,min_periods=20).median()
wild=rng>25*med; rep["wild_range_bars"]=[str(t) for t in h.index[wild]][:30]
for t in h.index[wild]:   # clip the wick to the body +- 3x median range
    o,c,m=h.at[t,"o"],h.at[t,"c"],med.loc[t]
    h.at[t,"h"]=min(h.at[t,"h"],max(o,c)+3*m); h.at[t,"l"]=max(h.at[t,"l"],min(o,c)-3*m)
# 5) months with few bars
cnt=h.groupby(h.index.strftime("%Y-%m")).size(); rep["thin_months"]={k:int(v) for k,v in cnt.items() if v<300 and k!=now.strftime("%Y-%m")}
# 6) gaps > 72h on weekdays
gp=h.index.to_series().diff(); rep["gaps_over_72h"]=[f"{a} ({g})" for a,g in gp[gp>pd.Timedelta(hours=72)].items()][:30]
# 7) cross-check 1: Dukascopy day candles (separate files) vs daily close rebuilt from the 1h copy
def dayfile(y):
    st,raw=fetch(f"{BASE}/{y}/BID_candles_day_1.bi5"); return decode(raw,dt.datetime(y,1,1))
with ThreadPoolExecutor(16) as ex: dr=[r for rs in ex.map(dayfile,range(2012,now.year+1)) for r in rs]
if dr:
    D=pd.DataFrame(dr,columns=["t","o","h","l","c","v"]).set_index("t"); D.index=pd.to_datetime(D.index,utc=True); D=D[D.v>0]
    # Dukascopy day candles close at 00:00 UTC-ish; compare close to last 1h close of that UTC day
    hc=h.c.groupby(h.index.normalize()).last(); j=pd.concat([D.c.rename("day"),hc.rename("h1")],axis=1).dropna()
    df=(j.h1/j.day-1).abs()*100
    rep["check_vs_dukascopy_day_files"]={"days":len(j),"median_diff%":round(df.median(),4),"p99_diff%":round(df.quantile(.99),3),"days_over_0.5%":int((df>0.5).sum())}
# 8) cross-check 2: Yahoo GC=F (COMEX futures) daily moves vs our daily moves
try:
    import yfinance as yf
    y=yf.download("GC=F",start="2012-01-01",interval="1d",progress=False,auto_adjust=False)
    yc=(y["Close"].iloc[:,0] if isinstance(y.columns,pd.MultiIndex) else y["Close"]); yc.index=pd.to_datetime(yc.index).tz_localize("UTC")
    hc=h.c.groupby(h.index.normalize()).last()
    j=pd.concat([hc.rename("d"),yc.rename("y")],axis=1).dropna()
    r1=j.d.pct_change(); r2=j.y.pct_change(); ok=r1.notna()&r2.notna()
    rep["check_vs_yahoo_GC=F"]={"days":int(ok.sum()),"daily_move_correlation":round(float(np.corrcoef(r1[ok],r2[ok])[0,1]),4),
        "median_price_gap%":round(float(((j.y/j.d-1)*100).median()),3),"note":"futures sit a little above spot (carry), so a small gap is normal"}
except Exception as e: rep["check_vs_yahoo_GC=F"]={"err":str(e)[:200]}
rep.update({"clean_bars":len(h),"from":str(h.index[0]),"to":str(h.index[-1]),
  "sample":{str(k):[round(x,2) for x in v] for k,v in h[["o","h","l","c"]].iloc[[0,len(h)//4,len(h)//2,3*len(h)//4,-1]].iterrows()},
  "bars_per_year":{k:int(v) for k,v in h.groupby(h.index.year).size().items()},"seconds":round(time.time()-T0)})
os.makedirs("research/out",exist_ok=True); h.round(3).to_csv("research/out/xauusd_h1.csv.gz",compression="gzip")
json.dump(rep,open("research/result.json","w"),indent=1); print(json.dumps(rep,indent=1)[:4000])
