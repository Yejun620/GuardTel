'use strict';
const $ = id => document.getElementById(id);
const copy = {
  en: {
    eyebrow:'RETAINED EVIDENCE · HISTORICAL NETWORK QUERIES',heading:'Answer when the evidence is enough.',subtitle:'Ask about network flows after the query service loses access to the original records.',
    live:'Live demo',results:'Research results',question:'Ask a question',decision:'Follow the decision',examples:'Public demo questions',querylabel:'Query · editable',syntax:'COUNT or SUM(IN_BYTES), with up to three conditions. A flow is one recorded network connection summary.',ask:'Ask GuardTel →',
    model:'Generated tables',summary:'Statistical summary',abstain:'Withhold the answer',emptytitle:'A number needs a reason.',emptybody:'Choose a question and run the retained-only service.',why:'See the evidence',heuristic:'The gate score is a heuristic, not a probability of correctness.',
    boundarytitle:'Original records stay outside the serving worker.',boundarybody:'Each answer is computed from retained generated tables and summaries. The worker cannot read raw records, answer keys or evaluation reports.',
    finaltag:'COMPLETED FINAL EVALUATION',finalheading:'More answers, with fewer serious errors than the Gate alone.',finalscope:'144 questions · three fixed training seeds · mean of per-seed rates. These stored results do not enter the live decision.',
    comparison:'Fixed-policy comparison',method:'Method',coverage:'Answered',risk:'Serious errors among answers',errordef:'A serious error exceeds max(50% of the true answer, the fixed aggregate floor). The absolute floors are 10 flows for COUNT and 49,368.737 bytes for SUM.',
    followuptitle:'What did the followup experiments show?',limits:'What we can claim',claim:'Combining the Gate and retained summaries improves the measured coverage–error tradeoff over the Gate alone. The improvement comes from summary-supported questions; general questions retain the Gate’s behavior.',
    caution:'The final error rate is still 18.3%. The method does not guarantee a correct answer. Followup results are development evidence; the original final test is closed.',footer:'Non-private research prototype · no differential-privacy guarantee · no reproduction claim for PrvTel paper results.',
    ready:'● Retained service ready',unavailable:'● Live service unavailable',loading:'Checking retained evidence…',error:'Could not run this query',withheld:'Answer withheld',estimated:'Estimated',flows:'flows',bytes:'bytes',
    support:'Matching generated rows',disagreement:'Disagreement between training seeds',score:'Gate score / threshold',supported:'Summary supports this query',precise:'Summary noise check passed',yes:'Yes',no:'No',
    answerReason:'The fixed Gate accepted the estimate from the generated tables.',summaryReason:'The retained summary supports the question and passed its noise check.',abstainReason:'The available evidence does not support an accepted answer.',conflictReason:'The model and summary disagree. The summary also failed its noise check, so the answer is withheld.',
    answer_all:'Answer every query',g2:'Gate only',summary_only:'Summary only',hybrid:'Gate + summary',riskcard:'Serious-error rate',coveragecard:'Questions answered',gaincard:'Coverage gain over Gate',gainnote:'percentage points',risknote:'Among answers, averaged over three seeds',coveragenote:'Final benchmark, 144 questions per seed',
    seeds:'New training seeds',seedsbody:'Six seeds combined: {c}% answered, {r}% serious errors. The effect survives more training initializations.',data:'Disjoint 100k sample',databody:'{c}% answered, {r}% serious errors. Different records from the same dataset; not an external-data test.',codec:'Log + standard codec',codecbody:'{c}% answered, {r}% serious errors. Better codec reconstruction did not improve query reliability. Kept the original method.',dev:'DEVELOPMENT ONLY',notadopted:'NOT ADOPTED',observed:'CPU response',noNumber:'No numeric answer is released.'
  },
  ko: {
    eyebrow:'보관한 근거 · 과거 네트워크 통계 질의',heading:'근거가 충분할 때 답합니다.',subtitle:'질의 서비스가 원본 기록에 접근할 수 없는 상황에서 네트워크 통계를 묻습니다.',
    live:'라이브 데모',results:'연구 결과',question:'질문하기',decision:'답변 결정 확인',examples:'공개 개발 질의 예시',querylabel:'질의 · 직접 수정 가능',syntax:'COUNT 또는 SUM(IN_BYTES), 조건은 최대 3개입니다. 흐름 하나는 네트워크 연결을 요약한 기록입니다.',ask:'GuardTel에 질문하기 →',
    model:'생성 표본',summary:'요약 통계',abstain:'응답 보류',emptytitle:'숫자에는 근거가 필요합니다.',emptybody:'질문을 선택하고 보관한 근거로 답변을 계산해 보세요.',why:'판단 근거 보기',heuristic:'Gate 점수는 판단 신호이며 정답 확률을 뜻하지 않습니다.',
    boundarytitle:'응답 프로세스는 원본 기록을 읽지 않습니다.',boundarybody:'보관한 생성 표본과 요약 통계로 답변을 계산합니다. 원본 기록·정답·평가 보고서 읽기는 차단됩니다.',
    finaltag:'완료된 최종 평가',finalheading:'Gate만 사용할 때보다 더 많이 답하고 심각한 오류는 줄였습니다.',finalscope:'질의 144개 · 고정 학습 seed 3개 · seed별 비율의 평균입니다. 이 저장된 평가 결과는 실시간 판단에 들어가지 않습니다.',
    comparison:'고정된 정책 비교',method:'방법',coverage:'응답률',risk:'응답 중 심각한 오류율',errordef:'심각한 오류는 max(정답 절댓값의 50%, 고정 절대 기준)를 초과한 경우입니다. 절대 기준은 COUNT 10개, SUM 49,368.737바이트입니다.',
    followuptitle:'추가 실험에서 무엇을 확인했나요?',limits:'현재 주장할 수 있는 범위',claim:'Gate와 요약 통계를 결합해 Gate 단독 대비 응답률과 오류율을 개선했습니다. 개선은 요약이 지원하는 질의에서 나왔으며, 일반 질의는 기존 Gate와 같은 동작을 유지합니다.',
    caution:'최종 오류율은 여전히 18.3%입니다. 정답을 보장하는 방법은 아닙니다. 후속 실험은 개발 결과이며 기존 최종 평가를 대체하지 않습니다.',footer:'비사설 연구용 프로토타입 · 차등 프라이버시 보장 없음 · PrvTel 논문 수치 재현 주장 없음',
    ready:'● 응답 서비스 준비됨',unavailable:'● 응답 서비스 연결 안 됨',loading:'보관한 근거를 확인하고 있습니다…',error:'질의를 실행하지 못했습니다',withheld:'응답을 보류했습니다',estimated:'추정값',flows:'개 흐름',bytes:'바이트',
    support:'조건에 맞는 생성 표본 수',disagreement:'학습 seed 간 불일치',score:'Gate 점수 / 기준값',supported:'요약 통계의 질의 지원 여부',precise:'요약 노이즈 검사 통과',yes:'예',no:'아니요',
    answerReason:'고정된 Gate가 생성 표본의 추정값을 승인했습니다.',summaryReason:'요약 통계가 이 질의를 지원하고 노이즈 검사를 통과했습니다.',abstainReason:'현재 근거로는 승인할 수 있는 답변이 없습니다.',conflictReason:'모델과 요약의 차이가 크고 요약의 노이즈 검사도 통과하지 못해 응답을 보류합니다.',
    answer_all:'모든 질의에 답변',g2:'Gate만 사용',summary_only:'요약 통계만 사용',hybrid:'Gate + 요약 통계',riskcard:'심각한 오류율',coveragecard:'질의 응답률',gaincard:'Gate 대비 응답률 증가',gainnote:'퍼센트포인트',risknote:'응답 중 오류율, 세 seed 평균',coveragenote:'최종 질의 144개, seed별 평가',
    seeds:'새 학습 seed 추가',seedsbody:'전체 6개 seed 평균: 응답률 {c}%, 오류율 {r}%. 학습 초기값을 늘려도 개선 경향이 유지됐습니다.',data:'별도의 10만 건 표본',databody:'응답률 {c}%, 오류율 {r}%. 같은 데이터셋의 다른 기록이며 외부 데이터셋 검증은 아닙니다.',codec:'로그 + 표준화 변환',codecbody:'응답률 {c}%, 오류율 {r}%. 변환 복원 개선이 질의 신뢰성 개선으로 이어지지 않아 기존 방법을 유지했습니다.',dev:'개발 결과',notadopted:'채택하지 않음',observed:'CPU 응답 시간',noNumber:'숫자 답변을 제공하지 않습니다.'
  }
};
const parameters = new URLSearchParams(location.search);
let lang = (parameters.get('lang') || localStorage.getItem('guardtel-language')) === 'ko' ? 'ko' : 'en';
let questions = [], evidence = null, record = null, available = false;
const t = key => copy[lang][key] || key;
const pct = x => (100*x).toFixed(1);
const num = x => Number(x).toLocaleString(lang === 'ko' ? 'ko-KR' : 'en-US', {maximumFractionDigits:1});
function element(tag, text, cls) { const el=document.createElement(tag); if(text!==undefined)el.textContent=text; if(cls)el.className=cls; return el; }
function language() {
  document.documentElement.lang=lang;
  document.querySelectorAll('[data-i18n]').forEach(el=>el.textContent=t(el.dataset.i18n));
  $('language').textContent=lang==='en'?'한국어':'English';
  $('connection').textContent=t(available?'ready':'unavailable');
  const selected=$('examples').selectedIndex;
  $('examples').replaceChildren(...questions.map((q,i)=>{const op=element('option',q[lang]);op.value=i;return op;}));
  if(selected>=0)$('examples').selectedIndex=selected;
  if(record)renderAnswer();
  if(evidence)renderEvidence();
}
function renderAnswer() {
  const r=record;
  for(const d of ['ANSWER','SUMMARY','ABSTAIN'])$('route'+d).classList.toggle('selected',d===r.decision);
  const box=element('div',undefined,'result '+r.decision);
  box.append(element('div',r.decision,'badge'));
  if(r.decision==='ABSTAIN') {
    box.append(element('div',t('withheld'),'answerValue withheld'),element('div',t('noNumber'),'unit'));
  } else {
    box.append(element('div','≈ '+num(r.estimate),'answerValue'),element('div',t('estimated')+' · '+t(r.query.aggregate.function==='count'?'flows':'bytes'),'unit'));
  }
  const reason=r.decision==='ANSWER'?'answerReason':r.decision==='SUMMARY'?'summaryReason':r.summary_conflict?'conflictReason':'abstainReason';
  box.append(element('p',t(reason),'reason'),element('p',`${t('observed')}: ${num(r.elapsed_ms)} ms`,'timing'));
  $('answer').replaceChildren(box);$('details').hidden=false;
  const signalRows=[['support',num(r.signals.support)],['disagreement',num(r.signals.seed_disagreement)],['score',num(r.g2_score)+' / '+num(r.g2_threshold)],['supported',t(r.summary_supported?'yes':'no')],['precise',t(r.summary_precise?'yes':'no')]];
  $('signals').replaceChildren(...signalRows.flatMap(([key,val])=>[element('dt',t(key)),element('dd',val)]));
}
function renderEvidence() {
  const m=evidence.final.metrics,h=m.hybrid;
  const cards=[['coveragecard',pct(h.coverage)+'%','coveragenote'],['riskcard',pct(h.serious_rate_among_answers)+'%','risknote'],['gaincard','+'+pct(h.coverage-m.g2.coverage),'gainnote']];
  $('metricCards').replaceChildren(...cards.map(([label,value,note])=>{const el=element('div',undefined,'metric');el.append(element('small',t(label)),element('strong',value),element('p',t(note)));return el;}));
  $('comparisonRows').replaceChildren(...['answer_all','g2','summary_only','hybrid'].map(p=>{
    const tr=element('tr',undefined,p==='hybrid'?'featured':'');
    const cov=element('td',pct(m[p].coverage)+'%');const bar=element('div',undefined,'bar');const fill=element('span');fill.style.width=pct(m[p].coverage)+'%';bar.append(fill);cov.append(bar);
    tr.append(element('td',t(p)),cov,element('td',pct(m[p].serious_rate_among_answers)+'%'));return tr;
  }));
  $('followupCards').replaceChildren(...evidence.followups.map((f,i)=>{
    const el=element('article',undefined,'experiment'),key=['seeds','data','codec'][i],m=i===0?f.combined_six_seed:f.metrics.hybrid;
    const body=t(key+'body').replace('{c}',pct(m.coverage)).replace('{r}',pct(m.serious_rate_among_answers));
    el.append(element('span',t(i===2?'notadopted':'dev'),'tag'),element('h4',t(key)),element('p',body));return el;
  }));
}
$('language').onclick=()=>{lang=lang==='en'?'ko':'en';localStorage.setItem('guardtel-language',lang);language();};
$('examples').onchange=()=>{$('query').value=questions[Number($('examples').value)].text;};
for(const [tab,view] of [['liveTab','liveView'],['resultsTab','resultsView']])$(tab).onclick=()=>{
  $('liveView').hidden=view!=='liveView';$('resultsView').hidden=view!=='resultsView';
  $('liveTab').classList.toggle('active',tab==='liveTab');$('resultsTab').classList.toggle('active',tab==='resultsTab');
};
$('queryForm').onsubmit=async event=>{
  event.preventDefault();$('ask').disabled=true;$('ask').textContent=t('loading');$('queryError').hidden=true;
  try {
    const response=await fetch('/api/query',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:$('query').value})});
    const value=await response.json();if(!response.ok)throw new Error(value.error||t('error'));
    record=value.record;renderAnswer();
  } catch(error) {$('queryError').textContent=error.message;$('queryError').hidden=false;}
  finally {$('ask').disabled=!available;$('ask').textContent=t('ask');}
};
async function start() {
  try {
    const embedded=$('bootstrap');
    const values=embedded?JSON.parse(embedded.textContent):await Promise.all(['/api/status','/api/questions','/api/evidence'].map(async path=>{const response=await fetch(path);if(!response.ok)throw new Error('Could not load demo');return response.json();}));
    available=values[0].available;questions=values[1].questions;evidence=values[2];
    $('connection').classList.toggle('ready',available);language();$('query').value=questions[0].text;$('ask').disabled=!available;
    if(parameters.get('view')==='results')$('resultsTab').click();
    if(!available){$('queryError').textContent=values[0].reason||t('unavailable');$('queryError').hidden=false;}
  }catch(error){$('queryError').textContent=error.message;$('queryError').hidden=false;$('ask').disabled=true;}
}
language();start();
