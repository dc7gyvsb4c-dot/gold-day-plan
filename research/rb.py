# Research only (not part of the page). Reel of 3 Dec 2026 (Forex-Saga "Rejection Block"):
# after a down move, a candle sweeps sell-side liquidity with a long lower wick while its body stays above the old low.
# The wick (body bottom -> wick low) is the rejection block. Price moves away, later comes back into the wick;
# the entry is a limit order at the wick's 50% level, stop just past the wick end. Mirror for sells.
# Fixed rules tested on GC=F 1h (730 days) and 15m (60 days), same session/cost rules as the page research.
import sys, json
import pandas as pd, numpy as np, yfinance as yf
from bt import stats
from bt2 import prep, run

def get(period, iv):
    h = yf.download("GC=F", period=period, interval=iv, auto_adjust=False, progress=False)
    if isinstance(h.columns, pd.MultiIndex): h.columns = h.columns.get_level_values(0)
    h = h[["Open","High","Low","Close","Volume"]].dropna(); h.columns = ["o","h","l","c","v"]
    h.index = pd.to_datetime(h.index, utc=True)
    return h

def blocks(h, look=10, wick=0.5, wick_atr=0.5, disp=6, wait=24):
    """list of (side, k, fill_bar_j, zone_edge, mid, wick_end) - known only from data up to bar j"""
    o,c,hh,ll,A=h.o.values,h.c.values,h.h.values,h.l.values,h.atr.values; n=len(h); out=[]
    for k in range(look+1,n-2):
        rg=hh[k]-ll[k]
        if not rg>0 or not A[k]>0: continue
        bl,bh=min(o[k],c[k]),max(o[k],c[k]); lw=bl-ll[k]; uw=hh[k]-bh
        plo=ll[k-look:k].min(); phi=hh[k-look:k].max()
        for side in (1,-1):
            if side==1: ok=lw>=wick*rg and lw>=wick_atr*A[k] and ll[k]<plo and bl>plo
            else:       ok=uw>=wick*rg and uw>=wick_atr*A[k] and hh[k]>phi and bh<phi
            if not ok: continue
            edge=bl if side==1 else bh; end=ll[k] if side==1 else hh[k]; mid=(edge+end)/2
            m=next((x for x in range(k+1,min(n,k+1+disp)) if ((c[x]>hh[k]) if side==1 else (c[x]<ll[k]))),None)
            if m is None: continue
            for j in range(m+1,min(n,m+1+wait)):
                if (ll[j]<=edge) if side==1 else (hh[j]>=edge):
                    out.append((side,k,j,edge,mid,end)); break
    return out

def run_rb(h, d, B, cfg):
    trades=[]; days=set(); tgt=cfg.get("tgt",2); at=cfg.get("at","mid")
    for side,k,j,edge,mid,end in sorted(B,key=lambda x:x[2]):
        A=h.atr.iloc[k]
        # the price must actually reach the entry level (mid or edge); find the first bar that does, from j on
        ent=mid if at=="mid" else edge; fj=None
        for x in range(j,min(len(h),j+24)):
            if (h.l.iloc[x]<=ent) if side==1 else (h.h.iloc[x]>=ent): fj=x; break
            if (h.l.iloc[x]<end) if side==1 else (h.h.iloc[x]>end): break
        if fj is None: continue
        ts=h.index[fj]; day=ts.date()
        if day in days or ts.weekday()>=5 or not (7<=ts.hour+1<=cfg.get("end",17)): continue
        D=pd.Timestamp(day); prev=d.loc[:D-pd.Timedelta(days=1)]
        if len(prev)<55: continue
        y=prev.iloc[-1]
        if cfg.get("trend") and not ((y.c>y.s20) if side==1 else (y.c<y.s20)): continue
        stp=end-side*cfg.get("buf",0.1)*A; risk=abs(ent-stp)
        if not risk>0 or risk<cfg.get("minrisk",0)*A: continue
        tp=ent+side*tgt*risk; R=None; last=ent; days.add(day)
        for x in range(fj,len(h)):
            t2=h.index[x]
            if t2.date()!=day or t2.hour+1>20: break
            b2=h.iloc[x]
            if (b2.l<=stp) if side==1 else (b2.h>=stp): R=-1.0; break        # same-bar stop counts first (worst case)
            if x>fj and ((b2.h>=tp) if side==1 else (b2.l<=tp)): R=float(tgt); break
            last=b2.c
        if R is None: R=(last-ent)*side/risk
        trades.append({"d":str(day),"R":R-0.40/risk,"usd_risk":round(risk,2)})
    return trades

def page_signal(h, B):
    """page-style version: the bar that comes back to the wick's 50% and CLOSES back out of it (+1 buy / -1 sell)"""
    s=np.zeros(len(h),int)
    for side,k,j,edge,mid,end in B:
        for x in range(j,min(len(h),j+24)):
            if (h.l.iloc[x]<end) if side==1 else (h.h.iloc[x]>end): break
            if (h.l.iloc[x]<=mid) if side==1 else (h.h.iloc[x]>=mid):
                if (h.c.iloc[x]>mid) if side==1 else (h.c.iloc[x]<mid): s[x]=s[x] or side
                break
    return s

def section(h, d, split_mid=None):
    res={}; days=sorted({x for x in h.index.date if pd.Timestamp(x).weekday()<5})
    mid=split_mid or days[len(days)//2].isoformat()
    def put(name,tr):
        R=[t["R"] for t in tr]
        res[name]={"all":stats(tr),"h1":stats([t for t in tr if t["d"]<mid]),"h2":stats([t for t in tr if t["d"]>=mid]),
                   "avg_risk_usd":round(float(np.mean([t.get("usd_risk",0) for t in tr])),2) if tr and "usd_risk" in tr[0] else None}
    B=blocks(h); res["_blocks_found"]=len(B); res["_split"]=mid
    for tg in (2,3):
        put(f"RB as in reel: limit at wick 50%, stop past wick, {tg}R",run_rb(h,d,B,{"tgt":tg}))
        put(f"RB limit at wick 50%, {tg}R, with daily trend",run_rb(h,d,B,{"tgt":tg,"trend":1}))
        put(f"RB limit at body edge, {tg}R",run_rb(h,d,B,{"tgt":tg,"at":"edge"}))
        put(f"RB limit at wick 50%, {tg}R, min risk 0.5 ATR",run_rb(h,d,B,{"tgt":tg,"minrisk":0.5}))
    B0=blocks(h,wick=0,wick_atr=0); res["_control_blocks_found"]=len(B0)
    put("CONTROL: same sweep + 50% entry but NO long-wick rule, 2R",run_rb(h,d,B0,{"tgt":2}))
    B2=blocks(h,look=20,wick=0.6,wick_atr=0.8)
    res["_strict_blocks_found"]=len(B2)
    put("RB strict (20-bar sweep, wick 60%, wick >=0.8 ATR), 50%, 2R",run_rb(h,d,B2,{"tgt":2}))
    put("RB strict, 50%, 2R, daily trend",run_rb(h,d,B2,{"tgt":2,"trend":1}))
    h["sL"]=page_signal(h,B)
    live={"setups":"ABC","ext":1.5}
    put("LIVE page plan (A/B/C, no-chasing)",run(h,d,live))
    put("LIVE + rejection block setup",run(h,d,{**live,"setups":"ABCL"}))
    put("ALONE rejection block via page exits (1.5 ATR stop, 2R)",run(h,d,{"setups":"L"}))
    return res

if __name__=="__main__":
    out={"res":{}}
    h,d=prep(get("730d","1h")); out["1h_from"]=str(h.index[0]); out["1h_to"]=str(h.index[-1])
    out["res"]["1h"]=section(h,d,"2025-12-01")
    h15=get("60d","15m"); h15,_=prep(h15); out["15m_from"]=str(h15.index[0]); out["15m_to"]=str(h15.index[-1])
    out["res"]["15m"]=section(h15,d)
    json.dump(out,open("research/result.json","w"),indent=1)
    print(json.dumps(out,indent=1))
