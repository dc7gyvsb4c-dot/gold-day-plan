# Research only: dumps the last 2 days of gold 15m candles (for reviewing a trade)
import json, yfinance as yf, pandas as pd
h=yf.download("GC=F",period="2d",interval="15m",auto_adjust=False,progress=False)
if isinstance(h.columns,pd.MultiIndex): h.columns=h.columns.get_level_values(0)
h=h[["Open","High","Low","Close"]].dropna().tail(80)
json.dump([[str(i)]+[round(float(x),2) for x in r] for i,r in zip(h.index,h.values)],open("research/result.json","w"))
