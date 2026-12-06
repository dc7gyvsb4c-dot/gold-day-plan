// Research only: backtest every chart pattern of patterns.js on Dukascopy XAU/USD 1h (2012-2026) and 4h built from it.
// node research/patbt.js h1full.csv.gz [k] [stop=pat|atr] [tgt=mm|2|1.5]
const fs=require('fs'),zlib=require('zlib'),G=require('../patterns.js');
const [,,file,kA,stopA,tgtA,tfA]=process.argv;const k=+(kA||2),stop=stopA||'pat',tgt=tgtA==null||tgtA==='mm'?'mm':+tgtA,tf=tfA||'1h';
let b=zlib.gunzipSync(fs.readFileSync(file)).toString().trim().split('\n').slice(1).map(r=>{const a=r.split(',');return{t:Date.parse(a[0].replace(' ','T')),o:+a[1],h:+a[2],l:+a[3],c:+a[4]}}).filter(x=>x.h>x.l);
if(tf==='4h'){const m=new Map();b.forEach(x=>{const key=Math.floor(x.t/144e5)*144e5;const y=m.get(key);if(!y)m.set(key,{t:key,o:x.o,h:x.h,l:x.l,c:x.c});else{y.h=Math.max(y.h,x.h);y.l=Math.min(y.l,x.l);y.c=x.c}});b=[...m.values()]}
const A=G.atr(b),z=G.zigzag(b,A,k),P=z.piv,N=b.length-1,COST=0.4,HOLD=tf==='4h'?30:48;
const seen=new Set(),tr=[];
for(let m=4;m<=P.length;m++){const sub=P.slice(Math.max(0,m-7),m);
  G.detect(sub,A[sub[sub.length-1].c]).forEach(pt=>{if(seen.has(pt.key))return;seen.add(pt.key);
    const r=G.play(pt,b,A,pt.born,N,{stop,tgt});if(r.st!=='trade')return;
    let R=null,j=r.j+1;for(;j<=Math.min(N,r.j+HOLD);j++){const x=b[j];const hs=r.side===1?x.l<=r.sl:x.h>=r.sl,ht=r.side===1?x.h>=r.tp:x.l<=r.tp;
      if(hs){R=-1;break}if(ht){R=Math.abs(r.tp-r.e)/r.risk;break}}
    if(R==null){j=Math.min(N,r.j+HOLD);R=r.side*(b[j].c-r.e)/r.risk}
    R-=COST/r.risk;tr.push({type:pt.type,t:b[r.j].t,R,side:r.side,risk:r.risk,ex:j,h:new Date(b[r.j].t).getUTCHours()})})}
const st=L=>{if(!L.length)return'n0';let s=0,pk=0,dd=0;L.sort((a,b)=>a.t-b.t).forEach(x=>{s+=x.R;pk=Math.max(pk,s);dd=Math.max(dd,pk-s)});
  const yr={};L.forEach(x=>{const y=new Date(x.t).getUTCFullYear();yr[y]=(yr[y]||0)+x.R});const h=Math.floor(L.length/2);
  const sum=a=>a.reduce((q,x)=>q+x.R,0);return`n${L.length} win${Math.round(100*L.filter(x=>x.R>0).length/L.length)}% avg${(s/L.length).toFixed(3)} tot${s.toFixed(1)} dd${dd.toFixed(1)} h1 ${sum(L.slice(0,h)).toFixed(1)} h2 ${sum(L.slice(h)).toFixed(1)} losingYrs ${Object.values(yr).filter(v=>v<0).length}/${Object.keys(yr).length}`};
console.log(`tf ${tf} k ${k} stop ${stop} tgt ${tgt} bars ${b.length} pivots ${P.length}`);
const types=[...new Set(tr.map(x=>x.type))].sort();
types.forEach(t=>console.log(t.padEnd(7),st(tr.filter(x=>x.type===t))));
console.log('ALL    ',st(tr.slice()));
if(process.env.SESS)types.forEach(t=>console.log('10-20KSA',t.padEnd(7),st(tr.filter(x=>x.type===t&&x.h>=7&&x.h<17))));
if(process.env.DUMP)fs.writeFileSync(process.env.DUMP,JSON.stringify(tr));
