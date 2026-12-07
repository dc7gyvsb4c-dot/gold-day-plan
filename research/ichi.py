# Research only (7 Dec 2026): does Ichimoku (seen on chart.openkrill.app) help Plan 1 or Plan 2, or work alone?
# 14y Dukascopy XAU/USD 1h. Ichimoku = 9/26/52, cloud spans shifted 26 bars (value at bar i uses data up to i-26 only).
# Filters use the state at the signal bar close (Plan 1) or at the last closed bar before the limit fill (Plan 2).
import sys, json, subprocess, os
import pandas as pd, numpy as np
from bt2 import prep, run
import long

def st(tr, cost):
    if not tr: return {"n":0}
    R=np.array([t["R"]-(cost-0.40)/t["st"] for t in tr]); eq=np.cumsum(R)
    return {"n":len(R),"win":round(float((R>0).mean()*100),1),"totR":round(float(R.sum()),1),"dd":round(float(np.max(np.maximum.accumulate(eq)-eq)),1)}
def full(tr):
    o={}
    for cost in (0.40,0.80):
        k=f"${cost:.2f}"; yrs=sorted({t["d"][:4] for t in tr})
        Y={y:st([t for t in tr if t["d"][:4]==y],cost).get("totR",0) for y in yrs}
        o[k]={"all":st(tr,cost),"2012-18":st([t for t in tr if t["d"]<"2019"],cost),"2019-26":st([t for t in tr if t["d"]>="2019"],cost),
              "losing_years":sum(1 for v in Y.values() if v<0),"years":Y}
    return o

h=long.load(); os.makedirs("research/out",exist_ok=True)
h[["o","h","l","c","v"]].to_csv("research/out/xauusd_h1.csv.gz",compression="gzip")
h,d=prep(h); res={"bars":len(h),"from":str(h.index[0]),"to":str(h.index[-1])}
# Plan 1 (A+B+C, no chasing 1.5 ATR) with Ichimoku filters
for ic in [None,"cloud","tk","both","notin","future"]:
    res[f"Plan1 ichi={ic}"]=full(run(h,d,{"setups":"ABC","ext":1.5,"ichi":ic}))
# Ichimoku alone (page exits: stop 1.5 ATR, 2R, flat 20:00 UTC, 1 trade/day)
for nm,cfg in {"alone TK cross (B)":{"setups":"B"},"alone TK cross (B) no-chase":{"setups":"B","ext":1.5},
               "alone kumo breakout":{"setups":"k"},"alone kumo breakout no-chase":{"setups":"k","ext":1.5},
               "alone B+kumo no-chase":{"setups":"Bk","ext":1.5}}.items():
    res[nm]=full(run(h,d,cfg))
# Plan 2: the page's own obScan on these bars, then Ichimoku filters
b=[{"t":int(t.value//10**6),"o":r.o,"h":r.h,"l":r.l,"c":r.c} for t,r in h[["o","h","l","c"]].iterrows()]
json.dump(b,open("/tmp/b.json","w")); subprocess.run(["node","research/obnode.js","index.html","/tmp/b.json","/tmp/ob.json"],check=True)
ob=json.load(open("/tmp/ob.json")); pos={int(t.value//10**6):k for k,t in enumerate(h.index)}
C,TOP,BOT,TK,KJ,FA,FB=(h[x].values for x in ["c","ctop","cbot","tk","kj","fsa","fsb"])
base=[]
for t in ob:
    j=pos[t["t"]]-1; dr=1 if t["side"]=="BUY" else -1; risk=abs(t["entry"]-t["sl"])
    base.append({"d":str(pd.Timestamp(t["t"],unit="ms").date()),"R":t["r"]-0.40/risk,"st":risk,"dr":dr,"j":j})
def keep(t,ic):
    j,dr=t["j"],t["dr"]
    if np.isnan(TOP[j]): return False
    return {"cloud":(C[j]>TOP[j]) if dr==1 else (C[j]<BOT[j]),"tk":(TK[j]-KJ[j])*dr>0,
            "both":((C[j]>TOP[j]) if dr==1 else (C[j]<BOT[j])) and (TK[j]-KJ[j])*dr>0,
            "notin":not (BOT[j]<=C[j]<=TOP[j]),"future":(FA[j]-FB[j])*dr>0,
            "against_cloud":(C[j]<BOT[j]) if dr==1 else (C[j]>TOP[j])}[ic]
res["Plan2 ichi=None"]=full(base)
for ic in ["cloud","tk","both","notin","future","against_cloud"]:
    res[f"Plan2 ichi={ic}"]=full([t for t in base if keep(t,ic)])
json.dump(res,open("research/result.json","w"),indent=1)
for k,v in res.items():
    if isinstance(v,dict): print(k, v["$0.40"]["all"], "| 0.80:", v["$0.80"]["all"]["totR"], "| halves", v["$0.40"]["2012-18"].get("totR"), v["$0.40"]["2019-26"].get("totR"), "| losing yrs", v["$0.40"]["losing_years"])
