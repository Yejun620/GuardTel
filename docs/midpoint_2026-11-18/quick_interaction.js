(() => {
  const pages=[...document.querySelectorAll('.page')];
  let index=0,presenting=false,language='bi';
  const prev=document.getElementById('prev'),next=document.getElementById('next');
  function update(){index=Math.max(0,Math.min(pages.length-1,index));pages.forEach((p,i)=>p.classList.toggle('active',i===index));document.getElementById('counter').textContent=`${index+1} / ${pages.length}`;prev.disabled=index===0;next.disabled=index===pages.length-1;}
  function go(n,scroll=true){index=n;update();if(scroll&&!presenting)pages[index].scrollIntoView({behavior:'smooth',block:'start'});}
  function setLanguage(value){if(!['ko','en','bi'].includes(value))return;language=value;document.body.dataset.language=value;document.documentElement.lang=value==='en'?'en':'ko';document.querySelectorAll('button[data-language]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.language===value)));}
  function setPresentation(value){presenting=Boolean(value);document.body.classList.toggle('present',presenting);document.getElementById('present').setAttribute('aria-pressed',String(presenting));update();if(presenting)window.scrollTo(0,0);}
  document.querySelectorAll('button[data-language]').forEach(b=>b.addEventListener('click',()=>setLanguage(b.dataset.language)));
  prev.addEventListener('click',()=>go(index-1));next.addEventListener('click',()=>go(index+1));document.getElementById('present').addEventListener('click',()=>setPresentation(!presenting));document.getElementById('print').addEventListener('click',()=>window.print());
  document.addEventListener('keydown',e=>{if(e.key==='Escape')setPresentation(false);if(presenting&&['ArrowRight','ArrowLeft','PageDown','PageUp'].includes(e.key)){e.preventDefault();go(index+(['ArrowRight','PageDown'].includes(e.key)?1:-1),false);}});
  const observer=new IntersectionObserver(entries=>{if(presenting)return;const shown=entries.filter(e=>e.isIntersecting).sort((a,b)=>b.intersectionRatio-a.intersectionRatio)[0];if(shown){index=pages.indexOf(shown.target);update();}},{rootMargin:'-130px 0px -30% 0px',threshold:[0,.3,.6]});pages.forEach(p=>observer.observe(p));
  window.quickReview={setLanguage,setPresentation,go,state:()=>({index,language,presenting,pages:pages.length})};update();
})();
