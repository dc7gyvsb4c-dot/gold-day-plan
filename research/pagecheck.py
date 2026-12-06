# Research only: opens the live page in a real headless browser from GitHub, reports the live-data line, price and errors,
# and compares the page price with other gold quotes at the same moment.
import json, subprocess, sys, time, urllib.request
subprocess.run([sys.executable,"-m","pip","install","-q","playwright"],check=True)
subprocess.run([sys.executable,"-m","playwright","install","--with-deps","chromium"],check=True,capture_output=True)
from playwright.sync_api import sync_playwright
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=20) as r: return json.loads(r.read())
    except Exception as e: return {"err":str(e)}
out={"runs":[]}
with sync_playwright() as p:
    b=p.chromium.launch()
    for k in range(3):
        pg=b.new_page(); errs=[]; reqs=[]
        pg.on("console",lambda m: errs.append(m.type+": "+m.text) if m.type in("error","warning") else None)
        pg.on("pageerror",lambda e: errs.append("pageerror: "+str(e)))
        pg.on("requestfailed",lambda r: reqs.append(r.url[:120]+" "+str(r.failure)))
        t=time.time(); pg.goto("https://dc7gyvsb4c-dot.github.io/gold-day-plan/?x=%d"%time.time(),wait_until="load"); pg.wait_for_timeout(20000)
        g=lambda s: pg.evaluate(f"(document.getElementById('{s}')||{{}}).textContent||''")
        out["runs"].append({"lsrc":g("lsrc"),"lpx":g("lpx"),"ltick":g("ltick"),"lsig":g("lsig")[:200],"obsig":g("obsig"),"papsum":g("papsum"),"spot":g("tvq"),"mt5note":g("mt5note"),"pdh":pg.evaluate("document.getElementById('pdh').value"),"pdl":pg.evaluate("document.getElementById('pdl').value"),"pc":pg.evaluate("document.getElementById('pc').value"),"lchg":g("lchg"),"errors":errs[:20],"failed_requests":reqs[:20],"sec":round(time.time()-t,1)})
        pg.close()
    b.close()
out["spot_gold_api"]=get("https://api.gold-api.com/price/XAU")
out["paxg_binance"]=get("https://data-api.binance.vision/api/v3/ticker/price?symbol=PAXGUSDT")
out["paxg_binance_com"]=get("https://api.binance.com/api/v3/ticker/price?symbol=PAXGUSDT")
try:
    import yfinance as yf
    out["yahoo_spot_XAUUSD=X"]=float(yf.Ticker("XAUUSD=X").fast_info["last_price"])
except Exception as e: out["yahoo_spot_XAUUSD=X"]=str(e)
try: out["yahoo_GC=F"]=float(yf.Ticker("GC=F").fast_info["last_price"])
except Exception as e: out["yahoo_GC=F"]=str(e)
json.dump(out,open("research/result.json","w"),indent=1)
