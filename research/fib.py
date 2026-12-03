# Research only (not part of the page). Reel of 3 Dec 2026 (fx.gokhul "Fibonacci + Fair Value Gap", XAUUSD 15m):
# strong up leg -> Fib from bottom to top with levels 0.61 / 0.705 / 0.79 (golden zone) -> a fair value gap of the leg
# sits inside the zone -> when price comes back into it, a bullish candle = BUY. Targets -0.27 (and -1) extensions. Mirror for sells.
# Stops tested: (W) past the whole leg (100% level), (Z) just past the zone / candle low with 2R target, (P) page exits 1.5 ATR 2R.
import sys, json
import pandas as pd, numpy as np
from bt import stats
from bt2 import prep, run
from rb import get

def setups(h, minleg=3.0, look=30, wait=30):
    o,c,hh,ll,A=h.o.values,h.c.values,h.h.values,h.l.values,h.atr.values; n=len(h); S=[]
    ph=np.zeros(n,bool); pl=np.zeros(n,bool)
    for i in range(2,n-2):
        ph[i]=hh[i]>hh[i-2:i].max() and hh[i]>=hh[i+1:i+3].max(); pl[i]=ll[i]<ll[i-2:i].min() and ll[i]<=ll[i+1:i+3].min()
    for side in (1,-1):
        P=ph if side==1 else pl
        for p in range(look+2,n-3):
            if not P[p] or not A[p]>0: continue
            seg=range(p-look,p)
            q=min(seg,key=lambda x:ll[x]) if side==1 else max(seg,key=lambda x:hh[x])
            top=hh[p] if side==1 else ll[p]; bot=ll[q] if side==1 else hh[q]; leg=abs(top-bot)
            if leg<minleg*A[p] or p-q<3: continue
            lv=lambda r: top-side*r*leg
            z_in,z_out=lv(0.61),lv(0.79)                     # zone edges: z_in nearer the top
            zlo,zhi=min(z_in,z_out),max(z_in,z_out)
            gaps=[]
            for i in range(q+2,p+1):
                glo,ghi=(hh[i-2],ll[i]) if side==1 else (hh[i],ll[i-2])
                if glo<ghi and glo<zhi and ghi>zlo: gaps.append((glo,ghi))
            if not gaps: continue
            glo,ghi=gaps[-1]
            for j in range(p+3,min(n,p+3+wait)):                 # p confirmed at p+2
                if (hh[j]>top) if side==1 else (ll[j]<top): break
                if (c[j]<z_out) if side==1 else (c[j]>z_out): break
                touch=(ll[j]<=ghi and ll[j]<=zhi) if side==1 else (hh[j]>=glo and hh[j]>=zlo)
                if not touch: continue
                ok=(c[j]>o[j] and c[j]>=glo) if side==1 else (c[j]<o[j] and c[j]<=ghi)
                if ok:
                    S.append(dict(j=j,side=side,ent=c[j],leg_end=bot,top=top,leg=leg,
                                  zstop=(min(ll[j],zlo) if side==1 else max(hh[j],zhi)),
                                  t027=top+side*0.27*leg,t1=top+side*1.0*leg))
                break
    return S

def run_s(h, d, S, cfg):
    trades=[]; days=set(); A=h.atr.values
    for s in sorted(S,key=lambda x:x["j"]):
        j,side,ent=s["j"],s["side"],s["ent"]; ts=h.index[j]; day=ts.date()
        if day in days or ts.weekday()>=5 or not (7<=ts.hour+1<=17): continue
        D=pd.Timestamp(day); prev=d.loc[:D-pd.Timedelta(days=1)]
        if len(prev)<55: continue
        y=prev.iloc[-1]
        if cfg.get("trend") and not ((y.c>y.s20) if side==1 else (y.c<y.s20)): continue
        st=cfg["stop"]
        if st=="W": stp=s["leg_end"]-side*0.1*A[j]
        elif st=="Z": stp=s["zstop"]-side*0.2*A[j]
        else: stp=ent-side*1.5*A[j]
        risk=abs(ent-stp)
        if not risk>0 or (ent-stp)*side<=0: continue
        tg=cfg["tgt"]; tp=s["t027"] if tg=="027" else s["t1"] if tg=="1" else ent+side*tg*risk
        if (tp-ent)*side<=0: continue
        rr=abs(tp-ent)/risk; R=None; last=ent; days.add(day)
        for x in range(j+1,len(h)):
            t2=h.index[x]
            if t2.date()!=day or t2.hour+1>20: break
            b2=h.iloc[x]
            if (b2.l<=stp) if side==1 else (b2.h>=stp): R=-1.0; break
            if (b2.h>=tp) if side==1 else (b2.l<=tp): R=rr; break
            last=b2.c
        if R is None: R=(last-ent)*side/risk
        trades.append({"d":str(day),"R":R-0.40/risk,"usd_risk":round(risk,2),"rr":round(rr,2)})
    return trades

def section(h, d, split_mid=None):
    res={}; days=sorted({x for x in h.index.date if pd.Timestamp(x).weekday()<5})
    mid=split_mid or days[len(days)//2].isoformat(); res["_split"]=mid
    def put(name,tr):
        res[name]={"all":stats(tr),"h1":stats([t for t in tr if t["d"]<mid]),"h2":stats([t for t in tr if t["d"]>=mid]),
                   "avg_risk_usd":round(float(np.mean([t["usd_risk"] for t in tr])),2) if tr and "usd_risk" in tr[0] else None,
                   "avg_rr":round(float(np.mean([t["rr"] for t in tr])),2) if tr and "rr" in tr[0] else None}
    live={"setups":"ABC","ext":1.5}
    put("LIVE page plan (A/B/C, no-chasing)",run(h,d,live))
    S=setups(h); res["_setups"]=len(S)
    for st,sn in (("W","stop past whole leg"),("Z","stop past zone/candle"),("P","page stop 1.5 ATR")):
        for tg,tn in (("027","target -0.27 ext"),("1","target -1 ext"),(2,"target 2R")):
            put(f"Fib+FVG, {sn}, {tn}",run_s(h,d,S,{"stop":st,"tgt":tg}))
        put(f"Fib+FVG, {sn}, 2R + daily trend",run_s(h,d,S,{"stop":st,"tgt":2,"trend":1}))
    S2=setups(h,minleg=5.0); res["_setups_bigleg"]=len(S2)
    put("Fib+FVG big leg (>=5 ATR), stop past zone, 2R",run_s(h,d,S2,{"stop":"Z","tgt":2}))
    col=np.zeros(len(h),int)
    for s in S: col[s["j"]]=col[s["j"]] or s["side"]
    h["sP"]=col
    put("LIVE + Fib+FVG (page exits)",run(h,d,{**live,"setups":"ABCP"}))
    return res

if __name__=="__main__":
    out={"res":{}}
    h,d=prep(get("730d","1h")); out["1h_from"]=str(h.index[0]); out["1h_to"]=str(h.index[-1])
    out["res"]["1h"]=section(h,d,"2025-12-01")
    h15,_=prep(get("60d","15m")); out["15m_from"]=str(h15.index[0]); out["15m_to"]=str(h15.index[-1])
    out["res"]["15m"]=section(h15,d)
    json.dump(out,open("research/result.json","w"),indent=1)
    print(json.dumps(out,indent=1))
