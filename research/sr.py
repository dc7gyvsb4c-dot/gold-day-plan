# Research only (not part of the page). Reel of 3 Dec 2026 (fx.gokhul "Support & Resistance", XAUUSD 15m), 3 setups:
#  1 Breakout retest: close breaks a level, wait for price to come back to it, enter on a rejection candle that closes back on the breakout side.
#  2 Reversal: price touches a level, rejection candle closes back, NEXT candle closes beyond the rejection candle -> enter; stop just past the level.
#  3 Fakeout trap: breakout fails (closes back through the level), then a 2nd breakout -> enter; stop past the low/high of the fall.
# Levels tested two ways: (Y) yesterday's high/low, (M) multi-touch swing levels (2+ swing points within 0.25 ATR in the last 60 bars).
# Same session/cost rules as the other research: fills 07-17 UTC, flat 20:00 UTC, $0.40 cost, 1 trade per day per variant.
import sys, json
import pandas as pd, numpy as np
from bt import stats
from bt2 import prep, run
from rb import get

def levels(h, d, kind):
    n=len(h); hh,ll,A=h.h.values,h.l.values,h.atr.values; out=[()]*n
    if kind=="Y":
        dd=d.copy(); dd["yh"]=dd.h.shift(1); dd["yl"]=dd.l.shift(1)
        key=pd.to_datetime(pd.Series(h.index.date,index=h.index))
        yh=dd.yh.reindex(key.values).values; yl=dd.yl.reindex(key.values).values
        return [tuple(x for x in (yh[i],yl[i]) if not np.isnan(x)) for i in range(n)]
    ph=np.zeros(n,bool); pl=np.zeros(n,bool)
    for i in range(2,n-2):
        ph[i]=hh[i]>=hh[i-2:i].max() and hh[i]>=hh[i+1:i+3].max(); pl[i]=ll[i]<=ll[i-2:i].min() and ll[i]<=ll[i+1:i+3].min()
    for i in range(63,n):
        v=[hh[p] for p in range(i-60,i-2) if ph[p]]+[ll[p] for p in range(i-60,i-2) if pl[p]]   # pivot p known at p+2 < i
        if not v or not A[i-1]>0: continue
        v=np.sort(v); tol=0.25*A[i-1]; lv=[]; g=[v[0]]
        for x in v[1:]:
            if x-g[-1]<=tol: g.append(x)
            else:
                if len(g)>=2: lv.append(float(np.mean(g)))
                g=[x]
        if len(g)>=2: lv.append(float(np.mean(g)))
        out[i]=tuple(lv)
    return out

def signals(h, LV, setup, wait=12):
    """list of (j, side, entry, stop) known at the close of bar j"""
    o,c,hh,ll,A=h.o.values,h.c.values,h.h.values,h.l.values,h.atr.values; n=len(h); S=[]
    for i in range(65,n-1):
        L=LV[i]
        if not L or not A[i]>0: continue
        a=A[i]
        for side in (1,-1):
            if setup in (1,3):
                br=[x for x in L if ((c[i-1]<=x<c[i]) if side==1 else (c[i]<x<=c[i-1]))]
                if not br: continue
                lv=max(br) if side==1 else min(br)
                if setup==1:     # retest + rejection candle
                    for j in range(i+1,min(n,i+1+wait)):
                        if (c[j]<lv-0.5*a) if side==1 else (c[j]>lv+0.5*a): break
                        touch=(ll[j]<=lv+0.1*a) if side==1 else (hh[j]>=lv-0.1*a)
                        if touch:
                            rej=(c[j]>lv and c[j]>o[j]) if side==1 else (c[j]<lv and c[j]<o[j])
                            if rej:
                                stp=(min(ll[j],lv)-0.2*a) if side==1 else (max(hh[j],lv)+0.2*a)
                                S.append((j,side,c[j],stp))
                            break
                else:            # fakeout: closes back through, then a 2nd breakout
                    f=next((j for j in range(i+1,min(n,i+1+wait)) if ((c[j]<lv) if side==1 else (c[j]>lv))),None)
                    if f is None: continue
                    for j in range(f+1,min(n,f+1+2*wait)):
                        if (c[j]>lv and c[j-1]<=lv) if side==1 else (c[j]<lv and c[j-1]>=lv):
                            ext=ll[i:j+1].min() if side==1 else hh[i:j+1].max()
                            S.append((j,side,c[j],ext-side*0.2*a)); break
            else:                # reversal: candle k pokes the level and closes back (rejection), j=k+1 closes past k's low/high
                k=i; j=i+1
                hit=[x for x in L if (hh[k]>=x-0.1*a and c[k]<x and c[k-1]<x) ] if side==-1 else [x for x in L if (ll[k]<=x+0.1*a and c[k]>x and c[k-1]>x)]
                if not hit: continue
                lv=min(hit) if side==-1 else max(hit)
                rg=hh[k]-ll[k]
                if side==-1: rej=rg>0 and (hh[k]-max(o[k],c[k]))>=0.4*rg
                else:        rej=rg>0 and (min(o[k],c[k])-ll[k])>=0.4*rg
                if not rej: continue
                if (c[j]<ll[k]) if side==-1 else (c[j]>hh[k]):
                    stp=(max(hh[k],lv)+0.2*a) if side==-1 else (min(ll[k],lv)-0.2*a)
                    S.append((j,side,c[j],stp))
    return S

def run_sig(h, d, S, cfg):
    trades=[]; days=set(); tgt=cfg.get("tgt",2)
    for j,side,ent,stp in sorted(S):
        ts=h.index[j]; day=ts.date()
        if day in days or ts.weekday()>=5 or not (7<=ts.hour+1<=17): continue
        D=pd.Timestamp(day); prev=d.loc[:D-pd.Timedelta(days=1)]
        if len(prev)<55: continue
        y=prev.iloc[-1]
        if cfg.get("trend") and not ((y.c>y.s20) if side==1 else (y.c<y.s20)): continue
        if cfg.get("page"): stp=ent-side*1.5*h.atr.iloc[j]
        risk=abs(ent-stp)
        if not risk>0: continue
        if cfg.get("maxrisk") and risk>cfg["maxrisk"]*h.atr.iloc[j]: continue
        tp=ent+side*tgt*risk; R=None; last=ent; days.add(day)
        for x in range(j+1,len(h)):
            t2=h.index[x]
            if t2.date()!=day or t2.hour+1>20: break
            b2=h.iloc[x]
            if (b2.l<=stp) if side==1 else (b2.h>=stp): R=-1.0; break
            if (b2.h>=tp) if side==1 else (b2.l<=tp): R=float(tgt); break
            last=b2.c
        if R is None: R=(last-ent)*side/risk
        trades.append({"d":str(day),"R":R-0.40/risk,"usd_risk":round(risk,2)})
    return trades

NAMES={1:"Breakout retest",2:"Reversal at level",3:"Fakeout trap 2nd breakout"}
COL={1:"sD",2:"sH",3:"sI"}; LET={1:"D",2:"H",3:"I"}

def section(h, d, split_mid=None):
    res={}; days=sorted({x for x in h.index.date if pd.Timestamp(x).weekday()<5})
    mid=split_mid or days[len(days)//2].isoformat(); res["_split"]=mid
    def put(name,tr):
        res[name]={"all":stats(tr),"h1":stats([t for t in tr if t["d"]<mid]),"h2":stats([t for t in tr if t["d"]>=mid]),
                   "avg_risk_usd":round(float(np.mean([t["usd_risk"] for t in tr])),2) if tr and "usd_risk" in tr[0] else None}
    live={"setups":"ABC","ext":1.5}
    put("LIVE page plan (A/B/C, no-chasing)",run(h,d,live))
    for kind,kn in (("Y","yesterday high/low"),("M","multi-touch swing levels")):
        LV=levels(h,d,kind)
        for s in (1,2,3):
            S=signals(h,LV,s); res[f"_{kind}{s}_signals"]=len(S); nm=f"{NAMES[s]} [{kn}]"
            put(nm+" as in reel, 2R",run_sig(h,d,S,{"tgt":2}))
            put(nm+" 2R + daily trend",run_sig(h,d,S,{"tgt":2,"trend":1}))
            put(nm+" page exits (1.5 ATR, 2R)",run_sig(h,d,S,{"page":1}))
            col=np.zeros(len(h),int)
            for j,side,_,_ in S: col[j]=col[j] or side
            h[COL[s]]=col
            put("LIVE + "+nm,run(h,d,{**live,"setups":"ABC"+LET[s]}))
    return res

if __name__=="__main__":
    out={"res":{}}
    h,d=prep(get("730d","1h")); out["1h_from"]=str(h.index[0]); out["1h_to"]=str(h.index[-1])
    out["res"]["1h"]=section(h,d,"2025-12-01")
    h15,_=prep(get("60d","15m")); out["15m_from"]=str(h15.index[0]); out["15m_to"]=str(h15.index[-1])
    out["res"]["15m"]=section(h15,d)
    json.dump(out,open("research/result.json","w"),indent=1)
    print(json.dumps(out,indent=1))
