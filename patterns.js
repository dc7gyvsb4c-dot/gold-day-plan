// Chart pattern finder for the Gold Day Plan chart page. The same file runs the 14-year backtest (research/patbt.js),
// so what the page draws is exactly what was tested. Bars: [{t,o,h,l,c}], oldest first.
// Swings come from a zigzag that only confirms a high after price falls K x ATR from it (and the other way round),
// so nothing here looks into the future: a pattern only exists once its last swing is confirmed.
(function(root){
'use strict';
const K=2;                       // zigzag size in ATR(14)
// 14-year Dukascopy XAU/USD 1h test, 2012-2026, $0.40 cost a trade (research/patbt.js). v: ok = held up, mixed = weak, no = lost or broke even.
// rule = the stop/target that was tested: atr = 1.5 x ATR stop, pat = the pattern's own swing; tgt = R multiple or mm (measured move).
const STATS={
  bflag:{v:'ok',rule:{stop:'atr',tgt:2},t:'54 trades, 54% won, +0.55R each, worst losing run 3.4R. Inside 12:30–22:30 India time: 38 trades, +0.51R each. Rare (about 4 a year).'},
  dbot:{v:'mixed',rule:{stop:'atr',tgt:2},t:'190 trades, 42% won, +0.18R each, worst losing run 14R. Inside 12:30–22:30 India time it only broke even.'},
  tbot:{v:'mixed',rule:{stop:'pat',tgt:'mm'},t:'Only 31 trades in 14 years, 58% won, +0.22R each. Too few to trust.'},
  dtop:{v:'no',rule:{stop:'pat',tgt:'mm'},t:'138 trades, +0.09R each with the textbook stop but −0.12R with a 1.5 ATR stop; lost in 6 of 15 years.'},
  hs:{v:'no',t:'91 trades, 33% won, −0.27R each. Lost money.'},
  ihs:{v:'no',t:'110 trades, 35% won, −0.12R each. Lost money.'},
  ttop:{v:'no',t:'37 trades, 41% won, −0.33R each. Lost money.'},
  asc:{v:'no',t:'166 trades, 40% won, +0.02R each (break-even), worst losing run 20R.'},
  desc:{v:'no',t:'182 trades, 40% won, −0.07R each. Lost money.'},
  sym:{v:'no',t:'668 trades, 34% won, +0.08R each but worst losing run 43R. Too risky.'},
  rwedge:{v:'no',t:'493 trades, 32% won, +0.05R each, worst losing run 41R, lost in the recent 7 years.'},
  fwedge:{v:'no',t:'384 trades, 34% won, +0.01R each (break-even), worst losing run 57R.'},
  sflag:{v:'no',t:'18 trades, 33% won, −0.15R each. Lost money.'}};
const ruleOf=t=>(STATS[t]&&STATS[t].rule)||{stop:'pat',tgt:'mm'};
function atr(b,n){n=n||14;const a=new Array(b.length).fill(NaN);let s=0;
  for(let i=1;i<b.length;i++){const tr=Math.max(b[i].h-b[i].l,Math.abs(b[i].h-b[i-1].c),Math.abs(b[i].l-b[i-1].c));
    if(i<=n){s+=tr;if(i===n)a[i]=s/n}else a[i]=(a[i-1]*(n-1)+tr)/n}
  for(let i=0;i<b.length&&isNaN(a[i]);i++)a[i]=b[i].h-b[i].l||1;return a}
function zigzag(b,A,k){k=k||K;const P=[];if(b.length<3)return{piv:P,cur:null};
  let dir=1,eh=b[0].h,ih=0,el=b[0].l,il=0;
  for(let j=1;j<b.length;j++){const th=k*A[j];
    if(dir===1){if(b[j].h>eh){eh=b[j].h;ih=j}else if(eh-b[j].l>=th){P.push({i:ih,p:eh,k:'H',c:j});dir=-1;el=b[j].l;il=j}}
    else{if(b[j].l<el){el=b[j].l;il=j}else if(b[j].h-el>=th){P.push({i:il,p:el,k:'L',c:j});dir=1;eh=b[j].h;ih=j}}}
  return{piv:P,cur:dir===1?{i:ih,p:eh,k:'H'}:{i:il,p:el,k:'L'}}}
const lineAt=(L,j)=>L.v1+(L.v2-L.v1)*(j-L.i1)/((L.i2-L.i1)||1);
const mk=(a,b,role,label)=>({i1:a.i,v1:a.p,i2:b.i,v2:b.p,role,label});
const flat=(i1,v,i2,role,label)=>({i1,v1:v,i2,v2:v,role,label});
// Patterns that end at the latest confirmed swing. p = last swings (oldest first), A = ATR now.
function detect(p,A){const out=[],n=p.length;if(n<4)return out;const P=k=>p[n-k];      // P(1) = latest swing
  const span=(a,b)=>b.i-a.i;
  // Double / triple top and bottom: equal peaks with a clear dip between, after a move into them
  for(const top of [true,false]){
    const s=top?-1:1,X=top?'H':'L';
    if(P(1).k===X&&n>=4){const h1=P(3),m=P(2),h2=P(1),pre=P(4);const ex=top?Math.max(h1.p,h2.p):Math.min(h1.p,h2.p),ht=Math.abs(ex-m.p);
      if(ht>=3*A&&Math.abs(h1.p-h2.p)<=Math.max(.5*A,.2*ht)&&span(h1,h2)>=5&&span(h1,h2)<=150&&(top?pre.p<m.p:pre.p>m.p))
        out.push({type:top?'dtop':'dbot',name:top?'Double top':'Double bottom',side:s,piv:[h1,m,h2],
          lines:[mk(h1,h2,'peak',top?'Tops':'Bottoms'),flat(h1.i,m.p,h2.i,'neck','Neckline')],trig:1,stop:ex,ht,inv:ex})}
    if(P(1).k===X&&n>=6){const a=P(5),m1=P(4),b2=P(3),m2=P(2),c=P(1),pre=P(6);const ex=top?Math.max(a.p,b2.p,c.p):Math.min(a.p,b2.p,c.p),
      nk=top?Math.min(m1.p,m2.p):Math.max(m1.p,m2.p),ht=Math.abs(ex-nk),tol=Math.max(.5*A,.2*ht);
      if(ht>=3*A&&Math.max(a.p,b2.p,c.p)-Math.min(a.p,b2.p,c.p)<=tol&&span(a,c)<=200&&(top?pre.p<nk:pre.p>nk))
        out.push({type:top?'ttop':'tbot',name:top?'Triple top':'Triple bottom',side:s,piv:[a,m1,b2,m2,c],
          lines:[mk(a,c,'peak',top?'Tops':'Bottoms'),flat(a.i,nk,c.i,'neck','Neckline')],trig:1,stop:ex,ht,inv:ex})}
    // Head and shoulders (top) / inverse (bottom)
    if(P(1).k===X&&n>=6){const ls=P(5),n1=P(4),hd=P(3),n2=P(2),rs=P(1),pre=P(6);
      const big=top?(hd.p>ls.p&&hd.p>rs.p):(hd.p<ls.p&&hd.p<rs.p);const neck=mk(n1,n2,'neck','Neckline');const nkH=lineAt(neck,hd.i),ht=Math.abs(hd.p-nkH);
      if(big&&ht>=3*A&&Math.abs(ls.p-rs.p)<=.35*ht&&Math.abs(hd.p-ls.p)>=.25*ht&&Math.abs(hd.p-rs.p)>=.25*ht&&span(ls,rs)<=200&&(top?pre.p<Math.min(n1.p,n2.p):pre.p>Math.max(n1.p,n2.p)))
        out.push({type:top?'hs':'ihs',name:top?'Head and shoulders':'Inverse head and shoulders',side:s,piv:[ls,n1,hd,n2,rs],
          lines:[neck,mk(ls,hd,'shape',''),mk(hd,rs,'shape','')],trig:0,stop:rs.p,ht,inv:hd.p})}}
  // Triangles and wedges: line through the last 2 highs and the last 2 lows
  {const hs=p.slice(-5).filter(x=>x.k==='H').slice(-2),ls=p.slice(-5).filter(x=>x.k==='L').slice(-2);
    if(hs.length===2&&ls.length===2){const U=mk(hs[0],hs[1],'upper','Top line'),L=mk(ls[0],ls[1],'lower','Bottom line'),i0=Math.min(hs[0].i,ls[0].i),i1=Math.max(hs[1].i,ls[1].i);
      const du=hs[1].p-hs[0].p,dl=ls[1].p-ls[0].p,w0=lineAt(U,i0)-lineAt(L,i0),w1=lineAt(U,i1)-lineAt(L,i1),fl=.75*A;
      if(w0>=3*A&&w1>0&&i1-i0>=8&&i1-i0<=200){let t=null;
        if(w1<=.8*w0){if(Math.abs(du)<=fl&&dl>fl)t=['asc','Ascending triangle',1];else if(du<-fl&&Math.abs(dl)<=fl)t=['desc','Descending triangle',-1];
          else if(du<-fl&&dl>fl)t=['sym','Symmetrical triangle',0];else if(du>fl&&dl>fl)t=['rwedge','Rising wedge',-1];else if(du<-fl&&dl<-fl)t=['fwedge','Falling wedge',1]}
        if(t)out.push({type:t[0],name:t[1],side:t[2],piv:[...hs,...ls].sort((a,b)=>a.i-b.i),lines:[U,L],trig:t[2]===1?0:t[2]===-1?1:-1,ht:w0,
          stop:t[2]===1?ls[1].p:hs[1].p,stopUp:ls[1].p,stopDn:hs[1].p,opp:t[2]===1?1:t[2]===-1?0:null})}}}
  // Flags and pennants: a strong pole, then a small pause that drifts against it
  {for(const up of [true,false]){const T=up?'H':'L';
    // pole start, pole end (top), pause swing, pause end
    if(n>=4&&P(1).k===T){const p0=P(4),pt=P(3),q=P(2),r=P(1);const pole=Math.abs(pt.p-p0.p),back=Math.abs(pt.p-q.p);
      if(pole>=5*A&&span(p0,pt)<=15&&back<=.5*pole&&(up?r.p<=pt.p+.25*A:r.p>=pt.p-.25*A)&&span(pt,r)<=30){
        const U=mk(pt,r,up?'upper':'lower',up?'Flag top':'Flag bottom'),sl=(r.p-pt.p)/((r.i-pt.i)||1);
        const L={i1:pt.i,v1:q.p+sl*(pt.i-q.i),i2:r.i,v2:q.p+sl*(r.i-q.i),role:up?'lower':'upper',label:''};
        out.push({type:up?'bflag':'sflag',name:up?'Bull flag':'Bear flag',side:up?1:-1,piv:[p0,pt,q,r],lines:[mk(p0,pt,'pole','Pole'),U,L],trig:1,ht:pole,
          stop:q.p,inv:q.p})}}}}
  out.forEach(x=>{x.key=x.type+':'+x.piv.map(v=>v.i).join(',');x.born=Math.max(...x.piv.map(v=>v.c==null?v.i:v.c));x.last=Math.max(...x.piv.map(v=>v.i));x.first=Math.min(...x.piv.map(v=>v.i))});
  return out}
// Walk a pattern forward from its birth: did price close through the trigger line? Returns the trade (or the state now).
// opts.tgt: 'mm' measured move, or a number of R. Stops are the pattern's own invalidation swing.
function play(pt,b,A,from,to,opts){opts=opts||{};const exp=pt.born+Math.min(60,Math.max(15,2*(pt.last-pt.first)));
  for(let j=Math.max(from,pt.born);j<=Math.min(to,b.length-1,exp);j++){const x=b[j],a=A[j];
    const tryS=s=>{let lv;if(pt.trig===-1)lv=lineAt(pt.lines[s===1?0:1],j);else lv=lineAt(pt.lines[pt.trig],j);
      if(s===1?x.c>lv:x.c<lv){const e=x.c,sl0=pt.trig===-1?(s===1?pt.stopUp:pt.stopDn):pt.stop,sl=opts.stop==='atr'?e-s*1.5*a:sl0-s*.1*a,risk=s*(e-sl);
        if(!(risk>=.5*a&&risk<=5*a))return{st:'skip',j,why:risk<.5*a?'stop too close':'stop too far'};
        const tgt=opts.tgt||'mm',tp=tgt==='mm'?e+s*Math.max(pt.ht,risk):e+s*tgt*risk;return{st:'trade',j,side:s,e,sl,tp,risk}}
      return null};
    if(pt.inv!=null&&pt.trig!==-1&&(pt.side===1?x.l<pt.inv:x.h>pt.inv))return{st:'failed',j};
    if(pt.opp!=null&&(pt.side===1?x.c<lineAt(pt.lines[pt.opp],j):x.c>lineAt(pt.lines[pt.opp],j)))return{st:'failed',j};
    if(pt.trig===-1){const u=tryS(1)||tryS(-1);if(u)return u}else{const u=tryS(pt.side);if(u)return u}}
  return{st:to>=exp?'expired':'waiting',exp}}
// Support / resistance: swing prices that were hit 2+ times (within 0.6 ATR), strongest first
function levels(piv,A,px,maxN){const cl=[];piv.forEach(v=>{const c=cl.find(z=>Math.abs(z.p-v.p)<=.6*A);if(c){c.n++;c.p=(c.p*(c.n-1)+v.p)/c.n;c.last=Math.max(c.last,v.i)}else cl.push({p:v.p,n:1,last:v.i})});
  const ok=cl.filter(z=>z.n>=2);const up=ok.filter(z=>z.p>px).sort((a,b)=>a.p-b.p).slice(0,maxN||2),dn=ok.filter(z=>z.p<=px).sort((a,b)=>b.p-a.p).slice(0,maxN||2);return{up,dn}}
// Everything the chart needs for the latest bar
function scan(b,opts){opts=opts||{};const A=atr(b),z=zigzag(b,A,opts.k),n=b.length-1;if(n<30)return{piv:z.piv,cur:z.cur,pats:[],lv:{up:[],dn:[]},A:A[n]};
  const pats=[],seen=new Set();
  for(let m=4;m<=z.piv.length;m++){const sub=z.piv.slice(Math.max(0,m-7),m);if(sub[sub.length-1].c==null)continue;
    detect(sub,A[sub[sub.length-1].c]).forEach(pt=>{if(seen.has(pt.key))return;seen.add(pt.key);pt.res=play(pt,b,A,pt.born,n,opts.rule?opts:ruleOf(pt.type));if(n-pt.last<=(opts.keep||150))pats.push(pt)})}
  return{piv:z.piv,cur:z.cur,pats,lv:levels(z.piv.filter(v=>n-v.i<=300),A[n],b[n].c),A:A[n]}}
// Would-be trade if the pattern breaks on bar j (for the chart). null for two-way patterns.
function plan(pt,A,j,a){if(pt.trig===-1)return null;const r=ruleOf(pt.type),s=pt.side,e=lineAt(pt.lines[pt.trig],j),sl=r.stop==='atr'?e-s*1.5*a:pt.stop-s*.1*a,risk=s*(e-sl);
  if(!(risk>0))return null;return{side:s,e,sl,tp:r.tgt==='mm'?e+s*Math.max(pt.ht,risk):e+s*r.tgt*risk,risk}}
// What the chart page shows: all patterns from the 2 ATR zigzag, flags from the 1.5 ATR one (the sizes they were tested at)
function scanPage(b){const a=scan(b,{k:2}),f=scan(b,{k:1.5});a.pats=a.pats.filter(p=>!/flag/.test(p.type)).concat(f.pats.filter(p=>/flag/.test(p.type))).sort((x,y)=>x.last-y.last);return a}
// 10 Dec 2026 (Anju chose real money): the 3 patterns that held up on 22 years of 1h gold (2003-2026, cost 0.02% of price,
// stop <= ~$30, one trade at a time, 48h max): Double bottom, Bull flag, Triple bottom = 310 trades, 44% won, +78R, worst drop 13.6R.
// Entry = close of the 1h candle that breaks the line (market), stop/target = the tested rule, exit after 48 candles if neither hit.
const REAL={dbot:2,tbot:2,bflag:1.5};
function realScan(b,now,cap){const H=3600e3,out={tr:[],wait:[]};if(!b||b.length<60)return out;const A=atr(b),N=b.length-1,all=[];
  for(const k of [2,1.5]){const P=zigzag(b,A,k).piv,seen=new Set();
    for(let m=4;m<=P.length;m++){const sub=P.slice(Math.max(0,m-7),m);
      detect(sub,A[sub[sub.length-1].c]).forEach(pt=>{if(REAL[pt.type]!==k||seen.has(pt.key))return;seen.add(pt.key);
        const r=play(pt,b,A,pt.born,N,ruleOf(pt.type));
        if(r.st==='trade')all.push({pt,r});else if(r.st==='waiting'&&N-pt.last<=60){const w=plan(pt,A,N+1,A[N]);if(w)out.wait.push({type:pt.type,name:pt.name,e:w.e,sl:w.sl,tp:w.tp,risk:w.risk,big:w.risk>cap})}})}}
  all.sort((x,y)=>x.r.j-y.r.j);let busy=-1;
  all.forEach(({pt,r})=>{if(r.j<=busy)return;const t=b[r.j].t+H,big=r.risk>cap;
    const o={pl:'pat',type:pt.type,name:pt.name,side:'BUY',t,entry:+r.e.toFixed(2),sl:+r.sl.toFixed(2),tp:+r.tp.toFixed(2),risk:r.risk,big,res:'open',r:0};
    if(!big){let j=r.j+1;for(;j<=Math.min(N,r.j+48);j++){const x=b[j];if(x.l<=r.sl){o.res='loss';o.r=-1;break}if(x.h>=r.tp){o.res='win';o.r=(r.tp-r.e)/r.risk;break}}
      if(o.res==='open'&&r.j+48<=N){j=r.j+48;o.res='closed';o.r=(b[j].c-r.e)/r.risk}o.end=o.res==='open'?null:b[Math.min(j,N)].t+H;busy=o.res==='open'?N:Math.min(j,N)}
    out.tr.push(o)});
  return out}
const api={K,STATS,REAL,atr,zigzag,detect,play,plan,levels,scan,scanPage,lineAt,realScan};
if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.GPat=api;
})(typeof window!=='undefined'?window:this);
