#!/usr/bin/env python3
"""Create an editable 14-slide English team draft with EN/KO speaker notes.

Only existing aggregate evidence is read. No original data, inference, training,
or final queries are accessed. Charts/diagrams use editable PowerPoint shapes.
The PDF preview uses the identical scene geometry; a native Office renderer may
replace it after export. Installing the author's tools never changes cse310.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import fitz
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'docs/final_presentation_2026-11-30'
W, H = 960, 540
NAVY='102F40';TEAL='009D87';BLUE='367ABD';RED='CC614A'
BG='F5F7F9';WHITE='FFFFFF';INK='183344';MUTED='607583';PALE='E3EAF0';LIGHT='D6E2E9'
FONT='Arial'
KO_FONT='Noto Sans CJK KR'
CLAIMS=[];SOURCES={}


def read(name):
    path=ROOT/name;raw=path.read_bytes()
    SOURCES[name]=hashlib.sha256(raw).hexdigest()
    return json.loads(raw)


def value(name,path):
    data=read(name)
    for key in path:data=data[key]
    CLAIMS.append(dict(id=f'finaldraft.{len(CLAIMS)+1}',text=' / '.join(map(str,path)),
                       file=name,path=path,value=data,tol=0))
    return data


class Page:
    def __init__(self,section,owner,seconds,title='',sub='',source='',dark=False):
        self.section=section;self.owner=owner;self.seconds=seconds;self.dark=dark
        self.ops=[];self.english='';self.korean='';self.references=[]
        self.rect(0,0,W,H,NAVY if dark else BG)
        self.text(48,25,600,20,'GUARDTEL  /  '+section.upper(),10,TEAL if dark else MUTED,True)
        self.text(752,25,160,20,owner,11,WHITE if dark else INK,True,align='right')
        if title:self.text(48,65,864,88,title,31,WHITE if dark else INK,True)
        if sub:self.text(48,139,864,33,sub,14,LIGHT if dark else MUTED)
        self.source=source

    def rect(self,x,y,w,h,fill,line=None,radius=False):
        self.ops.append(dict(kind='rect',x=x,y=y,w=w,h=h,fill=fill,line=line,radius=radius))

    def text(self,x,y,w,h,text,size=18,color=INK,bold=False,align='left',font=FONT):
        self.ops.append(dict(kind='text',x=x,y=y,w=w,h=h,text=str(text),size=size,
                             color=color,bold=bold,align=align,font=font))

    def line(self,x1,y1,x2,y2,color=PALE,width=1):
        self.ops.append(dict(kind='line',x=x1,y=y1,x2=x2,y2=y2,color=color,width=width))

    def arrow(self,x,y,w=28,color=MUTED):
        self.line(x,y,x+w-6,y,color,1.5)
        self.ops.append(dict(kind='triangle',x=x+w-9,y=y-4,w=8,h=8,fill=color))

    def img(self,path,x,y,w,h):
        self.ops.append(dict(kind='image',path=str(path),x=x,y=y,w=w,h=h))

    def card(self,x,y,w,h,label,body,accent=TEAL):
        self.rect(x,y,w,h,WHITE,radius=True)
        self.rect(x,y,4,h,accent)
        self.text(x+20,y+19,w-40,27,label,18,INK,True)
        self.text(x+20,y+59,w-40,h-66,body,16,MUTED)

    def note(self,en,ko,refs=(),extra=''):
        self.english=en;self.korean=ko;self.references=list(refs);self.extra=extra


def build_pages():
    contract='artifacts/serving/final_demo_v1/serving_index.json'
    n=value(contract,['contract','archive_rows'])
    base='docs/results/guard_refinement_2026-11-27/evidence.json'
    public=value(base,['summaries','public_fine','reserved_public','answered'])
    public_n=value(base,['summaries','public_fine','reserved_public','queries'])
    midpoint=value(base,['summaries','public_fine','reserved_midpoint','answered'])
    midpoint_n=value(base,['summaries','public_fine','reserved_midpoint','queries'])
    for suite in ('reserved_public','reserved_midpoint'):
        assert value(base,['summaries','public_fine',suite,'serious_errors'])==0
    storage=value(base,['summary_costs','public_fine','common_deflate6_bytes'])
    old=value(base,['combined_final_backoff_controls','public_medium','g2_fallback','risk'])
    repaired=value(base,['combined_final_backoff_controls','public_medium','projected_g2','risk'])
    coverage=value(base,['combined_final_backoff_controls','public_medium','projected_g2','coverage'])
    assert coverage==value(base,['combined_final_backoff_controls','public_medium','g2_fallback','coverage'])
    strength='docs/results/team_strengthening_2026-11-27.json'
    native=value(strength,['mean_per_seed','native','development','normalized_model_sum_error'])
    backoff=value(strength,['mean_per_seed','context_backoff','development','normalized_model_sum_error'])
    integration='docs/results/bilol_integration_2026-11-30/report.json'
    gates=[]
    for seed in (42,43,44):
        path=['cases',f'backoff_seed{seed}','suites','mixed_validation']
        gates.append((seed,value(integration,path+['bilol_fine','answered']),
                      value(integration,path+['bilol_fine','serious_errors'])))
    fine_n=value(integration,['cases','backoff_seed42','suites','mixed_validation','fine','answered'])
    mixed_n=value(integration,['cases','backoff_seed42','suites','mixed_validation','fine','queries'])
    assert value(integration,['cases','backoff_seed42','suites','mixed_validation','fine','serious_errors'])==0
    pages=[]

    p=Page('Final presentation','Bilol',15,dark=True);pages.append(p)
    p.text(48,93,770,65,'GuardTel',52,WHITE,True)
    p.text(48,166,840,115,'Answering network queries\nwithout original records',34,WHITE,True)
    p.text(48,298,730,36,'Retain evidence. Check each answer. Abstain when needed.',18,LIGHT)
    p.rect(48,370,864,1,'355363')
    p.text(48,397,864,32,'Bilol  /  Yejun  /  Sunghyun  /  Jungu',19,WHITE)
    p.text(48,443,864,28,'CSE 310   |   15-minute slot, including demo   |   Team-editable draft',12,LIGHT)
    p.note('We study how to answer network statistics queries when the serving system cannot read the original flow records. GuardTel checks retained evidence and chooses a model answer, a summary answer, or abstention.',
           '원본 flow 기록을 읽을 수 없는 서비스에서 네트워크 통계 질의에 답하는 프로젝트입니다. GuardTel은 보관한 근거를 검사해 모델 응답, 요약 응답, 보류를 선택합니다.',
           ['docs/midpoint_2026-11-18/presented/README.md'])

    p=Page('Brief introduction','Bilol',40,'The question is simple.\nThe evidence is incomplete.');pages.append(p)
    p.rect(48,185,550,219,WHITE,radius=True)
    p.text(72,207,490,25,'EXAMPLE QUESTIONS',11,TEAL,True)
    p.text(72,250,490,50,'How many TCP flows were there?',23,INK,True)
    p.text(72,316,490,58,'How many bytes did they transfer?',22,INK)
    p.text(644,202,250,30,'A flow record',19,INK,True)
    p.text(644,246,250,69,'A summary of one\nnetwork communication.',17,MUTED)
    p.text(644,332,250,69,'COUNT = how many\nSUM(IN_BYTES) = volume',17,INK,True)
    p.text(48,439,864,36,'Constraint: the online service must answer from retained evidence.',20,TEAL,True)
    p.note('A flow record summarizes a network communication. COUNT tells us how many flows match a condition. SUM of incoming bytes tells us the traffic volume. We want useful answers even when the online system cannot access the original archive.',
           'Flow record는 네트워크 통신을 요약한 한 행입니다. COUNT는 조건을 만족하는 흐름 수, SUM(IN_BYTES)는 해당 트래픽 양입니다. 원본을 온라인에서 읽지 않고 이 질문에 답하는 것이 문제입니다.')

    p=Page('Brief introduction','Bilol',40,'What should we keep?',
           'We compared three ways to retain information.');pages.append(p)
    p.card(48,196,272,205,'A trained model','Generate new samples.\nRequires model storage.\nCan learn biased patterns.',BLUE)
    p.card(344,196,272,205,'Generated tables','Keep fixed samples.\nReplay the same answers.\nNo new independent draw.',BLUE)
    p.card(640,196,272,205,'Small summaries','Keep aggregate evidence.\nAnswer supported queries.\nLimited by retained detail.',TEAL)
    p.text(48,439,864,36,'Our focus: useful coverage, serious errors, and retained storage.',20,TEAL,True)
    p.note('A model gives us flexibility, saved tables let us replay fixed samples, and summaries preserve selected aggregates. Our contribution is to compare their costs and limits, then use the evidence to decide which answers to show.',
           '모델은 새 표본을 만들 수 있고, 저장 표는 고정 표본의 응답을 재현하며, 요약은 선택된 집계 정보를 보존합니다. 보관 비용과 오류·응답률을 함께 비교하고, 근거에 따라 응답을 선택하는 것이 목표입니다.',
           ['docs/results/team_research_2026-11-26/evidence.json'])

    p=Page('Overall stats','Bilol',45,'How we measured progress',
           'One shared contract for the current integrated COUNT/SUM comparisons.');pages.append(p)
    for x,big,label in [(48,f'{n:,}','NF-UNSW-NB15-v2 flows'),(344,'3','training seeds: 42 / 43 / 44'),(640,'2','aggregates: COUNT and SUM')]:
        p.rect(x,188,272,100,WHITE,radius=True);p.text(x+20,200,232,48,big,34,TEAL,True)
        p.text(x+20,252,232,24,label,12,MUTED)
    p.text(48,323,400,31,'Coverage',23,INK,True)
    p.text(48,363,400,61,'Answered queries\ndivided by all queries.',18,MUTED)
    p.text(510,323,402,31,'Serious-error rate',23,INK,True)
    p.text(510,363,402,61,'Serious errors\ndivided by answered queries.',18,MUTED)
    p.text(48,451,864,31,'Serious error: |estimate - truth| > max(50% of truth, absolute floor).',16,INK)
    p.source='Contract: relative 50%; absolute floors COUNT 10, SUM 49,368.737 bytes. Zero serious errors is not zero error.'
    p.note('We use a 100,000-flow archive and repeat model comparisons across seeds 42, 43 and 44. Coverage measures how many queries receive an answer. Risk measures serious errors among the answers shown. A serious error exceeds the larger of half the true value and the fixed absolute floor. Different historical evaluations use different contracts, so we keep them separate.',
           '100k 원본과 세 seed를 사용합니다. 응답률은 전체 질문 중 답한 비율, 심각 오류율은 답한 질문 중 큰 오류의 비율입니다. 상대 50%와 절대 하한 중 큰 값을 넘는 오류를 심각 오류로 봅니다. 과거 개인 실험의 다른 오류 규칙과 섞지 않습니다.',[contract])

    p=Page('Overall stats','Bilol',70,'A compact summary is\nour strongest current baseline.',
           'Frozen final test · 576 unique queries · selected on development before testing');pages.append(p)
    for y,label,a,b in [(213,'Public-grid queries',public,public_n),(314,'Between-grid queries',midpoint,midpoint_n)]:
        p.text(48,y-26,500,27,label,18,INK,True)
        p.rect(48,y+10,526,29,PALE,radius=True);p.rect(48,y+10,526*a/b,29,TEAL,radius=True)
        p.text(48,y+50,526,27,f'{a}/{b} answered  ·  {100*a/b:.1f}% coverage',17,INK)
    p.rect(626,188,286,230,WHITE,radius=True)
    p.text(648,208,242,66,'0',52,TEAL,True)
    p.text(648,277,242,51,'serious errors\non answered queries',18,INK,True)
    p.text(648,354,242,38,f'{storage:,} bytes retained',19,INK,True)
    p.text(48,451,864,32,'Some answers are approximate. The result depends on the query grid and tolerance.',16,MUTED)
    p.source='Nov27 final: evidence.json → summaries.public_fine. Storage: common DEFLATE6 component bytes; runtime excluded.'
    p.note(f'The fine public synopsis was selected using development results before this final test. It answered all {public_n} public-grid queries and {midpoint} of {midpoint_n} between-grid queries, with no serious errors under the fixed tolerance. This does not mean every answer was exact. The retained summary components use {storage:,} bytes with common compression; that excludes the Python runtime and is not the whole web application size.',
           '개발 결과로 미리 선택한 fine 요약을 새 최종 576개에 한 번 평가했습니다. 공개 경계 질의 288개 전부, 경계 사이 질의는 257/288에 답했고 고정 기준의 심각 오류는 0건입니다. 정확 일치를 뜻하지 않으며 일부 응답은 근삿값입니다. 17,337바이트는 같은 압축 기준의 요약 구성요소이며 앱 전체 용량이 아닙니다.',[base])

    p=Page('Overall stats','Bilol',50,'Summary bounds can also\nrepair model fallback answers.',
           'Same frozen final workload · medium synopsis + byte-backoff model · three fixed seeds');pages.append(p)
    for y,label,v,color in [(221,'G2 fallback',old,BLUE),(323,'Interval projection',repaired,TEAL)]:
        p.text(48,y-23,430,26,label,19,INK,True)
        p.rect(48,y+16,480*v/.08,34,color,radius=True)
        p.text(544,y+8,125,46,f'{100*v:.2f}%',30,color,True)
    p.rect(711,206,201,197,WHITE,radius=True)
    p.text(731,228,161,55,f'{100*coverage:.2f}%',31,TEAL,True)
    p.text(731,301,161,75,'coverage\nunchanged',18,INK,True)
    p.text(48,447,864,32,'Lower serious-error rate among answers; no model policy was promoted after testing.',16,MUTED)
    p.source='Nov27 final: evidence.json → combined_final_backoff_controls.public_medium. Pooled fixed-model decisions, not independent datasets.'
    p.note('This separate comparison keeps the medium summary and the same model decisions. Projecting fallback estimates into valid summary intervals reduced serious-error rate from 6.03% to 4.38% at unchanged 87.27% coverage. The bound can reduce error without certifying every model answer. This is a preregistered comparison, and we did not promote a model policy after seeing the final result.',
           '같은 medium 요약과 고정 모델에서 fallback 값을 요약 구간 안으로 보정하면 응답률 87.27%를 유지하면서 심각 오류율이 6.03%에서 4.38%로 줄었습니다. 구간 보정이 모든 모델 응답의 정확성을 보증하는 것은 아닙니다. 사전 지정 비교이며 최종 결과를 보고 운영 정책을 승격하지 않았습니다.',[base])

    p=Page('Since midpoint','Yejun',45,'From separate experiments\nto a tested shared pipeline.');pages.append(p)
    p.text(48,180,240,28,'MIDPOINT',12,MUTED,True)
    p.text(48,218,240,155,'20k pilot\nSeparate components\nUnstable Gate',21,INK,True)
    p.arrow(310,278,52,TEAL)
    p.text(400,180,512,28,'SINCE THEN',12,TEAL,True)
    items=[('01','Scale','100k archive; repeated seed comparisons.'),
           ('02','Strengthen','Byte prediction, summaries, interval repair.'),
           ('03','Integrate','Shared backend and bilingual chat demo.'),
           ('04','Verify','Frozen checks; retained-only serving.')]
    for i,(num,label,detail) in enumerate(items):
        y=216+i*57;p.text(400,y,35,25,num,14,TEAL,True)
        p.text(447,y-1,145,27,label,18,INK,True);p.text(592,y,320,41,detail,15,MUTED)
    p.source='Midpoint archive: docs/midpoint_2026-11-18/presented. Later evidence: Nov22–Nov30 result snapshots.'
    p.note('At midpoint we had separate experiments on a 20,000-record pilot and an inconsistent Gate. Since then, I expanded the archive to 100,000, compared multiple seeds and byte methods, added stronger summary baselines and interval checks, and provided a shared backend. We now distinguish implementation success from evidence that a method is actually better.',
           '중간점검 때는 20k에서 개인 실험을 하고 Gate가 불안정했습니다. 이후 100k 확장, seed 반복, byte 예측 개선, 강한 요약 비교군, 구간 보정과 공통 백엔드를 구현했습니다. 구현 완료와 실제 성능 개선을 구분해서 정리했습니다.',
           ['docs/midpoint_2026-11-18/presented/README.md',strength,base])

    p=Page('Since midpoint','Yejun',55,'Byte prediction improved SUM.\nIt did not solve reliable gating.',
           'Previously used development queries · 100k archive · mean over three training seeds');pages.append(p)
    p.text(48,192,430,50,'Predict traffic volume from\nprotocol + destination-port context.',19,INK,True)
    for y,label,v,col in [(291,'Original generator',native,BLUE),(373,'Context + backoff',backoff,TEAL)]:
        p.text(48,y-25,500,24,label,17,INK,True)
        p.rect(48,y+8,470*v/native,27,col,radius=True)
        p.text(540,y-1,100,46,f'{v:.3f}',27,col,True)
    p.rect(690,197,222,220,WHITE,radius=True)
    p.text(710,220,182,57,f'{100*(1-backoff/native):.1f}%',35,TEAL,True)
    p.text(710,294,182,97,'lower normalized\nmodel SUM error\non this dev set',17,INK,True)
    p.text(48,452,864,29,'A better average byte estimate does not guarantee a safe answer to every condition.',16,MUTED)
    p.source='Nov27 strengthening → mean_per_seed.*.development.normalized_model_sum_error. Mean absolute SUM error / archive total bytes.'
    p.note('Bytes measure data volume. Our generator could produce plausible flow counts but badly overestimate byte totals. A small byte head uses protocol and destination-port information, with a backoff for uncovered conditions. On this already-used development set, normalized model SUM error decreased from 1.014 to 0.113, about 88.8%. This is development evidence; it does not establish safe gating or final-test superiority.',
           'Bytes는 트래픽 크기입니다. 흐름 수가 비슷해도 생성된 bytes가 과대 추정될 수 있어 protocol·목적지 포트 기반 byte head와 backoff를 적용했습니다. 기존 개발 세트의 모델 SUM 정규화 오차는 1.014→0.113으로 줄었습니다. 정규화 분모는 원본 전체 byte 합이며, 개발 결과이지 Gate의 안전성이나 새 최종 성능 보장은 아닙니다.',[strength])

    p=Page('Since midpoint','Yejun',55,'The extra answers still carry risk.',
           'Transferred Bilol Gate + fine synopsis · exploratory mixed validation · 1,024 queries');pages.append(p)
    cols=[48,308,500,705];widths=[260,192,205,207]
    headers=['Policy / seed','Answered','Added answers','Serious errors']
    for x,w,t in zip(cols,widths,headers):p.text(x+12,191,w-20,25,t,14,MUTED,True)
    table=[('Fine synopsis',fine_n,0,0)]+[(f'Fine + Gate / {s}',a,a-fine_n,e) for s,a,e in gates]
    for i,rowdata in enumerate(table):
        y=225+i*45;p.rect(48,y,864,43,WHITE if i%2==0 else 'ECF1F4')
        for j,(x,w,t) in enumerate(zip(cols,widths,rowdata)):
            p.text(x+12,y+11,w-22,24,t,17,RED if j==3 and i else INK,j==3 or i==0)
    p.text(48,437,864,40,'Implemented as an experimental option. The default policy was preserved.',19,TEAL,True)
    p.source='Nov30 transfer → report.json / backoff seeds42–44 / mixed_validation. Same error contract; not a new final test.'
    p.note('We connected Bilol’s variance Gate, support-consensus check and retained-evidence rules to our current samples. In mixed validation the fine summary answered 978 questions with no serious errors. Adding the transferred Gate produced 1,001 to 1,007 answers, but also five to twelve serious errors. These are previously examined development queries. The original 20k thresholds are not calibrated for our 100k setting, so this remains an experimental option.',
           'Bilol 코드의 변동 Gate, seed 지지도 합의, 보관 요약 규칙을 현재 백엔드에 실제 연결했습니다. 요약만 쓰면 978개 응답·심각 오류 0이고, 결합하면 응답은 늘지만 5~12개 오류가 생겼습니다. 기존에 살펴본 혼합 검증이며 새 최종 시험이 아닙니다. 원래 임계값이 100k에서 보정됐다는 뜻도 아니므로 기본 정책은 유지했습니다.',[integration])

    p=Page('Since midpoint','Yejun',40,'The team now has a shared interface.',
           'Current serving code, the merged chat demo, and experimental policies stay identifiable.');pages.append(p)
    p.card(48,190,272,207,'Shared backend','COUNT and SUM\nDecision + estimate\nSource + evidence',BLUE)
    p.card(344,190,272,207,'Jungu’s chat demo','English / Korean\nThree visible decisions\nOptional Gemini parsing',TEAL)
    p.card(640,190,272,207,'Experimental options','Fine summary + Bilol Gate\nPinned source versions\nNo automatic promotion',BLUE)
    p.text(48,438,864,37,'Live chat includes an extra zero-support rule; its decisions differ from frozen hybrid.',16,MUTED)
    p.source='Code snapshot: app/backend_api.py, app/bilol_backend.py, app/chat. Chat source: a626cfa; merged as 54d5db8.'
    p.note('The demo team can now call a common backend and show the decision together with its evidence. Jungu’s new bilingual chat is merged locally. Its extra zero-support rule is a demo-specific override, so historical hybrid performance numbers do not directly describe this UI policy. The fine-summary and Bilol transfer experiments are separate callable options, not automatically connected to every demo engine.',
           '팀은 공통 백엔드 응답 형식으로 판단과 근거를 함께 보여줄 수 있습니다. Jungu의 새 채팅 데모도 병합했습니다. 데모에는 생성 지지도가 0일 때 적용하는 추가 규칙이 있으므로 과거 hybrid 평가 수치와 동일한 정책이라고 말하지 않습니다. fine/Bilol 옵션을 모든 데모에 기본 연결했다고 주장하지 않습니다.',
           ['app/chat/config.json','app/chat/worker.py','app/bilol_backend.py'],
           '편집: 웹/데모 담당자는 최종 선택한 엔진과 추가 규칙 상태를 여기와 아키텍처 슬라이드에 함께 갱신하세요.')

    p=Page('Architecture','Sunghyun',60,'Prepare offline. Serve from retained evidence.');pages.append(p)
    p.rect(48,168,864,134,WHITE,radius=True)
    p.text(66,181,150,22,'OFFLINE PREPARATION',11,MUTED,True)
    for x,w,title,detail in [(66,170,'Original archive','100k flow records'),(304,230,'Generator / preparation','Train and generate; aggregate'),(610,282,'Retained evidence','Generated tables + summaries')]:
        p.text(x,220,w,28,title,17,INK,True);p.text(x,256,w,24,detail,13,MUTED)
    p.arrow(244,242,36);p.arrow(553,242,36)
    p.line(48,323,912,323,LIGHT,1)
    p.text(66,336,420,21,'ONLINE SERVING · NO ORIGINAL RECORDS',11,TEAL,True)
    for x,w,title,detail in [(66,170,'Query','Parse and validate'),(304,230,'GuardTel worker','Check model / summary evidence'),(610,282,'Decision','MODEL / SUMMARY / ABSTAIN')]:
        p.rect(x,368,w,78,WHITE,radius=True);p.text(x+12,380,w-24,25,title,18,INK,True)
        p.text(x+12,413,w-24,24,detail,12,MUTED)
    p.arrow(244,406,36);p.arrow(553,406,36)
    p.text(48,470,864,20,'Separate evaluator: compare sealed decisions with original answers offline.',14,MUTED)
    p.source='Serving sources: app/team_scale.py, app/grid_synopsis.py, app/bilol_backend.py, app/chat/worker.py.'
    p.note('The original archive is used offline to train, generate samples and build aggregate summaries. Online, only the retained evidence is loaded. The worker evaluates a validated query and chooses a model estimate, a summary result or abstention. A separate evaluator compares sealed predictions against original answers. Those true answers are never input to the online Gate. The Python audit boundary supports this separation; it is not an operating-system security proof.',
           '원본은 offline 학습·표본 생성·요약 구축에만 사용합니다. 온라인 worker는 보관된 표본·참조·요약만 읽고 MODEL/SUMMARY/ABSTAIN을 선택합니다. 정답은 예측 봉인 후 별도 평가에서만 사용하며 Gate 입력으로 주지 않습니다. Python 감사 경계이며 OS 차원의 보안을 입증했다는 주장은 아닙니다.',
           ['app/team_scale.py','app/grid_synopsis.py','app/chat/worker.py'])

    p=Page('Architecture','Sunghyun',45,'A question follows a checked path.',
           'The language interface proposes a query. Backend execution supplies the numbers.');pages.append(p)
    boxes=[(48,'1','Understand','English / Korean\nDSL, rule parser,\nor optional Gemini'),
           (272,'2','Validate','Check aggregate,\nfields, operators\nand supported scope'),
           (496,'3','Execute','Retained-only\nworker returns\nresult + evidence'),
           (720,'4','Explain','Template card\nshows decision,\nsource and reason')]
    for x,num,title,body in boxes:
        p.rect(x,193,192,210,WHITE,radius=True);p.text(x+16,211,160,28,num,16,TEAL,True)
        p.text(x+16,252,160,31,title,20,INK,True);p.text(x+16,302,160,86,body,16,MUTED)
        if x<720:p.arrow(x+198,295,20)
    p.text(48,440,864,41,'Unsupported or withheld answers stay ABSTAIN; raw estimates are separate.',18,TEAL,True)
    p.source='Chat: router.py, plan.py, worker.py, render.py. Rule-based translation derives from Sunghyun’s nlq2 work.'
    p.note('For English and Korean input, the router first tries direct commands and deterministic parsing, with optional Gemini assistance. The plan is validated before execution. Every displayed number and decision comes from backend computation, and templates format the reply. Unsupported query types remain ABSTAIN even if a raw estimate can be inspected separately. Natural-language parsing can still misunderstand intent; it is not a correctness guarantee.',
           '영어·한국어 입력은 직접 DSL과 규칙 파서를 우선 사용하고 필요하면 Gemini를 선택적으로 이용합니다. 질의 범위를 검증한 뒤 backend에서 숫자와 판단을 계산하고 템플릿으로 출력합니다. 지원 범위 밖의 값은 참고용 raw estimate가 있더라도 ABSTAIN입니다. 자연어 해석 자체의 오류 가능성은 남습니다.',
           ['app/chat/router.py','app/chat/plan.py','app/chat/render.py'])

    p=Page('Live demo','Jungu',240,dark=True);pages.append(p)
    p.text(48,83,864,62,'Live Demo — Jungu',42,WHITE,True)
    p.text(48,159,864,45,'여기서부터 데모 시연',26,LIGHT,True,font=KO_FONT)
    p.text(48,242,365,36,'Switch to the local chatbot.',23,WHITE,True)
    p.text(48,302,365,108,'01   Ask a COUNT / SUM question\n02   Inspect the source and evidence\n03   Show an abstention',17,LIGHT)
    p.text(48,445,365,32,'Target: 4 minutes',15,TEAL,True)
    image=OUT/'assets/chat_demo.png'
    if image.exists():
        p.rect(450,224,462,245,'244657',radius=True);p.img(image,458,232,446,229)
    p.note('Switch to the local chat window. Show one supported COUNT question, one byte SUM question, and an abstention or an unsupported query. Expand evidence and explain MODEL versus SUMMARY. Keep unvalidated raw estimates separate. If time is short, show only one answer and one abstention, then return directly to Conclusion.',
           '여기서 PPT를 멈추고 로컬 채팅 창으로 전환합니다. COUNT, SUM, 보류 사례를 보여주고 근거를 펼쳐 MODEL과 SUMMARY를 설명합니다. 검증 범위 밖 raw 값은 보증된 답변처럼 설명하지 않습니다. 시간이 부족하면 정상 응답 하나와 보류 하나만 보여주고 Conclusion으로 돌아옵니다.',
           ['app/chat/server.py','app/chat/config.json'],
           'Jungu 편집 메모: 최종 시연 질문을 실제 엔진에서 미리 확인하세요. 데모 전환까지 약9분20초, 데모4분, 결론40초로 합계14분입니다. 15분 상한 대비1분 여유입니다. 네트워크 없이 --no-llm으로도 동작하며 실제 Gemini 경로는 별도 점검이 필요합니다. 명령: python -B -m app.chat.server --port 8890 --no-llm. 종료: Ctrl+C. 채팅 zero_support_guard는 평가된 hybrid에 없는 데모 규칙입니다.')

    p=Page('Conclusion','Bilol',40,'Retain evidence.\nAnswer selectively. Show uncertainty.');pages.append(p)
    p.card(48,191,272,187,'What we built','An executable\nretained-only pipeline\nwith visible decisions.',BLUE)
    p.card(344,191,272,187,'What we found','Compact summaries\nare a strong baseline\nfor these workloads.',TEAL)
    p.card(640,191,272,187,'What remains','Model fallback adds\nuseful answers, but\nreliable gating is open.',RED)
    p.text(48,415,864,49,'Scope: one archive, fixed COUNT/SUM workloads, and non-private retained evidence.',17,MUTED)
    p.text(48,473,864,29,'Thank you.  Questions?',19,TEAL,True)
    p.note('We built a working system that answers from retained evidence and exposes its decisions. Our strongest result is the compact summary baseline for the checked workloads. Model answers can add value, and interval checks reduce some errors, but selecting additional answers reliably is still unresolved. Our results concern one archive and fixed query families, with no differential-privacy guarantee.',
           '원본 없이 보관 근거로 답하고 판단을 보여주는 실행 시스템을 구현했습니다. 현재 가장 강한 결과는 검사한 질의에서의 작은 요약 통계입니다. 모델은 추가 답변을 제공할 수 있고 구간 검사는 일부 오류를 줄이지만 신뢰할 추가 답변을 고르는 Gate는 해결되지 않았습니다. 한 아카이브와 고정 질의군에 대한 비사설 결과입니다.',[base,integration])
    assert len(pages)==14 and sum(p.seconds for p in pages)==840
    return pages


def rgb(value):return RGBColor.from_string(value)


def create_pptx(pages,path):
    prs=Presentation();prs.slide_width=Pt(W);prs.slide_height=Pt(H)
    prs.core_properties.title='GuardTel — Final Presentation · Collaborative Draft'
    prs.core_properties.subject='15-minute slot including a four-minute live demo'
    prs.core_properties.author='GuardTel Team: Bilol, Yejun, Sunghyun, Jungu'
    prs.core_properties.keywords='editable; English slides; Korean and English speaker notes; non-private; no new final scoring'
    for i,page in enumerate(pages,1):
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        for op in page.ops:
            x,y=op['x'],op['y']
            if op['kind']=='rect':
                shape=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if op['radius'] else MSO_SHAPE.RECTANGLE,
                    Pt(x),Pt(y),Pt(op['w']),Pt(op['h']))
                if op['radius']:shape.adjustments[0]=.08
                shape.fill.solid();shape.fill.fore_color.rgb=rgb(op['fill'])
                if op['line']:shape.line.color.rgb=rgb(op['line'])
                else:shape.line.fill.background()
            elif op['kind']=='text':
                shape=slide.shapes.add_textbox(Pt(x),Pt(y),Pt(op['w']),Pt(op['h']))
                tf=shape.text_frame;tf.clear();tf.word_wrap=False;tf.auto_size=MSO_AUTO_SIZE.NONE
                tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
                tf.vertical_anchor=MSO_ANCHOR.TOP
                for j,line in enumerate(op['text'].split('\n')):
                    para=tf.paragraphs[0] if j==0 else tf.add_paragraph()
                    para.text=line;para.font.name=op['font'];para.font.size=Pt(op['size'])
                    para.font.bold=op['bold'];para.font.color.rgb=rgb(op['color'])
                    para.space_before=Pt(0);para.space_after=Pt(0);para.line_spacing=Pt(op['size']*1.16)
                    para.alignment=PP_ALIGN.RIGHT if op['align']=='right' else PP_ALIGN.LEFT
            elif op['kind']=='line':
                shape=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x),Pt(y),Pt(op['x2']),Pt(op['y2']))
                shape.line.color.rgb=rgb(op['color']);shape.line.width=Pt(op['width'])
            elif op['kind']=='triangle':
                shape=slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE,Pt(x),Pt(y),Pt(op['w']),Pt(op['h']))
                shape.rotation=90;shape.fill.solid();shape.fill.fore_color.rgb=rgb(op['fill']);shape.line.fill.background()
            elif op['kind']=='image':
                # Crop into the preview window without stretching the real capture.
                from pptx.enum.shapes import PP_PLACEHOLDER
                pic=slide.shapes.add_picture(op['path'],Pt(x),Pt(y),height=Pt(op['h']))
                if pic.width>Pt(op['w']):
                    excess=(pic.width-Pt(op['w']))/pic.width/2
                    pic.crop_left=pic.crop_right=excess;pic.width=Pt(op['w'])
        footer=slide.shapes.add_textbox(Pt(48),Pt(511),Pt(800),Pt(16))
        p=footer.text_frame.paragraphs[0];p.text=page.source or 'GuardTel  |  CSE 310  |  Collaborative draft'
        p.font.name=FONT;p.font.size=Pt(8);p.font.color.rgb=rgb(LIGHT if page.dark else MUTED)
        footer.text_frame.margin_left=footer.text_frame.margin_top=0
        num=slide.shapes.add_textbox(Pt(865),Pt(510),Pt(47),Pt(20));p=num.text_frame.paragraphs[0]
        p.text=f'{i:02d} / 14';p.font.name=FONT;p.font.size=Pt(10);p.font.color.rgb=rgb(LIGHT if page.dark else MUTED)
        num.text_frame.margin_left=num.text_frame.margin_top=0
        elapsed=sum(s.seconds for s in pages[:i-1])
        note=(f'OWNER: {page.owner} | SECTION: {page.section}\n'
              f'TARGET: {page.seconds}s | starts {elapsed//60}:{elapsed%60:02d}\n'
              'Total planned:14:00 including demo4:00; buffer1:00 before the15:00 limit.\n\n'
              'EN — Suggested speaking text\n'+page.english+'\n\n'
              'KO — 설명 및 편집 메모\n'+page.korean+'\n\n'+getattr(page,'extra','')+'\n\n'
              'EVIDENCE / CODE REFERENCES\n'+'\n'.join(page.references)+'\n\n'
              'EDITING: text, bars, tables and diagrams are native editable shapes. '
              'The demo image is a real captured screenshot. Keep evaluation scopes and absolute floors with the numbers. '
              'Non-private; no PrvTel paper numerical reproduction; no new final execution for this deck.')
        slide.notes_slide.notes_text_frame.text=note
    prs.save(path)


def create_pdf_preview(pages,path):
    regular=fitz.Font(fontfile='/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf')
    bold=fitz.Font(fontfile='/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf')
    korean=fitz.Font(fontfile='/home/yjlee/.local/share/fonts/Pretendard/Pretendard-Regular.otf')
    def color(h):return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
    doc=fitz.open();issues=[]
    for index,page in enumerate(pages,1):
        pdf=doc.new_page(width=W,height=H);tw=fitz.TextWriter(pdf.rect)
        for op in page.ops:
            x,y=op['x'],op['y'];kind=op['kind']
            if kind=='rect':
                pdf.draw_rect(fitz.Rect(x,y,x+op['w'],y+op['h']),color=color(op['line']) if op['line'] else None,
                              fill=color(op['fill']),width=.7)
            elif kind=='text':
                font=korean if op['font']==KO_FONT else bold if op['bold'] else regular
                for j,line in enumerate(op['text'].split('\n')):
                    length=font.text_length(line,fontsize=op['size'])
                    if length>op['w']+.5:issues.append(dict(slide=index,text=line,problem='width',actual=length,limit=op['w']))
                    xx=x+op['w']-length if op['align']=='right' else x
                    writer=fitz.TextWriter(pdf.rect)
                    writer.append((xx,y+op['size']*.91+j*op['size']*1.16),line,font=font,fontsize=op['size'])
                    writer.write_text(pdf,color=color(op['color']))
                height=len(op['text'].split('\n'))*op['size']*1.16
                if height>op['h']+3:issues.append(dict(slide=index,text=op['text'],problem='height',actual=height,limit=op['h']))
            elif kind=='line':pdf.draw_line((x,y),(op['x2'],op['y2']),color=color(op['color']),width=op['width'])
            elif kind=='triangle':
                shape=pdf.new_shape();shape.draw_polyline([(x,y),(x+op['w'],y+op['h']/2),(x,y+op['h']),(x,y)])
                shape.finish(color=None,fill=color(op['fill']));shape.commit()
            elif kind=='image':pdf.insert_image(fitz.Rect(x,y,x+op['w'],y+op['h']),filename=op['path'],keep_proportion=True)
        pdf.insert_text((48,520),page.source or 'GuardTel  |  CSE 310  |  Collaborative draft',fontsize=8,
                        fontname='helv',color=color(LIGHT if page.dark else MUTED))
        pdf.insert_text((865,520),f'{index:02d} / 14',fontsize=10,fontname='helv',color=color(LIGHT if page.dark else MUTED))
    doc.save(path,garbage=4,deflate=True)
    return issues


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replace-generated',action='store_true')
    args=parser.parse_args();OUT.mkdir(parents=True,exist_ok=True)
    pptx=OUT/'GuardTel_Final_Team_Draft.pptx';pdf=OUT/'GuardTel_Final_Team_Draft.pdf'
    if pptx.exists() and not args.replace_generated:raise FileExistsError('Preserve edited PPTX; choose --replace-generated explicitly')
    pages=build_pages();create_pptx(pages,pptx);issues=create_pdf_preview(pages,pdf)
    (OUT/'claims.json').write_text(json.dumps(dict(scope='Final-presentation draft: separate frozen-final and exploratory evidence',claims=CLAIMS),indent=2)+'\n')
    provenance=dict(presentation_version='team-draft-v1',evidence_snapshot_date='2026-11-30',
        source_files_sha256=SOURCES,generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        language=dict(slides='English; Korean live-demo marker',speaker_notes='English and Korean'),
        slides=14,planned_seconds=840,live_demo_seconds=240,limit_seconds=900,
        final_slide='Conclusion',shape_layout_issues=issues,
        preview_renderer='PyMuPDF mirror of scene geometry; native PPTX export preferred when available',
        editable_content='Native PowerPoint text, bars, tables, and diagrams; demo capture is an image',
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,new_final_queries_executed=0)
    (OUT/'provenance.json').write_text(json.dumps(provenance,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(dict(pptx=str(pptx),pdf=str(pdf),slides=len(pages),layout_issues=issues),ensure_ascii=False))


if __name__=='__main__':main()
