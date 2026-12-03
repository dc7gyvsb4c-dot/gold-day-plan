# Research only. Second pass on the Dukascopy copy: re-download weekdays that came back empty or thin
# (server busy / 503 on the first pass), slowly and with more retries, merge them in and re-check.
import json, lzma, struct, datetime as dt, urllib.request, time, os, io, collections
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
BASE="https://datafeed.dukascopy.com/datafeed/XAUUSD"; T0=time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]",*a,flush=True)
stat=collections.Counter()
def fetch(url, tries=10):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=60) as r:
                b=r.read(); stat["ok"]+=1; return b
        except Exception as e:
            c=getattr(e,"code",0); stat[f"err{c}"]+=1
            if c==404: return b""
            time.sleep(min(60,5*(k+1)))
    stat["gave_up"]+=1; return None
def decode(raw, start):
    if not raw: return []
    b=lzma.decompress(raw); return [(start+dt.timedelta(seconds=t),o/1000,h/1000,l/1000,c/1000,v) for t,o,c,l,h,v in (struct.unpack(">iiiiif",b[i:i+24]) for i in range(0,len(b)//24*24,24))]
raw=urllib.request.urlopen("https://raw.githubusercontent.com/dc7gyvsb4c-dot/gold-day-plan/research-results/xauusd_h1.csv.gz",timeout=120).read()
h=pd.read_csv(io.BytesIO(raw),compression="gzip",index_col=0,parse_dates=True); h.index=pd.to_datetime(h.index,utc=True); log("loaded",len(h))
cnt=h.groupby(h.index.normalize()).size()
days=pd.bdate_range(pd.Timestamp("2012-01-02",tz="UTC"),h.index[-1].normalize()+pd.Timedelta(days=1))
todo=[d for d in days if cnt.get(d,0)<20 and not (d.month==12 and d.day==25) and not (d.month==1 and d.day==1)]
log("days to re-download",len(todo))
def day(d):
    ds=dt.datetime(d.year,d.month,d.day); b=fetch(f"{BASE}/{d.year}/{d.month-1:02d}/{d.day:02d}/BID_candles_min_1.bi5")
    return d,(None if b is None else decode(b,ds))
got=[];still=[];empty=[]
with ThreadPoolExecutor(6) as ex:
    for d,rows in ex.map(day,todo):
        if rows is None: still.append(str(d.date()))
        elif not rows: empty.append(str(d.date()))
        else: got+=rows
if got:
    x=pd.DataFrame(got,columns=["t","o","h","l","c","v"]).set_index("t"); x.index=pd.to_datetime(x.index,utc=True)
    r=x.resample("1h").agg({"o":"first","h":"max","l":"min","c":"last","v":"sum"}).dropna()
    r=r[~((r.v<=0)&(r.h==r.l))]
    new=r[~r.index.isin(h.index)]; log("new hours",len(new))
    h=pd.concat([h,new]).sort_index(); h=h[~h.index.duplicated()]
cnt=h.groupby(h.index.normalize()).size()
left=[str(d.date()) for d in days if cnt.get(d,0)==0 and not (d.month==12 and d.day==25) and not (d.month==1 and d.day==1)]
rep={"days_retried":len(todo),"still_failed_download":still,"no_data_at_dukascopy":empty,"weekdays_still_missing":left,
     "bars":len(h),"bars_per_year":{k:int(v) for k,v in h.groupby(h.index.year).size().items()},"http":dict(stat),"seconds":round(time.time()-T0),
     "from":str(h.index[0]),"to":str(h.index[-1])}
os.makedirs("research/out",exist_ok=True); h.round(3).to_csv("research/out/xauusd_h1.csv.gz",compression="gzip")
json.dump(rep,open("research/result.json","w"),indent=1); print(json.dumps(rep,indent=1)[:3000])
