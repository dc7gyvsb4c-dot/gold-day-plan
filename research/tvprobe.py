# Research only: which TradingView single-quote widget symbol shows the real gold price (phone-size, iPhone UA).
import json, subprocess, sys, time
subprocess.run([sys.executable,"-m","pip","install","-q","playwright"],check=True)
subprocess.run([sys.executable,"-m","playwright","install","--with-deps","chromium"],check=True,capture_output=True)
from playwright.sync_api import sync_playwright
SYMS=["OANDA:XAUUSD","FX_IDC:XAUUSD","TVC:GOLD","PEPPERSTONE:XAUUSD","FOREXCOM:XAUUSD","CAPITALCOM:GOLD","FXOPEN:XAUUSD","ICMARKETS:XAUUSD"]
out={}
with sync_playwright() as p:
    b=p.chromium.launch()
    for mob in (False,True):
        ctx=b.new_context(**(p.devices["iPhone 13"] if mob else {}))
        for s in SYMS:
            pg=ctx.new_page()
            html='<html><body style="background:#111"><div class="tradingview-widget-container"><div class="tradingview-widget-container__widget"></div><script src="https://s3.tradingview.com/external-embedding/embed-widget-single-quote.js" async>'+json.dumps({"symbol":s,"width":"100%","isTransparent":True,"colorTheme":"dark","locale":"en"})+'</script></div></body></html>'
            pg.set_content(html); pg.wait_for_timeout(9000)
            txt=[]
            for f in pg.frames[1:]:
                try: txt.append(f.inner_text("body")[:200])
                except Exception as e: txt.append("err "+str(e)[:80])
            out[("mobile " if mob else "desktop ")+s]=txt
            pg.close()
        ctx.close()
    b.close()
json.dump(out,open("research/result.json","w"),indent=1); print(json.dumps(out,indent=1))
