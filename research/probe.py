# Research only: checks which Dukascopy files GitHub can reach (status, size, first decoded row)
import json, time, urllib.request, lzma, struct
B="https://datafeed.dukascopy.com/datafeed/XAUUSD"
U=[B+"/2020/00/BID_candles_hour_1.bi5",B+"/2020/00/02/BID_candles_min_1.bi5",B+"/2020/BID_candles_day_1.bi5",B+"/2020/00/02/10h_ticks.bi5",B+"/2026/10/BID_candles_hour_1.bi5",B+"/2026/11/02/BID_candles_min_1.bi5"]
out=[]
for u in U:
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30); b=r.read(); st=r.status
        try: x=lzma.decompress(b); row=list(struct.unpack(">iiiiif",x[:24])) if len(x)>=24 else None; n=len(x)
        except Exception as e: row=str(e); n=None
    except Exception as e: st=str(e); b=b""; row=None; n=None
    out.append({"u":u,"status":st,"bytes":len(b),"unpacked":n,"row":row,"sec":round(time.time()-t,2)})
json.dump(out,open("research/result.json","w"),indent=1)
