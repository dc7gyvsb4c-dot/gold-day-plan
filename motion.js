// Look and motion only: dock, sliding tab thumbs, card reveal, sheet drag. Reads the page, never changes trading data or logic.
(function(){
  const d=document,root=d.documentElement,$=i=>d.getElementById(i),calm=matchMedia('(prefers-reduced-motion: reduce)');
  if(root.classList.contains('gone'))return;
  // iOS only applies :active when a touch listener exists
  d.addEventListener('touchstart',()=>{},{passive:true});

  // ---- sliding thumb behind the selected button
  function thumb(box,sel,attr){
    const t=d.createElement('span');t.className='thumb';t.setAttribute('aria-hidden','true');box.prepend(t);box.classList.add('has-thumb');
    let ready=false;
    const place=()=>{const b=box.querySelector(sel);if(!b||!b.offsetWidth){t.style.opacity=0;return}
      if(ready)t.classList.add('go');t.style.opacity=1;t.style.width=b.offsetWidth+'px';t.style.transform='translateX('+b.offsetLeft+'px)';
      if(!ready)requestAnimationFrame(()=>{ready=true})};
    new MutationObserver(place).observe(box,{subtree:true,attributes:true,attributeFilter:[attr]});
    new ResizeObserver(place).observe(box);place();
  }
  ['cpseg','ctf','tfb2'].forEach(i=>{const e=$(i);if(e)thumb(e,'[aria-pressed="true"]','aria-pressed')});

  // ---- dock
  const ic={live:'<path d="M3 17l5-6 4 3 8-9"/><path d="M15 5h5v5"/>',trades:'<rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10.5h18M7 15h4"/>',plan:'<path d="M9 5h11M9 12h11M9 19h11"/><path d="M3.5 5l1 1 1.8-2M3.5 12l1 1 1.8-2M3.5 19l1 1 1.8-2"/>',journal:'<path d="M5 4.5h11a3 3 0 0 1 3 3v12H8a3 3 0 0 1-3-3z"/><path d="M9 9h6M9 13h6"/>'};
  const plan=$('plan')&&$('plan').closest('.panel');
  const tabs=[['live','Live',()=>d.body,''],['trades','Trades',()=>$('rsec'),'own'],['plan','Plan',()=>plan,''],['journal','Journal',()=>$('jsec'),'own']];
  const dock=d.createElement('nav');dock.className='dock';dock.setAttribute('aria-label','Sections');
  tabs.forEach(([k,n,,c],i)=>{const b=d.createElement('button');b.type='button';b.className=c;b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+ic[k]+'</svg>'+n;b.setAttribute('aria-current',String(i===0));
    b.addEventListener('click',()=>{const e=tabs[i][2]();if(!e)return;set(i);lock=Date.now()+1200;
      scrollTo({top:i?e.getBoundingClientRect().top+scrollY-14:0,behavior:calm.matches?'auto':'smooth'})});dock.append(b)});
  d.body.append(dock);
  const bs=[...dock.children];let lock=0,cur=0,tk=false;
  function set(i){if(i===cur)return;cur=i;bs.forEach((b,k)=>b.setAttribute('aria-current',String(k===i)))}
  thumb(dock,'[aria-current="true"]','aria-current');
  addEventListener('scrollend',()=>{lock=0});
  addEventListener('scroll',()=>{if(tk)return;tk=true;requestAnimationFrame(()=>{tk=false;if(Date.now()<lock)return;let n=0;
    tabs.forEach((t,i)=>{if(!i)return;const e=t[2]();if(e&&e.offsetParent&&e.getBoundingClientRect().top<innerHeight*.45)n=i});set(n)})},{passive:true});
  // hide the dock while the keyboard is up
  const typing=e=>e.matches&&e.matches('input:not([type=checkbox]),select');
  d.addEventListener('focusin',e=>{if(typing(e.target))root.classList.add('kb')});
  d.addEventListener('focusout',e=>{if(typing(e.target))root.classList.remove('kb')});

  // ---- cards rise in as they come on screen
  if(!calm.matches&&'IntersectionObserver'in window){
    const io=new IntersectionObserver(es=>{let n=0;es.forEach(e=>{if(!e.isIntersecting)return;const x=e.target;io.unobserve(x);x.style.transitionDelay=(n++*70)+'ms';x.classList.add('on');
      // clean up so popups inside a card keep their place on screen
      setTimeout(()=>{x.classList.remove('mo-in','on');x.style.transitionDelay=''},1100)})},{rootMargin:'0px 0px 12% 0px'});
    d.querySelectorAll('.band>.wrap>.panel,.grid2>.panel,.band .clock,.band .sess').forEach(x=>{x.classList.add('mo-in');io.observe(x)});
  }

  // ---- pull the chart sheet down to close it
  const cp=$('cpanel'),pg=$('cpage'),hd=pg&&pg.querySelector('.cphead');
  if(hd){let y0=null,dy=0,t0=0,on=false;
    hd.addEventListener('pointerdown',e=>{if(innerWidth>=900)return;y0=e.clientY;dy=0;t0=e.timeStamp;on=false});
    addEventListener('pointermove',e=>{if(y0===null)return;dy=e.clientY-y0;if(!on&&dy>8){on=true;cp.classList.add('drag')}if(on)pg.style.transform='translateY('+Math.max(0,dy)+'px)'});
    const end=e=>{if(y0===null)return;const fast=dy/Math.max(1,e.timeStamp-t0)>.6;y0=null;if(!on)return;on=false;cp.classList.remove('drag');pg.getBoundingClientRect();pg.style.transform='';if(e.type==='pointerup'&&(dy>130||(fast&&dy>30)))$('cpx').click()};
    addEventListener('pointerup',end);addEventListener('pointercancel',end);
  }
})();
