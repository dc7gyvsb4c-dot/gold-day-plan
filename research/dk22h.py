# Research only. Dukascopy XAU/USD HOURLY files 2003-2011 (108 monthly files, sequential, slow + retries) -> branch research-22y.
# Exits 1 on purpose so the workflow's save step does not overwrite research-results.
import os, sys, lzma, struct, datetime as dt, urllib.request, time, subprocess
import pandas as pd
B="https://datafeed.dukascopy.com/datafeed/XAUUSD"
def fetch(url):
    for k in range(10):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=40) as r:
                d=r.read()
                if len(d)>200 or len(d)==0: return d
        except Exception as e:
            if getattr(e,"code",0)==404: return b""
        time.sleep(5*(k+1))
    return None
rows=[];miss=[]
for y in range(2003,2012):
    for m in range(12):
        raw=fetch(f"{B}/{y}/{m:02d}/BID_candles_hour_1.bi5")
        if raw is None: miss.append(f"{y}-{m+1}"); continue
        if not raw: continue
        try: b=lzma.decompress(raw)
        except Exception: miss.append(f"{y}-{m+1}bad"); continue
        base=dt.datetime(y,m+1,1)
        for i in range(0,len(b)//24*24,24):
            t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
            if v>0: rows.append((base+dt.timedelta(seconds=t),o/1000,h/1000,l/1000,c/1000))
        print(y,m+1,flush=True); time.sleep(1.5)
x=pd.DataFrame(rows,columns=["t","o","h","l","c"]).set_index("t").sort_index(); x.index=pd.to_datetime(x.index,utc=True)
os.makedirs("/tmp/o",exist_ok=True); x.to_csv("/tmp/o/xauusd_h1_2003_2011.csv.gz")
open("/tmp/o/info.txt","w").write(f"rows {len(x)} from {x.index[0]} to {x.index[-1]} missing {miss}\n"); print(open("/tmp/o/info.txt").read())
sh=lambda c: subprocess.run(c,shell=True,check=True)
sh("git config user.name research-bot && git config user.email research-bot@users.noreply.github.com")
sh("git checkout -q --orphan research-22y && git rm -rqf . && cp /tmp/o/* . && git add xauusd_h1_2003_2011.csv.gz info.txt && git commit -qm 'Dukascopy XAUUSD H1 2003-2011' && git push -f origin research-22y")
sys.exit(1)
