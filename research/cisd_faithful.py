"""Faithful port of HTF Sweep CISD Setups v1.7.1 (full Pine, Anju's docx 8 Dec 2026), default inputs:
auto HTF (1h->D), sweep prev + any untaken HTF H/L (10), no wait for close, Entry = Breaker Close (pivot required, len 3),
stop = sweep extreme, limit, expiry 60, risk 0.25-3 ATR, disp 0.5 ATR, skip already-traded, same-bar both -> skip,
reversal on opposite signal, Balanced TP 1/2/3R (whole position exits at TP3 or stop; BE after TP1).
Engine runs on chart bars (like the indicator). intrabar='cons' (stop first) or 'opt' (indicator default)."""
import numpy as np, pandas as pd

def atr_rma(h, l, c, n=14):
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h-l, np.abs(h-pc), np.abs(l-pc)]), axis=0); tr[0] = h[0]-l[0]
    a = np.full(len(h), np.nan); a[n-1] = tr[:n].mean()
    for i in range(n, len(h)): a[i] = (a[i-1]*(n-1) + tr[i]) / n
    return np.nan_to_num(a)

class Ctx:
    def __init__(s, d): s.d = d; s.active = False; s.pv = []  # (p, b, lw, cl)

def run(df, htf_key, tps=(1, 2, 3), be=True, intrabar='cons', cost=0.8, piv=3, maxwait=36, maxage=120, prebars=30,
        expiry=60, minr=.25, maxr=3., disp=.5, look=10, reversal=True, reqob=False):
    t = df.index.values; o, h, l, c = (df[k].values.astype(float) for k in 'ohlc')
    n = len(c); A = atr_rma(h, l, c); hk = htf_key(df.index)
    # transformed series per side: d=1 raw, d=-1 negated with high/low swapped
    T = {1: (o, h, l, c), -1: (-o, -l, -h, -c)}
    ctx = {1: Ctx(1), -1: Ctx(-1)}
    liqH, liqL, htfs = [], [], []; cur = None; first_done = False; hcnt = 0; bPD = sPD = False
    tr = None; pend = None; trades = []
    def adv(x, bi, cnt):
        O, H, L, C = T[x.d]; a = A[bi]
        dsp = C[bi] - O[bi] >= disp * a
        newExt = False
        if cnt and (x.ext is None or L[bi] < x.ext):
            x.ext = L[bi]; x.extBar = bi; newExt = True
        if C[bi] < O[bi]:
            if not x.inRun: x.inRun = True; x.rOpen = O[bi]; x.rLow = L[bi]; x.rStart = bi
            else: x.rLow = min(x.rLow, L[bi])
        else: x.inRun = False
        if newExt:
            x.kOpen = x.rOpen; x.kLow = x.rLow; x.kStart = x.rStart; x.brk = False; x.obX = False
        elif x.inRun and x.rStart == x.kStart: x.kLow = x.rLow
        if cnt and x.extBar is not None and bi >= x.extBar:
            if x.obX and C[bi] < x.kLow: x.obX = False
            if x.brk and C[bi] < x.brBot: x.brk = False
            if not x.obX and x.kOpen is not None and C[bi] > x.kOpen and dsp: x.obX = True
            if not x.brk:
                for (p, pb, lw, cl) in reversed(x.pv):
                    if pb < x.extBar and pb + piv <= bi:
                        if C[bi] > p and dsp:
                            x.brk = True; x.brX = bi; x.brC = cl; x.brBot = lw
                        break
    def close_trade(i, px, why):
        nonlocal tr
        r = tr['d'] * (px - tr['en']) / tr['risk']
        trades.append(dict(t=t[tr['bar']], d=tr['d'], en=tr['en'], sl=tr['sl0'], r=r, risk=tr['risk'], why=why, hit1=tr['hit1'], exit=t[i]))
        tr = None
    for i in range(n):
        # A) pivots confirmed on this bar
        j = i - piv
        if j >= piv:
            w = h[j-piv:j+piv+1]
            if h[j] == w.max() and (w == h[j]).sum() == 1:
                ctx[1].pv.append((h[j], j, l[j], c[j])); ctx[1].pv = ctx[1].pv[-40:]
            w = l[j-piv:j+piv+1]
            if l[j] == w.min() and (w == l[j]).sum() == 1:
                ctx[-1].pv.append((-l[j], j, -h[j], -c[j])); ctx[-1].pv = ctx[-1].pv[-40:]
        # B) HTF aggregation
        bt = None; st = None  # trigger (lvl, anchor)
        def put(tg, lvl, anch, d):
            if tg is None: return [lvl, anch]
            if (d == 1 and lvl < tg[0]) or (d == -1 and lvl > tg[0]): tg[0] = lvl
            tg[1] = min(tg[1], anch); return tg
        if cur is None or hk[i] != cur['k']:
            if cur is not None and first_done:
                htfs.append(cur); hcnt += 1
                liqH.append([cur['h'], hcnt]); liqL.append([cur['l'], hcnt])
            if cur is not None: first_done = True
            cur = dict(k=hk[i], h=h[i], l=l[i]); bPD = sPD = False
        else:
            cur['h'] = max(cur['h'], h[i]); cur['l'] = min(cur['l'], l[i])
        if htfs:
            p = htfs[-1]
            if not bPD and l[i] < p['l']: bt = put(bt, p['l'], i, 1); bPD = True
            if not sPD and h[i] > p['h']: st = put(st, p['h'], i, -1); sPD = True
        for arr, isH in ((liqL, False), (liqH, True)):
            sw = None
            for q in list(reversed(arr)):
                if hcnt - q[1] >= look: arr.remove(q)
                elif (h[i] > q[0]) if isH else (l[i] < q[0]):
                    if sw is None or (q[0] > sw if isH else q[0] < sw): sw = q[0]
                    arr.remove(q)
            if sw is not None:
                if isH: st = put(st, sw, i, -1)
                else: bt = put(bt, sw, i, 1)
        # E/F) contexts
        for d, tg in ((1, bt), (-1, st)):
            x = ctx[d]; started = False
            if tg is not None:
                lvT = d * tg[0]
                if not x.active:
                    x.active = True; x.trig = i; x.created = i; x.level = lvT; x.anchor = tg[1]
                    x.ext = None; x.extBar = None; x.brk = False; x.obX = False; x.inRun = False; x.rOpen = None; x.rStart = None; x.kOpen = None; x.kLow = None; x.kStart = None; started = True
                else:
                    x.trig = i; x.level = min(x.level, lvT)
            if x.active:
                m = min(max(i - x.anchor, 0) + prebars, 450, i - 2) if started else 0
                for k in range(max(m, 0), -1, -1):
                    bi = i - k; adv(x, bi, bi >= x.anchor)
            if x.active and (i - x.trig > maxwait or i - x.created > maxage): x.active = False
        # H) trade management (bar > entry bar)
        if tr is not None and i > tr['bar']:
            d = tr['d']; eSL = tr['sl']
            slHit = l[i] <= eSL if d == 1 else h[i] >= eSL
            tpH = [(h[i] >= v) if d == 1 else (l[i] <= v) for v in tr['tp']]
            gapSl = (o[i] <= eSL) if d == 1 else (o[i] >= eSL)
            gapTp = (o[i] >= tr['tp'][0]) if d == 1 else (o[i] <= tr['tp'][0])
            slFirst = slHit and (gapSl or (intrabar == 'cons' and not gapTp))
            tp1First = tpH[0] and not tr['hit1'] and not slFirst
            if tp1First: tr['hit1'] = True
            if be and tp1First and not tr['be']: tr['sl'] = tr['en']; tr['be'] = True
            tpLast = tpH[-1] and not slFirst
            beyond = (c[i] <= eSL) if d == 1 else (c[i] >= eSL)
            bySl = slHit and not tpLast and (slFirst or not tp1First or beyond)
            if tpLast: close_trade(i, max(o[i], tr['tp'][-1]) if d == 1 else min(o[i], tr['tp'][-1]), 'tp')
            elif bySl: close_trade(i, min(o[i], eSL) if d == 1 else max(o[i], eSL), 'be' if tr['be'] else 'sl')
        if pend is not None and tr is None and i > pend['bar']:
            d = pend['d']; e = pend['en']
            touched = l[i] <= e if d == 1 else h[i] >= e
            tp1b = h[i] >= pend['tp'][0] if d == 1 else l[i] <= pend['tp'][0]
            if i - pend['bar'] > expiry: pend = None
            elif touched:
                fp = min(o[i], e) if d == 1 else max(o[i], e)
                tr = dict(d=d, en=fp, sl=pend['sl'], sl0=pend['sl'], tp=pend['tp'], risk=abs(fp - pend['sl']), bar=i, hit1=False, be=False)
                pend = None
                gapStop = d * (fp - tr['sl']) <= 0
                touch = l[i] <= tr['sl'] if d == 1 else h[i] >= tr['sl']
                cbey = c[i] <= tr['sl'] if d == 1 else c[i] >= tr['sl']
                if gapStop or (touch if intrabar == 'cons' else cbey):
                    close_trade(i, fp if gapStop else tr['sl'], 'sl')
            elif tp1b: pend = None
        # I) setups
        plans = {}
        if i >= 50:
            for d in (1, -1):
                x = ctx[d]
                if not x.active or not x.brk or (reqob and not x.obX): continue
                O, H, L, C = T[d]
                e = x.brC; s = x.ext
                nb = min(i - x.brX - 1, 400)
                if any(L[i-k] <= e for k in range(1, nb + 1)): continue   # stale: entry already traded
                cT = C[i]
                if not (e > s and cT > s): continue
                mkt = cT <= e; en = cT if mkt else e; risk = en - s
                if not (risk > 0 and cT > s) or A[i] <= 0: continue
                ra = risk / A[i]
                if ra < minr or ra > maxr: continue
                trd = tr['d'] if tr else 0; pdd = pend['d'] if pend else 0
                fresh = tr is not None and tr['d'] == -d and tr['bar'] == i
                acc = d != trd and d != pdd and not fresh
                x.active = False
                plans[d] = dict(d=d, acc=acc, mkt=mkt, en=d*en, sl=d*s, tp=[d*(en + m*risk) for m in tps])
        if 1 in plans and -1 in plans and plans[1]['acc'] and plans[-1]['acc']:
            plans[1]['acc'] = plans[-1]['acc'] = False
        sig = next((p for p in plans.values() if p['acc']), None)
        if sig:
            d = sig['d']
            if reversal and tr is not None and tr['d'] == -d: close_trade(i, c[i], 'rev')
            if pend is not None and pend['d'] == -d: pend = None
            if tr is None:
                if sig['mkt']:
                    tr = dict(d=d, en=sig['en'], sl=sig['sl'], sl0=sig['sl'], tp=sig['tp'], risk=abs(sig['en']-sig['sl']), bar=i, hit1=False, be=False)
                else:
                    pend = dict(d=d, en=sig['en'], sl=sig['sl'], tp=sig['tp'], bar=i)
    df_t = pd.DataFrame(trades)
    if len(df_t): df_t['t'] = pd.to_datetime(df_t.t, utc=True)
    return df_t, tr, pend

def report(df, cost):
    if df.empty: return 'n0'
    r = df.r - cost / df.risk; eq = r.cumsum(); dd = (eq.cummax() - eq).max(); yr = r.groupby(df.t.dt.year).sum()
    return (f"n{len(df)} hitTP1 {df.hit1.mean()*100:.0f}% win(R>0) {(r>0).mean()*100:.0f}% tot{r.sum():+.1f}R dd{dd:.1f} "
            f"2012-18 {r[df.t<'2019-01-01'].sum():+.1f} 2019-26 {r[df.t>='2019-01-01'].sum():+.1f} lose_yrs {(yr<0).sum()} medrisk${df.risk.median():.1f} "
            f"exits {df.why.value_counts().to_dict()}")
