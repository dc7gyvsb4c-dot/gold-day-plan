"""Rebuild of 'HTF Sweep CISD Setups' defaults, backtested on Dukascopy XAU/USD M5 (2019-2026).
LTF signals, M5 fills/exits (real limit fills, stop-first when ambiguous)."""
import sys, numpy as np, pandas as pd

m5 = pd.read_csv(__import__('os').environ.get('M5','/home/user/data/m5.csv.gz'), parse_dates=['t']).set_index('t')
M_t = m5.index.values; M_h = m5.h.values; M_l = m5.l.values; M_o = m5.o.values; M_c = m5.c.values

def rs(rule, off=None):
    sh = pd.Timedelta(off) if off else pd.Timedelta(0)
    x = m5.copy(); x.index = x.index + pd.Timedelta(hours=24) - sh
    d = x.resample(rule, label='left', closed='left').agg({'o':'first','h':'max','l':'min','c':'last'}).dropna()
    d.index = d.index - pd.Timedelta(hours=24) + sh
    return d

def atr(d, n=14):
    pc = d.c.shift()
    tr = np.maximum(d.h-d.l, np.maximum((d.h-pc).abs(), (d.l-pc).abs()))
    return tr.ewm(alpha=1/n, adjust=False).mean().values

def run(ltf, htf, htf_off, entry='close', tps=(1,2,3), be=True, lookback=10, pivlen=3,
        maxwait=36, maxage=120, prebars=30, expiry=60, minr=.25, maxr=3., disp=.5, hours=None, mode='cisd', bdisp=0.):
    L = rs(ltf); H = rs(htf, htf_off)
    A = atr(L)
    lt = L.index.values; lo, hi, op, cl = L.l.values, L.h.values, L.o.values, L.c.values
    ht = H.index.values
    hstep = pd.Timedelta(htf).to_timedelta64()
    # HTF candle id for each LTF bar
    hid = np.searchsorted(ht, lt, side='right') - 1
    Hl, Hh = H.l.values, H.h.values
    n = len(L); lstep = pd.Timedelta(ltf).to_timedelta64()
    # confirmed pivots
    ph = np.full(n, False); pl = np.full(n, False)
    for i in range(pivlen, n-pivlen):
        w = hi[i-pivlen:i+pivlen+1]
        if hi[i] == w.max() and (w == hi[i]).sum() == 1: ph[i] = True
        w = lo[i-pivlen:i+pivlen+1]
        if lo[i] == w.min() and (w == lo[i]).sum() == 1: pl[i] = True
    trades = []; ctx = {1: None, -1: None}; used = set(); busy_until = np.datetime64('1970-01-01')
    # untaken levels tracking: for each completed HTF candle k, taken flags
    takenL = {}; takenH = {}; cur_h = -1
    last_ph = []; last_pl = []  # (bar index) of confirmed pivots
    for i in range(1, n):
        if hid[i] < 1: continue
        if hid[i] != cur_h:
            cur_h = hid[i]
            k = cur_h - 1  # just completed candle
            takenL[k] = False; takenH[k] = False
            for kk in list(takenL):
                if kk < cur_h - lookback: takenL.pop(kk); takenH.pop(kk, None)
        # pivots confirmed at bar i (pivot at i-pivlen)
        j = i - pivlen
        if j >= 0 and ph[j]: last_ph.append(j)
        if j >= 0 and pl[j]: last_pl.append(j)
        # sweeps
        for kk in takenL:
            if not takenL[kk] and lo[i] < Hl[kk]:
                takenL[kk] = True
                c = ctx[1]
                if c is None or i - c['start'] > maxage: ctx[1] = dict(start=i, last=i)
                else: c['last'] = i
            if not takenH[kk] and hi[i] > Hh[kk]:
                takenH[kk] = True
                c = ctx[-1]
                if c is None or i - c['start'] > maxage: ctx[-1] = dict(start=i, last=i)
                else: c['last'] = i
        for d in (1, -1):
            c = ctx[d]
            if c is None: continue
            if i - c['last'] > maxwait or i - c['start'] > maxage: ctx[d] = None; continue
            if i == c['last'] and False: continue
            piv = last_ph if d == 1 else last_pl
            if not piv: continue
            seg = lo[c['start']:i+1] if d == 1 else hi[c['start']:i+1]
            x = c['start'] + (int(np.argmin(seg)) if d == 1 else int(np.argmax(seg)))
            ext = seg.min() if d == 1 else seg.max()
            if mode == 'cisd':
                if 'cisd' not in c or c.get('x') != x:
                    c['x'] = x; c.pop('cisd', None)
                    r = x
                    opp = (lambda k: cl[k] < op[k]) if d == 1 else (lambda k: cl[k] > op[k])
                    if not opp(r): r -= 1
                    while r - 1 >= max(0, x - prebars) and opp(r - 1): r -= 1
                    c['lvl'] = op[r] if opp(r) else None
                if c['lvl'] is None or x == i: continue
                if not c.get('cisd'):
                    ok = cl[i] > c['lvl'] if d == 1 else cl[i] < c['lvl']
                    if not ok or abs(cl[i]-op[i]) < disp*A[i]: continue
                    c['cisd'] = True
                cand = [q for q in piv if q < x and q >= x - prebars]
                if not cand: continue
                p = cand[-1]
                ok = cl[i] > hi[p] if d == 1 else cl[i] < lo[p]
                if not ok: continue
                if abs(cl[i]-op[i]) < bdisp*A[i]: continue
            else:
                p = piv[-1]
                if p < c['start'] - prebars: continue
                lvl = hi[p] if d == 1 else lo[p]
                crossed = cl[i] > lvl and cl[i-1] <= lvl if d == 1 else cl[i] < lvl and cl[i-1] >= lvl
                if not crossed: continue
                if abs(cl[i]-op[i]) < disp*A[i]: continue
            if entry == 'close': e = cl[p]
            elif entry == 'hl': e = hi[p] if d == 1 else lo[p]
            else: e = (max(op[p],cl[p]) + (min(op[p],cl[p]))) / 2
            if d == 1 and e <= ext or d == -1 and e >= ext: continue
            risk = abs(e - ext)
            if risk < minr*A[i] or risk > maxr*A[i]: continue
            key = (d, round(e, 6))
            ctx[d] = None
            if key in used: continue
            t0 = lt[i] + lstep  # order live from next LTF bar
            if t0 < busy_until: continue
            if hours is not None:
                hh = (pd.Timestamp(lt[i]).hour + 3) % 24
                if not (hours[0] <= hh < hours[1]): continue
            used.add(key)
            res = sim(d, e, ext, t0, t0 + expiry*lstep, tps, be)
            if res is None: continue
            r, tend, rk = res
            busy_until = tend
            trades.append((pd.Timestamp(t0), d, r, rk))
    return pd.DataFrame(trades, columns=['t','d','r','risk'])

def sim(d, e, s, t0, texp, tps, be):
    a = np.searchsorted(M_t, t0); b = np.searchsorted(M_t, texp)
    risk = abs(e - s)
    tp1 = e + d*tps[0]*risk
    fill = None
    for k in range(a, min(b, len(M_t))):
        if d == 1:
            if M_l[k] <= e: fill = k; break
            if M_h[k] >= tp1: return None
        else:
            if M_h[k] >= e: fill = k; break
            if M_l[k] <= tp1: return None
    if fill is None: return None
    ent = min(e, M_o[fill]) if d == 1 else max(e, M_o[fill])  # gap through limit -> better price
    stop = s; parts = len(tps); done = 0; R = 0.0; hit = 0
    tgt = [e + d*x*risk for x in tps]
    k = fill
    # fill bar: stop check only (conservative)
    if (d == 1 and M_l[k] <= stop) or (d == -1 and M_h[k] >= stop):
        return ((stop-ent)*d/risk, M_t[k], risk)
    k += 1
    while k < len(M_t):
        if (d == 1 and M_l[k] <= stop) or (d == -1 and M_h[k] >= stop):
            R += (parts-hit)/parts * (stop-ent)*d/risk; return (R, M_t[k], risk)
        while hit < parts and ((d == 1 and M_h[k] >= tgt[hit]) or (d == -1 and M_l[k] <= tgt[hit])):
            R += (tgt[hit]-ent)*d/risk/parts; hit += 1
            if be and hit == 1: stop = ent
        if hit == parts: return (R, M_t[k], risk)
        k += 1
    return (R, M_t[-1], risk)

def report(df, cost):
    if df.empty: return 'n0'
    r = df.r - cost/df.risk
    eq = r.cumsum(); dd = (eq.cummax()-eq).max()
    yr = r.groupby(df.t.dt.year).sum().round(1)
    h1 = r[df.t < '2023-01-01'].sum(); h2 = r[df.t >= '2023-01-01'].sum()
    return (f"n{len(df)} win{(r>0).mean()*100:.0f}% tot{r.sum():+.1f}R avg{r.mean():+.2f} dd{dd:.1f} "
            f"19-22 {h1:+.1f} 23-26 {h2:+.1f} lose_yrs {(yr<0).sum()} medrisk${df.risk.median():.2f} | "
            + ' '.join(f"{y%100}:{v:+.0f}" for y, v in yr.items()))

if __name__ == '__main__':
    cfgs = {
      '1H->D':  dict(ltf='1h', htf='1D', htf_off='22h'),
      '15m->4H': dict(ltf='15min', htf='4h', htf_off='22h'),
    }
    variants = {
      'default TP1/2/3+BE': {},
      'single 2R':          dict(tps=(2,), be=False),
      'entry=breaker H/L':  dict(entry='hl'),
      'KSA 10-20 only':     dict(hours=(10, 20)),
    }
    for cn, c in cfgs.items():
        for vn, v in variants.items():
            df = run(**c, **v)
            for cost in (.4, .8):
                print(f"{cn:8} {vn:20} ${cost}: {report(df, cost)}", flush=True)
