# Research only. Dukascopy XAU/USD minute files 2003-05..2011 -> M5 csv, pushed to branch research-22y.
# Exits 1 at the end on purpose so the workflow's save step does not overwrite research-results.
import os, sys, lzma, struct, datetime as dt, urllib.request, time, subprocess
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
BASE="https://datafeed.dukascopy.com/datafeed/XAUUSD"
def fetch(url):
    for k in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=40) as r: return r.read()
        except Exception as e:
            if getattr(e,"code",0)==404: return b""
            time.sleep(3*(k+1))
    return None
miss=[]
def day(ds):
    raw=fetch(f"{BASE}/{ds.year}/{ds.month-1:02d}/{ds.day:02d}/BID_candles_min_1.bi5")
    if raw is None: miss.append(str(ds.date())); return []
    if not raw: return []
    b=lzma.decompress(raw); out=[]
    for i in range(0,len(b)//24*24,24):
        t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
        if v>0: out.append((ds+dt.timedelta(seconds=t),o/1000,h/1000,l/1000,c/1000))
    return out
days=[dt.datetime(2003,4,1)+dt.timedelta(d) for d in range((dt.datetime(2012,1,1)-dt.datetime(2003,4,1)).days)]
days=[d for d in days if d.weekday()!=5]
rows=[]
with ThreadPoolExecutor(24) as ex:
    for r in ex.map(day,days): rows+=r
retry=list(miss); miss.clear()
for ds in retry:
    rows+=day(dt.datetime.fromisoformat(ds)); time.sleep(0.5)
m=pd.DataFrame(rows,columns=["t","o","h","l","c"]).set_index("t").sort_index()
m.index=pd.to_datetime(m.index,utc=True)
m5=m.resample("5min").agg({"o":"first","h":"max","l":"min","c":"last"}).dropna(); m5.index.name="t"
os.makedirs("/tmp/o",exist_ok=True); m5.to_csv("/tmp/o/xauusd_m5_2003_2011.csv.gz")
open("/tmp/o/info.txt","w").write(f"rows {len(m5)} from {m5.index[0]} to {m5.index[-1]} days {len(days)} still_missing {miss}\n")
print(open("/tmp/o/info.txt").read())
sh=lambda c: subprocess.run(c,shell=True,check=True)
sh("git config user.name research-bot && git config user.email research-bot@users.noreply.github.com")
sh("git checkout -q --orphan research-22y && git rm -rqf . && cp /tmp/o/* . && git add xauusd_m5_2003_2011.csv.gz info.txt && git commit -qm 'Dukascopy XAUUSD M5 2003-2011' && git push -f origin research-22y")
sys.exit(1)
