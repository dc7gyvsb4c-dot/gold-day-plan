// Phone alert when the live page shows a clean signal. Runs the real page (same rules as on the phone), no keys, no trades.
// Checks the normal 1h plan only (Anju, 3 Dec: test the real plan, no practice alerts) and sends each new signal once.
const {chromium}=require('playwright');const fs=require('fs');
const TOPIC='gdp-gold-6b4c233034c8',PAGE='https://dc7gyvsb4c-dot.github.io/gold-day-plan/',mode=process.argv[2]||'';
async function push(title,msg,prio,tags){const r=await fetch('https://ntfy.sh/'+TOPIC,{method:'POST',body:msg,headers:{Title:title,Priority:prio,Tags:tags,Click:PAGE}});console.log('ntfy',r.status)}
async function look(b,practice){const c=await b.newContext();await c.addInitScript(v=>{try{localStorage.setItem('gdp-practice',v)}catch(e){}},practice?'true':'false');
  const p=await c.newPage();await p.goto('http://localhost:8000/index.html');
  await p.waitForFunction(()=>/\d/.test((document.getElementById('lpx')||{}).textContent||''),null,{timeout:60000}).catch(()=>{});
  await p.waitForTimeout(9000);await p.fill('#bal','1000').catch(()=>{});await p.waitForTimeout(500);
  const s=await p.evaluate(()=>({px:document.getElementById('lpx').textContent.trim(),key:sigKey,side:sigSide,age:sigT?(Date.now()-sigT)/6e4:null,stale:feedStale,
    nfp:document.getElementById('nfp').checked,box:document.getElementById('lsig').innerText.replace(/\s+/g,' ').trim(),
    ent:document.getElementById('ent').value,sl:document.getElementById('tSl').textContent,tp:document.getElementById('tTp').textContent,
    grade:/A-grade/.test(sigGr)?'A-grade':/B-grade/.test(sigGr)?'B-grade':'',
    paper:[...((typeof pAuto!=='undefined'&&Array.isArray(pAuto))?pAuto:[]),...((typeof oAuto!=='undefined'&&Array.isArray(oAuto))?oAuto:[]),...((typeof cAuto!=='undefined'&&Array.isArray(cAuto))?cAuto:[])],ob:(typeof obPend!=='undefined')?obPend:null,day:new Date(Date.now()+3*3600e3).toISOString().slice(0,10)}));
  await c.close();console.log(practice?'PRACTICE':'REAL',JSON.stringify(s));return s}
(async()=>{const b=await chromium.launch();const real=await look(b,false);await b.close();
  if(mode==='test'){await push('Bismillah Gold: alerts are on','Test message. Price now '+real.px+'. Real plan: '+real.box.slice(0,120)+'','default','white_check_mark');return}
  let st={};try{st=JSON.parse(fs.readFileSync('state/last.txt','utf8'))}catch(e){}if(typeof st!=='object'||!st)st={};
  const fresh=s=>s.key&&!s.stale&&!s.nfp&&s.age>=0&&s.age<(s.key.startsWith('P|')?40:70);
  if(fresh(real)&&st.real!==real.key){
    await push(`${real.side} gold now (${real.grade||'signal'})`,`${real.box.replace(/^(BUY|SELL) /,'').split('.')[0]}. Entry about ${real.ent}, stop ${real.sl}, target ${real.tp} (page price; your MT5 may differ by your offset). Check no big news in 30 min, then open the page and place it yourself in MT5.`,'urgent','rotating_light');st.real=real.key}
  // Order Block plan (second plan on paper test until 17 Dec): one push when the paper limit order fills today.
  // (Pending limits are shown on the page only: about 8 in 9 never fill, so pushing them would be noise.)
  const obNew=real.paper.filter(t=>t.pl==='ob'&&t.res==='open'&&new Date(t.t+3*3600e3).toISOString().slice(0,10)===real.day);
  if(obNew.length&&!real.stale&&st.ob!=='T|'+obNew[0].t){const o=obNew[0];
    await push(`Order Block ${o.side} filled (demo test)`,`Paper trade: ${o.side} at ${o.entry}, stop ${o.sl}, target ${o.tp} (2R). Closes at 23:00 Saudi if neither is hit. Demo only: this plan is on test until 17 Dec.`,'high','bell');st.ob='T|'+o.t}
  // Plan 3 Sweep CISD (paper test until 17 Dec): one push when its paper limit order fills (trades can stay open for days)
  const csNew=real.paper.filter(t=>t.pl==='cisd'&&t.res==='open');
  if(csNew.length&&!real.stale&&st.cs!=='C|'+csNew[0].t){const o=csNew[0];
    await push(`Sweep CISD ${o.side} filled (demo test)`,`Paper trade: ${o.side} at ${o.entry}, stop ${o.sl}, target ${o.tp} (2R). Stays open until stop or target. Demo only: this plan is on test until 17 Dec.`,'high','bell');st.cs='C|'+o.t}
  // auto (paper) trades of the normal plan and the Order Block plan: keep every trade the page took today, update results, keep 60 days
  if(real.day&&real.paper.length){st.paper=st.paper||{};const old=st.paper[real.day]||[];
    real.paper.forEach(t=>{const dy=new Date(t.t+3*3600e3).toISOString().slice(0,10),o=st.paper[dy]=st.paper[dy]||(dy===real.day?old:[]);const i=o.findIndex(x=>x.t===t.t&&(x.pl||'')===(t.pl||''));if(i>=0)o[i]=t;else o.push(t)});st.paper[real.day]=st.paper[real.day]||old;
    Object.keys(st.paper).sort().slice(0,-60).forEach(k=>delete st.paper[k])}
  st.hb={at:new Date().toISOString(),px:real.px,real:real.box.slice(0,160)};
  fs.mkdirSync('state',{recursive:true});fs.writeFileSync('state/last.txt',JSON.stringify(st));
  // one spoken sentence for the iPhone 'Hey Bond' shortcut (Get Contents of URL -> Speak Text)
  const hm=new Date(Date.now()+3*3600e3).toISOString().slice(11,16),pt=(st.paper&&st.paper[real.day])||[],tr=pt.filter(t=>t.pl==='1h');
  fs.writeFileSync('state/say.txt',`Forex trade status at ${hm} Saudi time. Gold is ${real.px}. ${real.box.replace(/\s+/g,' ').slice(0,220)} Auto trades today: ${tr.length?tr.map(t=>`${t.side} at ${t.entry}, ${t.res==='open'?'still open':t.res==='win'?'won':t.res==='loss'?'stopped out':'closed'}`).join('; '):'none'}.`)})();
