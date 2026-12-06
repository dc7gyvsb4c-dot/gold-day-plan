# Research only: yesterday's high/low of gold from several real sources, on UTC days and on New York 17:00 (MT5/TradingView) days.
import json, urllib.request, datetime as dt
def get(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0","Origin":"https://dc7gyvsb4c-dot.github.io"}),timeout=25)
    return r.read().decode("utf8","replace"), r.headers.get("Access-Control-Allow-Origin")
out={}
def days(bars,shift_h):
    d={}
    for t,h,l,c in bars:
        k=(dt.datetime.utcfromtimestamp(t)+dt.timedelta(hours=shift_h)).strftime("%Y-%m-%d")
        x=d.setdefault(k,[h,l,c]); x[0]=max(x[0],h); x[1]=min(x[1],l); x[2]=c
    return {k:[round(v,2) for v in x] for k,x in sorted(d.items())[-6:]}
try:
    s,_=get("https://data-api.binance.vision/api/v3/klines?symbol=PAXGUSDT&interval=1h&limit=200")
    b=[(k[0]/1000,float(k[2]),float(k[3]),float(k[4])) for k in json.loads(s)]
    out["paxg_utc"]=days(b,0); out["paxg_ny17"]=days(b,2)  # NY 17:00 EST = 22:00 UTC -> shift +2h
    s,_=get("https://data-api.binance.vision/api/v3/klines?symbol=PAXGUSDT&interval=1d&limit=6")
    out["paxg_1d"]={dt.datetime.utcfromtimestamp(k[0]/1000).strftime("%Y-%m-%d"):[k[2],k[3],k[4]] for k in json.loads(s)}
except Exception as e: out["paxg_err"]=str(e)[:200]
for sym in ["GC=F","XAUUSD=X"]:
    try:
        s,_=get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1h&range=7d")
        r=json.loads(s)["chart"]["result"][0]; q=r["indicators"]["quote"][0]
        b=[(t,h,l,c) for t,h,l,c in zip(r["timestamp"],q["high"],q["low"],q["close"]) if h and l and c]
        out[sym+"_utc"]=days(b,0); out[sym+"_ny17"]=days(b,2)
    except Exception as e: out[sym+"_err"]=str(e)[:200]
for u in ["https://stooq.com/q/d/l/?s=xauusd&i=d","https://stooq.com/q/l/?s=xauusd&f=sd2t2ohlc&h&e=csv","https://api.gold-api.com/price/XAU"]:
    try: s,c=get(u); out[u]={"cors":c,"body":s[-600:]}
    except Exception as e: out[u]={"err":str(e)[:200]}
json.dump(out,open("research/result.json","w"),indent=1); print(json.dumps(out,indent=1))
