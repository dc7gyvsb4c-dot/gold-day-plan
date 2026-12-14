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
const TDK=(process.env.TD_KEY||'').trim(),useTD=!!TDK&&(new Date().getUTCMinutes()<10||mode==='test');
// 13 Dec (Anju: alerts as Claude app notifications, own tone): every push is also kept in state/feed.json (last 50).
// An hourly Claude scheduled task reads it from the alert-state branch and sends the new REAL / Plan 3 ones as Claude notifications.
const feed=[],_push=push;push=async(t,m,p,g)=>{feed.push({at:new Date().toISOString(),title:t,msg:m,prio:p});return _push(t,m,p,g)};
async function look(b,practice){const c=await b.newContext();await c.addInitScript(v=>{try{localStorage.setItem('gdp-practice',v)}catch(e){}},practice?'true':'false');
  if(useTD)await c.addInitScript(k=>{try{localStorage.setItem('gdp-tdkey',JSON.stringify(k))}catch(e){}},TDK);
  const p=await c.newPage();await p.goto('http://localhost:8000/index.html');
  await p.waitForFunction(()=>/\d/.test((document.getElementById('lpx')||{}).textContent||''),null,{timeout:60000}).catch(()=>{});
  await p.waitForTimeout(9000);await p.fill('#bal','1000').catch(()=>{});await p.waitForTimeout(500);
  const s=await p.evaluate(()=>({px:document.getElementById('lpx').textContent.trim(),key:sigKey,side:sigSide,age:sigT?(Date.now()-sigT)/6e4:null,stale:feedStale,
    nfp:document.getElementById('nfp').checked,box:document.getElementById('lsig').innerText.replace(/\s+/g,' ').trim(),
    ent:document.getElementById('ent').value,sl:document.getElementById('tSl').textContent,tp:document.getElementById('tTp').textContent,
    grade:/A-grade/.test(sigGr)?'A-grade':/B-grade/.test(sigGr)?'B-grade':'',
    paper:[...((typeof pAuto!=='undefined'&&Array.isArray(pAuto))?pAuto:[]),...((typeof oAuto!=='undefined'&&Array.isArray(oAuto))?oAuto:[]),...((typeof cAuto!=='undefined'&&Array.isArray(cAuto))?cAuto:[])],ob:(typeof obPend!=='undefined')?obPend:null,cs:(typeof csPend!=='undefined')?csPend:null,csbox:((document.getElementById('cssig')||{}).innerText||'').replace(/\s+/g,' ').trim(),src:(document.getElementById('lsrc')||{}).textContent||'',dp:(typeof dpWin==='function')?dpWin():null,pt:(typeof ptWin==='function')?ptWin():null,day:new Date(Date.now()+3*3600e3).toISOString().slice(0,10)}));
  // 10 Dec (Anju: every signal the page shows must reach the phone, they decide): chart patterns (1h, same scan as the chart)
  // and Pattern-trade skips. Labelled INFO / SKIP so real signals stay clear.
  s.info=await p.evaluate(()=>{const out=[],now=Date.now(),f=x=>(+x).toFixed(2);try{
    const b=(typeof hBars!=='undefined'?hBars:[]).filter(x=>x.t+3600e3<=now);if(!window.GPat||b.length<60)return out;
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
  const csOK=!real.stale&&(!TDK||real.td);
  const cp=real.cs;
  if(csOK&&cp&&cp.key&&st.csp!==cp.key){const big=cp.risk>30,lim=cp.side==='BUY'?'Buy Limit':'Sell Limit';
    await push(big?`Plan 3 ${cp.side} setup: SKIP (stop $${cp.risk.toFixed(0)})`:`REAL: Plan 3 ${lim} ${cp.entry}`,
      big?`New Plan 3 setup, but at 0.01 lot the stop costs about $${cp.risk.toFixed(2)} (over $30). Skip it with real money unless you raised your limit on the page.`
         :`MT5: ${lim}, 0.01 lot, price ${cp.entry}, stop loss ${cp.sl}, take profit ${cp.tp}. Risk about $${cp.risk.toFixed(2)}. Open the page to check the price matches your MT5, then place it.`,
      big?'default':'urgent',big?'warning':'rotating_light');st.csp=cp.key}
  // 14 Dec: one-time live TEST through the real path (feed.json -> Claude notification task, and ntfy), asked by Anju
  if(Date.now()>=Date.parse('2026-12-14T03:05:00Z')&&Date.now()<Date.parse('2026-12-14T06:30:00Z')&&st.test!=='T1'){
    await push('TEST, NOT A TRADE: Bismillah Gold alerts work',`Test only, do not trade. Sent ${new Date(Date.now()+3*3600e3).toISOString().slice(11,16)} Saudi by the live alert checker. Gold ${real.px}. If you see this, the 10:00 Daily trade alert will come the same way.`,'default','white_check_mark');st.test='T1'}
  // 10 Dec: Daily trade (real money, 0.01 lot): push once per day as soon as the 10:00 Saudi window is open (any data source)
  const dw=real.dp;
  if(!real.stale&&dw&&dw.e!=null&&st.dp!=='DP|'+real.day){const S=dw.side===1?'BUY':'SELL',f=x=>(+x).toFixed(2);
    await push(`REAL: Daily trade ${S} now (10:00 Saudi)`,`MT5: ${S==='BUY'?'Buy':'Sell'} at market, 0.01 lot. Price about ${f(dw.e)}, stop loss ${f(dw.sl)}, take profit ${f(dw.tp)} (stop $${f(dw.risk)} from your fill, target 2x). Only until 10:59 Saudi; close by 23:00 Saudi.`,'urgent','rotating_light');st.dp='DP|'+real.day}
  // 10 Dec: Pattern trade (real money, 0.01 lot, BUY): push once per pattern break, during the hour after the 1h candle closed
  const pw=real.pt;
  if(!real.stale&&pw&&st.pt!=='PT|'+pw.t){const f=x=>(+x).toFixed(2),until=new Date(pw.t+3600e3+3*3600e3).toISOString().slice(11,16);
    await push(`REAL: Pattern trade BUY now (${pw.name})`,`MT5: Buy at market, 0.01 lot. Break price ${f(pw.entry)}, stop loss ${f(pw.sl)}, take profit ${f(pw.tp)}. Risk about $${f(pw.risk)}. Only until ${until} Saudi, don't enter late. Close after 48 hours if neither is hit.`,'urgent','rotating_light');st.pt='PT|'+pw.t}
  const csNew=real.paper.filter(t=>t.pl==='cisd'&&t.res==='open');
  if(csOK&&csNew.length&&st.cs!=='C|'+csNew[0].t){const o=csNew[0];
    await push(`Plan 3 ${o.side} filled at ${o.entry}`,`Your limit should be filled now: ${o.side} at ${o.entry}, stop ${o.sl}, target ${o.tp} (2R). It stays open until stop or target. Check it in MT5.`,'high','bell');st.cs='C|'+o.t}
  // every other signal the page shows: once each (INFO / SKIP labels), only on fresh data
  if(!real.stale&&Array.isArray(real.info)){st.info=Array.isArray(st.info)?st.info:[];
    for(const x of real.info.slice(0,4)){if(st.info.includes(x.k))continue;await push(x.title,x.msg,'default','information_source');st.info.push(x.k)}
    st.info=st.info.slice(-80)}
  // auto (paper) trades of the normal plan and the Order Block plan: keep every trade the page took today, update results, keep 60 days
  if(real.day&&real.paper.length){st.paper=st.paper||{};const old=st.paper[real.day]||[];
    real.paper.forEach(t=>{const dy=new Date(t.t+3*3600e3).toISOString().slice(0,10),o=st.paper[dy]=st.paper[dy]||(dy===real.day?old:[]);const i=o.findIndex(x=>x.t===t.t&&(x.pl||'')===(t.pl||''));if(i>=0)o[i]=t;else o.push(t)});st.paper[real.day]=st.paper[real.day]||old;
    Object.keys(st.paper).sort().slice(0,-60).forEach(k=>delete st.paper[k])}
  st.hb={at:new Date().toISOString(),px:real.px,real:real.box.slice(0,160)};
  fs.mkdirSync('state',{recursive:true});fs.writeFileSync('state/last.txt',JSON.stringify(st));
  if(feed.length){let fd=[];try{fd=JSON.parse(fs.readFileSync('state/feed.json','utf8'))}catch(e){}if(!Array.isArray(fd))fd=[];
    fs.writeFileSync('state/feed.json',JSON.stringify(fd.concat(feed).slice(-50)))}
  // one spoken sentence for the iPhone 'Hey Bond' shortcut (Get Contents of URL -> Speak Text)
  const hm=new Date(Date.now()+3*3600e3).toISOString().slice(11,16),pt=(st.paper&&st.paper[real.day])||[],tr=pt.filter(t=>t.pl==='1h');
  fs.writeFileSync('state/say.txt',`Forex trade status at ${hm} Saudi time. Gold is ${real.px}. ${real.csbox.replace(/\s+/g,' ').slice(0,260)} Auto trades today: ${tr.length?tr.map(t=>`${t.side} at ${t.entry}, ${t.res==='open'?'still open':t.res==='win'?'won':t.res==='loss'?'stopped out':'closed'}`).join('; '):'none'}.`)})();
