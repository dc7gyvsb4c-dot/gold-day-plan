// Phone alert when the live page shows a clean signal. Runs the real page (same rules as on the phone), no keys, no trades.
// Checks the normal 1h plan and Practice mode (demo, 15m) and sends each new signal once.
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
    paper:(typeof pAuto!=='undefined'&&Array.isArray(pAuto))?pAuto:[],day:new Date(Date.now()+3*3600e3).toISOString().slice(0,10)}));
  await c.close();console.log(practice?'PRACTICE':'REAL',JSON.stringify(s));return s}
(async()=>{const b=await chromium.launch();const real=await look(b,false),prac=await look(b,true);await b.close();
  if(mode==='test'){await push('Gold Day Plan: alerts are on','Test message. Price now '+real.px+'. Real plan: '+real.box.slice(0,120)+' | Practice: '+prac.box.slice(0,120),'default','white_check_mark');return}
  let st={};try{st=JSON.parse(fs.readFileSync('state/last.txt','utf8'))}catch(e){}if(typeof st!=='object'||!st)st={};
  const fresh=s=>s.key&&!s.stale&&!s.nfp&&s.age>=0&&s.age<(s.key.startsWith('P|')?40:70);
  if(fresh(real)&&st.real!==real.key){
    await push(`${real.side} gold now (${real.grade||'signal'})`,`${real.box.replace(/^(BUY|SELL) /,'').split('.')[0]}. Entry about ${real.ent}, stop ${real.sl}, target ${real.tp} (page price; your MT5 may differ by your offset). Check no big news in 30 min, then open the page and place it yourself in MT5.`,'urgent','rotating_light');st.real=real.key}
  if(fresh(prac)&&st.prac!==prac.key&&prac.key!==st.real){
    await push(`PRACTICE (demo): ${prac.side} gold`,`15m practice setup. Entry about ${prac.ent}, stop ${prac.sl}, target ${prac.tp}. Demo account only. Open the page, check the popup, place it on demo and log it in the journal.`,'high','test_tube');st.prac=prac.key}
  // auto practice (paper) trades: keep every trade the page took today, update results, keep 60 days
  if(prac.day&&prac.paper.length){st.paper=st.paper||{};const old=st.paper[prac.day]||[];
    prac.paper.forEach(t=>{const i=old.findIndex(x=>x.t===t.t);if(i>=0)old[i]=t;else old.push(t)});st.paper[prac.day]=old;
    Object.keys(st.paper).sort().slice(0,-60).forEach(k=>delete st.paper[k])}
  st.hb={at:new Date().toISOString(),px:real.px,real:real.box.slice(0,160),prac:prac.box.slice(0,160)};
  fs.mkdirSync('state',{recursive:true});fs.writeFileSync('state/last.txt',JSON.stringify(st))})();
