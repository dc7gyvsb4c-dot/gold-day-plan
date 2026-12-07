# Research only. 14y test of the rebuilt "HTF Sweep CISD" rules: Dukascopy XAU/USD minute files 2012-2018
# -> M5, joined to the checked 2019-2026 M5 copy, then cisd.py rules with real limit fills on M5.
import os, sys, json, lzma, struct, datetime as dt, urllib.request, time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
BASE="https://datafeed.dukascopy.com/datafeed/XAUUSD"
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
    if not raw: return []
    b=lzma.decompress(raw); out=[]
    for i in range(0,len(b)//24*24,24):
        t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
        if v>0: out.append((ds+dt.timedelta(seconds=t),o/1000,h/1000,l/1000,c/1000))
    return out
days=[dt.datetime(2012,1,1)+dt.timedelta(d) for d in range((dt.datetime(2019,1,1)-dt.datetime(2012,1,1)).days)]
days=[d for d in days if d.weekday()!=5]
rows=[]
with ThreadPoolExecutor(32) as ex:
    for r in ex.map(day,days): rows+=r
m=pd.DataFrame(rows,columns=["t","o","h","l","c"]).set_index("t").sort_index()
m.index=pd.to_datetime(m.index,utc=True)
m5=m.resample("5min").agg({"o":"first","h":"max","l":"min","c":"last"}).dropna()
old=pd.read_csv("/tmp/m5new.csv.gz",parse_dates=["t"]).set_index("t")
m5=pd.concat([m5[m5.index<old.index[0]],old]); m5.index.name="t"
os.makedirs("research/out",exist_ok=True); m5.to_csv("research/out/xauusd_m5_2012.csv.gz")
rep={"m5_rows":len(m5),"from":str(m5.index[0]),"to":str(m5.index[-1]),"days_fetched":len(days),
     "m5_rows_2012_18":int((m5.index<old.index[0]).sum())}
os.environ["M5"]="research/out/xauusd_m5_2012.csv.gz"
sys.argv=["x"]; src=open("research/cisd.py").read().split("if __name__")[0]; exec(src)
c1=dict(ltf='1h',htf='1D',htf_off='22h'); c15=dict(ltf='15min',htf='4h',htf_off='22h')
def rep2(df,cost):
    r=df.r-cost/df.risk; eq=r.cumsum(); yr=r.groupby(df.t.dt.year).sum().round(1)
    return {"n":len(df),"win%":round((r>0).mean()*100,1),"totR":round(r.sum(),1),"dd":round((eq.cummax()-eq).max(),1),
            "2012-18":round(r[df.t<'2019-01-01'].sum(),1),"2019-26":round(r[df.t>='2019-01-01'].sum(),1),
            "losing_years":int((yr<0).sum()),"years":{int(k):v for k,v in yr.items()},"med_risk":round(df.risk.median(),2)}
res={}
for name,cfg,v in [("1H default",c1,{}),("1H 2R",c1,dict(tps=(2,),be=False)),("1H 1.5R",c1,dict(tps=(1.5,),be=False)),
                   ("1H default piv2",c1,dict(pivlen=2)),("1H default wait24",c1,dict(maxwait=24)),("15m default",c15,{})]:
    df=run(**cfg,**v)
    for cost in (.4,.8): res[f"{name} ${cost}"]=rep2(df,cost)
    print(name,res[f"{name} $0.8"],flush=True)
rep["res"]=res
json.dump(rep,open("research/result.json","w"),indent=1)
