/* GuardTel chat UI (live). Talks to /api/chat and /api/status on the same origin.
   Derived from docs/chatbot/mockups; the design (flat or glass) is chosen in Settings. */
(function () {
  'use strict';
  const root = document.documentElement;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = n => Math.round(n).toLocaleString('en-US');

  /* ---------------------------------------------------------------- icons (one line set: 24 grid, 1.75 stroke, round) */
  const P = {
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    panel: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M9 4v16"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    arrowUp: '<path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/>',
    stop: '<rect x="7" y="7" width="10" height="10" rx="2"/>',
    chevDown: '<path d="m6 9 6 6 6-6"/>',
    chevRight: '<path d="m9 6 6 6-6 6"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    edit: '<path d="M12 4H6.5A2.5 2.5 0 0 0 4 6.5v11A2.5 2.5 0 0 0 6.5 20h11a2.5 2.5 0 0 0 2.5-2.5V12"/><path d="M17.6 3.6a2 2 0 0 1 2.8 2.8L12 14.8l-3.6.8.8-3.6z"/>',
    sliders: '<path d="M4 20v-6M4 10V4M12 20v-8M12 8V4M20 20v-4M20 12V4M2 14h4M10 8h4M18 16h4"/>',
    database: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13"/><path d="M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
    cpu: '<rect x="5" y="5" width="14" height="14" rx="2.5"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9.5 2v3M14.5 2v3M9.5 19v3M14.5 19v3M2 9.5h3M2 14.5h3M19 9.5h3M19 14.5h3"/>',
    sparkle: '<path d="M12 3.5 13.9 9a2 2 0 0 0 1.2 1.2l5.4 1.8-5.4 1.8a2 2 0 0 0-1.2 1.2L12 20.5 10.1 15a2 2 0 0 0-1.2-1.2L3.5 12l5.4-1.8A2 2 0 0 0 10.1 9z"/>',
    rules: '<path d="M8 6h12M8 12h12M8 18h12"/><path d="M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>',
    upload: '<path d="M12 15V4M7.5 8.5 12 4l4.5 4.5"/><path d="M4.5 15v3a2.5 2.5 0 0 0 2.5 2.5h10a2.5 2.5 0 0 0 2.5-2.5v-3"/>',
    check: '<path d="M20 6.5 9.5 17 4 11.5"/>',
    checkCircle: '<circle cx="12" cy="12" r="9"/><path d="m8.3 12.2 2.5 2.5 4.9-5.2"/>',
    layers: '<path d="m12 3.5 8.5 4.5-8.5 4.5L3.5 8z"/><path d="m3.5 12.5 8.5 4.5 8.5-4.5"/>',
    pause: '<circle cx="12" cy="12" r="9"/><path d="M10 9v6M14 9v6"/>',
    alert: '<path d="M10.3 4.2 2.7 17.5A2 2 0 0 0 4.4 20.5h15.2a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z"/><path d="M12 9.5v4M12 17h.01"/>',
    copy: '<rect x="8.5" y="8.5" width="12" height="12" rx="2.5"/><path d="M15.5 8.5V6A2.5 2.5 0 0 0 13 3.5H6A2.5 2.5 0 0 0 3.5 6v7A2.5 2.5 0 0 0 6 15.5h2.5"/>',
    refresh: '<path d="M20 11a8 8 0 0 0-14.3-4.9L4 8"/><path d="M4 3.5V8h4.5"/><path d="M4 13a8 8 0 0 0 14.3 4.9L20 16"/><path d="M20 20.5V16h-4.5"/>',
    code: '<path d="m8.5 16.5-4.5-4.5 4.5-4.5M15.5 7.5l4.5 4.5-4.5 4.5"/>',
    eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2.5 12h2M19.5 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M20 14.6A8.2 8.2 0 0 1 9.4 4a8.2 8.2 0 1 0 10.6 10.6z"/>',
    monitor: '<rect x="3" y="4" width="18" height="12.5" rx="2.5"/><path d="M8.5 20.5h7M12 16.5v4"/>',
    zap: '<path d="M13 2.5 4.5 13.5h6.5l-1 8 8.5-11h-6.5z"/>',
    key: '<circle cx="8" cy="15.5" r="3.8"/><path d="m10.8 12.8 8.4-8.4M16.5 7l2.5 2.5M14 9.5l2 2"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.5 3.8 5.5 3.8 9s-1.2 6.5-3.8 9c-2.6-2.5-3.8-5.5-3.8-9S9.4 5.5 12 3z"/>',
    shield: '<path d="M12 3 19 6v5.2c0 4.4-2.9 8.2-7 9.6-4.1-1.4-7-5.2-7-9.6V6z"/><path d="M8.3 12.4h1.9l1.1-2.6 1.6 5 1.1-2.4h1.7"/>'
  };
  const icon = (n, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;

  /* ---------------------------------------------------------------- settings (browser storage is a convenience only) */
  const store = {
    get(k, d) { try { const v = localStorage.getItem('gtchat.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem('gtchat.' + k, JSON.stringify(v)); } catch (e) { /* private mode */ } }
  };
  const S = { variant: store.get('variant', 'flat') === 'glass' ? 'glass' : 'flat', lang: store.get('lang', 'ko'), theme: store.get('theme', 'system'), motion: store.get('motion', 'rich'), evOpen: store.get('evOpen', false), engine: store.get('engine', 'hybrid') === 'witness' ? 'witness' : 'hybrid' };
  const sysDark = matchMedia('(prefers-color-scheme: dark)');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const rich = () => S.motion === 'rich' && !reduced.matches;
  function applyTheme() {
    root.dataset.theme = S.theme === 'system' ? (sysDark.matches ? 'dark' : 'light') : S.theme;
    FX.onTheme && FX.onTheme();
  }
  function applyMotion() { root.dataset.motion = rich() ? 'rich' : 'basic'; FX.onMotion && FX.onMotion(); }

  /* ---------------------------------------------------------------- spring easing via CSS linear() */
  function spring(stiffness, damping) {
    let x = 0, v = 0, t = 0; const dt = 1 / 240; const s = [0];
    while (t < 2.5) {
      const a = -stiffness * (x - 1) - damping * v; v += a * dt; x += v * dt; t += dt; s.push(x);
      if (t > .25 && Math.abs(1 - x) < .0008 && Math.abs(v) < .01) break;
    }
    const n = 56, pts = [];
    for (let i = 0; i <= n; i++) pts.push(i === n ? 1 : +s[Math.round(i / n * (s.length - 1))].toFixed(4));
    return { easing: `linear(${pts.join(', ')})`, duration: Math.round(t * 1000) };
  }
  const linearOK = window.CSS && CSS.supports && CSS.supports('transition-timing-function', 'linear(0, 1)');
  const SPRING = linearOK ? spring(210, 21) : { easing: 'cubic-bezier(.2,.9,.3,1.15)', duration: 620 };
  const SOFT = linearOK ? spring(150, 22) : { easing: 'cubic-bezier(.22,1,.36,1)', duration: 700 };
  if (linearOK) { root.style.setProperty('--ease-spring', SPRING.easing); }
  root.style.setProperty('--dur-spring', SPRING.duration + 'ms');
  const OUT = 'cubic-bezier(.22, 1, .36, 1)';

  /* ---------------------------------------------------------------- copy (KO / EN) */
  const T = {
    ko: {
      heroTitle: '네트워크 흐름에 대해 무엇이든 물어보세요',
      placeholder: 'GuardTel에게 질문하기',
      chips: ['TCP 흐름은 몇 개야?', '443번 포트로 들어온 바이트 합계는?', 'UDP 흐름 중 응답 없는 건 몇 개야?'],
      disclaimer: '비사설 연구 프로토타입이에요. GuardTel의 답도 틀릴 수 있어요.',
      newChat: '새 채팅', recent: '최근', settings: '설정', openSidebar: '사이드바 열기', closeSidebar: '사이드바 닫기',
      sbNote: '어떤 질문이든 같은 가짜 답이 나와요. 아래 채팅 3개에서 SUMMARY와 ABSTAIN 카드(두 종류)도 볼 수 있어요.', queryRan: '실행한 쿼리', llmUsed: n => `오늘 ${n}회 사용 · 무료 모델을 차례로 시도`, llmOff: '키가 없거나 한도를 다 써서 꺼져 있어요', off: '꺼짐', keyOn: '연결됨', keyOff: '없음 · 규칙 기반', viaGemini: m => `Gemini ${m}`, viaRules: '규칙 기반으로 답함', offline: '서버에 연결할 수 없어요', newHere: '새 대화', showRaw: '원시 추정값 보기', hideRaw: '원시 추정값 숨기기', design: '디자인', designDesc: '시안 비교용', flat: '플랫', glass: '글래스',
      addData: '입력 데이터 선택', inputData: '입력 데이터', inUse: '사용 중', soon: '준비 중',
      dsUNSWmeta: 'NetFlow · 흐름 100,000개', dsTONmeta: 'IoT 네트워크 · 보관물 준비 전', upload: '내 데이터 올리기', uploadMeta: 'pcap · CSV',
      engine: 'GuardTel 엔진', engHybridMeta: 'Gate + 요약 · 최종 평가 완료', engSummaryMeta: '요약 통계만 사용', engWitnessMeta: '모델 4개 비교 · 원본 데이터 없이', engSwitched: n => `엔진: ${n}`,
      llm: '질문 이해', llmAuto: 'Gemini · 자동 선택', llmAutoMeta: '무료 모델을 차례로 시도', llmRules: '규칙 기반 (nlq2 + 한국어 규칙)', llmRulesMeta: 'Gemini를 못 쓸 때 자동으로 사용',
      chooseModel: '엔진 선택', send: '보내기', stop: '중단',
      steps: ['질문 이해', '쿼리 실행', 'Gate 판정'],
      stepText: ['질문을 이해하는 중…', 'GuardTel 쿼리를 실행하는 중…', '답할지 판단하는 중…'],
      stopped: '응답을 중단했어요.',
      copy: '복사', retry: '다시 실행', copied: '복사했어요', copyFail: '복사하지 못했어요', soonToast: '아직 준비 중이에요', currentToast: '이미 사용 중이에요',
      readAs: '이렇게 이해했어요', evidence: '판단 근거', evCount: n => `${n}개 항목`,
      gateScore: 'Gate 점수', threshold: '임계값', accept: '← 모델 답 채택', withhold: '모델 답 보류 →',
      gateNote: 'Gate 점수는 판단 신호이며, 정답일 확률을 뜻하지 않아요.',
      settingsTitle: '설정', close: '닫기',
      theme: '테마', themeSystem: '시스템', themeLight: '라이트', themeDark: '다크',
      language: '언어', languageDesc: '화면 문구와 답변 언어',
      motion: '모션', motionDesc: '시안 비교용 · 포인터 반응과 스프링 애니메이션', motionRich: '풍부', motionBasic: '기본',
      motionReduced: '운영체제의 동작 줄이기가 켜져 있어 항상 기본으로 보여요',
      evDefault: '판단 근거 펼쳐 두기', evDefaultDesc: '답변 카드의 근거를 처음부터 펼쳐요',
      apiKey: 'Gemini API 키', apiKeyDesc: '서버 환경 변수에서 읽어요', apiKeyField: '준비 중'
    },
    en: {
      heroTitle: 'Ask anything about your network flows',
      placeholder: 'Ask GuardTel',
      chips: ['How many TCP flows are there?', 'Total bytes into port 443?', 'How many UDP flows got no reply?'],
      disclaimer: 'Non-private research prototype. GuardTel can be wrong, too.',
      newChat: 'New chat', recent: 'Recent', settings: 'Settings', openSidebar: 'Open sidebar', closeSidebar: 'Close sidebar',
      sbNote: 'Every question returns the same fake answer. The three chats below preview the SUMMARY card and both ABSTAIN cards.', queryRan: 'Query run', llmUsed: n => `${n} calls today · tries free models in order`, llmOff: 'Off: no key or quota used up', off: 'Off', keyOn: 'Connected', keyOff: 'None · rules only', viaGemini: m => `Gemini ${m}`, viaRules: 'Answered with rules', offline: 'Cannot reach the server', newHere: 'New chat', showRaw: 'Show raw estimate', hideRaw: 'Hide raw estimate', design: 'Design', designDesc: 'For comparing mockups', flat: 'Flat', glass: 'Glass',
      addData: 'Choose input data', inputData: 'Input data', inUse: 'In use', soon: 'Coming soon',
      dsUNSWmeta: 'NetFlow · 100,000 flows', dsTONmeta: 'IoT network · bundle not built yet', upload: 'Upload my data', uploadMeta: 'pcap · CSV',
      engine: 'GuardTel engine', engHybridMeta: 'Gate + summary · final-evaluated', engSummaryMeta: 'Summary statistics only', engWitnessMeta: 'Four models compared · no original data', engSwitched: n => `Engine: ${n}`,
      llm: 'Question parsing', llmAuto: 'Gemini · automatic', llmAutoMeta: 'Tries free models in order', llmRules: 'Rule-based (nlq2)', llmRulesMeta: 'Used when Gemini is unavailable',
      chooseModel: 'Choose engine', send: 'Send', stop: 'Stop',
      steps: ['Understand', 'Run query', 'Gate decision'],
      stepText: ['Reading your question…', 'Running the GuardTel query…', 'Deciding whether to answer…'],
      stopped: 'Response stopped.',
      copy: 'Copy', retry: 'Run again', copied: 'Copied', copyFail: 'Could not copy', soonToast: 'Coming soon', currentToast: 'Already in use',
      readAs: 'How I read it', evidence: 'Decision evidence', evCount: n => `${n} items`,
      gateScore: 'Gate score', threshold: 'threshold', accept: '← accept model', withhold: 'withhold model →',
      gateNote: 'The gate score is a decision signal, not a probability of being correct.',
      settingsTitle: 'Settings', close: 'Close',
      theme: 'Theme', themeSystem: 'System', themeLight: 'Light', themeDark: 'Dark',
      language: 'Language', languageDesc: 'Interface and answer language',
      motion: 'Motion', motionDesc: 'For comparing mockups · pointer effects and spring animation', motionRich: 'Rich', motionBasic: 'Basic',
      motionReduced: 'Your system asks for reduced motion, so Basic is always used',
      evDefault: 'Expand evidence', evDefaultDesc: 'Open the evidence on every answer card',
      apiKey: 'Gemini API key', apiKeyDesc: 'Read from a server environment variable', apiKeyField: 'Coming soon'
    }
  };
  const t = k => (T[S.lang][k] !== undefined ? T[S.lang][k] : T.ko[k]);

  const LABEL = { answer: 'MODEL', summary: 'SUMMARY', abstain: 'ABSTAIN' };
  const BADGE_ICON = { answer: 'cpu', summary: 'layers', abstain: 'pause' };

  /* ---------------------------------------------------------------- chats (kept in this browser only) */
  let chats = store.get('chats', []);
  if (!Array.isArray(chats)) chats = [];
  const state = { busy: false, run: null, active: null, status: null };
  const chatTitle = c => c.title;
  const saveChats = () => store.set('chats', chats.slice(0, 30));
  const uid = () => 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);

  /* ---------------------------------------------------------------- shell markup */
  document.body.insertAdjacentHTML('afterbegin', `
    <div class="bg" aria-hidden="true"></div>
    <div class="app" data-sidebar="closed">
      <aside class="sidebar" id="sidebar">
        <div class="sb-head">
          <span class="brand"><span class="logo">${icon('shield')}</span>GuardTel</span>
          <button class="icon-btn" id="sbClose" data-ta="closeSidebar">${icon('panel')}</button>
        </div>
        <button class="sb-new" id="sbNew">${icon('edit')}<span data-t="newChat"></span></button>
        <div class="sb-label" data-t="recent"></div>
        <nav class="sb-list" id="chatList"></nav>
        <div class="sb-foot"><button class="sb-item" id="openSettings">${icon('sliders')}<span class="t" data-t="settings"></span></button></div>
      </aside>
      <div class="scrim" id="scrim"></div>
      <main class="main is-empty" id="main">
        <header class="topbar">
          <button class="icon-btn menu-btn" id="sbOpen" data-ta="openSidebar" aria-controls="sidebar" aria-expanded="false">${icon('menu')}</button>
          <div class="top-spacer"></div>
        </header>
        <section class="thread" id="thread" aria-live="polite"><div class="thread-inner" id="threadInner"></div></section>
        <div class="stage" id="stage">
          <h1 class="hero" id="hero" data-t="heroTitle"></h1>
          <div class="dock" id="dock">
            <form class="composer spot" id="composer" autocomplete="off">
              <textarea id="input" rows="1" data-tp="placeholder"></textarea>
              <div class="composer-row">
                <div class="pop-wrap">
                  <button type="button" class="icon-btn" id="plusBtn" aria-haspopup="menu" aria-expanded="false" data-ta="addData">${icon('plus')}</button>
                  <div class="popover" id="plusMenu" role="menu"></div>
                </div>
                <div class="row-spacer"></div>
                <div class="pop-wrap">
                  <button type="button" class="model-btn" id="modelBtn" aria-haspopup="menu" aria-expanded="false" data-ta="chooseModel">${icon('cpu', 'sm')}<span id="engineName">hybrid</span>${icon('chevDown', 'xs chev')}</button>
                  <div class="popover right" id="modelMenu" role="menu"></div>
                </div>
                <button type="submit" class="send-btn" id="sendBtn" disabled></button>
              </div>
            </form>
            <div class="chips" id="chips"></div>
            <p class="disclaimer" data-t="disclaimer"></p>
          </div>
        </div>
      </main>
    </div>
    <div class="modal" id="settings" role="dialog" aria-modal="true" aria-labelledby="setTitle"><div class="dialog spot" id="dialog"></div></div>
    <div class="toast" id="toast" role="status"></div>`);

  const el = {
    app: $('.app'), main: $('#main'), thread: $('#thread'), inner: $('#threadInner'), hero: $('#hero'), dock: $('#dock'),
    composer: $('#composer'), input: $('#input'), send: $('#sendBtn'), plusBtn: $('#plusBtn'), plusMenu: $('#plusMenu'),
    modelBtn: $('#modelBtn'), modelMenu: $('#modelMenu'), chips: $('#chips'), list: $('#chatList'), modal: $('#settings'),
    dialog: $('#dialog'), toast: $('#toast'), bg: $('.bg')
  };

  /* ---------------------------------------------------------------- static text */
  function renderChrome() {
    root.lang = S.lang;
    $$('[data-t]').forEach(n => { n.textContent = t(n.dataset.t); });
    $$('[data-tp]').forEach(n => { n.placeholder = t(n.dataset.tp); });
    $$('[data-ta]').forEach(n => { n.setAttribute('aria-label', t(n.dataset.ta)); n.title = t(n.dataset.ta); });
    el.chips.innerHTML = t('chips').map(q => `<button type="button" class="chip spot" data-q="${esc(q)}">${esc(q)}</button>`).join('');
    el.plusMenu.innerHTML = `
      <div class="pop-label">${t('inputData')}</div>
      ${popItem('database', 'NF-UNSW-NB15-v2', t('dsUNSWmeta'), `<span class="tag-on">${t('inUse')}</span>`, 'current')}
      ${popItem('database', 'NF-ToN-IoT', t('dsTONmeta'), `<span class="tag-soon">${t('soon')}</span>`, 'soon')}
      <div class="pop-sep"></div>
      ${popItem('upload', t('upload'), t('uploadMeta'), `<span class="tag-soon">${t('soon')}</span>`, 'soon')}`;
    const llm = state.status && state.status.llm;
    const llmOn = !!(llm && llm.enabled);
    const used = llm && llm.models ? llm.models.reduce((a, m) => a + (m.used_today || 0), 0) : 0;
    const en = document.getElementById('engineName'); if (en) en.textContent = S.engine;
    el.modelMenu.innerHTML = `
      <div class="pop-label">${t('engine')}</div>
      ${popItem('cpu', 'GuardTel · hybrid', t('engHybridMeta'), S.engine === 'hybrid' ? icon('check', 'check') : '', 'engine:hybrid')}
      ${popItem('layers', 'GuardTel · witness', t('engWitnessMeta'), S.engine === 'witness' ? icon('check', 'check') : '', 'engine:witness')}
      ${popItem('layers', 'GuardTel · summary', t('engSummaryMeta'), `<span class="tag-soon">${t('soon')}</span>`, 'soon')}
      <div class="pop-sep"></div>
      <div class="pop-label">${t('llm')}</div>
      ${popItem('sparkle', t('llmAuto'), llmOn ? t('llmUsed')(used) : t('llmOff'), llmOn ? icon('check', 'check') : `<span class="tag-soon">${t('off')}</span>`, 'current')}
      ${popItem('rules', t('llmRules'), t('llmRulesMeta'), llmOn ? '' : icon('check', 'check'), 'current')}`;
    renderList();
    renderSettings();
    updateSend();
  }
  function popItem(ic, name, meta, tail, action) {
    return `<button type="button" class="pop-item${action === 'soon' ? ' soon' : ''}" role="menuitem" data-action="${action}">
      <span class="pi-ico">${icon(ic, 'sm')}</span><span class="pi-txt"><span class="pi-name">${esc(name)}</span><span class="pi-meta">${esc(meta)}</span></span>${tail}</button>`;
  }

  function renderList(newId) {
    el.list.innerHTML = chats.map(c => `<button class="sb-item${c.id === state.active ? ' active' : ''}" data-id="${c.id}">
      <span class="kind ${c.kind || ''}"></span><span class="t">${esc(chatTitle(c))}</span></button>`).join('');
    if (newId && rich()) {
      const n = $(`[data-id="${newId}"]`, el.list);
      n && n.animate([{ opacity: 0, transform: 'translateX(-12px)' }, { opacity: 1, transform: 'none' }], { duration: SPRING.duration, easing: SPRING.easing });
    }
  }

  function renderSettings() {
    const seg = (key, opts) => `<div class="seg" role="group">${opts.map(([v, label, ic]) =>
      `<button type="button" data-set="${key}" data-val="${v}" aria-pressed="${S[key] === v}">${ic ? icon(ic, 'xs') : ''}${label}</button>`).join('')}</div>`;
    el.dialog.innerHTML = `
      <div class="dialog-head"><h2 id="setTitle">${t('settingsTitle')}</h2><button class="icon-btn" data-close aria-label="${t('close')}">${icon('x')}</button></div>
      <div class="set-row"><div class="set-txt"><span class="set-name">${t('design')}</span><span class="set-desc">${t('designDesc')}</span></div>
        ${seg('variant', [['flat', t('flat')], ['glass', t('glass')]])}</div>
      <div class="set-row"><div class="set-txt"><span class="set-name">${t('theme')}</span></div>
        ${seg('theme', [['system', t('themeSystem'), 'monitor'], ['light', t('themeLight'), 'sun'], ['dark', t('themeDark'), 'moon']])}</div>
      <div class="set-row"><div class="set-txt"><span class="set-name">${t('language')}</span><span class="set-desc">${t('languageDesc')}</span></div>
        ${seg('lang', [['ko', '한국어'], ['en', 'English']])}</div>
      <div class="set-row"><div class="set-txt"><span class="set-name">${t('motion')}</span><span class="set-desc">${reduced.matches ? t('motionReduced') : t('motionDesc')}</span></div>
        ${seg('motion', [['rich', t('motionRich'), 'zap'], ['basic', t('motionBasic')]])}</div>
      <div class="set-row"><div class="set-txt"><span class="set-name">${t('evDefault')}</span><span class="set-desc">${t('evDefaultDesc')}</span></div>
        <button type="button" class="switch" role="switch" aria-checked="${S.evOpen}" data-toggle="evOpen" aria-label="${t('evDefault')}"></button></div>
      <div class="set-row"><div class="set-txt"><span class="set-name">${t('apiKey')}</span><span class="set-desc">${t('apiKeyDesc')}</span></div>
        <span class="key-field">${icon('key', 'xs')}${state.status && state.status.llm && state.status.llm.enabled ? t('keyOn') : t('keyOff')}</span></div>`;
  }

  /* ---------------------------------------------------------------- composer */
  function autosize() { el.input.style.height = 'auto'; el.input.style.height = Math.min(el.input.scrollHeight, 220) + 'px'; }
  function updateSend() {
    if (state.busy) {
      el.send.disabled = false; el.send.innerHTML = icon('stop', 'fill'); el.send.setAttribute('aria-label', t('stop')); el.send.title = t('stop');
    } else {
      el.send.innerHTML = icon('arrowUp'); el.send.setAttribute('aria-label', t('send')); el.send.title = t('send');
      el.send.disabled = !el.input.value.trim();
    }
  }
  function setBusy(b) { state.busy = b; root.dataset.busy = b ? '1' : ''; el.composer.classList.toggle('busy', b); updateSend(); }

  el.input.addEventListener('input', () => { autosize(); updateSend(); });
  el.input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); submit(); }
  });
  el.composer.addEventListener('submit', e => { e.preventDefault(); state.busy ? abort() : submit(); });
  el.chips.addEventListener('click', e => { const c = e.target.closest('.chip'); if (c) { el.input.value = c.dataset.q; autosize(); submit(); } });

  function submit(textArg) {
    const text = (textArg || el.input.value).trim();
    if (!text || state.busy) return;
    if (!textArg) { el.input.value = ''; autosize(); updateSend(); }
    let chat = chats.find(c => c.id === state.active);
    if (!chat) {
      chat = { id: uid(), title: text.slice(0, 80), kind: '', msgs: [], context: {} };
      chats.unshift(chat); state.active = chat.id; renderList(chat.id);
    }
    enterChat().then(() => { appendUser(text, true); ask(chat, text); });
  }

  /* ---------------------------------------------------------------- empty <-> chat transition (FLIP) */
  async function enterChat() {
    if (!el.main.classList.contains('is-empty')) return;
    const fading = [el.hero, $('#chips')];
    if (rich()) {
      await Promise.race([sleep(260), Promise.all(fading.map(n => n.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(-10px) scale(.98)' }],
        { duration: 200, easing: 'ease-in', fill: 'forwards' }).finished))]);
    }
    const first = el.dock.getBoundingClientRect();
    el.main.classList.remove('is-empty');
    fading.forEach(n => n.getAnimations().forEach(a => a.cancel()));
    const last = el.dock.getBoundingClientRect();
    if (rich()) el.dock.animate([{ transform: `translateY(${first.top - last.top}px)` }, { transform: 'none' }], { duration: SOFT.duration, easing: SOFT.easing });
  }
  function exitChat() {
    const first = el.dock.getBoundingClientRect();
    el.main.classList.add('is-empty'); el.inner.innerHTML = '';
    const last = el.dock.getBoundingClientRect();
    if (rich()) {
      el.dock.animate([{ transform: `translateY(${first.top - last.top}px)` }, { transform: 'none' }], { duration: SOFT.duration, easing: SOFT.easing });
      [el.hero, $('#chips')].forEach((n, i) => n.animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }],
        { duration: 420, delay: 160 + i * 60, easing: OUT, fill: 'backwards' }));
    }
  }

  /* ---------------------------------------------------------------- messages */
  function nearBottom() { const th = el.thread; return th.scrollHeight - th.scrollTop - th.clientHeight < 160; }
  function toEnd(force) { if (force || nearBottom()) el.thread.scrollTo({ top: el.thread.scrollHeight, behavior: rich() ? 'smooth' : 'auto' }); }

  function appendUser(text, animate) {
    const m = document.createElement('div');
    m.className = 'msg user';
    m.innerHTML = `<div class="bubble">${esc(text)}</div>`;
    el.inner.appendChild(m);
    if (animate && rich()) {
      const b = $('.bubble', m); b.style.transformOrigin = 'bottom right';
      b.animate([{ opacity: 0, transform: 'translateY(18px) scale(.94)' }, { opacity: 1, transform: 'none' }], { duration: SPRING.duration, easing: SPRING.easing });
    }
    toEnd(true);
    return m;
  }
  const sleep = (ms, run) => new Promise(res => { const id = setTimeout(res, ms); run && run.cancel.push(() => { clearTimeout(id); res(); }); });
  function abort() { const r = state.run; if (!r) return; r.aborted = true; r.ctrl && r.ctrl.abort(); r.cancel.splice(0).forEach(f => f()); }

  async function ask(chat, text, existing) {
    const msg = existing || botShell();
    msg.dataset.q = text;
    const body = $('.body', msg), avatar = $('.avatar', msg);
    const run = { aborted: false, cancel: [], ctrl: new AbortController() };
    state.run = run; setBusy(true); avatar.classList.add('busy');
    body.innerHTML = `<div class="thinking"><div class="think-steps">${t('steps').map((s, i) =>
      `${i ? '<span class="sep"></span>' : ''}<span class="step"><span class="dot"></span>${s}</span>`).join('')}</div>
      <div class="think-text shimmer"></div></div>`;
    if (rich()) $('.thinking', body).animate([{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }], { duration: 320, easing: OUT });
    toEnd(true);
    const stepEls = $$('.step', body), seps = $$('.sep', body), tt = $('.think-text', body);
    const step = i => { stepEls[i].classList.add('active'); swapText(tt, t('stepText')[i]); };
    const done = i => { stepEls[i].classList.replace('active', 'done'); seps[i] && seps[i].classList.add('fill'); };
    step(0);
    let reached = 0;
    const timers = [setTimeout(() => { if (!run.aborted) { done(0); step(1); reached = 1; } }, 700),
                    setTimeout(() => { if (!run.aborted) { done(1); step(2); reached = 2; } }, 1500)];
    run.cancel.push(() => timers.forEach(clearTimeout));
    let resp;
    try {
      const r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: run.ctrl.signal,
        body: JSON.stringify({ text, lang: S.lang, context: Object.assign({}, chat.context || {}, { engine: S.engine }) }) });
      resp = await r.json();
    } catch (e) {
      timers.forEach(clearTimeout);
      if (run.aborted) return stopped(msg, chat, text);
      resp = { ok: false, text: t('offline'), cards: [], suggest: [] };
    }
    timers.forEach(clearTimeout);
    if (run.aborted) return stopped(msg, chat, text);
    for (let i = reached; i < 3; i++) { if (!stepEls[i].classList.contains('active')) step(i); await sleep(rich() ? 160 : 0, run); done(i); }
    if (run.aborted) return stopped(msg, chat, text);
    const ctx = resp.context || {};
    if (ctx.engine === 'hybrid' || ctx.engine === 'witness') { S.engine = ctx.engine; store.set('engine', S.engine); renderChrome(); }
    if (ctx.reset) chat.context = {};
    else chat.context = Object.assign({}, chat.context, ctx);
    if (resp.cards && resp.cards[0]) chat.kind = resp.cards[resp.cards.length - 1].decision;
    if (!existing) chat.msgs.push({ q: text, resp });
    else { const m = chat.msgs.find(x => x.q === text); if (m) m.resp = resp; }
    saveChats(); renderList();
    avatar.classList.remove('busy');
    await renderResponse(msg, resp, run);
    state.run = null; setBusy(false);
  }
  function stopped(msg, chat, text) {
    const body = $('.body', msg);
    $('.avatar', msg).classList.remove('busy');
    body.innerHTML = `<div class="stopped">${t('stopped')}</div>`;
    body.appendChild(actions(true));
    state.run = null; setBusy(false);
  }
  async function renderResponse(msg, resp, run) {
    const body = $('.body', msg);
    body.innerHTML = '<div class="answer-text"></div>';
    const textNode = $('.answer-text', body);
    if (run) await streamText(textNode, resp.text || '', run); else textNode.innerHTML = md(resp.text || '');
    if (run && run.aborted) return;
    for (const c of resp.cards || []) {
      const block = buildCard(c);
      body.appendChild(block);
      if (run) revealCard(block); else { const dot = $('.meter-dot', block); dot && dot.style.setProperty('--pos', dot.dataset.pos); }
    }
    if (resp.suggest && resp.suggest.length) body.insertAdjacentHTML('beforeend', suggestHTML(resp.suggest));
    body.appendChild(actions(false, resp.route));
    toEnd(!!run);
  }
  function botShell() {
    const m = document.createElement('div');
    m.className = 'msg bot';
    m.innerHTML = `<div class="avatar">${icon('shield')}</div><div class="body"></div>`;
    el.inner.appendChild(m);
    return m;
  }
  function routeLabel(route) {
    if (!route) return '';
    if (route.parser === 'gemini' && route.model) return t('viaGemini')(route.model.replace(/^gemini-/, ''));
    if (route.fallback) return t('viaRules');
    return { slash: 'command', dsl: 'DSL', cache: 'cache', nlq2: 'nlq2' }[route.parser] || '';
  }
  function actions(onlyRetry, route) {
    const a = document.createElement('div');
    a.className = 'msg-actions';
    a.innerHTML = (onlyRetry ? '' : `<button class="icon-btn" data-act="copy" aria-label="${t('copy')}" title="${t('copy')}">${icon('copy', 'sm')}</button>`) +
      `<button class="icon-btn" data-act="retry" aria-label="${t('retry')}" title="${t('retry')}">${icon('refresh', 'sm')}</button>` +
      (route ? `<span class="route-meta">${esc(routeLabel(route))}${route.ms != null ? ` · ${route.ms} ms` : ''}</span>` : '');
    if (rich()) a.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, delay: 150, easing: 'ease', fill: 'backwards' });
    return a;
  }

  // minimal, safe markdown: **bold**, `code`, "- " bullets, line breaks
  function inline(s) { return esc(s).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`([^`]+)`/g, '<code class="ic">$1</code>'); }
  function md(text) {
    const out = []; let list = null;
    for (const line of String(text).split('\n')) {
      if (/^\s*-\s+/.test(line)) { if (!list) { list = []; } list.push(`<li>${inline(line.replace(/^\s*-\s+/, ''))}</li>`); continue; }
      if (list) { out.push(`<ul>${list.join('')}</ul>`); list = null; }
      if (line.trim()) out.push(`<p>${inline(line)}</p>`);
    }
    if (list) out.push(`<ul>${list.join('')}</ul>`);
    return out.join('');
  }
  function swapText(node, text) {
    if (!rich() || !node.textContent) { node.textContent = text; return; }
    node.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(-5px)' }], { duration: 130, easing: 'ease-in', fill: 'forwards' });
    setTimeout(() => {
      node.getAnimations().forEach(a => a.cancel());
      node.textContent = text;
      node.animate([{ opacity: 0, transform: 'translateY(5px)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: OUT });
    }, 140);
  }
  async function streamText(node, text, run) {
    node.innerHTML = md(text);
    if (!rich()) return;
    // fade words in place, keeping the markdown structure
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    const texts = []; while (walker.nextNode()) texts.push(walker.currentNode);
    const spans = [];
    for (const tn of texts) {
      const frag = document.createDocumentFragment();
      for (const w of tn.textContent.split(/(\s+)/)) {
        if (!w) continue;
        if (/^\s+$/.test(w)) { frag.appendChild(document.createTextNode(w)); continue; }
        const sp = document.createElement('span'); sp.className = 'w'; sp.textContent = w; sp.style.opacity = '0';
        frag.appendChild(sp); spans.push(sp);
      }
      tn.parentNode.replaceChild(frag, tn);
    }
    const gap = Math.max(8, Math.min(28, 900 / Math.max(1, spans.length)));
    for (const sp of spans) {
      sp.style.opacity = '';
      sp.animate([{ opacity: 0, filter: 'blur(4px)' }, { opacity: 1, filter: 'blur(0)' }], { duration: 300, easing: 'ease-out' });
      await sleep(gap, run);
      if (run.aborted) { spans.forEach(x => { x.style.opacity = ''; }); return; }
    }
  }
  function suggestHTML(list) {
    return `<div class="suggest">${list.map(s => `<button type="button" class="chip" data-q="${esc(s.q)}">${esc(s.label)}</button>`).join('')}</div>`;
  }

  /* ---------------------------------------------------------------- answer card */
  function fmtNum(v, c) {
    if (v === null || v === undefined) return '-';
    if (c.percent) return (v * 100).toFixed(1) + '%';
    return (c.digits ? v.toLocaleString('en-US', { maximumFractionDigits: c.digits, minimumFractionDigits: c.digits }) : Math.round(v).toLocaleString('en-US'));
  }
  function buildCard(c) {
    const L = T[S.lang], dk = c.decision;
    const block = document.createElement('div');
    block.className = 'answer-block';
    if (c.warn) block.insertAdjacentHTML('beforeend', `<div class="warn">${icon('alert', 'sm')}<span>${esc(c.warn)}</span></div>`);
    const card = document.createElement('article');
    card.className = `card ${dk}${c.raw ? ' raw' : ''} spot`;
    let main;
    if (c.table) {
      const vals = c.table.rows.map(r => r[2] || 0), max = Math.max(1, ...vals);
      const hasLabel = c.table.cols[1];
      main = `<table class="ref-table"><thead><tr><th>${esc(c.table.cols[0])}</th>${hasLabel ? `<th>${esc(c.table.cols[1])}</th>` : ''}<th></th><th style="text-align:right">${esc(c.table.cols[2])}</th></tr></thead><tbody>
        ${c.table.rows.map(r => `<tr><td>${esc(r[0])}</td>${hasLabel ? `<td>${esc(r[1] || '')}</td>` : ''}<td style="width:34%"><div class="ref-bar" style="width:${((r[2] || 0) / max * 100).toFixed(1)}%"></div></td><td class="n">${fmtNum(r[2], c)}</td></tr>`).join('')}
        </tbody></table>`;
    } else {
      main = `<div class="figure"><span class="num${c.raw ? ' raw' : ''}" data-to="${c.number == null ? '' : c.number}">${fmtNum(c.number, c)}</span><span class="unit">${esc(c.unit || '')}</span></div>`;
    }
    const routes = `<div class="routes">${['answer', 'summary', 'abstain'].map(k =>
      `<span class="route ${k}${k === dk ? ' on' : ''}" data-k="${k}">${LABEL[k]}</span>`).join('')}</div>`;
    let meter = '';
    if (typeof c.score === 'number' && typeof c.threshold === 'number') {
      const lo = Math.min(-4, c.threshold - 4), hi = Math.max(4, c.threshold + 4);
      const clamp = v => Math.max(0, Math.min(100, (v - lo) / (hi - lo) * 100));
      const thr = clamp(c.threshold), pos = clamp(c.score);
      const color = c.score <= c.threshold ? 'var(--answer)' : 'var(--abstain)';
      meter = `<div class="meter" style="--thr:${thr}%;--dot-color:${color}">
        <div class="meter-head"><span>${L.gateScore} <b>${c.score.toFixed(3)}</b></span><span>${L.threshold} <b>${c.threshold}</b></span></div>
        <div class="meter-track"><span class="meter-thr"></span><span class="meter-dot" data-pos="${pos}%" style="--pos:${thr}%"></span></div>
        <div class="meter-scale"><span>${L.accept}</span><span>${L.withhold}</span></div></div>`;
    }
    const open = S.evOpen;
    card.innerHTML = `
      <div class="card-head"><span class="badge ${dk}">${icon(BADGE_ICON[dk])}${LABEL[dk]}</span><span class="card-sub">${esc(c.sub || '')}</span>
        <span class="grow"></span><span class="ds-chip">${icon('database', 'xs')}NF-UNSW-NB15-v2 · 100k</span></div>
      ${c.raw ? `<div class="withheld">${icon('pause')}<span>${esc(c.withheld || '')}</span></div>
      <button type="button" class="raw-toggle" aria-expanded="false">${icon('eye', 'sm')}<span>${L.showRaw}</span>${icon('chevDown', 'xs chev')}</button>
      <div class="ev-wrap raw-wrap"><div class="ev-inner"><div>${main}<div class="caption">${esc(c.caption || '')}</div></div></div></div>`
      : `${main}<div class="caption">${esc(c.caption || '')}</div>`}
      ${routes}
      <button type="button" class="ev-toggle" aria-expanded="${open}">${icon('chevRight', 'sm chev')}${L.evidence}</button>
      <div class="ev-wrap${open ? ' open' : ''}"><div class="ev-inner"><div>
        <div class="ev-query"><div class="qb-label">${icon('code', 'xs')}${L.queryRan}</div>
          <div class="qb-code"><code>${esc(c.dsl || '')}</code><button type="button" class="icon-btn" data-act="copy-dsl" aria-label="${L.copy}" title="${L.copy}">${icon('copy', 'xs')}</button></div></div>
        <dl class="ev-list">${(c.evidence || []).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
        ${meter}
        ${meter ? `<p class="hint">${L.gateNote}</p>` : ''}
      </div></div></div>`;
    block.appendChild(card);
    if (c.suggest && c.suggest.length) block.insertAdjacentHTML('beforeend', suggestHTML(c.suggest));
    return block;
  }

  function revealCard(block) {
    const card = $('.card', block), warn = $('.warn', block), sugg = $('.suggest', block);
    const dot = $('.meter-dot', card);
    if (!rich()) {
      dot && dot.style.setProperty('--pos', dot.dataset.pos);
      block.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 150, easing: 'ease' });
      return;
    }
    card.animate([{ transform: 'translateY(10px) scale(.985)' }, { transform: 'none' }], { duration: SPRING.duration, easing: SPRING.easing });
    card.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, easing: 'ease-out' });
    [warn, sugg].forEach((n, i) => n && n.animate([{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }], { duration: 260, delay: i * 120, easing: OUT, fill: 'backwards' }));
    const num = $('.num', card);
    if (num && num.dataset.to !== '' && !num.closest('.raw-wrap')) countUp(num, +num.dataset.to, 300, num.textContent);
    if (dot) setTimeout(() => dot.style.setProperty('--pos', dot.dataset.pos), 150);
  }
  function countUp(node, to, ms, finalText) {
    const t0 = performance.now();
    const ease = x => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x));
    const decimals = /\.\d/.test(finalText || '') ? (finalText.split('.')[1] || '').replace(/\D.*/, '').length : 0;
    if (/%$/.test(finalText || '')) return;
    (function tick(now) {
      const p = Math.min(1, (now - t0) / ms);
      if (p >= 1) { node.textContent = finalText; return; }
      node.textContent = (to * ease(p)).toLocaleString('en-US', { maximumFractionDigits: decimals, minimumFractionDigits: decimals });
      requestAnimationFrame(tick);
    })(t0);
  }

  // card + action delegation
  el.inner.addEventListener('click', e => {
    const raw = e.target.closest('.raw-toggle');
    if (raw) {
      const open = raw.getAttribute('aria-expanded') !== 'true';
      const L = T[S.lang];
      raw.setAttribute('aria-expanded', open);
      $('span', raw).textContent = open ? L.hideRaw : L.showRaw;
      const wrap = raw.nextElementSibling;
      wrap.classList.toggle('open', open);
      if (open && rich()) {
        const num = $('.num', wrap);
        if (num && num.dataset.to !== '') countUp(num, +num.dataset.to, 300, num.textContent);
        $$('.ref-bar', wrap).forEach((b, i) => b.animate([{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], { duration: 320, delay: i * 40, easing: OUT, fill: 'backwards' }));
      }
      return;
    }
    const tog = e.target.closest('.ev-toggle');
    if (tog) {
      const open = tog.getAttribute('aria-expanded') !== 'true';
      tog.setAttribute('aria-expanded', open);
      tog.nextElementSibling.classList.toggle('open', open);
      return;
    }
    const chip = e.target.closest('.suggest .chip');
    if (chip) { if (!state.busy) submit(chip.dataset.q); return; }
    const btn = e.target.closest('[data-act]');
    if (!btn) return;
    const msg = btn.closest('.msg');
    if (btn.dataset.act === 'copy-dsl') return copy($('code', btn.parentElement).textContent);
    if (btn.dataset.act === 'copy') {
      return copy([$('.answer-text', msg).innerText, ...$$('.card code', msg).map(n => n.textContent)].join('\n').trim());
    }
    if (btn.dataset.act === 'retry' && !state.busy) {
      const chat = chats.find(c => c.id === state.active);
      if (chat && msg.dataset.q) ask(chat, msg.dataset.q, msg);
    }
  });
  function copy(text) {
    const done = ok => toast(ok ? t('copied') : t('copyFail'), ok ? 'check' : 'alert');
    try { navigator.clipboard.writeText(text).then(() => done(true), () => done(false)); } catch (e) { done(false); }
  }

  /* ---------------------------------------------------------------- popovers, sidebar, settings, toast */
  function closePops() { $$('.popover.open').forEach(p => p.classList.remove('open')); [el.plusBtn, el.modelBtn].forEach(b => b.setAttribute('aria-expanded', 'false')); }
  function togglePop(btn, pop) {
    const open = !pop.classList.contains('open');
    closePops();
    if (open) { pop.classList.add('open'); btn.setAttribute('aria-expanded', 'true'); }
  }
  el.plusBtn.addEventListener('click', () => togglePop(el.plusBtn, el.plusMenu));
  el.modelBtn.addEventListener('click', () => togglePop(el.modelBtn, el.modelMenu));
  [el.plusMenu, el.modelMenu].forEach(m => m.addEventListener('click', e => {
    const it = e.target.closest('.pop-item'); if (!it) return;
    closePops();
    if (it.dataset.action.startsWith('engine:')) {
      S.engine = it.dataset.action.slice(7); store.set('engine', S.engine); renderChrome();
      toast(t('engSwitched')('GuardTel · ' + S.engine), 'check'); return;
    }
    toast(it.dataset.action === 'soon' ? t('soonToast') : t('currentToast'), it.dataset.action === 'soon' ? 'sparkle' : 'check');
  }));
  document.addEventListener('click', e => { if (!e.target.closest('.pop-wrap')) closePops(); });

  function sidebar(open) {
    el.app.dataset.sidebar = open ? 'open' : 'closed';
    $('#sbOpen').setAttribute('aria-expanded', open);
  }
  $('#sbOpen').addEventListener('click', () => sidebar(true));
  $('#sbClose').addEventListener('click', () => sidebar(false));
  $('#scrim').addEventListener('click', () => sidebar(false));
  $('#sbNew').addEventListener('click', newChat);
  const mobile = () => innerWidth < 900;
  el.list.addEventListener('click', e => { const it = e.target.closest('.sb-item'); if (it) loadChat(it.dataset.id); });

  function newChat() {
    abort(); state.active = null; renderList();
    if (!el.main.classList.contains('is-empty')) exitChat();
    if (mobile()) sidebar(false);
    el.input.focus();
  }
  function loadChat(id) {
    if (state.active === id && !el.main.classList.contains('is-empty')) { if (mobile()) sidebar(false); return; }
    abort();
    const chat = chats.find(c => c.id === id); if (!chat) return;
    state.active = id; renderList();
    el.inner.innerHTML = '';
    const wasEmpty = el.main.classList.contains('is-empty');
    chat.msgs.forEach(m => { appendUser(m.q, false); const b = botShell(); b.dataset.q = m.q; if (m.resp) renderResponse(b, m.resp, null); });
    if (wasEmpty) { el.main.classList.remove('is-empty'); }
    if (rich()) el.inner.animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }], { duration: 360, easing: OUT });
    el.thread.scrollTop = el.thread.scrollHeight;
    if (mobile()) sidebar(false);
  }

  $('#openSettings').addEventListener('click', () => { el.modal.classList.add('open'); setTimeout(() => { const b = $('[data-close]', el.dialog); b && b.focus(); }, 50); });
  const closeModal = () => el.modal.classList.remove('open');
  el.modal.addEventListener('click', e => {
    if (e.target === el.modal || e.target.closest('[data-close]')) return closeModal();
    const s = e.target.closest('[data-set]');
    if (s) {
      S[s.dataset.set] = s.dataset.val; store.set(s.dataset.set, s.dataset.val);
      if (s.dataset.set === 'theme') applyTheme();
      if (s.dataset.set === 'variant') applyVariant();
      if (s.dataset.set === 'motion') applyMotion();
      if (s.dataset.set === 'lang') renderChrome(); else renderSettings();
      return;
    }
    const tg = e.target.closest('[data-toggle]');
    if (tg) { S.evOpen = !S.evOpen; store.set('evOpen', S.evOpen); renderSettings(); return; }
    if (e.target.closest('[data-soon]')) toast(t('soonToast'), 'sparkle');
  });

  let toastTimer;
  function toast(msg, ic) {
    el.toast.innerHTML = `${icon(ic || 'check', 'sm')}<span>${esc(msg)}</span>`;
    el.toast.classList.add('show');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => el.toast.classList.remove('show'), 1800);
  }

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      if ($('.popover.open')) return closePops();
      if (el.modal.classList.contains('open')) return closeModal();
      if (el.app.dataset.sidebar === 'open' && mobile()) return sidebar(false);
      if (state.busy) return abort();
    }
    if (e.key === '/' && !/^(TEXTAREA|INPUT)$/.test(document.activeElement.tagName)) { e.preventDefault(); el.input.focus(); }
  });

  /* ---------------------------------------------------------------- pointer layer (rich motion only) */
  const pointer = { x: -1e4, y: -1e4, active: false };
  let rafQueued = false;
  addEventListener('pointermove', e => { pointer.x = e.clientX; pointer.y = e.clientY; pointer.active = true; queue(); }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { pointer.active = false; queue(); });
  addEventListener('blur', () => { pointer.active = false; queue(); });
  function queue() { if (!rafQueued) { rafQueued = true; requestAnimationFrame(pointerFrame); } }
  function pointerFrame() {
    rafQueued = false;
    const on = rich() && pointer.active;
    const vh = innerHeight;
    $$('.spot').forEach(n => {
      const r = n.getBoundingClientRect();
      if (r.bottom < 0 || r.top > vh) return;
      const inside = on && pointer.x > r.left - 30 && pointer.x < r.right + 30 && pointer.y > r.top - 30 && pointer.y < r.bottom + 30;
      n.classList.toggle('lit', inside);
      if (inside) { n.style.setProperty('--mx', (pointer.x - r.left) + 'px'); n.style.setProperty('--my', (pointer.y - r.top) + 'px'); }
    });
  }

  /* ---------------------------------------------------------------- variant effects */
  const FX = {};
  let fxGen = 0;
  function applyVariant() {
    root.dataset.variant = S.variant;
    const link = $('#variantCss');
    if (link && link.getAttribute('href') !== S.variant + '.css') link.setAttribute('href', S.variant + '.css');
    setupFX();
  }
  function setupFX() {
    const gen = ++fxGen;
    el.bg.innerHTML = ''; FX.onMotion = null;
    if (S.variant !== 'glass') return;
    el.bg.innerHTML = '<div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div><div class="grain"></div>';
    const blobs = $$('.blob', el.bg);
    const K = [[70, 50], [-90, -60], [50, -80]];
    let cx = 0, cy = 0, running = false;
    const loop = () => {
      if (gen !== fxGen) return;
      const tx = pointer.active ? pointer.x / innerWidth - .5 : 0, ty = pointer.active ? pointer.y / innerHeight - .5 : 0;
      cx += (tx - cx) * .045; cy += (ty - cy) * .045;
      blobs.forEach((b, i) => { b.style.translate = `${(cx * K[i][0]).toFixed(1)}px ${(cy * K[i][1]).toFixed(1)}px`; });
      if (rich()) requestAnimationFrame(loop); else { running = false; blobs.forEach(b => { b.style.translate = '0px 0px'; }); }
    };
    FX.onMotion = () => { if (rich() && !running) { running = true; requestAnimationFrame(loop); } };
    FX.onMotion();
  }

  /* ---------------------------------------------------------------- server status */
  async function refreshStatus() {
    try { state.status = await (await fetch('/api/status', { cache: 'no-store' })).json(); }
    catch (e) { state.status = null; }
    renderChrome();
  }
  el.modelBtn.addEventListener('click', () => { if (el.modelMenu.classList.contains('open')) refreshStatus().then(() => el.modelMenu.classList.add('open')); });

  /* ---------------------------------------------------------------- boot */
  sysDark.addEventListener && sysDark.addEventListener('change', () => S.theme === 'system' && applyTheme());
  reduced.addEventListener && reduced.addEventListener('change', () => { applyMotion(); renderSettings(); });
  // URL shortcuts for reviewing states: ?theme=light|dark  ?motion=basic  ?chat=c-summary  ?ask=text  ?sidebar=1  ?settings=1
  const q = new URLSearchParams(location.search);
  if (q.get('variant')) S.variant = q.get('variant') === 'glass' ? 'glass' : 'flat';
  if (q.get('theme')) S.theme = q.get('theme');
  if (q.get('motion')) S.motion = q.get('motion');
  if (q.get('lang')) S.lang = q.get('lang');
  if (q.get('ev')) S.evOpen = q.get('ev') === '1';
  applyVariant();
  applyTheme();
  applyMotion();
  renderChrome();
  autosize();
  refreshStatus();
  if (!mobile()) el.input.focus();
  if (q.get('ask')) submit(q.get('ask'));
  if (q.get('sidebar') === '1') sidebar(true);
  if (q.get('settings') === '1') $('#openSettings').click();
  if (q.get('menu')) { const b = q.get('menu') === 'model' ? el.modelBtn : el.plusBtn; setTimeout(() => b.click(), 50); }
})();
