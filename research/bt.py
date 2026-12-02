# Research only (not part of the page): tests the Gold Day Plan 3-setup combo and filter ideas on GC=F 1h, 730 days.
import sys, json, itertools
import pandas as pd, numpy as np, yfinance as yf

def load():
    h = yf.download("GC=F", period="730d", interval="1h", auto_adjust=False, progress=False)
    if isinstance(h.columns, pd.MultiIndex): h.columns = h.columns.get_level_values(0)
    h = h[["Open","High","Low","Close"]].dropna(); h.columns = ["o","h","l","c"]
    h.index = pd.to_datetime(h.index, utc=True)
    return h

def ema(s,n): return s.ewm(span=n, adjust=False).mean()
def atr(df,n=14):
    pc=df.c.shift(); tr=pd.concat([df.h-df.l,(df.h-pc).abs(),(df.l-pc).abs()],axis=1).max(axis=1)
    return tr.ewm(alpha=1/n, adjust=False).mean()
def rsi(s,n=14):
    d=s.diff(); u=d.clip(lower=0).ewm(alpha=1/n,adjust=False).mean(); v=(-d.clip(upper=0)).ewm(alpha=1/n,adjust=False).mean()
    return 100-100/(1+u/v)

def prep(h):
    h=h.copy(); h["atr"]=atr(h); h["e20"]=ema(h.c,20); h["e50"]=ema(h.c,50); h["rsi"]=rsi(h.c)
    r=lambda n,f: getattr(h.h.rolling(n),'max')() if f else h.l.rolling(n).min()
    h["tk"]=(r(9,1)+r(9,0))/2; h["kj"]=(r(26,1)+r(26,0))/2
    sa=((h.tk+h.kj)/2).shift(26); sb=((r(52,1)+r(52,0))/2).shift(26)
    h["ctop"]=np.maximum(sa,sb); h["cbot"]=np.minimum(sa,sb); h["c26"]=h.c.shift(26)
    h4=h[["o","h","l","c"]].resample("4h").agg({"o":"first","h":"max","l":"min","c":"last"}).dropna()
    t4=np.sign(ema(h4.c,20)-ema(h4.c,50)); t4.index=t4.index+pd.Timedelta(hours=4)   # known only after the 4h bar closes
    h["t4"]=t4.reindex(h.index, method="ffill")
    d=h[["o","h","l","c"]].groupby(h.index.date).agg({"o":"first","h":"max","l":"min","c":"last"})
    d.index=pd.to_datetime(d.index); d["s20"]=d.c.rolling(20).mean(); d["s50"]=d.c.rolling(50).mean()
    return h,d

def run(h,d,cfg):
    trades=[]
    for day in sorted(set(h.index.date)):
        D=pd.Timestamp(day)
        if D.weekday()>=5: continue
        if D.weekday()==4 and day.day<=7: continue          # NFP Friday
        if cfg.get("skip_mon") and D.weekday()==0: continue
        prev=d.loc[:D-pd.Timedelta(days=1)]
        if len(prev)<55: continue
        y=prev.iloc[-1]; bars=h[h.index.date==day]; pre=bars[bars.index.hour<7]
        if len(pre)==0 or not pre.atr.iloc[-1]>0: continue
        A=pre.atr.iloc[-1]; sig=None
        for ts,b in bars.iterrows():
            ch=ts.hour+1
            if ch<7 or ch>cfg.get("last_hour",17): continue
            p=h.iloc[h.index.get_loc(ts)-1]; c=[]
            if "A" in cfg["setups"] and (y.h-y.l)<=6*A:
                if y.c>y.s20 and b.c>y.h and p.c<=y.h: c.append(1)
                if y.c<y.s20 and b.c<y.l and p.c>=y.l: c.append(-1)
            if "B" in cfg["setups"] and not np.isnan(b.ctop):
                if p.tk<=p.kj and b.tk>b.kj and b.c>b.ctop and b.c>b.c26: c.append(1)
                if p.tk>=p.kj and b.tk<b.kj and b.c<b.cbot and b.c<b.c26: c.append(-1)
            if "C" in cfg["setups"]:
                if y.c>y.s20>y.s50 and b.e20>b.e50 and p.c<p.e20 and b.c>b.e20: c.append(1)
                if y.c<y.s20<y.s50 and b.e20<b.e50 and p.c>p.e20 and b.c<b.e20: c.append(-1)
            for dr in c:
                if cfg.get("t4") and b.t4!=dr: continue
                if cfg.get("daily_agree") and not ((y.c>y.s20) if dr==1 else (y.c<y.s20)): continue
                if cfg.get("rsi_cap") and ((dr==1 and b.rsi>70) or (dr==-1 and b.rsi<30)): continue
                if cfg.get("ext") and abs(b.c-b.e20)>cfg["ext"]*A: continue
                sig=(ts,dr,b.c); break
            if sig: break
        if not sig: continue
        ts,dr,e=sig; st=1.5*A; tgt=cfg.get("tgt",2.0); be=cfg.get("be")
        sl=e-dr*st; tp=e+dr*tgt*st; R=None; last=e
        for t2,b2 in bars[bars.index>ts].iterrows():
            if t2.hour+1>20: break
            if (b2.l<=sl) if dr==1 else (b2.h>=sl): R=(sl-e)*dr/st; break
            if (b2.h>=tp) if dr==1 else (b2.l<=tp): R=tgt; break
            if be and sl!=e and ((b2.h>=e+dr*be*st) if dr==1 else (b2.l<=e+dr*be*st)): sl=e
            last=b2.c
        if R is None: R=(last-e)*dr/st
        trades.append({"d":str(day),"R":R-0.40/st})
    return trades

def stats(tr):
    if not tr: return {"n":0}
    R=np.array([t["R"] for t in tr]); eq=np.cumsum(R)
    return {"n":len(R),"win":round(float((R>0).mean()*100),1),"avgR":round(float(R.mean()),3),"totR":round(float(R.sum()),1),"dd":round(float(np.max(np.maximum.accumulate(eq)-eq)),1)}

if __name__=="__main__":
    h,d=prep(load()); split="2025-12-01"
    global_split=split
    ideas={"base":{},"target 1.5R":{"tgt":1.5},"target 2.5R":{"tgt":2.5},"breakeven at +1R":{"be":1.0},
     "4h trend agrees":{"t4":True},"daily trend agrees":{"daily_agree":True},"RSI not stretched":{"rsi_cap":True},
     "near EMA20 (<1.5 ATR)":{"ext":1.5},"no entry after 18:00 Saudi":{"last_hour":15},"skip Mondays":{"skip_mon":True},
     "only A + C":{"setups":"AC"}}
    out={"bars":len(h),"from":str(h.index[0]),"to":str(h.index[-1]),"split":split,"res":{}}
    def go(name,cfg):
        tr=run(h,d,{"setups":"ABC",**cfg})
        out["res"][name]={"all":stats(tr),"is":stats([t for t in tr if t["d"]<split]),"oos":stats([t for t in tr if t["d"]>=split])}
    for k,v in ideas.items(): go(k,v)
    if len(sys.argv)>1 and sys.argv[1]=="sweep":
        out["res"]={}
        for x in [0.75,1.0,1.25,1.5,1.75,2.0,2.5,3.0]:
            go(f"ext {x}",{"ext":x})
            for setups in ["A","B","C"]: go(f"ext {x} only {setups}",{"ext":x,"setups":setups})
        for setups in ["A","B","C"]: go(f"base only {setups}",{"setups":setups})
        for sp in ["2025-06-01","2026-03-01"]:
            split=sp; go(f"base split {sp}",{}); go(f"ext 1.5 split {sp}",{"ext":1.5})
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    ks=[k for k in ideas if k!="base"]
    for a,b in itertools.combinations(ks,2):
        if a.startswith("target") and b.startswith("target"): continue
        go(a+" + "+b,{**ideas[a],**ideas[b]})
    json.dump(out,open("research/result.json","w"),indent=1)
    for k,v in out["res"].items(): print(k,v)
