# Research only: which free XAU/USD spot feeds answer a browser (CORS) and how far PAXG is from them.
import json, urllib.request, time
U=["https://api.gold-api.com/price/XAU","https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD","https://api.gold-api.com/price/XAU","https://data-asg.goldprice.org/dbXRates/USD",
   "https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD",
   "https://data-api.binance.vision/api/v3/ticker/price?symbol=PAXGUSDT",
   "https://query1.finance.yahoo.com/v8/finance/chart/XAUUSD=X?interval=1m&range=1d"]
out={}
for u in U:
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0","Origin":"https://dc7gyvsb4c-dot.github.io"}),timeout=20)
        out[u]={"status":r.status,"cors":r.headers.get("Access-Control-Allow-Origin"),"ms":int((time.time()-t)*1000),"body":r.read()[:600].decode("utf8","replace")}
    except Exception as e: out[u]={"err":str(e)[:200]}
json.dump(out,open("research/result.json","w"),indent=1); print(json.dumps(out,indent=1))
