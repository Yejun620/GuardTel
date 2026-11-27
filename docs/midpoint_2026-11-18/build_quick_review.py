"""Build a five-page, offline bilingual visual brief from verified experiment results."""
from pathlib import Path
import base64
import html
import json
import statistics

ROOT=Path(__file__).resolve().parent
ASSETS=ROOT/'quick_assets';ASSETS.mkdir(exist_ok=True)
E=json.loads((ROOT/'evidence.json').read_text())

def T(ko,en):return {'ko':ko,'en':en}
def esc(s):return html.escape(str(s))
def tx(t,cls=''):
    return '<span class="pair '+cls+'"><span class="ko" lang="ko">'+esc(t['ko'])+'</span><span class="en" lang="en">'+esc(t['en'])+'</span></span>'

TEXT={
'goal':T('원본 없이, 무엇을 남겨 답할까?','What should we keep to answer queries?'),
'goal_sub':T('학습 모델 · 생성된 표 · 작은 요약 통계를 비교했다.','I compared a trained model, generated tables and small summaries.'),
'model':T('학습 모델','Trained model'),'model_body':T('필요할 때 새 표본 생성','Generate new samples when needed'),
'table':T('생성된 표','Generated tables'),'table_body':T('미리 만든 표본 보관','Keep samples generated earlier'),
'summary':T('작은 요약','Small summaries'),'summary_body':T('건수·byte 합계 등 보관','Keep counts, byte totals, and similar statistics'),
'gate':T('GuardTel: 정보원을 선택하고, 위험하면 보류','GuardTel: select a source, or abstain when risky'),
'query':T('질문: 통신은 몇 건이고, 데이터 양은 얼마인가?','Query: how many flows, and how many bytes?'),
'built':T('구현한 것','Built'),'built_body':T('실제 생성 → 질의 실행 → 선택/보류 → 별도 정답 평가','Fresh generation → queries → selection/abstention → separate reference evaluation'),
'generator':T('결과 1 · byte 예측을 바꾸자 오차가 줄었다','Result 1 · Changing byte prediction reduced error'),
'generator_sub':T('같은 학습 조건으로 context-only byte head를 비교했다.','I tested a context-only byte head under matched training conditions.'),
'lower':T('SUM 평균오차 감소','Lower mean SUM error'),
'gain_scope':T('세 학습 seed의 개발 결과 평균 · 이전 분포 head 대비','Mean across three training seeds on development queries · Versus the prior distribution head'),
'admission':T('전체 채택 기준 통과','Passed every admission check'),
'partial':T('개선은 유망하지만, 최종 모델은 아직 선택하지 않았다.','Promising improvement; a final model has not been selected.'),
'generator_caption':T('모델 출력만 비교 · 낮을수록 좋음 · 20k archive, seed별 생성 3×20k행','Model outputs only · Lower is better · 20k archive, 3×20k generated rows per training seed'),
'storage':T('결과 2 · 같은 표본을 저장하면 훨씬 작았다','Result 2 · The same retained samples cost much less'),
'storage_sub':T('모델이 쓰던 세 표본을 그대로 저장하고, 같은 정책으로 비교했다.','I retained the same three draws and compared them with the unchanged policy.'),
'less_storage':T('저장량 절감','Less retained storage'),
'equivalent':T('같은 답 · 같은 위험 신호 · 같은 정책 결정','Same answers · Same risk signals · Same policy decisions'),
'storage_caption':T('context + KL 구성 · 세 학습 seed의 평균 · MB = 1,000,000 bytes','Context + KL profiles · Means over three training seeds · MB = 1,000,000 bytes'),
'bank_limit':T('제한: 저장 표본은 새 seed의 독립 데이터를 생성하지 못한다.','Limit: retained draws cannot generate independent data for a new seed.'),
'storage_check':T('6개 bank에서 프로필마다 개발 질문 48개 × 라우팅 5개 mode의 동등성 확인','Equivalence checked for 48 development queries × 5 routing modes per profile across 6 banks'),
'gate_title':T('남은 문제 · Gate는 아직 일관되지 않다','Open issue · The Gate is still inconsistent'),
'gate_sub':T('실제 고정 threshold에서 모델+표, context+KL 프로필을 실행한 결과다.','Actual frozen-threshold results for the model+table, context+KL profile.'),
'within':T('오차 기준 이내','Within error limit'),'unsafe':T('큰 오답','Serious error'),'abstain':T('보류','Abstain'),
'squares':T('사각형 1개 = 질문 1개 · 결과별로 묶어 표시','One square = one query · Grouped by outcome'),
'gate_limit':T('0개 응답은 성공이 아니다. 안전하면서 유용한 답변을 늘렸다는 근거는 아직 부족하다.','Zero answers is not success. Useful, reliably safer coverage is not yet demonstrated.'),
'error_def':T('큰 오답: smoothed q-error > 2 (COUNT +1, SUM +1,024 bytes). 이미 본 개발 질문이며 최종 성능이 아니다.','Serious error: smoothed q-error > 2 (COUNT +1, SUM +1,024 bytes). These are previously inspected development queries, not final performance.'),
'conclusion':T('내 실험의 결론과 팀 논의 제안','My conclusion and proposal for the team'),
'conclusion_sub':T('“언제 모델을 남길 가치가 있는가?”를 중심으로 설명하자.','Focus the discussion on: “When is retaining a model worth it?”'),
'strong':T('가장 명확한 근거','Clearest evidence'),'strong_body':T('같은 고정 표본과 정책의 저장 비용 비교','Retention cost of the same fixed draws and policy'),
'promising':T('추가 검증 필요','Promising, needs validation'),'promising_body':T('byte 생성 개선은 일부 지표에서 확인','Byte prediction improved on some metrics'),
'open':T('아직 미해결','Still unresolved'),'open_body':T('Gate의 일관된 신뢰성 개선','Consistent reliability gains from the Gate'),
'next':T('다음 단계','Next'),'choose':T('팀 방향 선택','Choose team direction'),'freeze':T('방법·지표 고정','Freeze method and metrics'),'final':T('FINAL 144 평가','Evaluate FINAL144'),
'final_status':T('FINAL 144문항은 아직 채점하지 않았다.','FINAL144 is still unscored.'),
'scope':T('Yejun 개인 실험 · non-private 개발 결과 · 2026-11-17','Yejun’s track · Non-private development evidence · 2026-11-17'),
'sources':T('수치 근거','Evidence'),'full':T('상세 15장 보기','Full 15-page report'),
}

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'text.color':'#143346',
    'axes.labelcolor':'#5b7181','xtick.color':'#5b7181','ytick.color':'#5b7181',
    'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,
    'axes.edgecolor':'#d7e1e7','svg.fonttype':'none','axes.axisbelow':True})
NAVY='#173b53';TEAL='#008c7d';RED='#c75943';GRAY='#dce4e9'

def save(fig,name):
    fig.savefig(ASSETS/(name+'.svg'),bbox_inches='tight',pad_inches=.12,metadata={'Date':None})
    fig.savefig(ASSETS/(name+'.png'),dpi=160,bbox_inches='tight',pad_inches=.12)
    plt.close(fig)

raw=E['raw_sum'];x=np.arange(3);w=.29
fig,ax=plt.subplots(figsize=(10.4,3.0))
for off,vals,label,color in [(-w/2,[r['prior_sum_nae'] for r in raw],'Before',NAVY),
                           (w/2,[r['context_sum_nae'] for r in raw],'After: context-only',TEAL)]:
    bars=ax.bar(x+off,vals,width=w*.94,color=color,label=label)
    ax.bar_label(bars,labels=[f'{v:.4f}' for v in vals],fontsize=12,padding=5)
ax.set_xticks(x,[f'Seed {r["seed"]}' for r in raw]);ax.set_ylim(0,.033)
ax.set_yticks([0,.01,.02,.03],['0','.01','.02','.03']);ax.yaxis.grid(True,color='#e8eef2')
ax.set_ylabel('Mean normalized SUM error')
ax.legend(frameon=False,ncol=2,loc='upper right',fontsize=11)
fig.tight_layout();save(fig,'quick-sum')

bank=[b for b in E['draw_bank'] if b['method']=='kl_moments']
model_mean=statistics.mean(b['model_bytes'] for b in bank)/1e6
bank_mean=statistics.mean(b['bank_bytes'] for b in bank)/1e6
fig,ax=plt.subplots(figsize=(10.4,2.65));ys=[1,0]
bars=ax.barh(ys,[model_mean,bank_mean],height=.42,color=[NAVY,TEAL])
for b,v in zip(bars,[model_mean,bank_mean]):ax.text(v+.25,b.get_y()+b.get_height()/2,f'{v:.2f} MB',va='center',fontweight='bold',fontsize=17)
ax.set_yticks(ys,['Model profile','Same fixed draws']);ax.tick_params(axis='y',length=0,labelsize=13)
ax.set_xlim(0,20.6);ax.set_xticks([0,5,10,15,20]);ax.xaxis.grid(True,color='#e8eef2');ax.set_xlabel('Retained files (MB)')
ax.spines['bottom'].set_visible(False);fig.tight_layout();save(fig,'quick-storage')

gates=[g for g in E['actual_gate_context_kl'] if g['profile']=='model_table']
for g in gates:
    assert g['total']==48
    counts=[g['accepted']-g['unsafe_answers'],g['unsafe_answers'],48-g['accepted']]
    colors=[TEAL]*counts[0]+[RED]*counts[1]+[GRAY]*counts[2]
    fig,ax=plt.subplots(figsize=(3.0,2.1))
    for i,color in enumerate(colors):
        col=i%8;row=i//8
        ax.add_patch(Rectangle((col,5-row),.77,.77,facecolor=color,edgecolor='none'))
    ax.set_xlim(-.1,7.9);ax.set_ylim(-.1,5.9);ax.set_aspect('equal');ax.axis('off')
    save(fig,'quick-gate-'+str(g['seed']))

def img(name,alt):
    encoded=base64.b64encode((ASSETS/(name+'.svg')).read_bytes()).decode()
    return '<img src="data:image/svg+xml;base64,'+encoded+'" alt="'+esc(alt)+'">'

def notice(key,cls=''):
    return '<div class="notice '+cls+'">'+tx(TEXT[key])+'</div>'

def page(n,title,sub,body):
    return f'''<section class="page" id="page-{n}"><div class="content">
    <div class="eyebrow"><span>GUARDTEL / CSE310</span><span>MIDPOINT REVIEW <b>{n:02}</b></span></div>
    <h1>{tx(TEXT[title])}</h1><p class="subtitle">{tx(TEXT[sub])}</p>{body}</div>
    <footer>{tx(TEXT['scope'])}<span>{n} / 5</span></footer></section>'''

source_nodes=''.join('<div class="source"><span class="source-mark">'+label+'</span><h2>'+tx(TEXT[key])+'</h2><p>'+tx(TEXT[key+'_body'])+'</p></div>' for key,label in [('model','M'),('table','T'),('summary','Σ')])
one=page(1,'goal','goal_sub','''<div class="question">'''+tx(TEXT['query'])+'''</div>
<div class="source-grid">'''+source_nodes+'''</div><div class="converge" aria-hidden="true"><span>↓</span><span>↓</span><span>↓</span></div>
<div class="router">'''+tx(TEXT['gate'])+'''</div><div class="built"><b>'''+tx(TEXT['built'])+'''</b><p>'''+tx(TEXT['built_body'])+'</p></div>')

gain=f'{100*E["raw_mean_reduction_fraction"]:.1f}%'
two=page(2,'generator','generator_sub','''<div class="result-row"><div class="big-stat"><strong>−'''+gain+'''</strong><h2>'''+tx(TEXT['lower'])+'''</h2><p>'''+tx(TEXT['gain_scope'])+'''</p></div><div class="admission"><div class="dots" aria-label="One of three seeds passed all checks"><i></i><i class="pass"></i><i></i></div><strong>1 / 3</strong>'''+tx(TEXT['admission'])+'''</div></div>
<figure class="sum-chart">'''+img('quick-sum','Before and after SUM error for training seeds 42, 43 and 44; all three means decrease.')+'<figcaption>'+tx(TEXT['generator_caption'])+'</figcaption></figure>'+notice('partial','amber'))

three=page(3,'storage','storage_sub','''<div class="storage-top"><strong>92–93%</strong><h2>'''+tx(TEXT['less_storage'])+'''</h2></div>
<div class="equivalent">'''+tx(TEXT['equivalent'])+'''</div><figure class="storage-chart">'''+img('quick-storage',f'Mean retained storage: model profile {model_mean:.2f} MB; same fixed-draw bank {bank_mean:.2f} MB.')+'<figcaption>'+tx(TEXT['storage_caption'])+'</figcaption></figure><p class="micro">'+tx(TEXT['storage_check'])+'</p>'+notice('bank_limit','amber'))

gate_cards=[]
for g in gates:
    seed=g['seed'];accepted=g['accepted'];unsafe=g['unsafe_answers']
    a=T(f'응답 {accepted}/48',f'Answered {accepted}/48')
    b=T(f'큰 오답 {unsafe}/{accepted} 응답' if accepted else '위험률: 정의되지 않음',
        f'Serious errors: {unsafe}/{accepted} answers' if accepted else 'Risk: undefined')
    gate_cards.append('<div class="gate-card"><h2>Seed '+str(seed)+'</h2>'+img('quick-gate-'+str(seed),f'Seed {seed}: {accepted-unsafe} within error limit, {unsafe} serious errors, {48-accepted} abstentions out of 48.')+'<strong>'+tx(a)+'</strong><p>'+tx(b)+'</p></div>')
legend=''.join('<span><i class="'+cl+'"></i>'+tx(TEXT[key])+'</span>' for key,cl in [('within','green'),('unsafe','red'),('abstain','gray')])
four=page(4,'gate_title','gate_sub','<div class="legend">'+legend+'</div><div class="gate-grid">'+''.join(gate_cards)+'</div><p class="micro">'+tx(TEXT['squares'])+'</p>'+notice('gate_limit','amber')+'<p class="micro definition">'+tx(TEXT['error_def'])+'</p>')

decision=''.join('<div class="decision '+cl+'"><span class="status">'+tx(TEXT[title])+'</span><h2>'+tx(TEXT[body])+'</h2></div>' for cl,title,body in [('good','strong','strong_body'),('partial','promising','promising_body'),('open','open','open_body')])
five=page(5,'conclusion','conclusion_sub','<div class="decisions">'+decision+'</div><div class="next-label">'+tx(TEXT['next'])+'</div><div class="next-flow">'+''.join('<div>'+tx(TEXT[k])+'</div>' for k in ['choose','freeze','final'])+'</div>'+notice('final_status')+'<div class="references"><a href="evidence.json">'+tx(TEXT['sources'])+'</a><a href="GuardTel_Midpoint_KO_EN.html">'+tx(TEXT['full'])+'</a></div>')

# Embed only the glyphs needed for the short version.
from fontTools.ttLib import TTFont
from fontTools import subset
all_text=json.dumps(TEXT,ensure_ascii=False)+one+two+three+four+five+''.join(chr(i) for i in range(32,127))+'−←→한국어영어한영발표전체인쇄'
font_css=''
for weight,num in [('Regular',400),('Bold',700)]:
    f=TTFont('/home/yjlee/CSE310/poster_research_challenge/fonts/IBMPlexSansKR-'+weight+'.ttf')
    ss=subset.Subsetter();ss.populate(text=all_text);ss.subset(f)
    target=ASSETS/('Quick-'+weight+'.ttf');f.save(target)
    encoded=base64.b64encode(target.read_bytes()).decode()
    font_css+='@font-face{font-family:Quick;src:url(data:font/ttf;base64,'+encoded+') format("truetype");font-style:normal;font-weight:'+str(num)+';font-display:swap}'

toolbar='''<header class="toolbar"><a href="#page-1" class="brand">GUARDTEL <small>QUICK REVIEW · 5 PAGES</small></a><div class="controls"><div class="lang-group" aria-label="Language"><button data-language="ko" aria-pressed="false">한국어</button><button data-language="en" aria-pressed="false">English</button><button data-language="bi" aria-pressed="true">한영 / KO+EN</button></div><button id="present" aria-pressed="false">발표 / Present</button><button id="print">인쇄 / Print</button></div></header><nav class="navigation" aria-label="Page navigation"><button id="prev" aria-label="Previous page">←</button><span id="counter" aria-live="polite">1 / 5</span><button id="next" aria-label="Next page">→</button></nav>'''
doc='<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>GuardTel · Quick Review · KO / EN</title><style>'+font_css+(ROOT/'quick_style.css').read_text()+'</style></head><body data-language="bi">'+toolbar+'<main>'+one+two+three+four+five+'</main><script>'+(ROOT/'quick_interaction.js').read_text()+'</script></body></html>'
(ROOT/'GuardTel_Quick_Review_KO_EN.html').write_text(doc)
(ASSETS/'quick_content.json').write_text(json.dumps(TEXT,ensure_ascii=False,indent=2)+'\n')
(ASSETS/'quick_metrics.json').write_text(json.dumps(dict(gain_percent=100*E['raw_mean_reduction_fraction'],
    model_mean_mb=model_mean,bank_mean_mb=bank_mean,gate=gates,scope=E['scope']),ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'pages':5,'html_bytes':len(doc.encode()),'model_mean_mb':model_mean,'bank_mean_mb':bank_mean},ensure_ascii=False))
