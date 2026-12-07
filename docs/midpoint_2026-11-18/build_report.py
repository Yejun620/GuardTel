"""Build offline HTML, source package and publication-ready progress figures."""
from pathlib import Path
import base64
import hashlib
import html
import json
import re
import shutil
import statistics
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from content import PAGES, OPENING

REPO = Path('/home/yjlee/CSE310-yejun')
FIG = HERE / 'figures'
SOURCES = [
 ('S00','통합 연구제안서','Integrated proposal','docs/GuardTel_Integrated_Proposal_KO_EN_2026-11-12.md'),
 ('S01','첫 통합 Gate 결과','First integrated Gate','docs/YEJUN_RETENTION_PILOT_RESULTS_2026-11-12.md'),
 ('S02','byte 신호 절제','Byte-evidence ablation','docs/YEJUN_RETENTION_V2_2026-11-13.md'),
 ('S03','support 손실 진단','Support-loss diagnosis','docs/RETENTION_DIAGNOSIS_AND_INTERVENTION_2026-11-14.md'),
 ('S04','범주·조건부 출력','Categorical/conditional outputs','docs/FROZEN_OUTPUT_HEADS_RESULTS_2026-11-15.md'),
 ('S05','COUNT·SUM 손실 분해','COUNT/SUM loss decomposition','docs/results/conservation_followup_2026-11-16/conservation_diagnosis.md'),
 ('S06','세 seed 분포 복원','Three-seed distribution repair','docs/results/retention_repair_2026-11-16/report.md'),
 ('S07','최신 후속 결과','Latest follow-up results','docs/results/conservation_followup_2026-11-16/report.md'),
 ('S08','동일 draw 보관 대조','Matched-draw storage control','docs/results/conservation_followup_2026-11-16/draw_bank_control/report.md'),
 ('S09','검증 기록','Validation record','docs/results/conservation_followup_2026-11-16/validation.json'),
 ('S10','Gate 실패 분석','Gate-failure diagnosis','docs/results/conservation_followup_2026-11-16/gate_failure_diagnosis.md'),
 ('S11','개인 구현 안내','Implementation entry point','YEJUN_START_HERE.md'),
]

def load(rel):
    return json.loads((REPO / rel).read_text())

follow = load('docs/results/conservation_followup_2026-11-16/summary.json')
repair = load('docs/results/retention_repair_2026-11-16/report.json')
bank = load('docs/results/conservation_followup_2026-11-16/draw_bank_control/report.json')
heads = load('docs/results/frozen_output_heads_2026-11-15.json')
validation = load('docs/results/conservation_followup_2026-11-16/validation.json')
assert follow['final_labels_computed'] is False
assert validation['regression_tests_passed'] == 59
raw=[]
gate_rows=[]
correction_rows=[]
for seed,d in sorted(follow['seeds'].items()):
    old=d['raw_metrics']['mixture_sample']['development_assessment']['routes']['model']['sum']
    new=d['raw_metrics']['context_sample']['development_assessment']['routes']['model']['sum']
    raw.append(dict(seed=int(seed),prior_sum_nae=old['mean_normalized_abs_error'],
                    context_sum_nae=new['mean_normalized_abs_error'],prior_unsafe=old['unsafe'],
                    context_unsafe=new['unsafe'],raw_admission=d['raw_admission']))
    for profile in ['model_table','table_only']:
        g=d['gates']['context_sample__kl_moments__'+profile]
        gate_rows.append(dict(seed=int(seed),profile=profile,**g['metrics']['guardtel']))
    for method in ['none','kl_moments']:
        m=d['correction_metrics']['context_sample'][method]
        q=m['development_assessment']['summary_first']['sum']
        correction_rows.append(dict(seed=int(seed),method=method,**q,
                               ess=m.get('correction_diagnostics',{}).get('global_ess',60000)))
prior_mean=statistics.mean(r['prior_sum_nae'] for r in raw)
context_mean=statistics.mean(r['context_sum_nae'] for r in raw)
gain=1-context_mean/prior_mean
assert round(100*gain,1)==23.7
assert [r['raw_admission']['passed'] for r in raw]==[False,True,False]
assert [r['accepted'] for r in gate_rows]==[4,2,0,0,17,18]
assert [r['unsafe_answers'] for r in gate_rows]==[1,0,0,0,3,3]
banks=[dict(seed=p['seed'],method=p['correction_method'],model_bytes=p['source_profile_bytes'],
            bank_bytes=p['retained_bytes'],reduction_fraction=p['reduction_fraction'],
            equivalence=p['equivalence'],budget_feasibility=p['budget_feasibility'])
       for p in bank['profiles']]
assert len(banks)==6
assert all(p['equivalence']['exact_answers_and_legacy_policy_sources'] for p in banks)
assert all(p['bank_bytes']<2*1024**2 for p in banks)

manifest=[]
for sid,ko,en,rel in SOURCES:
    src=REPO/rel
    dst=HERE/'sources'/(sid+'_'+src.name)
    shutil.copyfile(src,dst)
    manifest.append(dict(id=sid,title={'ko':ko,'en':en},source=str(src),
                         path=str(dst.relative_to(HERE)),sha256=hashlib.sha256(src.read_bytes()).hexdigest()))
evidence=dict(prepared_date='2026-11-17',midpoint_date='2026-11-18',code_commit='711bec8',
              scope='Yejun track; non-private iterative development; no FINAL scoring',
              raw_sum=raw,raw_prior_mean=prior_mean,raw_context_mean=context_mean,
              raw_mean_reduction_fraction=gain,actual_gate_context_kl=gate_rows,
              summary_first_correction=correction_rows,draw_bank=banks,
              distribution_repair_modes=repair['modes'],validation=validation,sources=manifest)
(HERE/'evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
(HERE/'content.json').write_text(json.dumps({'pages':PAGES,'opening':OPENING},ensure_ascii=False,indent=2)+'\n')

# Use standard plotting tools for the figures, with standalone SVG and PNG exports.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,
    'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#ccd7dd',
    'axes.labelcolor':'#41566a','text.color':'#122e42','xtick.color':'#41566a',
    'ytick.color':'#41566a','svg.fonttype':'none','axes.axisbelow':True})
NAVY='#193b53';TEAL='#008b7c';GRAY='#a5b3bf';AMBER='#b36b12'

def saveplot(fig,name):
    fig.savefig(FIG/(name+'.svg'),bbox_inches='tight',pad_inches=.12,
                metadata={'Date':None,'Creator':'GuardTel midpoint report'})
    fig.savefig(FIG/(name+'.png'),dpi=180,bbox_inches='tight',pad_inches=.12)
    plt.close(fig)

fig,ax=plt.subplots(figsize=(12.8,2.8))
labels=['Native dense','Categorical','Unconditioned byte','Conditioned byte','Frequency sampling']
x=np.arange(len(labels));w=.23
for offset,vals,label,color in [(-w,[18,2,4,2,2],'Missing positive groups /25',GRAY),
                               (0,[21,13,13,8,11],'Serious COUNT errors /49',NAVY),
                               (w,[22,15,13,9,17],'Serious SUM errors /49',TEAL)]:
    bars=ax.bar(x+offset,vals,width=w*.94,label=label,color=color)
    ax.bar_label(bars,padding=3,fontsize=10)
ax.set_xticks(x,labels);ax.set_ylim(0,29);ax.set_yticks([0,10,20]);ax.yaxis.grid(True,color='#e6edef')
ax.legend(loc='upper center',bbox_to_anchor=(.5,1.14),ncol=3,frameon=False,fontsize=10)
ax.set_ylabel('Number of groups / queries');fig.tight_layout();saveplot(fig,'output_heads')

fig,ax=plt.subplots(figsize=(12.8,2.75));x=np.arange(3);w=.29
for offset,vals,label,color in [(-w/2,[r['prior_sum_nae'] for r in raw],'Prior distribution head',NAVY),
                               (w/2,[r['context_sum_nae'] for r in raw],'Context-only head',TEAL)]:
    bars=ax.bar(x+offset,vals,width=w*.95,label=label,color=color)
    ax.bar_label(bars,labels=[f'{v:.6f}' for v in vals],padding=4,fontsize=10)
ax.set_xticks(x,[f'Training seed {r["seed"]}' for r in raw]);ax.set_ylim(0,.0325)
ax.set_yticks([0,.01,.02,.03],['0','.01','.02','.03']);ax.yaxis.grid(True,color='#e6edef')
ax.set_ylabel('Raw mean normalized SUM error')
ax.legend(loc='upper right',frameon=False,ncol=2,fontsize=10);fig.tight_layout();saveplot(fig,'context_sum')

fig,ax=plt.subplots(figsize=(12.8,2.75));selected=[p for p in banks if p['method']=='kl_moments'];x=np.arange(3);w=.29
for offset,key,label,color in [(-w/2,'model_bytes','Model + table + summary + policy',NAVY),
                            (w/2,'bank_bytes','Matched draw bank + table + summary + policy',TEAL)]:
    values=[p[key]/1e6 for p in selected];bars=ax.bar(x+offset,values,width=w*.95,label=label,color=color)
    ax.bar_label(bars,labels=[f'{v:.3f} MB' for v in values],padding=4,fontsize=10)
ax.axhline(2*1024**2/1e6,color=AMBER,linestyle=(0,(4,3)),lw=1)
ax.text(2.48,2*1024**2/1e6+.4,'2 MiB budget',color=AMBER,ha='right',fontsize=10)
ax.set_xticks(x,[f'Training seed {p["seed"]}' for p in selected]);ax.set_ylim(0,22)
ax.set_yticks([0,5,10,15,20]);ax.yaxis.grid(True,color='#e6edef');ax.set_ylabel('Retained files (decimal MB)')
ax.legend(loc='upper center',bbox_to_anchor=(.5,1.17),ncol=2,frameon=False,fontsize=10)
fig.tight_layout();saveplot(fig,'storage_bank')

# Subset local fonts to the actual report glyphs; HTML embeds the resulting files.
from fontTools.ttLib import TTFont
from fontTools import subset
all_text=json.dumps({'pages':PAGES,'sources':manifest,'opening':OPENING},ensure_ascii=False)
all_text+=''.join(chr(i) for i in range(32,127))+'한국어영어한영병기발표모드전체핵심장인쇄이전다음목차닫기발표자노트'
for weight in ['Regular','Bold']:
    out=HERE/'fonts'/f'PlexKR-{weight}.ttf'
    font=TTFont(f'/home/yjlee/CSE310/poster_research_challenge/fonts/IBMPlexSansKR-{weight}.ttf')
    options=subset.Options();ss=subset.Subsetter(options=options);ss.populate(text=all_text);ss.subset(font);font.save(out)

def e(s):
    return html.escape(str(s))

def tx(t,cls=''):
    if isinstance(t,str):return e(t)
    return f'<span class="trans {cls}"><span class="ko" lang="ko">{e(t["ko"])}</span><span class="en" lang="en">{e(t["en"])}</span></span>'

def render_block(b):
    kind=b['kind']
    if kind=='text':return '<div class="copy '+b['tone']+'">'+tx(b['text'])+'</div>'
    if kind=='columns':return '<div class="explanations">'+''.join('<div class="explain"><h3>'+tx(i['title'])+'</h3><p>'+tx(i['body'])+'</p></div>' for i in b['items'])+'</div>'
    if kind=='table':
        return '<div class="table-wrap"><table><thead><tr>'+''.join('<th scope="col">'+tx(h)+'</th>' for h in b['headers'])+'</tr></thead><tbody>'+''.join('<tr>'+''.join(('<th scope="row">' if j==0 else '<td>')+tx(c)+('</th>' if j==0 else '</td>') for j,c in enumerate(row))+'</tr>' for row in b['rows'])+'</tbody></table></div>'
    if kind=='figure':
        data=base64.b64encode((FIG/b['file']).read_bytes()).decode()
        return '<figure><img alt="'+e(b['caption']['en'])+'" src="data:image/svg+xml;base64,'+data+'"><figcaption>'+tx(b['caption'])+'</figcaption></figure>'
    if kind=='metrics':return '<div class="metrics">'+''.join('<div class="metric"><div class="value">'+e(i['value'])+'</div><h3>'+tx(i['label'])+'</h3><div class="detail">'+tx(i['detail'])+'</div></div>' for i in b['items'])+'</div>'
    if kind=='flow':return '<div class="flows">'+''.join('<div class="flow-row"><div class="flow-label">'+tx(r['label'])+'</div><div class="flow-steps">'+''.join('<div class="flow-step">'+tx(s)+'</div>' for s in r['steps'])+'</div></div>' for r in b['rows'])+'</div>'
    if kind=='source-list':return '<div class="source-index">'+''.join('<a href="'+e(s['path'])+'"><b>'+s['id']+'</b> '+tx(s['title'])+'</a>' for s in manifest)+'</div>'
    raise ValueError(kind)

css=(HERE/'style.css').read_text()
font_css=''
for weight,n in [('Regular',400),('Bold',700)]:
    data=base64.b64encode((HERE/'fonts'/f'PlexKR-{weight}.ttf').read_bytes()).decode()
    font_css+=f'@font-face{{font-family:PlexKR;src:url(data:font/ttf;base64,{data}) format("truetype");font-weight:{n};font-style:normal;font-display:swap;}}'
pages=[]
core={'overview','question','support','context','gate-now','storage','decision','next'}
for n,p in enumerate(PAGES,1):
    refs=' · '.join('<a href="'+e(next(s['path'] for s in manifest if s['id']==sid))+'">'+sid+'</a>' for sid in p['sources'])
    pages.append(f'''<section class="sheet" id="{p['id']}" data-core="{str(p['id'] in core).lower()}" aria-labelledby="title-{p['id']}">
      <div class="sheet-content">
      <div class="eyebrow"><span>GUARDTEL / CSE310</span><span>{e(p['section'])} <b>{n:02}</b></span></div>
      <h1 id="title-{p['id']}">{tx(p['title'])}</h1>
      <div class="takeaway">{tx(p['takeaway'])}</div>
      {''.join(render_block(b) for b in p['blocks'])}
      </div>
      <aside class="speaker-note"><b>{tx({'ko':'발표자 노트','en':'Speaker note'})}</b>{tx(p['notes'])}</aside>
      <footer><span>Yejun · 17 NOV 2026 · Development evidence</span><span>{refs}</span><span>{n:02} / {len(PAGES):02}</span></footer>
    </section>''')

toolbar='''<header class="toolbar"><a class="brand" href="#overview">GUARDTEL<span>MIDPOINT / 18 NOV 2026</span></a>
<div class="tools"><div class="language-group" role="group" aria-label="Report language">
<button type="button" data-language="ko" aria-pressed="false">한국어</button><button type="button" data-language="en" aria-pressed="false">English</button><button type="button" data-language="bi" aria-pressed="true">한영 / KO+EN</button></div>
<button id="coreButton" type="button" aria-pressed="false">핵심 8장 / Core 8</button>
<button id="presentButton" type="button" aria-pressed="false">발표 / Present</button>
<button id="printButton" type="button">인쇄 / Print</button></div></header>
<nav class="reader-nav" aria-label="Page navigation"><button id="prevButton" type="button" aria-label="Previous page">←</button>
<select id="chapterSelect" aria-label="Choose a chapter"></select><span id="pageStatus" aria-live="polite"></span>
<button id="nextButton" type="button" aria-label="Next page">→</button>
<label class="notes-toggle"><input id="notesToggle" type="checkbox">노트 / Notes</label></nav>'''
doc='''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>GuardTel · Midpoint Progress · KO / EN · 18 Nov 2026</title><style>'''+font_css+css+'</style></head><body data-language="bi">'+toolbar+'<main>'+''.join(pages)+'</main><div class="endnote">Offline report · No external resources · <a href="Speaker_Notes_KO_EN.md">발표 노트 / Speaker notes</a> · <a href="evidence.json">수치 / Evidence</a></div><script>'+(HERE/'interaction.js').read_text()+'</script></body></html>'
(HERE/'GuardTel_Midpoint_KO_EN.html').write_text(doc)

notes=['# GuardTel midpoint — 발표자 노트 / Speaker notes','',
       'Prepared 2026-11-17 · Midpoint 2026-11-18 · Yejun’s individual track · Development evidence only.','',
       '## 사용 / Use','',
       '- HTML은 한국어·English·한영 병기 전환, 전체 15장·핵심 8장, 발표 모드, ←/→ 이동을 지원한다.',
       '- The HTML supports KO / EN / bilingual, all 15 pages / core 8, presentation mode and arrow navigation.',
       '- 짧게 설명할 때: 1 → 2 → 6 → 8 → 10 → 11 → 13 → 14. 필요하면 3~7·9·12·15를 펼친다.',
       '- Short route: 1 → 2 → 6 → 8 → 10 → 11 → 13 → 14. Use the remaining pages for details.','',
       '## 약 2분 도입 / Approximately two-minute opening','', '### 한국어','',OPENING['ko'],'','### English','',OPENING['en'],'']
for n,p in enumerate(PAGES,1):
    notes += [f'## {n:02}. {p["title"]["ko"]} / {p["title"]["en"]}','','### 한국어','',p['notes']['ko'],'','### English','',p['notes']['en'],'',f'Evidence: {", ".join(p["sources"])}','']
(HERE/'Speaker_Notes_KO_EN.md').write_text('\n'.join(notes)+'\n')
print(json.dumps({'pages':len(PAGES),'html_bytes':len(doc.encode()),'raw_sum_gain_percent':100*gain,
                  'fonts':[(x.name,x.stat().st_size) for x in (HERE/'fonts').glob('*.ttf')]},ensure_ascii=False))
