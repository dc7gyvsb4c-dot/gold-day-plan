# Research only (not part of the page). 15 Dec 2026, Anju: which currency pair suits the page's setups?
# Downloads Dukascopy hourly candles for 9 forex pairs (2003-2026), then runs the page's Plan 3 (Sweep CISD,
# same rules as cisdScan in index.html) and the Daily trade (same rules as dpScan) on each pair with retail costs.
# Writes research/result.json and the hourly data to /tmp/o; the workflow on this branch saves both to research-forex-results.
import os, json, lzma, struct, time, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
PAIRS={'EURUSD':(1e5,1e-5,1.0e-4),'GBPUSD':(1e5,1e-5,1.4e-4),'USDJPY':(1e3,1e-3,0.012),'AUDUSD':(1e5,1e-5,1.2e-4),
       'USDCHF':(1e5,1e-5,1.6e-4),'USDCAD':(1e5,1e-5,1.8e-4),'NZDUSD':(1e5,1e-5,1.8e-4),'EURJPY':(1e3,1e-3,0.020),'GBPJPY':(1e3,1e-3,0.030)}
H=3600; D=86400; miss=[]
def fetch(url):
    for k in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=40) as r: return r.read()
        except Exception as e:
            if getattr(e,"code",0)==404: return b""
        time.sleep(4*(k+1))
    return None
def month(args):
    p,y,m,div=args
    raw=fetch(f"https://datafeed.dukascopy.com/datafeed/{p}/{y}/{m:02d}/BID_candles_hour_1.bi5")
    if raw is None: miss.append(f"{p} {y}-{m+1}"); return []
    if not raw: return []
    try: b=lzma.decompress(raw)
    except Exception: miss.append(f"{p} {y}-{m+1} bad"); return []
    base=dt.datetime(y,m+1,1,tzinfo=dt.timezone.utc); out=[]
    for i in range(0,len(b)//24*24,24):
        t,o,c,l,h,v=struct.unpack(">iiiiif",b[i:i+24])
        if v>0: out.append((base+dt.timedelta(seconds=t),o/div,h/div,l/div,c/div))
    return out
def load(p,div):
    now=dt.datetime.utcnow(); jobs=[(p,y,m,div) for y in range(2003,now.year+1) for m in range(12) if (y,m)<=(now.year,now.month-1)]
    rows=[]
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(month,jobs): rows+=r
    x=pd.DataFrame(rows,columns=["t","o","h","l","c"]).set_index("t").sort_index()
    return x[~x.index.duplicated()]

def secs(ix): return ((ix-pd.Timestamp('1970-01-01',tz='UTC'))//pd.Timedelta(seconds=1)).values.astype(np.int64)

def cisd(df,tick,rt):
    t=secs(df.index); hi=df.h.values; lo=df.l.values; op=df.o.values; cl=df.c.values; n=len(df)
    A=np.full(n,np.nan); a=None
    for i in range(1,n):
        tr=max(hi[i]-lo[i],abs(hi[i]-cl[i-1]),abs(lo[i]-cl[i-1])); a=tr if a is None else a+(tr-a)/14; A[i]=a
    dk=(t+2*H)//D; days=[];Dh=[];Dl=[];hid=np.zeros(n,int)
    for i in range(n):
        if not days or days[-1]!=dk[i]: days.append(dk[i]);Dh.append(hi[i]);Dl.append(lo[i])
        else: Dh[-1]=max(Dh[-1],hi[i]);Dl[-1]=min(Dl[-1],lo[i])
        hid[i]=len(days)-1
    PL=3; ph=np.zeros(n,bool); pl=np.zeros(n,bool)
    for i in range(PL,n-PL):
        w=hi[i-PL:i+PL+1]; ph[i]=hi[i]==w.max() and (w==w.max()).sum()==1
        w=lo[i-PL:i+PL+1]; pl[i]=lo[i]==w.min() and (w==w.min()).sum()==1
    tk={}; ctx={1:None,-1:None}; used=set(); lph=[]; lpl=[]; cur=-1; busy=-np.inf; out=[]
    for i in range(1,n):
        if hid[i]<1: continue
        if hid[i]!=cur:
            cur=hid[i]; tk[cur-1]={'l':False,'h':False}
            for k in [k for k in tk if k<cur-10]: del tk[k]
        j=i-PL
        if j>=0 and ph[j]: lph.append(j)
        if j>=0 and pl[j]: lpl.append(j)
        for k,q in tk.items():
            if not q['l'] and lo[i]<Dl[k]:
                q['l']=True; c=ctx[1]
                if not c or i-c['start']>120: ctx[1]={'start':i,'last':i}
                else: c['last']=i
            if not q['h'] and hi[i]>Dh[k]:
                q['h']=True; c=ctx[-1]
                if not c or i-c['start']>120: ctx[-1]={'start':i,'last':i}
                else: c['last']=i
        for d in (1,-1):
            c=ctx[d]
            if not c: continue
            if i-c['last']>36 or i-c['start']>120: ctx[d]=None; continue
            x=c['start']
            for k in range(c['start']+1,i+1):
                if (lo[k]<lo[x]) if d==1 else (hi[k]>hi[x]): x=k
            ext=lo[x] if d==1 else hi[x]
            if not c.get('cisd') or c.get('x')!=x:
                c['x']=x; c['cisd']=False
                opp=(lambda k: cl[k]<op[k]) if d==1 else (lambda k: cl[k]>op[k])
                r=x
                if not opp(r): r-=1
                while r-1>=max(0,x-30) and opp(r-1): r-=1
                c['lvl']=op[r] if r>=0 and opp(r) else None
            if c['lvl'] is None or x==i: continue
            if not c['cisd']:
                if not ((cl[i]>c['lvl']) if d==1 else (cl[i]<c['lvl'])) or abs(cl[i]-op[i])<0.5*A[i]: continue
                c['cisd']=True
            pv=lph if d==1 else lpl; p=None
            for k in range(len(pv)-1,-1,-1):
                if pv[k]<x and pv[k]>=x-30: p=pv[k]; break
            if p is None or not ((cl[i]>hi[p]) if d==1 else (cl[i]<lo[p])) or (cl[i]-op[i])*d<0.5*A[i]: continue
            e=cl[p]
            if (e<=ext) if d==1 else (e>=ext): continue
            risk=abs(e-ext)
            if risk<0.25*A[i] or risk>3*A[i]: continue
            key=(d,int(round(e/tick))); ctx[d]=None
            if key in used: continue
            t0=t[i]+H
            if t0<busy: continue
            used.add(key)
            tp=e+d*2*risk; texp=t0+60*H; f=-1; k=i+1
            while k<n and t[k]<texp:
                if (lo[k]<=e) if d==1 else (hi[k]>=e): f=k; break
                if (hi[k]>=tp) if d==1 else (lo[k]<=tp): break
                k+=1
            if f<0: continue
            ent=min(e,op[f]) if d==1 else max(e,op[f]); res=None; R=0; te=None
            if (lo[f]<=ext) if d==1 else (hi[f]>=ext): res='loss'; R=(ext-ent)*d/risk; te=t[f]
            else:
                for m in range(f+1,n):
                    if (lo[m]<=ext) if d==1 else (hi[m]>=ext): res='loss'; R=(ext-ent)*d/risk; te=t[m]; break
                    if (hi[m]>=tp) if d==1 else (lo[m]<=tp): res='win'; R=(tp-ent)*d/risk; te=t[m]; break
            if res is None: busy=np.inf; continue
            busy=te; out.append((int(t[f]),R-rt/risk))
    return out

def daily(df,rt):
    t=secs(df.index); dk=(t+2*H)//D
    dd=df.assign(k=dk).groupby('k').agg(c=('c','last'))
    e20=dd.c.ewm(span=20,adjust=False).mean(); e50=dd.c.ewm(span=50,adjust=False).mean()
    side=np.where((dd.c>e20)&(e20>e50),1,np.where((dd.c<e20)&(e20<e50),-1,np.where(dd.c>e50,1,-1)))
    idx={v:i for i,v in enumerate(t)}; keys=list(dd.index); out=[]; o=df.o.values; h=df.h.values; l=df.l.values
    for j in range(60,len(keys)):
        t07=keys[j]*D-2*H+9*H
        if pd.Timestamp(t07,unit='s').weekday()>=5: continue
        i=idx.get(t07)
        if i is None: continue
        e=o[i]; s=int(side[j-1]); risk=e*0.0053; sl=e-s*risk; tp=e+s*2*risk; R=None
        for k in range(i,len(df)):
            if t[k]>=t07+13*H: R=(o[k]-e)*s/risk; break
            if (l[k]<=sl) if s==1 else (h[k]>=sl): R=-1; break
            if (h[k]>=tp) if s==1 else (l[k]<=tp): R=2; break
        if R is not None: out.append((int(t07),R-rt/risk))
    return out

def stats(tr):
    if not tr: return {'n':0}
    ts=np.array([x[0] for x in tr]); R=np.array([x[1] for x in tr]); eq=np.r_[0,np.cumsum(R)]
    st=mx=0
    for r in R: st=st+1 if r<0 else 0; mx=max(mx,st)
    yrs=pd.Series(R,index=pd.to_datetime(ts,unit='s').year).groupby(level=0).sum()
    half=pd.Timestamp('2015-01-01',tz='UTC').timestamp(); recent=pd.Timestamp('2020-01-01',tz='UTC').timestamp()
    return {'n':len(R),'win%':round(float((R>0).mean()*100),1),'totR':round(float(R.sum()),1),'avgR':round(float(R.mean()),3),
            'dd':round(float((np.maximum.accumulate(eq)-eq).max()),1),'worst_streak':mx,'losing_years':int((yrs<0).sum()),
            '2003-14':round(float(R[ts<half].sum()),1),'2015-26':round(float(R[ts>=half].sum()),1),'2020-26':round(float(R[ts>=recent].sum()),1),
            'costx2_totR':None,'years':{int(k):round(float(v),1) for k,v in yrs.items()}}

os.makedirs("/tmp/o",exist_ok=True); out={'source':'Dukascopy BID hourly','res':{},'rows':{}}
for p,(div,tick,rt) in PAIRS.items():
    x=load(p,div); out['rows'][p]=[len(x),str(x.index[0]) if len(x) else None,str(x.index[-1]) if len(x) else None]
    print(p,out['rows'][p],flush=True)
    if len(x)<1000: continue
    x.to_csv(f"/tmp/o/{p.lower()}_h1.csv.gz")
    a=cisd(x,tick,rt); b=daily(x,rt)
    s1=stats(a); s1['costx2_totR']=round(sum(r for _,r in cisd(x,tick,2*rt)),1)
    s2=stats(b); s2['costx2_totR']=round(sum(r for _,r in daily(x,2*rt)),1)
    out['res'][p]={'plan3':s1,'daily_trade':s2}
    print(p,'plan3',{k:v for k,v in s1.items() if k!='years'},'daily',{k:v for k,v in s2.items() if k!='years'},flush=True)
out['missing']=miss
json.dump(out,open("research/result.json","w"),indent=1)
