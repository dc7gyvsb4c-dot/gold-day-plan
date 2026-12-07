# Research only (not part of the page): turns popular strategies into fixed rules and tests them on GC=F 1h
# against the live Gold Day Plan combo (A breakout / B Ichimoku / C EMA pullback + no-chasing 1.5 ATR).
# Exits are the same for everything: stop 1.5 x 1h ATR (measured before 07:00 UTC), target 2R, flat 20:00 UTC, $0.40 cost.
import json
import pandas as pd, numpy as np, yfinance as yf
from bt import ema, atr, rsi, stats

def load():
    h = yf.download("GC=F", period="730d", interval="1h", auto_adjust=False, progress=False)
    if isinstance(h.columns, pd.MultiIndex): h.columns = h.columns.get_level_values(0)
    h = h[["Open","High","Low","Close","Volume"]].dropna(); h.columns = ["o","h","l","c","v"]
    h.index = pd.to_datetime(h.index, utc=True)
    return h

def prep(h):
    h=h.copy(); h["atr"]=atr(h); h["e20"]=ema(h.c,20); h["e50"]=ema(h.c,50); h["rsi"]=rsi(h.c)
    mac=ema(h.c,12)-ema(h.c,26); h["mh"]=mac-ema(mac,9)
    r=lambda n,f: h.h.rolling(n).max() if f else h.l.rolling(n).min()
    h["tk"]=(r(9,1)+r(9,0))/2; h["kj"]=(r(26,1)+r(26,0))/2
    sa=((h.tk+h.kj)/2).shift(26); sb=((r(52,1)+r(52,0))/2).shift(26)
    h["fsa"]=(h.tk+h.kj)/2; h["fsb"]=(r(52,1)+r(52,0))/2   # spans as plotted 26 bars ahead (future cloud colour), known now
    h["ctop"]=np.maximum(sa,sb); h["cbot"]=np.minimum(sa,sb); h["c26"]=h.c.shift(26)
    day=h.index.date; tp=(h.h+h.l+h.c)/3
    h["vwap"]=(tp*h.v).groupby(day).cumsum()/h.v.groupby(day).cumsum().replace(0,np.nan)
    h["hh5"]=h.h.rolling(5).max().shift(1); h["ll5"]=h.l.rolling(5).min().shift(1)
    # 24h volume point of control ($2 bins), known at the bar close
    poc=[np.nan]*len(h); c=h.c.values; v=h.v.values
    for i in range(24,len(h)):
        cc=c[i-23:i+1]; vv=v[i-23:i+1]
        if vv.sum()<=0: continue
        b=np.round(cc/2)*2; s=pd.Series(vv).groupby(b).sum(); poc[i]=s.idxmax()
    h["poc"]=poc
    # engulfing at the top/bottom of the last 20 bars (supply/demand), for the "valid engulfing" reel
    o_,c_,hh,ll=h.o.values,h.c.values,h.h.values,h.l.values; n=len(h); es=np.zeros(n,bool); eb=np.zeros(n,bool)
    for i in range(22,n):
        top=max(hh[i],hh[i-1])>=hh[i-21:i-1].max(); bot=min(ll[i],ll[i-1])<=ll[i-21:i-1].min()
        if top and c_[i-1]>o_[i-1] and c_[i]<o_[i] and o_[i]>=c_[i-1] and c_[i]<=o_[i-1]: es[i]=True
        if bot and c_[i-1]<o_[i-1] and c_[i]>o_[i] and o_[i]<=c_[i-1] and c_[i]>=o_[i-1]: eb[i]=True
    h["es"]=es; h["eb"]=eb
    h.attrs["uni"]=unicorn(h); extra(h)
    # RSI divergence over the last 20 bars: price higher high but RSI lower high (bearish), and the mirror
    ph=h.h.rolling(10).max(); pph=ph.shift(10); rh=h.rsi.rolling(10).max(); prh=rh.shift(10)
    pl=h.l.rolling(10).min(); ppl=pl.shift(10); rl=h.rsi.rolling(10).min(); prl=rl.shift(10)
    h["bear_div"]=(ph>pph)&(rh<prh); h["bull_div"]=(pl<ppl)&(rl>prl)
    d=h[["o","h","l","c"]].groupby(h.index.date).agg({"o":"first","h":"max","l":"min","c":"last"})
    d.index=pd.to_datetime(d.index); d["s20"]=d.c.rolling(20).mean(); d["s50"]=d.c.rolling(50).mean()
    return h,d

# ICT Unicorn (reel 2 Dec 2026): liquidity sweep -> market structure shift -> breaker block + FVG overlap -> entry on return
def unicorn(h):
    o,c,hh,ll,A=h.o.values,h.c.values,h.h.values,h.l.values,h.atr.values; n=len(h); out={}
    ph=np.zeros(n,bool); pl=np.zeros(n,bool)
    for i in range(2,n-2):
        ph[i]=hh[i]>hh[i-2:i].max() and hh[i]>=hh[i+1:i+3].max(); pl[i]=ll[i]<ll[i-2:i].min() and ll[i]<=ll[i+1:i+3].min()
    for side in (1,-1):
        P,Q=(ph,pl) if side==1 else (pl,ph)          # P = swing that gets broken (MSS), Q = swing that gets swept
        for m in range(62,n-1):
            a=next((x for x in range(m-3,m-31,-1) if P[x]),None)
            if a is None: continue
            lvl=hh[a] if side==1 else ll[a]
            if not ((c[m]>lvl) if side==1 else (c[m]<lvl)): continue
            if any(((c[x]>lvl) if side==1 else (c[x]<lvl)) for x in range(a+1,m)): continue
            seg=range(a+1,m); s=min(seg,key=lambda x:ll[x]) if side==1 else max(seg,key=lambda x:hh[x])
            ext=ll[s] if side==1 else hh[s]
            q=next((x for x in range(a-1,m-60,-1) if Q[x]),None)
            if q is None or not ((ll[q]>ext) if side==1 else (hh[q]<ext)): continue      # liquidity swept
            for i in range(s+2,m+2):
                if i>=n: break
                f=(hh[i-2],ll[i]) if side==1 else (hh[i],ll[i-2])                          # FVG bottom/top
                if f[0]>=f[1]: continue
                lo,hi=max(f[0],ll[a]),min(f[1],hh[a])                                     # overlap with breaker candle
                if lo>=hi: continue
                r=max(m,i)
                for j in range(r+1,min(n,r+13)):
                    if (ll[j]<ext) if side==1 else (hh[j]>ext): break
                    if (ll[j]<=hi) if side==1 else (hh[j]>=lo):
                        ent=hi if side==1 else lo; stp=ext-side*0.1*A[j]
                        if j not in out: out[j]=(side,ent,stp,lo,hi)
                        break
                break
    return out

def run_uni(h,tgt,own=True):
    U=h.attrs["uni"]; trades=[]; days=set()
    for j,(side,ent,stp,lo,hi) in sorted(U.items()):
        ts=h.index[j]; day=ts.date()
        if day in days or ts.weekday()>=5 or not (7<=ts.hour+1<=17): continue
        if not own:   # standard page exits: enter at close if it held the zone, stop 1.5 ATR
            b=h.iloc[j]
            if not ((b.c>lo) if side==1 else (b.c<hi)): continue
            ent=b.c; stp=ent-side*1.5*h.atr.iloc[j]
        risk=abs(ent-stp)
        if not risk>0: continue
        tp=ent+side*tgt*risk; R=None; last=ent; days.add(day)
        rng=range(j if own else j+1,len(h))
        for k in rng:
            t2=h.index[k]
            if t2.date()!=day or t2.hour+1>20: break
            b2=h.iloc[k]
            if (b2.l<=stp) if side==1 else (b2.h>=stp): R=-1.0; break
            if k>j or not own:
                if (b2.h>=tp) if side==1 else (b2.l<=tp): R=float(tgt); break
            last=b2.c
        if R is None: R=(last-ent)*side/risk
        trades.append({"d":str(day),"R":R-0.40/risk})
    return trades


# Reels of 2 Dec 2026 (capital circle): fixed-rule versions, signal +1/-1 known at the bar close
def extra(h):
    n=len(h); o,c,hh,ll=h.o.values,h.c.values,h.h.values,h.l.values; e20,e50,A=h.e20.values,h.e50.values,h.atr.values
    T=np.zeros(n,int); J=np.zeros(n,int); O=np.zeros(n,int); OF=np.zeros(n,int); K=np.zeros(n,int); F=np.zeros(n,int)
    # T: trend pullback to the 50 EMA + engulfing on the EMA
    for i in range(60,n):
        up=e20[i]>e50[i] and e50[i]>e50[i-10]; dn=e20[i]<e50[i] and e50[i]<e50[i-10]
        bull=c[i-1]<o[i-1] and c[i]>o[i] and c[i]>=o[i-1] and o[i]<=c[i-1]; bear=c[i-1]>o[i-1] and c[i]<o[i] and c[i]<=o[i-1] and o[i]>=c[i-1]
        if up and bull and min(ll[i],ll[i-1])<=e50[i] and c[i]>e50[i]: T[i]=1
        if dn and bear and max(hh[i],hh[i-1])>=e50[i] and c[i]<e50[i]: T[i]=-1
    # K: NR7 on 1h, first close outside the NR7 bar within 6 bars
    rg=hh-ll
    for i in range(8,n):
        if rg[i]<=rg[i-6:i].min():
            for j in range(i+1,min(n,i+7)):
                if c[j]>hh[i]: K[j]=K[j] or 1; break
                if c[j]<ll[i]: K[j]=K[j] or -1; break
    # F: fair value gap with the trend, entry when price returns to its middle and closes back out of the gap
    for i in range(60,n):
        big=abs(c[i-1]-o[i-1])>=1.0*A[i-1]
        if big and ll[i]>hh[i-2] and e20[i]>e50[i]:
            lo,hi=hh[i-2],ll[i]; mid=(lo+hi)/2
            for j in range(i+1,min(n,i+13)):
                if c[j]<lo: break
                if ll[j]<=mid:
                    if c[j]>mid: F[j]=F[j] or 1
                    break
        if big and hh[i]<ll[i-2] and e20[i]<e50[i]:
            lo,hi=hh[i],ll[i-2]; mid=(lo+hi)/2
            for j in range(i+1,min(n,i+13)):
                if c[j]>hi: break
                if hh[j]>=mid:
                    if c[j]<mid: F[j]=F[j] or -1
                    break
    # J: Asia range (00-07 UTC), London fakes it (sweep of Asia low/high), buy/sell when a bar closes back over the daily open
    # O / OF: New York opening range = the 1h bar that holds 9:30 New York time; O = close outside, OF = failed breakout faded
    idx=h.index; et=idx.tz_convert("America/New_York"); day=np.array(idx.date)
    starts=np.r_[0,np.flatnonzero(day[1:]!=day[:-1])+1,n]
    for a,b in zip(starts[:-1],starts[1:]):
        hrs=idx.hour[a:b]; asia=[k for k in range(a,b) if idx[k].hour<7]
        if asia:
            dop=o[a]; al=ll[asia].min(); ah=hh[asia].max(); swl=swh=False
            for k in range(a,b):
                if not (7<=idx[k].hour<=12): continue
                swl=swl or ll[k]<al; swh=swh or hh[k]>ah
                if swl and c[k]>dop and c[k-1]<=dop: J[k]=1
                if swh and c[k]<dop and c[k-1]>=dop: J[k]=-1
        r=[k for k in range(a,b) if et[k].hour==9]
        if r:
            r=r[0]; rh,rl=hh[r],ll[r]; done=False; brk=0
            for k in range(r+1,min(b,r+4)):
                if not done and c[k]>rh: O[k]=1; done=True; brk=1; continue
                if not done and c[k]<rl: O[k]=-1; done=True; brk=-1; continue
                if brk==1 and c[k]<rh: OF[k]=-1; break
                if brk==-1 and c[k]>rl: OF[k]=1; break
    h["sT"]=T; h["sJ"]=J; h["sO"]=O; h["sOF"]=OF; h["sK"]=K; h["sF"]=F

def run(h,d,cfg):
    trades=[]; S=cfg["setups"]
    for day in sorted(set(h.index.date)):
        D=pd.Timestamp(day)
        if D.weekday()>=5 or (D.weekday()==4 and day.day<=7): continue
        prev=d.loc[:D-pd.Timedelta(days=1)]
        if len(prev)<55: continue
        y=prev.iloc[-1]; bars=h[h.index.date==day]; pre=bars[bars.index.hour<7]
        if len(pre)==0 or not pre.atr.iloc[-1]>0: continue
        A=pre.atr.iloc[-1]; sig=None; nloss=0; low_so_far=np.inf; high_so_far=-np.inf; busy=None; nday=0
        for ts,b in bars.iterrows():
            low_so_far=min(low_so_far,b.l); high_so_far=max(high_so_far,b.h)
            ch=ts.hour+1
            if ch<7 or ch>cfg.get("end",17): continue
            if busy is not None and ts<=busy: continue
            p=h.iloc[h.index.get_loc(ts)-1]; c=[]
            if "A" in S and ((y.h-y.l)<=6*A or cfg.get("nowide")):
                if (y.c>y.s20 or cfg.get("aboth")) and b.c>y.h and p.c<=y.h: c.append(1)
                if (y.c<y.s20 or cfg.get("aboth")) and b.c<y.l and p.c>=y.l: c.append(-1)
            if "B" in S and not np.isnan(b.ctop):
                if p.tk<=p.kj and b.tk>b.kj and b.c>b.ctop and b.c>b.c26: c.append(1)
                if p.tk>=p.kj and b.tk<b.kj and b.c<b.cbot and b.c<b.c26: c.append(-1)
            if "k" in S and not np.isnan(b.ctop) and not np.isnan(p.ctop):   # Ichimoku kumo breakout: first close out of the cloud, TK and chikou agree
                if p.c<=p.ctop and b.c>b.ctop and b.tk>b.kj and b.c>b.c26: c.append(1)
                if p.c>=p.cbot and b.c<b.cbot and b.tk<b.kj and b.c<b.c26: c.append(-1)
            if "C" in S:
                if y.c>y.s20>y.s50 and b.e20>b.e50 and p.c<p.e20 and b.c>b.e20: c.append(1)
                if y.c<y.s20<y.s50 and b.e20<b.e50 and p.c>p.e20 and b.c<b.e20: c.append(-1)
            if "S" in S:   # SMC: liquidity sweep of yesterday's low/high today, then break of structure (close beyond last 5-bar high/low)
                if low_so_far<y.l and b.c>y.l and b.c>b.hh5 and p.c<=p.hh5: c.append(1)
                if high_so_far>y.h and b.c<y.h and b.c<b.ll5 and p.c>=p.ll5: c.append(-1)
            if "V" in S and not np.isnan(b.vwap) and not np.isnan(p.vwap):   # VWAP reclaim with the daily trend
                if y.c>y.s20 and p.c<p.vwap and b.c>b.vwap: c.append(1)
                if y.c<y.s20 and p.c>p.vwap and b.c<b.vwap: c.append(-1)
            if "R" in S:   # RSI 30/70 reversal
                if p.rsi<30<=b.rsi: c.append(1)
                if p.rsi>70>=b.rsi: c.append(-1)
            if "M" in S:   # MACD histogram crosses zero with the daily trend
                if y.c>y.s20 and p.mh<=0<b.mh: c.append(1)
                if y.c<y.s20 and p.mh>=0>b.mh: c.append(-1)
            if "W" in S:   # Wyckoff-style spring/upthrust: sweep of the 20-bar range then close back inside
                lo=h.l.iloc[max(0,h.index.get_loc(ts)-21):h.index.get_loc(ts)-1].min(); hi=h.h.iloc[max(0,h.index.get_loc(ts)-21):h.index.get_loc(ts)-1].max()
                if b.l<lo and b.c>lo and b.c>b.o: c.append(1)
                if b.h>hi and b.c<hi and b.c<b.o: c.append(-1)
            if "X" in S or "N" in S:   # M / W pattern: two equal highs (lows) within 0.5 ATR, 5+ bars apart, in the last 40 bars; neckline = low (high) between
                j=h.index.get_loc(ts); w=h.iloc[max(0,j-40):j]
                if len(w)>=20:
                    hv=w.h.values; lv=w.l.values; i1=int(np.argmax(hv[:-5])); i2=i1+5+int(np.argmax(hv[i1+5:])) if i1+5<len(hv) else None
                    if i2 is not None and abs(hv[i1]-hv[i2])<=0.5*A:
                        neck=lv[i1:i2+1].min()
                        if "X" in S and b.l<neck and b.c>neck and abs(b.c-b.o)<=0.5*(b.h-b.l): c.append(1)      # trap: sweep under neckline, rejection -> BUY
                        if "N" in S and b.c<neck and p.c>=neck: c.append(-1)                                     # textbook: sell neckline break
                    i1=int(np.argmin(lv[:-5])) if len(lv)>5 else 0; i2=i1+5+int(np.argmin(lv[i1+5:])) if i1+5<len(lv) else None
                    if len(w)>=20 and i2 is not None and abs(lv[i1]-lv[i2])<=0.5*A:
                        neck=hv[i1:i2+1].max()
                        if "X" in S and b.h>neck and b.c<neck and abs(b.c-b.o)<=0.5*(b.h-b.l): c.append(-1)
                        if "N" in S and b.c>neck and p.c<=neck: c.append(1)
            for key,col in (("T","sT"),("J","sJ"),("O","sO"),("Z","sOF"),("K","sK"),("F","sF"),("L","sL"),("D","sD"),("H","sH"),("I","sI"),("1","s1"),("2","s2"),("3","s3"),("4","s4"),("P","sP")):
                if key in S and b[col]!=0: c.append(int(b[col]))
            if "Y" in S and (y.h-y.l)<=d.loc[:D-pd.Timedelta(days=1)].assign(r=lambda x:x.h-x.l).r.iloc[-7:].min()+1e-9:   # daily NR7: break of yesterday's NR7 range
                if b.c>y.h and p.c<=y.h: c.append(1)
                if b.c<y.l and p.c>=y.l: c.append(-1)
            if "U" in S:
                u=h.attrs["uni"].get(h.index.get_loc(ts))
                if u and ((b.c>u[3]) if u[0]==1 else (b.c<u[4])): c.append(u[0])
            if set("GEQ")&set(S):
                j=h.index.get_loc(ts); C=h.c.values; O=h.o.values; Hh=h.h.values; Ll=h.l.values; ES=h.es.values; EB=h.eb.values
                if "G" in S:   # plain engulfing at the top/bottom: enter on its close
                    if ES[j]: c.append(-1)
                    if EB[j]: c.append(1)
                for k in range(max(0,j-12),j):
                    for side,F in ((-1,ES),(1,EB)):
                        if not F[k]: continue
                        lvl=Ll[k] if side==-1 else Hh[k]; inv=Hh[k] if side==-1 else Ll[k]
                        brk=[m for m in range(k+1,min(j+1,k+7)) if (C[m]<lvl if side==-1 else C[m]>lvl)]
                        if not brk: continue
                        m=brk[0]
                        if any((C[x]>inv if side==-1 else C[x]<inv) for x in range(k+1,j+1)): continue
                        if "E" in S and m==j: c.append(side)          # valid: a later candle CLOSES beyond the engulfing candle
                        if "Q" in S and m<j<=m+6:                       # retest of the broken level, rejected
                            touch=[x for x in range(m+1,j+1) if (Hh[x]>=lvl if side==-1 else Ll[x]<=lvl)]
                            if touch and touch[0]==j and (C[j]<lvl and C[j]<O[j] if side==-1 else C[j]>lvl and C[j]>O[j]): c.append(side)
            ok=[]
            for dr in c:
                if cfg.get("ext") and abs(b.c-b.e20)>cfg["ext"]*A: continue
                if cfg.get("vwap_f") and not np.isnan(b.vwap) and (b.c-b.vwap)*dr<0: continue
                if cfg.get("macd_f") and b.mh*dr<=0: continue
                if cfg.get("poc_f") and not np.isnan(b.poc) and (b.c-b.poc)*dr<0: continue
                if cfg.get("div_f") and ((dr==1 and b.bear_div) or (dr==-1 and b.bull_div)): continue
                if cfg.get("rsi_f") and ((dr==1 and b.rsi>70) or (dr==-1 and b.rsi<30)): continue
                if cfg.get("h1f") and b.h1d!=dr: continue
                # Ichimoku filters (7 Dec, chart.openkrill.app): state at the signal bar close, spans shifted 26 back (no lookahead)
                ic=cfg.get("ichi")
                if ic and np.isnan(b.ctop): continue
                if ic in ("cloud","both") and not ((b.c>b.ctop) if dr==1 else (b.c<b.cbot)): continue
                if ic in ("tk","both") and not ((b.tk-b.kj)*dr>0): continue
                if ic=="notin" and b.cbot<=b.c<=b.ctop: continue
                if ic=="future" and not ((b.fsa-b.fsb)*dr>0): continue
                if cfg.get("vol_f") and b.v < h.v.iloc[max(0,h.index.get_loc(ts)-20):h.index.get_loc(ts)].mean(): continue
                ok.append(dr)
            if not ok: continue
            dr=ok[0]; e=b.c; st=cfg.get("stopm",1.5)*A; sl=e-dr*st; tp=e+dr*cfg.get("tgt",2)*st; R=None; last=e; busy=bars.index[-1]
            for t2,b2 in bars[bars.index>ts].iterrows():
                if t2.hour+1>20: busy=t2; break
                busy=t2
                if (b2.l<=sl) if dr==1 else (b2.h>=sl): R=-1.0; break
                if (b2.h>=tp) if dr==1 else (b2.l<=tp): R=float(cfg.get("tgt",2)); break
                last=b2.c
            if R is None: R=(last-e)*dr/st
            trades.append({"d":str(day),"R":R-0.40/st,"st":st}); nday+=1; nloss=locals().get('nloss',0)+(1 if R<0 else 0)
            if cfg.get("maxloss") and nloss>=cfg["maxloss"]: break
            if nday>=cfg.get("maxday",1) or (R<0 and nday>=1 and cfg.get("stop_after_loss")): break
    return trades

if __name__=="__main__":
    import sys; mode=sys.argv[1] if len(sys.argv)>1 else ""
    h,d=prep(load()); split="2025-12-01"
    out={"bars":len(h),"vol_zero_share":round(float((h.v<=0).mean()),3),"from":str(h.index[0]),"to":str(h.index[-1]),"split":split,"res":{}}
    def go(name,cfg):
        tr=run(h,d,cfg)
        out["res"][name]={"all":stats(tr),"is":stats([t for t in tr if t["d"]<split]),"oos":stats([t for t in tr if t["d"]>=split]),
                          "is2":stats([t for t in tr if t["d"]<"2025-06-01"]),"oos2":stats([t for t in tr if t["d"]>="2025-06-01"])}
    live={"setups":"ABC","ext":1.5}
    go("LIVE (ABC + no-chasing)",live)
    if mode in ("freq","freq15"):
        if mode=="freq15":
            h15=yf.download("GC=F",period="60d",interval="15m",auto_adjust=False,progress=False)
            if isinstance(h15.columns,pd.MultiIndex): h15.columns=h15.columns.get_level_values(0)
            h15=h15[["Open","High","Low","Close","Volume"]].dropna(); h15.columns=["o","h","l","c","v"]; h15.index=pd.to_datetime(h15.index,utc=True)
            h,_=prep(h15); out["bars"]=len(h); out["from"]=str(h.index[0]); out["to"]=str(h.index[-1])
        wk=max(1,(h.index[-1]-h.index[0]).days/7); out["weeks"]=round(wk,1)
        C={"LIVE 1/day":live,"LIVE 2/day":{**live,"maxday":2},"ABC no-chase-off 2/day":{"setups":"ABC","maxday":2},
           "ABC+Unicorn 2/day":{"setups":"ABCU","ext":1.5,"maxday":2},"ABC+Unicorn no-chase-off 2/day":{"setups":"ABCU","maxday":2},
           "ABC+Unicorn 2/day window to 19":{"setups":"ABCU","ext":1.5,"maxday":2,"end":19},
           "ABC+Unicorn+VWAP reclaim 2/day":{"setups":"ABCUV","ext":1.5,"maxday":2},
           "ABC+Unicorn+MACD cross 2/day":{"setups":"ABCUM","ext":1.5,"maxday":2},
           "ABC+Unicorn+SMC 2/day":{"setups":"ABCUS","ext":1.5,"maxday":2},
           "ABC+Unicorn 2/day target 1.5R":{"setups":"ABCU","ext":1.5,"maxday":2,"tgt":1.5}}
        for k,v in C.items():
            go(k,v); out["res"][k]["per_week"]=round(out["res"][k]["all"].get("n",0)/wk,2)
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    if mode=="wide":   # 3 Dec: big BUY move after a $107 day against the daily trend was skipped -> do the A filters cost or save money?
        h["h1d"]=np.where((h.e20>h.e50)&(h.c>h.e50),1,np.where((h.e20<h.e50)&(h.c<h.e50),-1,0))
        go("A: no wide-day filter",{**live,"nowide":1})
        go("A: both directions (no daily trend)",{**live,"aboth":1})
        go("A: no wide filter + both directions",{**live,"nowide":1,"aboth":1})
        go("A: no wide filter + both + 1h trend agrees",{**live,"nowide":1,"aboth":1,"h1f":1})
        go("LIVE + 1h trend agrees",{**live,"h1f":1})
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    if mode=="uni":
        out["unicorn_setups"]=len(h.attrs["uni"])
        def go2(name,tr):
            out["res"][name]={"all":stats(tr),"is":stats([t for t in tr if t["d"]<split]),"oos":stats([t for t in tr if t["d"]>=split]),
                              "is2":stats([t for t in tr if t["d"]<"2025-06-01"]),"oos2":stats([t for t in tr if t["d"]>="2025-06-01"])}
        go2("ALONE Unicorn as in reel (limit at zone, stop past sweep, 3R)",run_uni(h,3))
        go2("ALONE Unicorn limit, stop past sweep, 2R",run_uni(h,2))
        go2("ALONE Unicorn page exits (1.5 ATR, 2R)",run_uni(h,2,own=False))
        go("ALONE Unicorn via page rules",{"setups":"U"}); go("ALONE Unicorn + MACD",{"setups":"U","macd_f":1})
        go("LIVE + setup Unicorn",{"setups":"ABCU","ext":1.5})
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    if mode=="four15b":   # 3 Dec: Anju's demo SELL lost against a 1h uptrend -> does a 1h-trend filter or a daily loss cap cut losses?
        hx=yf.download("GC=F",period="60d",interval="15m",auto_adjust=False,progress=False)
        if isinstance(hx.columns,pd.MultiIndex): hx.columns=hx.columns.get_level_values(0)
        hx=hx[["Open","High","Low","Close","Volume"]].dropna(); hx.columns=["o","h","l","c","v"]; hx.index=pd.to_datetime(hx.index,utc=True)
        h,_=prep(hx); out["bars"]=len(h); out["from"]=str(h.index[0]); out["to"]=str(h.index[-1]); out["res"]={}
        h1=hx.resample("1h",label="left",closed="left").agg({"o":"first","h":"max","l":"min","c":"last"}).dropna()
        e20=ema(h1.c,20); e50=ema(h1.c,50); dd=np.where((e20>e50)&(h1.c>e50),1,np.where((e20<e50)&(h1.c<e50),-1,0))
        s1=pd.Series(dd,index=h1.index+pd.Timedelta(hours=1))   # known when the 1h candle closes
        h["h1d"]=s1.reindex(h.index,method="ffill").fillna(0).astype(int).values
        days=sorted({x for x in h.index.date if pd.Timestamp(x).weekday()<5}); nd=len(days); out["days"]=nd; mid=days[len(days)//2].isoformat()
        base={"setups":"ABCTKF","maxday":4,"tgt":1.0,"stopm":1.0,"end":17,"ext":1.5}
        C={"NOW practice v2":base,"+ 1h trend filter":{**base,"h1f":1},"+ stop day after 2 losses":{**base,"maxloss":2},"+ stop day after 1 loss":{**base,"maxloss":1},
           "+ 1h trend + stop after 2 losses":{**base,"h1f":1,"maxloss":2},"+ 1h trend, target 1.5R":{**base,"h1f":1,"tgt":1.5},"+ 1h trend, stop 1.5 ATR":{**base,"h1f":1,"stopm":1.5},
           "+ 1h trend, all setups":{**base,"h1f":1,"setups":"ABCTKFOZJWSVM"},"+ 1h trend, max 6/day":{**base,"h1f":1,"maxday":6}}
        for k,cf in C.items():
            tr=run(h,d,cf); n=len(tr); dc={}
            for t in tr: dc[t["d"]]=dc.get(t["d"],0)+1
            out["res"][k]={"all":stats(tr),"h1":stats([t for t in tr if t["d"]<mid]),"h2":stats([t for t in tr if t["d"]>=mid]),"per_day":round(n/nd,2),"zero_days":round(1-len(dc)/nd,2)}
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    if mode in ("four15","four5"):   # Anju (2 Dec): demo wants ~4 trades a day, small target is fine
        iv="15m" if mode=="four15" else "5m"
        hx=yf.download("GC=F",period="60d",interval=iv,auto_adjust=False,progress=False)
        if isinstance(hx.columns,pd.MultiIndex): hx.columns=hx.columns.get_level_values(0)
        hx=hx[["Open","High","Low","Close","Volume"]].dropna(); hx.columns=["o","h","l","c","v"]; hx.index=pd.to_datetime(hx.index,utc=True)
        h,_=prep(hx); out["bars"]=len(h); out["from"]=str(h.index[0]); out["to"]=str(h.index[-1]); out["res"]={}
        days=sorted({x for x in h.index.date if pd.Timestamp(x).weekday()<5}); nd=len(days); out["days"]=nd
        ALL="ABCTKOZFJWSVMGU"
        C={"NOW practice (ABC, no-chase, 2/day, 2R)":{"setups":"ABC","ext":1.5,"maxday":2}}
        for st_ in ("ABC","ABCT","ABCTKF","ABCTKFOZJ","ABCTKFOZJWSVM",ALL):
            for md in (4,):
                for tg in (1.0,1.5,2.0):
                    for sm in (1.0,1.5):
                        for ex in (1.5,None):
                            for en in (17,19):
                                cf={"setups":st_,"maxday":md,"tgt":tg,"stopm":sm,"end":en}
                                if ex: cf["ext"]=ex
                                C[f"{st_} max{md} tgt{tg} stop{sm} {'nochase' if ex else 'chase-ok'} to{en}"]=cf
        for k,cf in C.items():
            tr=run(h,d,cf); n=len(tr); dd={}
            for t in tr: dd[t["d"]]=dd.get(t["d"],0)+1
            mid=days[len(days)//2].isoformat()
            out["res"][k]={"all":stats(tr),"h1":stats([t for t in tr if t["d"]<mid]),"h2":stats([t for t in tr if t["d"]>=mid]),
                           "per_day":round(n/nd,2),"zero_days":round(1-len(dd)/nd,2)}
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    if mode in ("reels","reels15"):
        if mode=="reels15":
            h15=yf.download("GC=F",period="60d",interval="15m",auto_adjust=False,progress=False)
            if isinstance(h15.columns,pd.MultiIndex): h15.columns=h15.columns.get_level_values(0)
            h15=h15[["Open","High","Low","Close","Volume"]].dropna(); h15.columns=["o","h","l","c","v"]; h15.index=pd.to_datetime(h15.index,utc=True)
            h,_=prep(h15); out["bars"]=len(h); out["from"]=str(h.index[0]); out["to"]=str(h.index[-1]); go("LIVE (ABC + no-chasing)",live)
        wk=max(1,(h.index[-1]-h.index[0]).days/7); out["weeks"]=round(wk,1)
        names={"T":"Trend pullback to 50 EMA + engulfing","J":"Asia range + London Judas swing, close back over daily open","O":"NY opening range breakout",
               "Z":"NY opening range failed breakout (fade)","K":"NR7 (1h) breakout","Y":"NR7 (daily) breakout","F":"FVG return to middle, with trend"}
        for s_,nm in names.items():
            go("ALONE "+nm,{"setups":s_}); go("ALONE "+nm+" + no-chasing",{"setups":s_,"ext":1.5})
            go("LIVE + setup "+nm,{"setups":"ABC"+s_,"ext":1.5})
        go("ALONE NY ORB + VWAP side",{"setups":"O","vwap_f":1})
        go("LIVE 2/day",{**live,"maxday":2})
        for k in out["res"]: out["res"][k]["per_week"]=round(out["res"][k]["all"].get("n",0)/wk,2)
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    if mode=="eng":
        for s_,n in {"G":"plain engulfing at 20-bar top/bottom","E":"VALID engulfing (close beyond it)","Q":"valid engulfing + retest"}.items():
            go("ALONE "+n,{"setups":s_}); go("ALONE "+n+" + no-chasing",{"setups":s_,"ext":1.5}); go("ALONE "+n+" + MACD",{"setups":s_,"macd_f":1})
            go("LIVE + setup "+n,{"setups":"ABC"+s_,"ext":1.5})
        go("LIVE + MACD side filter",{**live,"macd_f":1})
        json.dump(out,open("research/result.json","w"),indent=1); sys.exit(0)
    for k,f in {"VWAP side filter":{"vwap_f":1},"MACD side filter":{"macd_f":1},"Volume POC side filter":{"poc_f":1},
                "RSI divergence veto":{"div_f":1},"RSI 70/30 veto":{"rsi_f":1},"Volume above 20-bar avg":{"vol_f":1}}.items():
        go("LIVE + "+k,{**live,**f})
    names={"S":"SMC sweep + BOS","V":"VWAP reclaim","R":"RSI 30/70 reversal","M":"MACD zero cross","W":"Wyckoff spring/upthrust","X":"M/W trap (sweep neckline, reject)","N":"M/W textbook neckline break"}
    for s,n in names.items():
        go("ALONE "+n,{"setups":s}); go("ALONE "+n+" + no-chasing",{"setups":s,"ext":1.5})
        go("LIVE + setup "+n,{"setups":"ABC"+s,"ext":1.5})
    json.dump(out,open("research/result.json","w"),indent=1)
    for k,v in out["res"].items(): print(k,v)
