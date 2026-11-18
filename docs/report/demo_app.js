/* Standalone presentation logic. Live requests only target the same-origin,
   loopback demo wrapper; historical results never trigger model evaluation. */
(()=>{
'use strict';
const $=id=>document.getElementById(id);
const DATA=JSON.parse($('demo-data').textContent);
const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=(x,d=1)=>Number(x).toLocaleString('en-US',{maximumFractionDigits:d});
const range=(a,d=2)=>`${Math.min(...a).toFixed(d)}–${Math.max(...a).toFixed(d)}`;
const source=(id,label='Study evidence')=>`<a href="https://github.com/Yejun620/GuardTel/blob/${DATA.source_commit}/docs/studies/${id}/README.md" target="_blank" rel="noopener">${esc(label)} ↗</a>`;
const views=['overview','live','simulation','evidence','geometry'];
const titles=['Overview','Live archive query','Why decline?','Measured findings','A better numerical point'];
let currentView='overview';
function activate(id,focus=false){
 if(!views.includes(id))return;
 currentView=id;
 views.forEach(v=>{const selected=v===id;$(v).hidden=!selected;$('nav-'+v).setAttribute('aria-selected',String(selected));$('nav-'+v).tabIndex=selected?0:-1;});
 $('view-breadcrumb').textContent='Research demonstrator / '+titles[views.indexOf(id)];
 $('presentation-view').value=id;
 if(focus)$('nav-'+id).focus();
 window.scrollTo({top:0,behavior:'instant'});
}
views.forEach((id,i)=>{
 $('nav-'+id).addEventListener('click',()=>activate(id));
 $('nav-'+id).addEventListener('keydown',e=>{
  if(['ArrowRight','ArrowDown','ArrowLeft','ArrowUp','Home','End'].includes(e.key)){
   e.preventDefault();const n=e.key==='Home'?0:e.key==='End'?4:(i+(['ArrowRight','ArrowDown'].includes(e.key)?1:4))%5;activate(views[n],true);
  }
 });
});
document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>activate(b.dataset.view)));
$('presenter-toggle').addEventListener('click',()=>{const on=document.body.classList.toggle('presenter');$('presenter-toggle').setAttribute('aria-pressed',String(on));$('presenter-toggle').textContent=on?'Exit present':'Present';});
$('presentation-view').addEventListener('change',()=>activate($('presentation-view').value));

// Conditional point geometry, matching the frozen exact rule on these toy inputs.
// Truth is deliberately not a function argument.
function selectPoint(interval,defined=true,domain=1000){
 if(!interval)return {accepted:false,reason:'The needed field was not retained.'};
 if(!defined)return {accepted:false,reason:'We cannot establish that the group is nonempty, so its average may not exist.'};
 const [l,u]=interval;
 if(!Number.isFinite(l)||!Number.isFinite(u)||l<0||u<l||u>domain)return {accepted:false,reason:'The supplied interval is inconsistent with the public domain.'};
 const a=Math.max(0,u-.5*Math.max(u,1)),b=Math.min(domain,l+.5*Math.max(l,1));
 if(a>b)return {accepted:false,a,b,reason:'No single answer meets the tolerance for every possible truth in this range.'};
 const midpoint=(l+u)/2;
 return {accepted:true,point:Math.min(Math.max(midpoint,a),b),old:(a+b)/2,a,b,midpoint};
}
window.guardtelMini={selectPoint};

const scenarios={
 supported:{estimate:126,interval:[110,140],truth:120,unit:'connections',defined:true,context:'A supplied range puts the connection count between 110 and 140. The illustrative generator suggests 126.'},
 uncertain:{estimate:55,interval:[20,100],truth:20,unit:'connections',defined:true,context:'The count could be anywhere from 20 to 100. The illustrative generator still gives a plausible number: 55.'},
 missing:{estimate:80,interval:null,truth:50,unit:'connections',defined:true,context:'Source port was not saved in this invented summary. Its information cannot check this question, even if a generator supplies a number.'},
 undefined:{estimate:12,interval:[8,16],truth:null,unit:'seconds',defined:false,context:'The group may be empty. An interval for a hypothetical average does not establish that the average exists.'}
};
let scenario='supported',lastScenario=null;
function chooseScenario(key){
 scenario=key;lastScenario=null;
 document.querySelectorAll('[data-scenario]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.scenario===key)));
 $('scenario-context').textContent=scenarios[key].context;
 $('scenario-decision').textContent='Ready to run';$('scenario-decision').className='decision wait';$('scenario-response-card').className='card response-card';
 $('scenario-response').innerHTML='<p class="muted">Run this invented example to see whether the conditional rule can answer.</p>';
 $('scenario-reference').hidden=true;$('scenario-reference').textContent='';$('scenario-reveal').disabled=true;
}
document.querySelectorAll('[data-scenario]').forEach(b=>b.addEventListener('click',()=>chooseScenario(b.dataset.scenario)));
$('scenario-run').addEventListener('click',()=>{
 const e=scenarios[scenario],d=selectPoint(e.interval,e.defined);lastScenario={example:e,decision:d};
 $('scenario-decision').textContent=d.accepted?'Answer':'Decline';$('scenario-decision').className='decision'+(d.accepted?'':' decline');
 $('scenario-response-card').className='card response-card'+(d.accepted?'':' declined');
 $('scenario-response').innerHTML=d.accepted?
  `<div class="decision-value">${fmt(d.point)} <span>${e.unit}</span></div><p class="reason">A single answer works for every possible truth in the supplied range.</p><div class="micro-grid"><div><small>Possible truths</small><b>${fmt(e.interval[0])}–${fmt(e.interval[1])}</b></div><div><small>Allowed answers</small><b>${fmt(d.a)}–${fmt(d.b)}</b></div></div><p class="small">Illustrative generator estimate: ${e.estimate}. The displayed point is chosen by the numerical rule, not produced by model inference.</p>`:
  `<p class="reason">${esc(d.reason)}</p><div class="separator"><p>Illustrative generator estimate: <strong>${e.estimate} ${e.unit}</strong>.</p><p class="muted">The guarded response supplies no number.</p></div>`;
 $('scenario-reveal').disabled=false;$('scenario-reference').hidden=true;
});
$('scenario-reveal').addEventListener('click',()=>{
 if(!lastScenario)return;
 const {example:e,decision:d}=lastScenario;
 const err=e.truth===null?'Undefined':fmt(100*Math.abs(e.estimate-e.truth)/Math.max(e.truth,1))+'%';
 $('scenario-reference').innerHTML=`<p><strong>Invented reference: ${e.truth===null?'undefined (empty group)':fmt(e.truth)+' '+e.unit}</strong></p><p>Illustrative generator error: ${err}.</p>`+(d.accepted?`<p>Guarded-answer error: ${fmt(100*Math.abs(d.point-e.truth)/Math.max(e.truth,1))}%.</p>`:'<p>The guarded response declined; no numerical answer was supplied.</p>')+'<p class="small">This is invented data, not an experimental accuracy score.</p>';
 $('scenario-reference').hidden=false;
});

// Historical evidence. Only counters already present in committed aggregate JSON.
function counters(name,m){
 const n=m.total_queries??m.total,answers=m.answered,bad=m.serious_answered??m.serious;
 return {name,n,answers,bad,good:answers-bad};
}
function stacked(rows){
 return rows.map(r=>`<div class="bar-row"><span class="bar-name">${esc(r.name)}</span><div class="track" role="img" aria-label="${esc(r.name)}: ${r.good} within tolerance, ${r.bad} serious errors, ${r.n-r.answers} declined or undefined, of ${r.n} questions"><div class="bar" style="width:${100*r.good/r.n}%"></div><div class="bar bad" style="width:${100*r.bad/r.n}%"></div></div><b>${r.answers}/${r.n}</b></div>`).join('')+`<div class="axis"><span>0</span><span>${rows[0].n/2}</span><span>${rows[0].n} questions</span></div><div class="legend"><span><i class="dot"></i>Within tolerance</span><span><i class="dot bad"></i>Serious error</span><span><i class="dot abstain"></i>Declined / undefined</span></div>`;
}
function metricTable(rows){return `<div class="table-wrap"><table><thead><tr><th>Method</th><th>Answers</th><th>Within tolerance</th><th>Serious errors</th><th>Error / answered</th></tr></thead><tbody>${rows.map(r=>`<tr><th scope="row">${esc(r.name)}</th><td>${r.answers}/${r.n}</td><td>${r.good}</td><td>${r.bad}</td><td>${r.answers?fmt(100*r.bad/r.answers)+'%':'Undefined'}</td></tr>`).join('')}</tbody></table></div>`;}
function renderEvidence(){
 const study=$('evidence-study').value,aggregate=$('evidence-aggregate').value;
 $('aggregate-field').hidden=study!=='fallback';
 let content='';
 if(study==='calibration'){
  const c=DATA.cutoff,rows=[counters('Original cutoff',c.old_cutoff),counters('New cutoff',c.new_cutoff),counters('Answer all defined',c.answer_all)];
  content=`<div class="grid2"><div class="card"><div class="card-top"><h3>Same 180 average-value questions</h3><span class="pill saved">Real records</span></div><p class="chart-label">Stacked bars share a zero-based 180-question scale.</p>${stacked(rows)}</div><div class="card"><p class="metric">+37</p><p class="metric-description">More within-tolerance answers: 17 → 54, with zero observed serious errors under both cutoffs.</p><p class="separator">The calibrated cutoff keeps every old answer. The model, ranking and numerical estimates are unchanged.</p><p class="small" style="margin-top:13px">Answer-all supplies 79 defined estimates, including 18 serious errors. This is a new query mix on the same inspected archive, not an independent-network test.</p></div></div>${metricTable(rows)}<p class="evidence-footer">${source('07_mean_cutoff_transfer','Study 07: separate cutoff calibration')} · There are 79 defined synthetic estimates; displayed coverage uses all 180 questions.</p>`;
 }else if(study==='fallback'){
  const keys=[['Generator, all defined','answer_all'],['Summary alone','summary_only'],['Simple + summary','simple_summary_fallback'],['Learned + summary','learned_summary_fallback']];
  const rows=keys.map(([name,key])=>counters(name,aggregate==='all'?DATA.fallback[key]:DATA.fallback[key].strata[aggregate]));
  const small=DATA.storage.simple_summary_fallback.retained_bytes,large=DATA.storage.learned_summary_fallback.retained_bytes;
  content=`<div class="grid2"><div class="card"><div class="card-top"><h3>${aggregate==='all'?'All declared questions':esc({count:'Counting questions',sum:'Total-byte questions',mean:'Average-duration questions'}[aggregate])}</h3><span class="pill saved">Real records</span></div>${stacked(rows)}</div><div class="card"><p class="metric">${fmt(100*(1-small/large))}% less</p><p class="metric-description">Declared component storage for simple fallback.</p><div class="bar-row"><span>Learned + summary</span><div class="track"><div class="bar old" style="width:${100*large/1500000}%"></div></div><b>${fmt(large/1000000,3)} MB</b></div><div class="bar-row"><span>Simple + summary</span><div class="track"><div class="bar" style="width:${100*small/1500000}%"></div></div><b>${fmt(small/1000000,3)} MB</b></div><p class="small">Storage scale: 0–1.5 MB. Exact bytes: ${fmt(small,0)} versus ${fmt(large,0)}. Shared software/runtime excluded.</p><p class="separator">Overall workload: simple has 215 within-tolerance answers and four errors; learned has 217 and three. A measured cost/quality tradeoff, not statistical equivalence.</p></div></div>${metricTable(rows)}<p class="evidence-footer">${source('12_simple_gate_and_evidence','Study 12: simple versus learned fallback')} · Nonprivate artifacts. Exact-summary answers partly lower the overall error rate. Storage and “overall workload” statements do not change with the aggregate filter.</p>`;
 }else{
  const rows=DATA.precision;
  const pairs=rows.map(r=>{const rest=r.reduction.map(x=>100-x),lo=Math.min(...rest),hi=Math.max(...rest);return `<div class="precision-row"><h3>${esc(r.label)}</h3><div class="precision-pair"><span>Earlier rule</span><div class="track"><div class="bar old" style="width:100%"></div></div><b>100</b></div><div class="precision-pair"><span>Projected</span><div class="track"><div class="bar" style="width:${(lo+hi)/2}%"></div></div><b>${lo.toFixed(1)}–${hi.toFixed(1)}</b></div></div>`;}).join('');
  content=`<div class="grid2"><div class="card"><div class="card-top"><h3>Matched average absolute error</h3><span class="pill toy">Invented records</span></div><p class="chart-label">Earlier error = 100 in each trial. Lower is better.</p>${pairs}<p class="small">Bars show the center of each range. Labels span five full-summary trials, not confidence intervals.</p></div><div class="card"><p class="metric">98.3–98.6%</p><p class="metric-description">Lower matched error for totals. Average-duration error fell 81.4–83.6%.</p><p class="separator">Same 28 answered cases per target in each trial. Both targets passed the preset conditions in all five trials, with zero observed serious errors.</p><p class="small" style="margin-top:13px">The earlier adaptive calculation has a known weakness. Cases share statistics and noise. Real-data totals/averages validation remains pending.</p></div></div><div class="table-wrap"><table><thead><tr><th>Matched error / unit</th><th>Earlier</th><th>Projected</th><th>Reduction</th></tr></thead><tbody>${rows.map(r=>`<tr><th>${esc(r.label)}<small>${esc(r.unit)}</small></th><td>${range(r.before)}</td><td>${range(r.after)}</td><td>${range(r.reduction,1)}%</td></tr>`).join('')}</tbody></table></div><p class="evidence-footer">${source('25_integer_noise_utility','Study 25: actual integer-noise utility')} · Ranges are minima/maxima across replicates. Improved mean-duration errors still correspond to roughly 6–7 minutes on this large-cap invented mix.</p>`;
 }
 $('evidence-content').innerHTML=content;
}
$('evidence-study').addEventListener('change',renderEvidence);$('evidence-aggregate').addEventListener('change',renderEvidence);

// Interactive geometry. The displayed truth only enters the error calculation.
function geometryPlot(l,u,d,truth){
 const xmin=Math.min(l,d.accepted?d.old:l),xmax=u;
 const x=v=>45+(v-xmin)/(xmax-xmin)*650;
 const marker=(v,color,label,level,dashed=false)=>`<line x1="${x(v)}" x2="${x(v)}" y1="${level}" y2="82" stroke="${color}" stroke-width="3" ${dashed?'stroke-dasharray="4 4"':''}/><circle cx="${x(v)}" cy="82" r="5" fill="${color}"/><text x="${x(v)}" y="${level-9}" fill="${color}" font-size="16" font-weight="650" text-anchor="middle">${esc(label)}</text>`;
 const allowed=d.accepted?`<line x1="${x(Math.max(xmin,d.a))}" x2="${x(Math.min(xmax,d.b))}" y1="82" y2="82" stroke="#92bea2" stroke-width="13"/>`:'';
 const midpoint=d.accepted&&d.point!==d.midpoint?marker(d.midpoint,'#7d659d','Midpoint '+fmt(d.midpoint),29,true):'';
 return `<svg viewBox="0 0 740 155" role="img" aria-label="Invented true range ${l} to ${u}; true value ${truth}; ${d.accepted?'earlier point '+d.old+', projected point '+d.point:'both rules decline'}" xmlns="http://www.w3.org/2000/svg"><line x1="45" x2="695" y1="82" y2="82" stroke="#d6e3da" stroke-width="13"/>${allowed}${d.accepted?marker(d.old,'#82999f','Earlier '+fmt(d.old),33)+marker(d.point,'#087765','Projected '+fmt(d.point),130):''}${midpoint}${marker(truth,'#b37c32','Truth '+fmt(truth),58)}<text x="45" y="108" font-size="12" fill="#5c7076">${fmt(xmin)}</text><text x="695" y="108" text-anchor="end" font-size="12" fill="#5c7076">${fmt(xmax)}</text></svg>`;
}
function renderGeometry(){
 const l=100,u=Number($('geometry-upper').value);$('geometry-truth').max=String(u);
 if(Number($('geometry-truth').value)>u)$('geometry-truth').value=String(u);
 const truth=Number($('geometry-truth').value),d=selectPoint([l,u]);
 $('upper-value').textContent=fmt(u);$('truth-value').textContent=fmt(truth);$('geometry-range').textContent=`${l}–${u}`;
 $('geometry-allowed').textContent=d.accepted?`${fmt(d.a)}–${fmt(d.b)}`:'Empty set';
 $('geometry-plot').innerHTML=geometryPlot(l,u,d,truth);
 $('projection-note').hidden=!(d.accepted&&d.point!==d.midpoint);
 $('projection-note').textContent=d.accepted&&d.point!==d.midpoint?`The dashed purple point is the interval midpoint (${fmt(d.midpoint)}). It lies outside the allowed answers, so it is projected to ${fmt(d.point)}.`:'';
 if(d.accepted){
  const a=Math.abs(d.old-truth),b=Math.abs(d.point-truth),worstOld=Math.max(Math.abs(d.old-l),Math.abs(d.old-u)),worstNew=Math.max(Math.abs(d.point-l),Math.abs(d.point-u));
  $('geometry-status').textContent='Both rules can answer';$('geometry-status').className='geometry-status';
  $('geometry-table').innerHTML=`<div class="table-wrap"><table><thead><tr><th>Invented units</th><th>Earlier adaptive</th><th>Projected midpoint</th></tr></thead><tbody><tr><th>Selected answer</th><td>${fmt(d.old)}</td><td>${fmt(d.point)}</td></tr><tr><th>Error at this truth</th><td>${fmt(a)}</td><td>${fmt(b)}</td></tr><tr><th>Largest error over interval</th><td>${fmt(worstOld)}</td><td>${fmt(worstNew)}</td></tr></tbody></table></div>`;
  $('geometry-conclusion').textContent=b<a?'The projected point is closer to this truth and has no larger worst-case error.':b>a?'The earlier point is closer to this truth. The projected rule improves worst-case error, not every individual answer.':'Both points have the same error at this truth.';
  $('geometry-conclusion').className='comparison-result'+(b>a?' worse':'');
 }else{
  $('geometry-status').textContent='Both rules must decline';$('geometry-status').className='geometry-status decline';
  $('geometry-table').innerHTML='<p class="muted">No numerical point meets the stated tolerance for every possible truth in this range.</p>';
  $('geometry-conclusion').textContent='A better calculation cannot replace missing information. A narrower valid range or more relevant retained information would be needed.';
  $('geometry-conclusion').className='comparison-result worse';
 }
}
function preset(key){
 const p={narrow:[120,120],counter:[120,105],projected:[280,260],wide:[340,120]}[key];
 $('geometry-upper').value=String(p[0]);$('geometry-truth').max=String(p[0]);$('geometry-truth').value=String(p[1]);renderGeometry();
}
document.querySelectorAll('[data-preset]').forEach(b=>b.addEventListener('click',()=>preset(b.dataset.preset)));
$('geometry-upper').addEventListener('input',renderGeometry);$('geometry-truth').addEventListener('input',renderGeometry);

// Optional real inference, with no fallback that could look like a live answer.
let liveAvailable=false,catalogue=[],liveBusy=false,liveSequence=0;
async function request(path,options={},timeout=8000){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
 try{
  const response=await fetch(path,{...options,cache:'no-store',signal:controller.signal});
  const body=await response.json();if(!response.ok)throw new Error(body.error||'The local API returned an error.');return body;
 }finally{clearTimeout(timer);}
}
function offline(reason){
 liveAvailable=false;$('connection-state').textContent='Offline tools ready';$('connection-state').className='state';
 $('live-unavailable').hidden=false;$('live-offline-reason').textContent=reason;
 $('live-run').disabled=true;$('live-query').disabled=true;$('catalogue-count').textContent='No live API';
}
function selectedQuery(){return catalogue.find(q=>q.id===$('live-query').value);}
function clearLiveResult(){
 $('live-decision').textContent='Ready to run';$('live-decision').className='decision wait';$('live-response-card').className='card response-card';
 $('live-response').innerHTML='<p class="muted">The frozen API will decide after model inference. No true answer or accuracy score is returned.</p>';
 $('live-technical').hidden=true;
}
function updateLiveQuestion(){
 const query=selectedQuery();
 $('live-question-label').textContent=query?query.label:'No approved question matches this filter.';
 $('live-spec').textContent=query?JSON.stringify(query.query,null,2):'No query selected.';
 $('live-run').disabled=!liveAvailable||!query||liveBusy;
 if(!liveBusy)clearLiveResult();
}
function filterCatalogue(){
 const fn=$('live-function').value,search=$('live-search').value.trim().toLowerCase(),previous=$('live-query').value;
 const rows=catalogue.filter(q=>q.function===fn&&(!search||(q.label+' '+q.id).toLowerCase().includes(search)));
 $('live-query').innerHTML=rows.length?rows.map(q=>`<option value="${esc(q.id)}">${esc(q.id+' · '+q.label)}</option>`).join(''):'<option value="">No approved questions match</option>';
 if(rows.some(q=>q.id===previous))$('live-query').value=previous;
 $('live-query').disabled=!liveAvailable||liveBusy||!rows.length;
 $('catalogue-count').textContent=`${rows.length} shown / ${catalogue.length} approved`;
 updateLiveQuestion();
}
async function connect(){
 if(liveBusy)return;
 $('live-reconnect').disabled=true;
 if(!['http:','https:'].includes(location.protocol)){offline('This standalone file is in offline mode. Start the local demo launcher to enable genuine model inference.');$('live-reconnect').disabled=false;return;}
 try{
  const status=await request('/api/status');
  if(!status.available){offline(status.reason||'The local frozen API is not running.');return;}
  const payload=await request('/api/catalogue');
  if(!Array.isArray(payload.queries)||!payload.queries.length)throw new Error('No approved development catalogue was returned.');
  catalogue=payload.queries;liveAvailable=true;$('live-unavailable').hidden=true;
  $('connection-state').textContent=status.health.model_loaded?'CPU model loaded':'Live API connected';$('connection-state').className='state online';
  filterCatalogue();
 }catch(error){offline('Cannot reach the local demo API. Open this file offline, or start the local launcher and use its localhost URL.');}
 finally{$('live-reconnect').disabled=false;}
}
$('live-reconnect').addEventListener('click',connect);
$('live-function').addEventListener('change',filterCatalogue);$('live-search').addEventListener('input',filterCatalogue);$('live-query').addEventListener('change',updateLiveQuestion);
const reasons={accepted:'The fixed consensus rule accepted this estimate.',sampling_uncertainty:'Variation across the sampled synthetic estimates exceeds the frozen rule’s threshold.',undefined_estimate:'The model samples do not supply a defined estimate for this question.',synthetic_support:'The fixed rule found insufficient synthetic support.',undefined_sampling_uncertainty:'Sampling uncertainty could not be calculated for this estimate.',saved_output_support_disagreement:'The primary and saved synthetic outputs disagree about whether this group exists.'};
async function runLive(){
 const q=selectedQuery();if(!q||!liveAvailable||liveBusy)return;
 liveBusy=true;const sequence=++liveSequence;
 ['live-run','live-query','live-function','live-search','live-reconnect'].forEach(id=>$(id).disabled=true);
 $('live-decision').textContent='Running the frozen model';$('live-decision').className='decision wait';
 $('live-technical').hidden=true;$('live-response-card').className='card response-card';
 const started=performance.now();
 const pending=()=>{$('live-response').innerHTML=`<p><span class="busy-dot"></span>Waiting for the actual API response · ${((performance.now()-started)/1000).toFixed(1)} s</p><p class="small" style="margin-top:16px">First use can load the model and generate the fixed synthetic batches. No simulated answer will be substituted.</p>`;};
 pending();const timer=setInterval(pending,200);
 $('live-response-card').scrollIntoView({block:'center',behavior:'smooth'});
 try{
  const data=await request('/api/query',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query_id:q.id})},130000);
  if(sequence!==liveSequence)return;
  clearInterval(timer);
  const r=data.response;
  if(data.mode!=='live_frozen_development_api'||data.scored!==false||r.scope!=='development_only'||r.privacy_guarantee_claimed!==false||!['answer','abstain'].includes(r.decision))throw new Error('The server returned an unexpected response scope.');
  if(r.query_id!==q.id||(r.decision==='answer'&&(typeof r.estimate!=='number'||!Number.isFinite(r.estimate))))throw new Error('The server returned an inconsistent query response.');
  const accepted=r.decision==='answer',unit=q.function==='count'?'connections':q.function==='sum'?'bytes':'ms';
  $('live-decision').textContent=accepted?'Answer':'Decline';$('live-decision').className='decision'+(accepted?'':' decline');
  $('live-response-card').className='card response-card'+(accepted?'':' declined');
  $('live-response').innerHTML=(accepted?`<div class="decision-value">${esc(fmt(r.estimate))} <span>${unit}</span></div>`:'<p class="muted">No numerical estimate is returned.</p>')+`<p class="reason">${esc(reasons[r.reason]||r.reason)}</p><div class="separator"><p class="small">Actual retained PrvTel model · frozen consensus gate · approved development question</p><p class="small" style="margin-top:10px">Observed API round trip: ${esc(data.observed_seconds)} s. One local observation, not a latency benchmark.</p><p class="small" style="margin-top:10px">No truth lookup or correctness score. This nonprivate research model can still make errors.</p></div>`;
  $('live-json').textContent=JSON.stringify(data,null,2);$('live-technical').hidden=false;
  $('connection-state').textContent='CPU model loaded';$('connection-state').className='state online';
 }catch(error){
  clearInterval(timer);$('live-decision').textContent='Live query unavailable';$('live-decision').className='decision error';
  $('connection-state').textContent='Live query failed';$('connection-state').className='state';
  const message=error.name==='AbortError'?'The local model did not respond within the demo timeout. It may still be processing; inspect the terminal.':error.message;
  $('live-response').innerHTML=`<p>${esc(message)}</p><p class="small" style="margin-top:15px">No invented or stored answer has been substituted. The other views remain usable.</p>`;
 }finally{
  clearInterval(timer);liveBusy=false;['live-function','live-search','live-reconnect'].forEach(id=>$(id).disabled=false);$('live-query').disabled=!liveAvailable;$('live-run').disabled=!liveAvailable||!selectedQuery();
 }
}
$('live-run').addEventListener('click',runLive);

// Guided narration keeps the research question and the source of each result visible.
const tour=[
 {view:'overview',title:'The question we are investigating',text:'Say: “We want useful answers after retaining less data. The challenge is knowing when the saved representation is misleading.”'},
 {view:'live',title:'Run a genuine model query',text:'Choose an approved question and click Run live query. Explain the returned reason. A live answer is an operational demonstration, not evidence that it is correct.'},
 {view:'simulation',title:'Show why a plausible number can be unsafe',text:'Run the wide-range example and reveal the invented reference. Explain that refusing to answer can be useful when retained information is insufficient.',setup:()=>chooseScenario('uncertain')},
 {view:'evidence',title:'Connect the demonstration to measured findings',text:'Show calibration first, then switch to simple versus learned fallback. The historical experiments compare useful answers, errors and storage; these are stored results.',setup:()=>{$('evidence-study').value='calibration';renderEvidence();}},
 {view:'geometry',title:'Explain the numerical improvement and its limit',text:'Try Better worst-case error, then Earlier point wins here. Widen the range until both rules decline. A better point cannot recover missing information.',setup:()=>preset('narrow')},
 {view:'overview',title:'Close with the next decisive experiment',text:'Say: “We have specific gains and important negative results. Next we must test totals and averages on real records against stronger summary controls. That design is frozen; the new evaluation has not run.”'}
];
let tourIndex=-1;
function tourStep(index){
 tourIndex=Math.max(0,Math.min(tour.length-1,index));const step=tour[tourIndex];
 $('coach').hidden=false;$('coach-count').textContent=`GUIDED WALKTHROUGH · ${tourIndex+1} OF ${tour.length}`;
 $('coach-title').textContent=step.title;$('coach-text').textContent=step.text;
 if(step.view==='live'&&!liveAvailable)$('coach-text').textContent='Live inference is not connected in this view. The local launcher enables it. Continue to the invented examples for now; they are explicitly labeled and will not be presented as live model output.';
 $('coach-back').disabled=tourIndex===0;$('coach-next').textContent=tourIndex===tour.length-1?'Finish walkthrough':'Next step →';
 activate(step.view);if(step.setup)step.setup();
}
$('start-tour').addEventListener('click',()=>tourStep(0));$('coach-back').addEventListener('click',()=>tourStep(tourIndex-1));
$('coach-next').addEventListener('click',()=>{if(tourIndex===tour.length-1){$('coach').hidden=true;tourIndex=-1;}else tourStep(tourIndex+1);});
$('coach-close').addEventListener('click',()=>{$('coach').hidden=true;tourIndex=-1;});
document.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.target.closest('input,textarea,select,[contenteditable]'))return;
 if(e.key==='Escape'&&tourIndex>=0){$('coach').hidden=true;tourIndex=-1;}
});
chooseScenario('supported');renderEvidence();renderGeometry();connect();
})();
