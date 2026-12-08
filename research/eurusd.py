# Research only (not part of the page). Is EURUSD better/lower-risk than gold for Plan 3 (Sweep CISD 1H->Daily, 2R)?
# Dukascopy EURUSD hourly files 2012 -> now, same Plan 3 rules (research/cisd.py, breaker body >= 0.5 ATR), limit fills checked on H1 (stop-first).
# Gold 14y rerun on H1 (from the M5 copy) with the same code, so both are measured the same way.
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
def month(ym):
    y,mo=ym; st=dt.datetime(y,mo+1,1)
    raw=fetch(f"{BASE}/{y}/{mo:02d}/BID_candles_hour_1.bi5")
    if raw:
        b=lzma.decompress(raw); out=[]
        for i in range(0,len(b)//24*24,24):
            t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
            if v>0: out.append((st+dt.timedelta(seconds=t),o/1e5,h/1e5,l/1e5,c/1e5))
        return ym,out
    out=[]  # running month: daily minute files -> hourly
    for d in range(1,32):
        try: ds=dt.datetime(y,mo+1,d)
        except ValueError: break
        if ds>now or ds.weekday()==5: continue
        raw=fetch(f"{BASE}/{y}/{mo:02d}/{d:02d}/BID_candles_min_1.bi5")
        if not raw: continue
        b=lzma.decompress(raw)
        for i in range(0,len(b)//24*24,24):
            t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
            if v>0: out.append((ds+dt.timedelta(seconds=t),o/1e5,h/1e5,l/1e5,c/1e5))
    return ym,out
now=dt.datetime.utcnow()
months=[(y,m) for y in range(2012,now.year+1) for m in range(12) if dt.datetime(y,m+1,1)<=now]
rows=[]; miss=[]
with ThreadPoolExecutor(16) as ex:
    for ym,r in ex.map(month,months):
        rows+=r
        if not r: miss.append(ym)
m=pd.DataFrame(rows,columns=["t","o","h","l","c"]).drop_duplicates("t").set_index("t").sort_index()
m.index=pd.to_datetime(m.index,utc=True)
m5=m.resample("1h").agg({"o":"first","h":"max","l":"min","c":"last"}).dropna(); m5.index.name="t"
os.makedirs("research/out",exist_ok=True); m5.to_csv("research/out/eurusd_h1.csv.gz")
out={"eur_h1_rows":len(m5),"from":str(m5.index[0]),"to":str(m5.index[-1]),"months_missing":len(miss),"missing_sample":miss[:40]}
# sanity: no crazy 5m jumps
ret=(m5.c/m5.c.shift()-1).abs(); out["h1_jumps_over_1pct"]=int((ret>0.01).sum())
x=pd.read_csv('/tmp/xau14.csv.gz',parse_dates=['t']).set_index('t').resample('1h').agg({'o':'first','h':'max','l':'min','c':'last'}).dropna(); x.to_csv('/tmp/xau14h1.csv.gz')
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
for name,path,costs,u in (("EURUSD","research/out/eurusd_h1.csv.gz",(0.0001,0.00015,0.0002),("pips",(1e4,1000))),
                           ("XAUUSD","/tmp/xau14h1.csv.gz",(0.8,1.2),("usd_per_oz",(1,1)))):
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
