# Research only (not part of the page). Reel of 3 Dec 2026 (fx.gokhul "4 ICT entry models", XAUUSD).
# Common context for all 4: liquidity sweep of an old swing low (high), then market structure shift (close beyond the
# last swing high (low)). Then the entry zone:
#  1 FVG:      first fair value gap of the up move, limit at its 50%
#  2 IFVG:     a gap made on the way DOWN that price then closes back through (inversion); enter when price retests its top
#  3 OB:       last down candle before the up move (order block), limit at its 50% level
#  4 Breaker:  the swing-high candle that got broken (failed order block), enter when price retests it with a rejection
# Stop just past the sweep extreme, 2R (also 3R). Same session/cost rules as the other research, 1 trade per day.
import sys, json
import pandas as pd, numpy as np
from bt import stats
from bt2 import prep, run
from rb import get

def events(h):
    """(side, a = broken swing, m = MSS bar, s = sweep extreme bar, ext)"""
    c,hh,ll=h.c.values,h.h.values,h.l.values; n=len(h); ev=[]
    ph=np.zeros(n,bool); pl=np.zeros(n,bool)
    for i in range(2,n-2):
        ph[i]=hh[i]>hh[i-2:i].max() and hh[i]>=hh[i+1:i+3].max(); pl[i]=ll[i]<ll[i-2:i].min() and ll[i]<=ll[i+1:i+3].min()
    for side in (1,-1):
        P,Q=(ph,pl) if side==1 else (pl,ph)
        for m in range(62,n-1):
            a=next((x for x in range(m-3,m-31,-1) if P[x]),None)       # swing confirmed 2 bars later, so a<=m-3
            if a is None: continue
            lvl=hh[a] if side==1 else ll[a]
            if not ((c[m]>lvl and c[m-1]<=lvl) if side==1 else (c[m]<lvl and c[m-1]>=lvl)): continue
            seg=range(a+1,m); s=min(seg,key=lambda x:ll[x]) if side==1 else max(seg,key=lambda x:hh[x])
            ext=ll[s] if side==1 else hh[s]
            q=next((x for x in range(a-1,m-60,-1) if Q[x]),None)
            if q is None or not ((ll[q]>ext) if side==1 else (hh[q]<ext)): continue   # old low swept
            ev.append((side,a,m,s,ext))
    return ev

def zones(h, ev, model):
    """(side, ready_bar, zone_lo, zone_hi, entry, ext, mode) ; mode 'limit' fills at entry, 'close' needs a close back out"""
    o,c,hh,ll=h.o.values,h.c.values,h.h.values,h.l.values; n=len(h); Z=[]
    for side,a,m,s,ext in ev:
        if model==1:     # bullish FVG between the sweep low and the MSS: ll[i] > hh[i-2]
            for i in range(s+2,min(n,m+2)):
                lo,hi=(hh[i-2],ll[i]) if side==1 else (hh[i],ll[i-2])
                if lo<hi: Z.append((side,max(i,m),lo,hi,(lo+hi)/2,ext,"limit")); break
        elif model==2:   # bearish FVG made on the way down (a..s), closed through at/after the MSS
            for i in range(s,a+1,-1):
                lo,hi=(hh[i],ll[i-2]) if side==1 else (hh[i-2],ll[i])
                if lo<hi and ((c[m]>hi) if side==1 else (c[m]<lo)):
                    e=hi if side==1 else lo; Z.append((side,m,lo,hi,e,ext,"close")); break
        elif model==3:   # last opposite candle at or before the sweep extreme
            k=next((x for x in range(s,max(a,s-6),-1) if ((c[x]<o[x]) if side==1 else (c[x]>o[x]))),None)
            if k is None: continue
            lo,hi=ll[k],hh[k]; Z.append((side,m,lo,hi,(lo+hi)/2,ext,"limit"))
        else:            # breaker: the broken swing candle a
            lo,hi=ll[a],hh[a]; e=hi if side==1 else lo; Z.append((side,m,lo,hi,e,ext,"close"))
    return Z

def fills(h, Z, wait=12):
    """(j, side, entry, stop) ; entry known at bar j (limit touched, or close back out of the zone)"""
    c,hh,ll,A=h.c.values,h.h.values,h.l.values,h.atr.values; n=len(h); F=[]
    for side,r,lo,hi,e,ext,mode in Z:
        for j in range(r+1,min(n,r+1+wait)):
            if (ll[j]<ext) if side==1 else (hh[j]>ext): break
            if (ll[j]<=e) if side==1 else (hh[j]>=e):
                if mode=="limit": F.append((j,side,e,ext-side*0.1*A[j],"limit"))
                elif (c[j]>e) if side==1 else (c[j]<e): F.append((j,side,c[j],ext-side*0.1*A[j],"close"))
                break
    return F

def run_f(h, d, F, cfg):
    trades=[]; days=set(); tgt=cfg.get("tgt",2)
    for j,side,ent,stp,mode in sorted(F):
        ts=h.index[j]; day=ts.date()
        if day in days or ts.weekday()>=5 or not (7<=ts.hour+1<=17): continue
        D=pd.Timestamp(day); prev=d.loc[:D-pd.Timedelta(days=1)]
        if len(prev)<55: continue
        y=prev.iloc[-1]
        if cfg.get("trend") and not ((y.c>y.s20) if side==1 else (y.c<y.s20)): continue
        risk=abs(ent-stp)
        if not risk>0: continue
        tp=ent+side*tgt*risk; R=None; last=ent; days.add(day)
        start=j if mode=="limit" else j+1
        for x in range(start,len(h)):
            t2=h.index[x]
            if t2.date()!=day or t2.hour+1>20: break
            b2=h.iloc[x]
            if (b2.l<=stp) if side==1 else (b2.h>=stp): R=-1.0; break
            if x>j and ((b2.h>=tp) if side==1 else (b2.l<=tp)): R=float(tgt); break
            last=b2.c
        if R is None: R=(last-ent)*side/risk
        trades.append({"d":str(day),"R":R-0.40/risk,"usd_risk":round(risk,2)})
    return trades

NAMES={1:"FVG 50%",2:"Inversion FVG retest",3:"Order block 50%",4:"Breaker retest + rejection"}

def section(h, d, split_mid=None):
    res={}; days=sorted({x for x in h.index.date if pd.Timestamp(x).weekday()<5})
    mid=split_mid or days[len(days)//2].isoformat(); res["_split"]=mid
    def put(name,tr):
        res[name]={"all":stats(tr),"h1":stats([t for t in tr if t["d"]<mid]),"h2":stats([t for t in tr if t["d"]>=mid]),
                   "avg_risk_usd":round(float(np.mean([t["usd_risk"] for t in tr])),2) if tr and "usd_risk" in tr[0] else None}
    live={"setups":"ABC","ext":1.5}
    put("LIVE page plan (A/B/C, no-chasing)",run(h,d,live))
    ev=events(h); res["_sweep_mss_events"]=len(ev)
    allF=[]
    for mdl in (1,2,3,4):
        F=fills(h,zones(h,ev,mdl)); res[f"_{mdl}_fills"]=len(F); allF+=F; nm=NAMES[mdl]
        put(nm+", 2R",run_f(h,d,F,{"tgt":2}))
        put(nm+", 3R",run_f(h,d,F,{"tgt":3}))
        put(nm+", 2R + daily trend",run_f(h,d,F,{"tgt":2,"trend":1}))
        col=np.zeros(len(h),int)
        for j,side,ent,stp,mode in F:
            if (h.c.iloc[j]>ent) if side==1 else (h.c.iloc[j]<ent): col[j]=col[j] or side   # page enters at a close that held the zone
        h["s"+str(mdl)]=col
        put("LIVE + "+nm,run(h,d,{**live,"setups":"ABC"+str(mdl)}))
    put("ANY of the 4 models, 2R",run_f(h,d,allF,{"tgt":2}))
    put("ANY of the 4 models, 2R + daily trend",run_f(h,d,allF,{"tgt":2,"trend":1}))
    return res

def combo(h, d):
    """the page plan and a separate limit-order model running side by side (up to 1 trade each per day)"""
    res={}; live=run(h,d,{"setups":"ABC","ext":1.5}); ev=events(h)
    F1=fills(h,zones(h,ev,1)); F3=fills(h,zones(h,ev,3))
    C={"OB 50% 2R":run_f(h,d,F3,{"tgt":2}),"OB 50% 2R + trend":run_f(h,d,F3,{"tgt":2,"trend":1}),
       "FVG 50% 2R":run_f(h,d,F1,{"tgt":2}),"FVG 50% 2R + trend":run_f(h,d,F1,{"tgt":2,"trend":1})}
    def yr(tr): return {y:stats([t for t in tr if t["d"][:4]==y]) for y in ("2024","2025","2026")}
    res["LIVE alone"]={"all":stats(live),"years":yr(live)}
    for k,tr in C.items():
        both=sorted(live+tr,key=lambda t:t["d"])
        res[k+" alone"]={"all":stats(tr),"years":yr(tr)}
        res["LIVE + "+k+" side by side"]={"all":stats(both),"years":yr(both),"same_day_both":len({t["d"] for t in live}&{t["d"] for t in tr})}
    return res

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="combo":
        h,d=prep(get("730d","1h")); out={"from":str(h.index[0]),"to":str(h.index[-1]),"res":combo(h,d)}
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    out={"res":{}}
    h,d=prep(get("730d","1h")); out["1h_from"]=str(h.index[0]); out["1h_to"]=str(h.index[-1])
    out["res"]["1h"]=section(h,d,"2025-12-01")
    h15,_=prep(get("60d","15m")); out["15m_from"]=str(h15.index[0]); out["15m_to"]=str(h15.index[-1])
    out["res"]["15m"]=section(h15,d)
    json.dump(out,open("research/result.json","w"),indent=1)
    print(json.dumps(out,indent=1))
