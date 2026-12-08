# Research only (not part of the page). Is EURUSD better/lower-risk than gold for Plan 3 (Sweep CISD 1H->Daily, 2R)?
# Dukascopy EURUSD minute files 2012 -> now -> M5, then the same Plan 3 rules (research/cisd.py, breaker body >= 0.5 ATR)
# with real limit fills on M5. Gold 14y M5 rerun with the same code as a check (should give ~+59R at $0.80).
import os, sys, json, lzma, struct, datetime as dt, urllib.request, time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, numpy as np
BASE="https://datafeed.dukascopy.com/datafeed/EURUSD"
def fetch(url):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=40) as r: return r.read()
        except Exception as e:
            if getattr(e,"code",0)==404: return b""
            time.sleep(3*(k+1))
    return b""
def day(ds):
    raw=fetch(f"{BASE}/{ds.year}/{ds.month-1:02d}/{ds.day:02d}/BID_candles_min_1.bi5")
    if not raw: return ds,[]
    b=lzma.decompress(raw); out=[]
    for i in range(0,len(b)//24*24,24):
        t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
        if v>0: out.append((ds+dt.timedelta(seconds=t),o/1e5,h/1e5,l/1e5,c/1e5))
    return ds,out
now=dt.datetime.utcnow()
days=[dt.datetime(2012,1,1)+dt.timedelta(d) for d in range((now-dt.datetime(2012,1,1)).days+1)]
days=[d for d in days if d.weekday()!=5]
rows=[]; miss=[]
with ThreadPoolExecutor(32) as ex:
    for ds,r in ex.map(day,days):
        rows+=r
        if not r and ds.weekday()<5: miss.append(str(ds.date()))
m=pd.DataFrame(rows,columns=["t","o","h","l","c"]).drop_duplicates("t").set_index("t").sort_index()
m.index=pd.to_datetime(m.index,utc=True)
m5=m.resample("5min").agg({"o":"first","h":"max","l":"min","c":"last"}).dropna(); m5.index.name="t"
os.makedirs("research/out",exist_ok=True); m5.to_csv("research/out/eurusd_m5.csv.gz")
out={"eur_m5_rows":len(m5),"from":str(m5.index[0]),"to":str(m5.index[-1]),"weekday_days_missing":len(miss),"missing_sample":miss[:40]}
# sanity: no crazy 5m jumps
ret=(m5.c/m5.c.shift()-1).abs(); out["m5_jumps_over_1pct"]=int((ret>0.01).sum())
src=open("research/cisd.py").read().split("if __name__")[0]
def rep(df,cost,unit,usd_per_unit):
    if df.empty: return {"n":0}
    r=df.r-cost/df.risk; eq=r.cumsum(); yr=r.groupby(df.t.dt.year).sum().round(1)
    last=df[df.t>='2025-06-01']
    return {"n":len(df),"win%":round(100*(r>0).mean(),1),"totR":round(r.sum(),1),"dd":round((eq.cummax()-eq).max(),1),
      "2012-18":round(r[df.t<'2019'].sum(),1),"2019-26":round(r[df.t>='2019'].sum(),1),"losing_yrs":int((yr<0).sum()),
      "per_year":round(len(df)/ (df.t.max()-df.t.min()).days*365,1),
      "med_stop_"+unit:round(df.risk.median()*usd_per_unit[0],2),"med_stop_usd_001lot":round(df.risk.median()*usd_per_unit[1],2),
      "last18m_med_stop_usd":round(last.risk.median()*usd_per_unit[1],2) if len(last) else None,
      "pct_stops_le_20usd":round(100*(df.risk*usd_per_unit[1]<=20).mean(),1),
      "years":{int(k):float(v) for k,v in yr.items()}}
P3=dict(ltf='1h',htf='1D',htf_off='22h',tps=(2,),be=False,bdisp=.5)
res={}
for name,path,costs,u in (("EURUSD","research/out/eurusd_m5.csv.gz",(0.0001,0.00015,0.0002),("pips",(1e4,1000))),
                           ("XAUUSD","/tmp/xau14.csv.gz",(0.8,1.2),("usd_per_oz",(1,1)))):
    if not os.path.exists(path): res[name]="no data"; continue
    g={}; os.environ["M5"]=path; exec(src,g)
    df=g["run"](**P3)
    for c in costs: res[f"{name} Plan3 cost {c}"]=rep(df,c,*u)
    if name=="EURUSD":
        tr=df.copy(); tr["t"]=tr.t.astype(str); res["EURUSD last 15 trades"]=tr.tail(15).round(5).values.tolist()
        x=g["m5"]; d=x.resample("1D").agg({"h":"max","l":"min"}).dropna()
        res["EURUSD avg daily range pips 2025-26"]=round(((d.h-d.l)[d.index>='2025-01-01']).mean()*1e4,1)
out["res"]=res
json.dump(out,open("research/result.json","w"),indent=1,default=str); print(json.dumps(out,indent=1,default=str)[:6000])
