(() => {
  const sheets = [...document.querySelectorAll('.sheet')];
  const select = document.getElementById('chapterSelect');
  const status = document.getElementById('pageStatus');
  const prev = document.getElementById('prevButton');
  const next = document.getElementById('nextButton');
  let language = 'bi', index = 0, core = false, presenting = false;
  const visible = () => sheets.filter(s => !core || s.dataset.core === 'true');
  function titleFor(s) {
    const ko = s.querySelector('h1 .ko').textContent;
    const en = s.querySelector('h1 .en').textContent;
    return language === 'ko' ? ko : language === 'en' ? en : ko + ' / ' + en;
  }
  function refresh() {
    const pages = visible(); index = Math.min(Math.max(index, 0), pages.length - 1);
    sheets.forEach(s => { s.classList.toggle('core-hidden', core && s.dataset.core !== 'true'); s.classList.remove('active'); });
    pages[index].classList.add('active');
    select.replaceChildren(...pages.map((s, i) => { const o = document.createElement('option'); o.value = String(i); o.textContent = `${i+1}. ${titleFor(s)}`; return o; }));
    select.value = String(index); status.textContent = `${index+1} / ${pages.length}`;
    prev.disabled = index === 0; next.disabled = index === pages.length - 1;
  }
  function go(n, scroll = true) {
    index = n; refresh();
    if (scroll && !presenting) visible()[index].scrollIntoView({behavior:'smooth', block:'start'});
  }
  function setLanguage(value) {
    if (!['ko','en','bi'].includes(value)) return;
    language = value; document.body.dataset.language = value;
    document.documentElement.lang = value === 'en' ? 'en' : 'ko';
    document.querySelectorAll('[data-language]').forEach(b => { if (b.tagName === 'BUTTON') b.setAttribute('aria-pressed', String(b.dataset.language === value)); });
    refresh();
  }
  function setCore(value) { core = Boolean(value); index = 0; document.getElementById('coreButton').setAttribute('aria-pressed', String(core)); refresh(); }
  function setPresentation(value) { presenting = Boolean(value); document.body.classList.toggle('present',presenting); document.getElementById('presentButton').setAttribute('aria-pressed',String(presenting)); refresh(); if(presenting)window.scrollTo(0,0); }
  document.querySelectorAll('button[data-language]').forEach(b => b.addEventListener('click', () => setLanguage(b.dataset.language)));
  prev.addEventListener('click', () => go(index-1)); next.addEventListener('click', () => go(index+1));
  select.addEventListener('change', () => go(Number(select.value)));
  document.getElementById('coreButton').addEventListener('click', () => setCore(!core));
  document.getElementById('presentButton').addEventListener('click', () => setPresentation(!presenting));
  document.getElementById('notesToggle').addEventListener('change', e => document.body.classList.toggle('show-notes', e.target.checked));
  document.getElementById('printButton').addEventListener('click', () => window.print());
  document.addEventListener('keydown', e => {
    if (/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return;
    if (e.key === 'Escape') setPresentation(false);
    if (presenting && ['ArrowRight','PageDown','ArrowLeft','PageUp'].includes(e.key)) {
      e.preventDefault(); go(index + (['ArrowRight','PageDown'].includes(e.key) ? 1 : -1),false);
    }
  });
  const observer = new IntersectionObserver(entries => {
    if (presenting) return;
    const shown = entries.filter(e => e.isIntersecting).sort((a,b) => b.intersectionRatio-a.intersectionRatio)[0];
    if (shown) { const n = visible().indexOf(shown.target); if(n >= 0 && n !== index) { index=n; refresh(); } }
  }, {rootMargin:'-130px 0px -30% 0px',threshold:[0,.2,.5]});
  sheets.forEach(s => observer.observe(s));
  window.midpoint = {setLanguage,setCore,setPresentation,go,state:() => ({language,index,core,presenting,count:visible().length})};
  refresh();
})();
