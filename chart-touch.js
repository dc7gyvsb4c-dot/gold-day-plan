// Chart feel and labels only (MT5-style touch + tidy labels). Reads the chart, never changes candles, signals or alerts.
(function(){
  // ---- two fingers: the candle under the fingers stays under them and the zoom follows the fingers exactly.
  // The chart library's own pinch zooms in fixed steps, so zooming out lagged far behind the fingers.
  const MIN=1.2,MAX=60;
  // true while a finger moves the chart and while it still glides after a flick
  let down=0,upAt=0;const busy=()=>down>0||Date.now()-upAt<700;
  function touch(chart,box){
    const cnt=e=>{down=e.touches.length;upAt=Date.now()};
    ['touchstart','touchend','touchcancel'].forEach(k=>box.addEventListener(k,cnt,{capture:true,passive:true}));
    const ts=chart.timeScale();let g=null;
    const width=()=>ts.width();
    const mid=(e,left)=>{const a=e.touches,x=a.length>1?(a[0].clientX+a[1].clientX)/2:a[0].clientX;return x-left};
    const dist=e=>{const a=e.touches;return Math.max(24,Math.hypot(a[0].clientX-a[1].clientX,a[0].clientY-a[1].clientY))};
    // remember which candle (as a fraction) sits under the fingers, and how wide candles are now
    function hold(e){const r=ts.getVisibleLogicalRange(),W=width();if(!r||!W)return false;const left=box.getBoundingClientRect().left,s=W/(r.to-r.from+1),x=mid(e,left);
      g={left,W,s,at:r.to-(W-1-x)/s,d:e.touches.length>1?dist(e):0};return true}
    box.addEventListener('touchstart',e=>{if(e.touches.length===2||g)hold(e)},{capture:true,passive:true});
    box.addEventListener('touchmove',e=>{if(!g)return;
      // the library must not also pan with one of these fingers
      e.stopPropagation();if(e.cancelable)e.preventDefault();
      const s=g.d&&e.touches.length>1?Math.min(Math.max(MIN,Math.min(MAX,g.W/4)),Math.max(MIN,g.s*dist(e)/g.d)):g.s,to=g.at+(g.W-1-mid(e,g.left))/s;
      ts.setVisibleLogicalRange({from:to-g.W/s+1,to})},{capture:true,passive:false});
    const end=e=>{if(!g)return;if(!e.touches.length)g=null;else hold(e)};
    box.addEventListener('touchend',end,{capture:true,passive:true});box.addEventListener('touchcancel',end,{capture:true,passive:true});
  }

  // ---- one button that brings back the normal view after zooming or dragging the price scale
  function reset(chart,series,btn){
    const ts=chart.timeScale(),ps=chart.priceScale('right');
    const show=()=>{btn.hidden=ps.options().autoScale&&ts.scrollPosition()>-3};
    let q=0;const later=()=>{if(q)return;q=requestAnimationFrame(()=>{q=0;show()})};
    ts.subscribeVisibleLogicalRangeChange(later);
    ['pointerup','pointercancel','touchend','dblclick'].forEach(k=>btn.parentNode.addEventListener(k,later,{passive:true}));
    const run=()=>{ps.applyOptions({autoScale:true});ts.applyOptions({barSpacing:10});ts.scrollToRealTime();btn.hidden=true};
    // keep taps on the button away from the chart
    ['touchstart','touchend','pointerdown','mousedown'].forEach(k=>btn.addEventListener(k,e=>e.stopPropagation(),{passive:true}));
    btn.addEventListener('click',run);
    return{run,fitPrice(){ps.applyOptions({autoScale:true});later()}}
  }

  // ---- labels drawn by the chart itself, so they move in the same frame as the candles and never cover each other
  // item: {v:price, text, color, t:time to stand at (missing = left edge, clear of the TradingView logo), side:1 below / -1 above a candle; no side = ends at that time, just above the line}
  function labels(chart,series){
    let items=[],sig='',req=null;const H=18,F='600 11px "Instrument Sans",system-ui,sans-serif';
    const draw=(c,W,Ht)=>{const used=[],ts=chart.timeScale();c.save();c.font=F;c.textBaseline='middle';
      for(const it of items){const y0=series.priceToCoordinate(it.v);if(y0==null||y0<-4||y0>Ht+4)continue;const w=Math.ceil(c.measureText(it.text).width)+12;let x=6;
        if(it.t!=null){const a=ts.timeToCoordinate(it.t);if(a==null||a<-20||a>W+20)continue;x=it.side==null?a-w:a-w/2;x=Math.max(4,Math.min(x,W-w-4))}
        const base=it.side===1?y0+12:it.side===-1?y0-12-H:y0-H-2;let y=null;
        for(const k of [0,1,-1,2,-2,3,-3]){const v=base+k*(H+2);if(v<2||v+H>Ht-2)continue;if(it.t==null)x=v+H>Ht-42?58:6;if(!used.some(u=>x<u[0]+u[2]+3&&x+w+3>u[0]&&v<u[1]+H+1&&v+H+1>u[1])){y=v;break}}
        if(y==null)continue;used.push([x,y,w]);
        c.fillStyle='rgba(13,13,16,.82)';c.beginPath();c.roundRect?c.roundRect(x,y,w,H,6):c.rect(x,y,w,H);c.fill();
        c.fillStyle=it.color;c.fillText(it.text,x+6,y+H/2+.5)}
      c.restore()};
    const view={zOrder:()=>'top',renderer:()=>({draw:t=>t.useMediaCoordinateSpace(s=>draw(s.context,s.mediaSize.width,s.mediaSize.height))})};
    series.attachPrimitive({attached:p=>{req=p.requestUpdate},detached(){req=null},updateAllViews(){},paneViews:()=>[view]});
    return{set(a){const k=JSON.stringify(a);if(k===sig)return;sig=k;items=a;if(req)req()},count:()=>items.length}
  }
  window.GChart={touch,reset,labels,busy};
})();
