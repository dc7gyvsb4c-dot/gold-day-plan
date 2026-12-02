// Phone alert when the live page shows a clean signal. Runs the real page (same rules as on the phone), no keys, no trades.
const {chromium}=require('playwright');const fs=require('fs');
const TOPIC='gdp-gold-6b4c233034c8',PAGE='https://dc7gyvsb4c-dot.github.io/gold-day-plan/',mode=process.argv[2]||'';
async function push(title,msg,prio,tags){const r=await fetch('https://ntfy.sh/'+TOPIC,{method:'POST',body:msg,headers:{Title:title,Priority:prio,Tags:tags,Click:PAGE}});console.log('ntfy',r.status)}
(async()=>{const b=await chromium.launch();const p=await b.newPage();
  await p.goto('http://localhost:8000/index.html');
  await p.waitForFunction(()=>/\d/.test((document.getElementById('lpx')||{}).textContent||''),null,{timeout:60000}).catch(()=>{});
  await p.waitForTimeout(8000);
  await p.fill('#bal','1000').catch(()=>{});await p.waitForTimeout(500);
  const s=await p.evaluate(()=>({px:document.getElementById('lpx').textContent.trim(),key:sigKey,side:sigSide,t:sigT,age:sigT?(Date.now()-sigT)/6e4:null,stale:feedStale,
    nfp:document.getElementById('nfp').checked,box:document.getElementById('lsig').innerText.replace(/\s+/g,' ').trim(),
    ent:document.getElementById('ent').value,sl:document.getElementById('tSl').textContent,tp:document.getElementById('tTp').textContent,
    grade:/A-grade/.test(sigGr)?'A-grade':/B-grade/.test(sigGr)?'B-grade':''}));
  console.log(JSON.stringify(s));await b.close();
  if(mode==='test'){await push('Gold Day Plan: alerts are on','Test message. Price now '+s.px+'. You will get a message like this when a tested setup fires. Signal box now: '+s.box.slice(0,160),'default','white_check_mark');return}
  if(!s.key||s.stale||s.nfp||!(s.age>=0&&s.age<70))return;
  let last='';try{last=fs.readFileSync('state/last.txt','utf8').trim()}catch(e){}
  if(last===s.key){console.log('already sent');return}
  await push(`${s.side} gold now (${s.grade||'signal'})`,`${s.box.split('.')[0]}. Entry about ${s.ent}, stop ${s.sl}, target ${s.tp} (page price; your MT5 may differ by your offset). Check no big news in 30 min, then open the page and place it yourself in MT5.`,'urgent','rotating_light');
  fs.mkdirSync('state',{recursive:true});fs.writeFileSync('state/last.txt',s.key)})();
