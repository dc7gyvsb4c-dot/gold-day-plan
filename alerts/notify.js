// Phone alert when the live page shows a clean signal. Runs the real page (same rules as on the phone), no keys, no trades.
// 8 Dec: real money follows Plan 3 (Sweep CISD) only: push each NEW Plan 3 limit setup once (so Anju can place it in MT5), and its fill.
// Plan 1 and Plan 2 pushes stay as low-priority info. With the TD_KEY secret, the first check after each hour close uses
// Twelve Data XAU/USD (same data as Anju's phone) and only those checks decide Plan 3 pushes; other checks use the free gold token feed.
const {chromium}=require('playwright');const fs=require('fs');
const TOPIC='gdp-gold-6b4c233034c8',PAGE='https://dc7gyvsb4c-dot.github.io/gold-day-plan/',mode=process.argv[2]||'';
// 14 Dec: every push is also written to state/feed.json (alert-state branch); Anju's Claude notification tasks read it.
async function push(title,msg,prio,tags){let f=[];try{f=JSON.parse(fs.readFileSync('state/feed.json','utf8'))}catch(e){}if(!Array.isArray(f))f=[];
  f.push({at:new Date().toISOString(),title,msg,prio});fs.mkdirSync('state',{recursive:true});fs.writeFileSync('state/feed.json',JSON.stringify(f.slice(-200)));
  try{const r=await fetch('https://ntfy.sh/'+TOPIC,{method:'POST',body:msg,headers:{Title:title,Priority:prio,Tags:tags,Click:PAGE}});console.log('ntfy',r.status)}catch(e){console.log('ntfy failed',e.message)}}
// 31 Dec 2026: every time in a message is India time (UTC+5:30; Anju is in India for 3 months). The trading day itself stays on Saudi time.
const DTZ=5.5,hmI=t=>{const h=new Date(t+DTZ*3600e3).toISOString().slice(11,16);return h<'05:00'?h+' (night)':h};
// 31 Dec 2026 bug: without a TD_KEY secret every check used the gold token (PAXG), so Plan 3 levels were $5-10 off real gold and moved
// at every check. Now every check reads real XAU/USD spot candles (Dukascopy, free, no key) and hands them to the page in the format
// it already knows for real spot data. If that source fails, the page falls back to the token as before (see spotOK below).
const DK={'1min':'1MIN','1h':'1HOUR','15min':'15MIN','5min':'5MIN','1day':'1DAY'},dkC={};
async function dk(iv,n){const k=iv+n;if(!dkC[k])dkC[k]=(async()=>{let er;for(let i=0;i<3;i++){try{
    const u='https://freeserv.dukascopy.com/2.0/index.php?path=chart%2Fjson3&splits=true&stocks=true&time_direction=P&interval='+DK[iv]+'&offer_side=B&instrument=XAU%2FUSD&limit='+n+'&timestamp='+Date.now()+'&jsonp=_callbacks____1abc';
    const r=await fetch(u,{headers:{'User-Agent':'Mozilla/5.0',Referer:'https://freeserv.dukascopy.com/2.0/?path=chart/index&showUI=true'},signal:AbortSignal.timeout(20000)}),t=await r.text();
    const a=JSON.parse(t.slice(t.indexOf('(')+1,t.lastIndexOf(')')));if(!Array.isArray(a)||a.length<Math.min(n,300)*0.8||!a.every(x=>x.length>4&&x[2]>=x[3]&&x[3]>500))throw new Error('bad candles');
    return a.sort((x,y)=>y[0]-x[0])}catch(e){er=e;await new Promise(q=>setTimeout(q,1500))}}throw er})();return dkC[k]}
// the price right now: Dukascopy candles can run about 10 minutes late, so the newest price comes from a live spot quote (bid, like MT5 charts)
async function liveBid(){const g=async u=>{const r=await fetch(u,{signal:AbortSignal.timeout(8000)});return r.json()};
  try{const j=await g('https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD'),q=j.filter(x=>Date.now()-x.ts<120e3).sort((a,b)=>b.ts-a.ts)[0],v=+q.spreadProfilePrices[0].bid;if(v>500)return v}catch(e){}
  try{const j=await g('https://api.gold-api.com/price/XAU');if(+j.price>500&&Date.now()-Date.parse(j.updatedAt)<300e3)return +j.price}catch(e){}return null}
let hourFull=false;// true when the last closed 1h candle has all its minutes: only then do candle signals count
async function spotRoute(c){if(process.env.NO_SPOT)return false;let h;try{h=await dk('1h',3800)}catch(e){console.log('spot candles failed',e.message);return false}
  // Dukascopy's hourly list lags by an hour or more, so the newest hours are built from its 1-minute candles
  let m1;try{m1=await dk('1min',400)}catch(e){console.log('spot minutes failed',e.message);return false}
  const merge=(a,ms)=>{const t0=Math.ceil(m1[m1.length-1][0]/ms)*ms,g=new Map();for(let i=m1.length-1;i>=0;i--){const x=m1[i],t=Math.floor(x[0]/ms)*ms;if(t<t0)continue;const q=g.get(t);
      if(q){q[2]=Math.max(q[2],x[2]);q[3]=Math.min(q[3],x[3]);q[4]=x[4]}else g.set(t,[t,x[1],x[2],x[3],x[4]])}
    return[...g.values()].reverse().concat(a.filter(x=>x[0]<t0))};
  // prices must be live: newest minute under 25 minutes old plus a live quote, else use the backup feed (while gold is shut nothing trades, so old is fine)
  const age=(Date.now()-m1[0][0])/6e4,d=new Date(),wd=d.getUTCDay(),uh=d.getUTCHours(),off=wd===6||(wd===5&&uh>=21)||(wd===0&&uh<23)||uh===21||uh===22;
  if(age>25&&!off){console.log('spot candles old',Math.round(age)+' min');return false}
  if(!off){const v=await liveBid();if(v==null||Math.abs(v-m1[0][4])>60){console.log('no live spot quote',v);return false}
    const t=Math.floor(Date.now()/6e4)*6e4;if(t>m1[0][0])m1=[[t,v,v,v,v],...m1]}
  hourFull=(m1.length&&m1.find(x=>x[0]<Math.floor(Date.now()/3600e3)*3600e3)||[0])[0]>=Math.floor(Date.now()/3600e3)*3600e3-180e3;
  h=merge(h,3600e3);
  await c.route('https://api.twelvedata.com/**',async rt=>{try{const q=new URL(rt.request().url()).searchParams,iv=q.get('interval'),n=Math.min(5000,+q.get('outputsize')||300);
      if(!DK[iv])throw new Error('interval '+iv);const a=(iv==='1h'?h:iv==='1day'?await dk(iv,n):merge(await dk(iv,n),iv==='5min'?300e3:900e3)).slice(0,n);
      await rt.fulfill({contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify({status:'ok',values:a.map(x=>({datetime:new Date(x[0]).toISOString().slice(0,iv==='1day'?10:19).replace('T',' '),open:x[1],high:x[2],low:x[3],close:x[4]}))})})}
    catch(e){console.log('spot route',e.message);await rt.fulfill({contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{"status":"error","message":"no spot candles"}'})}});
  await c.addInitScript(()=>{try{localStorage.setItem('gdp-tdkey',JSON.stringify('spot'))}catch(e){}});return true}
const TDK=(process.env.TD_KEY||'').trim(),useTD=!!TDK&&(new Date().getUTCMinutes()<10||mode==='test');
async function look(b,practice){const c=await b.newContext();await c.addInitScript(v=>{try{localStorage.setItem('gdp-practice',v)}catch(e){}},practice?'true':'false');
  const spot=await spotRoute(c);
  if(!spot&&useTD)await c.addInitScript(k=>{try{localStorage.setItem('gdp-tdkey',JSON.stringify(k))}catch(e){}},TDK);
  const p=await c.newPage();await p.goto('http://localhost:8000/index.html');
  await p.waitForFunction(()=>/\d/.test((document.getElementById('lpx')||{}).textContent||''),null,{timeout:60000}).catch(()=>{});
  await p.waitForTimeout(9000);await p.fill('#bal','1000').catch(()=>{});await p.waitForTimeout(500);
  const s=await p.evaluate(()=>({px:document.getElementById('lpx').textContent.trim(),key:sigKey,side:sigSide,age:sigT?(Date.now()-sigT)/6e4:null,stale:feedStale,
    nfp:document.getElementById('nfp').checked,box:document.getElementById('lsig').innerText.replace(/\s+/g,' ').trim(),
    ent:document.getElementById('ent').value,sl:document.getElementById('tSl').textContent,tp:document.getElementById('tTp').textContent,
    grade:/A-grade/.test(sigGr)?'A-grade':/B-grade/.test(sigGr)?'B-grade':'',
    paper:[...((typeof pAuto!=='undefined'&&Array.isArray(pAuto))?pAuto:[]),...((typeof oAuto!=='undefined'&&Array.isArray(oAuto))?oAuto:[]),...((typeof cAuto!=='undefined'&&Array.isArray(cAuto))?cAuto:[]),...((typeof sdAuto!=='undefined'&&Array.isArray(sdAuto))?sdAuto:[])],ob:(typeof obPend!=='undefined')?obPend:null,cs:(typeof csPend!=='undefined')?csPend:null,csbox:((document.getElementById('cssig')||{}).innerText||'').replace(/\s+/g,' ').trim(),src:(document.getElementById('lsrc')||{}).textContent||'',dp:(typeof dpWin==='function')?dpWin():null,mh:window.MKT_HOL||{},shut:(typeof gShut==='function')?gShut(Date.now()):false,soon:(typeof gShut==='function')?gShut(Date.now()+5*3600e3):false,csx:(typeof csPend!=='undefined'&&csPend&&typeof gShut==='function')?gShut(csPend.until-1):false,dpl:(()=>{const r=window.__dpLast;return r&&r.e!=null?{side:r.side,e:r.e,sl:r.sl,tp:r.tp,res:r.res,cby:r.cby}:null})(),pt:(typeof ptWin==='function')?ptWin():null,day:new Date(Date.now()+3*3600e3).toISOString().slice(0,10)}));
  // 10 Dec (Anju: every signal the page shows must reach the phone, they decide): chart patterns (1h, same scan as the chart)
  // and Pattern-trade skips. Labelled INFO / SKIP so real signals stay clear.
  s.info=await p.evaluate(()=>{const out=[],now=Date.now(),f=x=>(+x).toFixed(2);try{
    const b=(typeof hBars!=='undefined'?hBars:[]).filter(x=>x.t+3600e3<=now);if(!window.GPat||b.length<60)return out;
    if(now-b[b.length-1].t>2.2*3600e3)return out; // 27 Dec: newest candle is from before a weekend/holiday: old news, no push
    const S=GPat.scanPage(b),n=b.length-1,A=GPat.atr(b),R=GPat.REAL||{};
    S.pats.forEach(p=>{const st=(GPat.STATS[p.type]||{}).v,tag=st==='ok'?'tested: held up':st==='mixed'?'tested: weak':'tested: lost or broke even';
      if(p.res.st==='waiting'&&n-p.born<=2){const w=GPat.plan(p,A,n+1,A[n]);
        out.push({k:'F|'+p.type+'|'+b[p.last].t,title:`INFO: ${p.name} forming (1h)`,msg:`Not a trade yet. ${w?`${w.side===1?'BUY':'SELL'} only if a 1h candle closes ${w.side===1?'above':'below'} ${f(w.e)}, stop ${f(w.sl)} ($${f(w.risk)} at 0.01 lot), target ${f(w.tp)}.`:'Waits for a close outside its lines.'} ${p.type in R?'If it breaks, the page gives a REAL Pattern trade alert.':'Chart info only, '+tag+'. You decide.'}`})}
      if(p.res.st==='trade'&&!(p.type in R)&&p.res.j>=n-1){const r=p.res;
        out.push({k:'B|'+p.type+'|'+b[r.j].t,title:`INFO only: ${p.name} broke ${r.side===1?'up':'down'} (not tested as a real trade)`,msg:`${r.side===1?'BUY':'SELL'} at ${f(r.e)}, stop ${f(r.sl)} ($${f(Math.abs(r.e-r.sl))} at 0.01 lot), target ${f(r.tp)}. Not part of the real plan (${tag}). Look at the page and decide yourself.`})}});
    const pr=(typeof ptR!=='undefined'&&ptR.tr)||[],l=pr[pr.length-1];
    if(l&&l.big&&now-l.t<3600e3)out.push({k:'PS|'+l.t,title:`Pattern trade SKIP: stop $${f(l.risk)}`,msg:`${l.name} BUY ${f(l.entry)}, stop ${f(l.sl)}, target ${f(l.tp)}. At 0.01 lot the stop costs about $${f(l.risk)}, over your limit. Skip it unless you raised your limit.`})
  }catch(e){}return out}).catch(()=>[]);
  await c.close();s.td=/Twelve Data/.test(s.src)&&!/failed/.test(s.src);console.log(practice?'PRACTICE':'REAL',JSON.stringify({...s,src:s.src.slice(0,60)}));return s}
(async()=>{const b=await chromium.launch();const real=await look(b,false);await b.close();
  if(mode==='test'){await push('Bismillah Gold: alerts are on','Test message. Price now '+real.px+(real.td?' (Twelve Data)':' (gold token)')+'. '+real.csbox.slice(0,160),'default','white_check_mark');return}
  let st={};try{st=JSON.parse(fs.readFileSync('state/last.txt','utf8'))}catch(e){}if(typeof st!=='object'||!st)st={};
  // 25 Dec: gold holiday hours (table MKT_HOL in index.html, Exness server time = UTC). 24 Dec gold closed 18:45 UTC while the alerts said
  // close by 23:00 Saudi, and on closed days the free gold-token feed still moves, so no trade pushes at all on a closed day.
  const MH=real.mh||{},now=Date.now(),dU=new Date(now).toISOString().slice(0,10),hd=MH[dU],closed=!!(hd&&hd.x),f2=x=>(+x).toFixed(2),
    sHM=hmI;
  if(closed){real.cs=null;real.pt=null;real.dp=null;real.info=[];
    if(now>=Date.parse(dU+'T06:59:00Z')&&st.hol!==dU){await push(`REAL: Daily trade NONE today: gold market closed (${hd.n})`,`No trade today, don't place anything. Gold reopens ${hd.ro||'next trading day'}. Alerts keep running.`,'default','no_entry');st.hol=dU}}
  // 27 Dec: gold shut (weekend, holiday, before the Sunday open): no trade or pattern pushes, only the timed close / reopen reminders
  if(real.shut){real.cs=null;real.pt=null;real.dp=null;real.info=[];real.paper=[]}
  // close warning ~45 min before an early close, or before the normal close (21:58 UTC) when the next weekday is closed
  {const nd=new Date(now);let nx=null;for(let i=1;i<5;i++){const d=new Date(Date.UTC(nd.getUTCFullYear(),nd.getUTCMonth(),nd.getUTCDate()+i)),w=d.getUTCDay();if(w===0||w===6)continue;nx=MH[d.toISOString().slice(0,10)]||null;break}
   const cl=closed?null:hd&&hd.cl?Date.parse(dU+'T'+hd.cl+':00Z'):nx&&nx.x?Date.parse(dU+'T21:58:00Z'):null;
   const nxt=Object.keys(MH).sort().find(k=>k>dU&&MH[k].x),ro=nxt?MH[nxt]:null;
   if(cl&&now>=cl-45*6e4&&now<cl&&st.clw!==dU){const d=real.dpl,dOpen=d&&(d.res==='open'||d.res==='closed'),/* 'closed' = the plan's time exit: still to be closed in MT5 */c3=real.paper.find(t=>t.pl==='cisd'&&t.res==='open'&&Math.abs(t.entry-t.sl)<=30);
     const parts=[];if(dOpen)parts.push(`Close your Daily trade ${d.side===1?'BUY':'SELL'} (entry ${f2(d.e)}) in MT5 now, before ${sHM(cl)} India time.`);
     if(c3)parts.push(`Plan 3 ${c3.side} from ${c3.entry} is still open: it stays open over the holiday${ro?' until '+ro.ro:''} unless you close it now.`);
     if(!parts.length)parts.push('No plan trade is open on the page. Check MT5 for anything you still hold.');
     await push(`REAL: Gold market closes at ${sHM(cl)} India time today`,`${parts.join(' ')} Gold is closed${ro?' until '+ro.ro+' ('+ro.n+')':''}.`,dOpen||c3?'urgent':'high','alarm_clock');st.clw=dU;
     if(dOpen&&ro&&ro.rt)st.hold={k:'H|'+dU,day:dU,side:d.side,e:d.e,sl:d.sl,tp:d.tp,rt:ro.rt}}}
  // 24 Dec 2026: Anju's Daily SELL could not be closed before the early close; remind them when gold reopens
  if(!st.hold&&st.holdDone!=='H|2026-12-24'&&dU<='2026-12-28')st.hold={k:'H|2026-12-24',day:'2026-12-24',side:-1,e:3653.80,sl:3673.17,tp:3615.07,rt:'2026-12-27T23:05:00Z'};
  if(st.hold&&now>=Date.parse(st.hold.rt)&&st.holdDone!==st.hold.k){const h=st.hold,S=h.side===1?'BUY':'SELL';
    await push(`REAL: Gold is open again: close your ${S} from ${h.day.slice(8)} Dec`,`Gold reopened at ${sHM(Date.parse(h.rt))} India time. Your Daily trade ${S} from ${h.day} (entry ${f2(h.e)}, stop ${f2(h.sl)}, take profit ${f2(h.tp)}) was meant to close the same day: close it now in MT5 if it is still open. Gold now about ${real.px}.`,'urgent','rotating_light');
    st.holdDone=h.k;delete st.hold}
  const fresh=s=>s.key&&!s.stale&&!s.nfp&&s.age>=0&&s.age<(s.key.startsWith('P|')?40:70);
  // 9 Dec: single plan (Plan 3). Plan 1 and Plan 2 info pushes are off.
  if(false&&fresh(real)&&st.real!==real.key){
    await push(`Plan 1 info: ${real.side} gold (not real money)`,`${real.box.replace(/^(BUY|SELL) /,'').split('.')[0]}. Entry about ${real.ent}, stop ${real.sl}, target ${real.tp} (page price; your MT5 may differ by your offset). Check no big news in 30 min, then open the page and compare. Real money follows Plan 3 only.`,'default','information_source');st.real=real.key}
  // Order Block plan (second plan on paper test until 17 Dec): one push when the paper limit order fills today.
  // (Pending limits are shown on the page only: about 8 in 9 never fill, so pushing them would be noise.)
  const obNew=real.paper.filter(t=>t.pl==='ob'&&t.res==='open'&&new Date(t.t+3*3600e3).toISOString().slice(0,10)===real.day);
  if(false&&obNew.length&&!real.stale&&st.ob!=='T|'+obNew[0].t){const o=obNew[0];
    await push(`Plan 2 info: Order Block ${o.side} filled (paper)`,`Paper trade: ${o.side} at ${o.entry}, stop ${o.sl}, target ${o.tp} (2R). Info only: real money follows Plan 3.`,'low','information_source');st.ob='T|'+o.t}
  // Plan 3 Sweep CISD (paper test until 17 Dec): one push when its paper limit order fills (trades can stay open for days)
  // Plan 3 = the real-money plan. Only checks on the same data as Anju's phone decide (Twelve Data when the secret is set).
  // 31 Dec: gold-token checks shift old candles by today's token gap, so their Plan 3 levels drift (31 Dec: +$4.81 vs the
  // Twelve Data alert). Keep the levels from the Twelve Data check and show those in the spoken status for the same setup.
  if(real.cs&&real.cs.key){const c=real.cs;
    if(real.td)st.cstd={key:c.key,entry:c.entry,sl:c.sl,tp:c.tp};
    else if(st.cstd&&st.cstd.key===c.key){const q=st.cstd;
      for(const k of ['entry','sl','tp'])if(typeof c[k]==='number'&&typeof q[k]==='number')real.csbox=real.csbox.split((+c[k]).toFixed(2)).join((+q[k]).toFixed(2));
      Object.assign(c,{entry:q.entry,sl:q.sl,tp:q.tp})}}
  if(real.td)st.spot=now;const spotOK=real.td||now-(st.spot||0)>30*6e4,rough=real.td?'':' Levels are approximate (backup price feed): use the levels on your page.';
  const full=!real.td||hourFull||new Date(now).getUTCHours()===22;if(!full)console.log('last hour not complete yet: candle signals wait for the next round');
  const csOK=!closed&&!real.stale&&spotOK&&full;
  const cp=real.cs;
  if(csOK&&cp&&cp.key&&st.csp!==cp.key){const big=cp.risk>30,lim=cp.side==='BUY'?'Buy Limit':'Sell Limit';
    await push(big?`Plan 3 ${cp.side} setup: SKIP (stop $${cp.risk.toFixed(0)})`:`REAL: Plan 3 ${lim} ${cp.entry}`,
      big?`New Plan 3 setup, but at 0.01 lot the stop costs about $${cp.risk.toFixed(2)} (over $30). Skip it with real money unless you raised your limit on the page.`
         :`MT5: ${lim}, 0.01 lot, price ${cp.entry}, stop loss ${cp.sl}, take profit ${cp.tp}. Risk about $${cp.risk.toFixed(2)}. Open the page to check the price matches your MT5, then place it.${rough}`,
      big?'default':'urgent',big?'warning':'rotating_light');st.csp=cp.key}
  // 31 Dec: tell Anju to DELETE a Plan 3 limit that is over (target reached first, expired) or that would expire while gold is shut.
  // Before this the phone only heard about new limits, so a dead order could stay in MT5 and fill later.
  if(real.td&&full&&!real.stale&&!closed&&!real.shut){
    const mine=cp&&cp.key&&cp.risk<=30&&st.csp===cp.key&&st.csdel!==cp.key?{key:cp.key,side:cp.side,entry:cp.entry,tp:cp.tp,until:cp.until,at:cp.at}:null;if(mine&&(!st.csl||st.csl.key===cp.key))st.csl=mine;
    const q=st.csl;if(q){const same=cp&&cp.key===q.key,filled=real.paper.some(t=>t.pl==='cisd'&&t.o===q.at);let why='';
      if(filled)delete st.csl;
      else if(!same)why=now>=q.until?'its time ran out before it filled':cp?'a newer setup replaced it':'price reached the target without filling it';
      else if(real.csx&&real.soon)why='gold closes tonight and the order runs out before it opens again, so delete it before you sleep';
      if(why){const l=q.side==='BUY'?'Buy Limit':'Sell Limit';
        await push(`REAL: DELETE the Plan 3 ${l} ${f2(q.entry)}`,`If this order is still waiting in MT5, delete it now: ${why}. If it already filled in MT5, keep its stop and target.`,'high','wastebasket');st.csdel=q.key;delete st.csl;if(mine&&mine.key!==q.key)st.csl=mine}}}
  // 14 Dec: one-time live TEST through the real path (feed.json -> Claude notification task, and ntfy), asked by Anju
  if(Date.now()>=Date.parse('2026-12-14T03:05:00Z')&&Date.now()<Date.parse('2026-12-14T06:30:00Z')&&st.test!=='T1'){
    await push('TEST, NOT A TRADE: Bismillah Gold alerts work',`Test only, do not trade. Sent ${hmI(Date.now())} India time by the live alert checker. Gold ${real.px}. If you see this, the 12:30 Daily trade alert will come the same way.`,'default','white_check_mark');st.test='T1'}
  // 10 Dec: Daily trade (real money, 0.01 lot): push once per day as soon as the 10:00 Saudi window is open (any data source)
  const dw=real.dp;
  if(!real.stale&&dw&&dw.e!=null&&st.dp!=='DP|'+real.day){const S=dw.side===1?'BUY':'SELL',f=x=>(+x).toFixed(2);
    if(dw.opp)await push(`REAL: Daily trade ${S}: SKIP today (against Plan 3)`,`Don't place it. Plan 3 is waiting to ${S==='BUY'?'SELL':'BUY'} right now. In the 22-year test, Daily trades against a waiting Plan 3 order won only 36% and lost money. Levels if you still want them: about ${f(dw.e)}, stop ${f(dw.sl)}, target ${f(dw.tp)}.`,'default','warning');
    else await push(`REAL: Daily trade ${S} now (12:30 India time)`,`MT5: ${S==='BUY'?'Buy':'Sell'} at market, 0.01 lot. Price about ${f(dw.e)}, stop loss ${f(dw.sl)}, take profit ${f(dw.tp)} (stop $${f(dw.risk)} from your fill, target 2x). Only until 13:29 India time; close by ${dw.cby||'01:30 (night)'} India time.${dw.cby&&dw.cby!=='01:30 (night)'?' Gold closes early today.':''}`,'urgent','rotating_light');st.dp='DP|'+real.day}
  // 10 Dec: Pattern trade (real money, 0.01 lot, BUY): push once per pattern break, during the hour after the 1h candle closed
  const pw=real.pt;
  if(!real.stale&&full&&pw&&st.pt!=='PT|'+pw.t){const f=x=>(+x).toFixed(2),until=hmI(pw.t+3600e3);
    await push(`REAL: Pattern trade BUY now (${pw.name})`,`MT5: Buy at market, 0.01 lot. Break price ${f(pw.entry)}, stop loss ${f(pw.sl)}, take profit ${f(pw.tp)}. Risk about $${f(pw.risk)}. Only until ${until} India time, don't enter late. Close after 48 hours if neither is hit.`,'urgent','rotating_light');st.pt='PT|'+pw.t}
  const csNew=real.paper.filter(t=>t.pl==='cisd'&&t.res==='open');
  if(csOK&&csNew.length&&st.cs!=='C|'+csNew[0].t){const o=csNew[0];
    // 29 Dec: a setup whose stop is over the $30 cap was a SKIP: its paper fill is info only, never "your limit is filled"
    const rk=Math.abs(o.entry-o.sl);if(rk>30)await push(`INFO only: Plan 3 ${o.side} SKIP setup filled on paper (stop $${rk.toFixed(0)}), NOT a real trade`,`Paper only: ${o.side} ${o.entry}, stop ${o.sl}, target ${o.tp}. Stop is over your $30 limit, so this was a SKIP: you should have no order for it. Don't place it.`,'default','information_source');
    else await push(`Plan 3 ${o.side} filled at ${o.entry}`,`Your limit should be filled now: ${o.side} at ${o.entry}, stop ${o.sl}, target ${o.tp} (2R). It stays open until stop or target. Check it in MT5.`,'high','bell');st.cs='C|'+o.t}
  // 26 Dec: Strong day = DEMO only (Anju's choice): one normal-priority push per paper signal, never labelled REAL
  const sd=real.paper.filter(t=>t.pl==='sd'&&t.res==='open').slice(-1)[0];
  if(!closed&&!real.stale&&full&&sd&&Date.now()<sd.t+3600e3&&st.sd!=='SD|'+sd.t){
    await push(`DEMO only, not real money: Strong day ${sd.side}`,`Paper trade, do not place it with real money. ${sd.side} about ${f2(sd.entry)}, stop ${f2(sd.sl)}, target ${f2(sd.tp)}. The page follows it by itself and keeps the demo score.`,'default','test_tube');st.sd='SD|'+sd.t}
  // every other signal the page shows: once each (INFO / SKIP labels), only on fresh data
  if(!real.stale&&full&&Array.isArray(real.info)){st.info=Array.isArray(st.info)?st.info:[];
    for(const x of real.info.slice(0,4)){if(st.info.includes(x.k))continue;await push(x.title,x.msg,'default','information_source');st.info.push(x.k)}
    st.info=st.info.slice(-80)}
  // auto (paper) trades of the normal plan and the Order Block plan: keep every trade the page took today, update results, keep 60 days
  if(real.day&&real.paper.length){st.paper=st.paper||{};const old=st.paper[real.day]||[];
    real.paper.forEach(t=>{const dy=new Date(t.t+3*3600e3).toISOString().slice(0,10),o=st.paper[dy]=st.paper[dy]||(dy===real.day?old:[]);const i=o.findIndex(x=>x.t===t.t&&(x.pl||'')===(t.pl||''));if(i>=0)o[i]=t;else o.push(t)});st.paper[real.day]=st.paper[real.day]||old;
    Object.keys(st.paper).sort().slice(0,-60).forEach(k=>delete st.paper[k])}
  st.hb={at:new Date().toISOString(),px:real.px,real:real.box.slice(0,160),closed:closed?hd.n+', reopens '+(hd.ro||''):''};
  fs.mkdirSync('state',{recursive:true});fs.writeFileSync('state/last.txt',JSON.stringify(st));
  // one spoken sentence for the iPhone 'Hey Bond' shortcut (Get Contents of URL -> Speak Text)
  const hm=hmI(Date.now()),pt=(st.paper&&st.paper[real.day])||[],tr=pt.filter(t=>t.pl==='1h');
  fs.writeFileSync('state/say.txt',`Forex trade status at ${hm} India time. Gold is ${real.px}. ${real.csbox.replace(/\s+/g,' ').slice(0,420)} Auto trades today: ${tr.length?tr.map(t=>`${t.side} at ${t.entry}, ${t.res==='open'?'still open':t.res==='win'?'won':t.res==='loss'?'stopped out':'closed'}`).join('; '):'none'}.`)})();
