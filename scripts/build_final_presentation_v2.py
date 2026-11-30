#!/usr/bin/env python3
"""Revised 15-minute team deck: introduction, stats, progress, architecture, demo, conclusion.

Uses preserved v1 drawing primitives, aggregate evidence, and unscored current
chat examples. Never reads original records or executes a closed final suite.
The original team-editable deck is preserved.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import build_final_presentation as base

OUT=ROOT/'docs/final_presentation_2026-12-01'
Page=base.Page
NAVY,TEAL,BLUE,RED=base.NAVY,base.TEAL,base.BLUE,base.RED
WHITE,INK,MUTED,PALE,LIGHT=base.WHITE,base.INK,base.MUTED,base.PALE,base.LIGHT


def footer(page,text):page.source=text


def make_pages():
    base.CLAIMS.clear();base.SOURCES.clear()
    val=base.value
    demo='docs/final_presentation_2026-12-01/demo_examples.json'
    examples=base.read(demo)['queries']
    model=val(demo,['queries',0,'cards',0,'number'])
    model_shown=int(model+.5)  # Match the chat card's JavaScript Math.round display.
    summary=val(demo,['queries',1,'cards',0,'number'])
    assert examples[0]['cards'][0]['decision']=='answer'
    assert examples[1]['cards'][0]['decision']=='summary'
    assert examples[5]['cards'][0]['decision']=='abstain'
    historical='docs/results/final_demo_2026-11-26.json'
    count=val(historical,['final','unique_queries'])
    rows=[]
    for key,label in [('answer_all','Model / no Gate'),('g2','Gate only'),
                      ('summary_only','Earlier summary only'),('hybrid','GuardTel hybrid')]:
        rows.append((label,val(historical,['final','metrics',key,'coverage']),
                     val(historical,['final','metrics',key,'serious_rate_among_answers'])))
    research='docs/results/guard_refinement_2026-11-27/evidence.json'
    pub=val(research,['summaries','public_fine','reserved_public','answered'])
    off=val(research,['summaries','public_fine','reserved_midpoint','answered'])
    total=val(research,['summaries','public_fine','reserved_public','queries'])
    assert total==val(research,['summaries','public_fine','reserved_midpoint','queries'])
    for suite in ('reserved_public','reserved_midpoint'):
        assert val(research,['summaries','public_fine',suite,'serious_errors'])==0
    size=val(research,['summary_costs','public_fine','common_deflate6_bytes'])
    strength='docs/results/team_strengthening_2026-11-27.json'
    before=val(strength,['mean_per_seed','native','development','normalized_model_sum_error'])
    after=val(strength,['mean_per_seed','context_backoff','development','normalized_model_sum_error'])
    risk_before=val(research,['combined_final_backoff_controls','public_medium','g2_fallback','risk'])
    risk_after=val(research,['combined_final_backoff_controls','public_medium','projected_g2','risk'])
    coverage=val(research,['combined_final_backoff_controls','public_medium','projected_g2','coverage'])
    assert coverage==val(research,['combined_final_backoff_controls','public_medium','g2_fallback','coverage'])
    contract='artifacts/serving/final_demo_v1/serving_index.json'
    archive=val(contract,['contract','archive_rows'])
    pages=[]

    p=Page('Brief introduction','Bilol',15,dark=True);pages.append(p)
    p.text(48,91,864,69,'GuardTel',52,WHITE,True)
    p.text(48,170,864,102,'Network statistics\nfrom retained evidence',35,WHITE,True)
    p.text(48,309,864,33,'PrvTel generates. GuardTel checks. The demo explains.',20,LIGHT)
    p.line(48,374,912,374,'355363')
    p.text(48,400,864,32,'Bilol  /  Yejun  /  Sunghyun  /  Jungu',19,WHITE)
    p.text(48,450,864,23,'CSE 310  |  Final presentation  |  15 minutes including live demo',12,LIGHT)
    p.note('Our project is GuardTel. We answer network-statistics questions using retained generated data and summaries, while the online service cannot read the original flow records.',
           'GuardTel은 원본 flow 기록을 온라인에서 읽지 않고, 저장한 생성 데이터와 요약 통계로 네트워크 통계 질문에 답하는 프로젝트입니다.')

    p=Page('Brief introduction','Bilol',45,'Our topic and what we implemented',
           'How can we answer a network query without reading the original flow archive online?');pages.append(p)
    p.rect(48,185,864,72,WHITE,radius=True)
    p.text(68,203,824,35,'“How many TCP flows were there?”',25,INK,True)
    p.card(48,290,272,139,'PrvTel','Generates synthetic\nnetwork-flow records.',BLUE)
    p.card(344,290,272,139,'GuardTel','Selects a model answer,\na summary, or abstention.',TEAL)
    p.card(640,290,272,139,'Interactive demo','Accepts English / Korean;\nshows answers and evidence.',BLUE)
    p.text(48,456,864,26,'COUNT measures flow count. SUM(IN_BYTES) measures traffic volume.',17,MUTED)
    p.note('We implemented three connected parts. PrvTel generates synthetic network records. GuardTel checks retained evidence and chooses a model answer, a summary answer, or abstention. The web demo lets a user ask in English or Korean and inspect the reason. Our validated numeric query scope is COUNT and SUM of incoming bytes.',
           'PrvTel은 합성 flow 기록을 생성하고, GuardTel은 보관 근거를 검사해 모델 응답·요약 응답·보류 중 하나를 선택합니다. 웹에서는 영어·한국어 질문과 판단 근거 확인을 지원합니다. 현재 검증한 숫자 질의는 COUNT와 SUM(IN_BYTES)입니다.',
           ['app/chat/worker.py','app/chat/router.py','app/backend_api.py'])

    p=Page('Overall stats','Bilol',50,'What the demo actually returns',
           'Illustrative current chat outputs — these examples do not measure accuracy.');pages.append(p)
    specs=[(48,'MODEL','Count TCP flows',f'{model_shown:,}','flows','Generated-table estimate',BLUE),
           (344,'SUMMARY','Count UDP flows',f'{round(summary):,}','flows','Retained-summary estimate',TEAL),
           (640,'ABSTAIN','Bytes on destination port 443','Withheld','','No accepted numeric answer',RED)]
    for x,decision,query,number,unit,detail,color in specs:
        p.rect(x,190,272,239,WHITE,radius=True);p.rect(x,190,272,5,color)
        p.text(x+18,211,236,28,decision,17,color,True)
        p.text(x+18,259,236,47,query,16,INK,True)
        p.text(x+18,324,236,49,number,32,color,True)
        if unit:p.text(x+18,369,236,21,unit,14,MUTED)
        p.text(x+18,401,236,22,detail,13,MUTED)
    p.text(48,454,864,31,'An abstention is a decision to withhold an answer, not an answer of zero.',17,INK)
    footer(p,'Actual chat examples: demo_examples.json; no original truth or Gemini calls. Raw estimates remain separate and hidden by default.')
    p.note('These are actual outputs from the current chat. A TCP count uses a model estimate of about 78,591 flows. A UDP count uses a retained summary of about 22,705 flows. The byte query for destination port 443 is withheld. An abstention does not mean the true value is zero. These examples illustrate behavior; they are not enough to calculate error rate.',
           '현재 채팅에서 실제 확인한 결과입니다. TCP 건수는 MODEL 약78,591, UDP 건수는 SUMMARY 약22,705로 나옵니다. 목적지443의 byte 합계는 ABSTAIN입니다. 보류는 정답이0이라는 뜻이 아닙니다. 예시3개만으로 오류율을 계산하지 않고, 다음 장의 고정 평가로 수치를 설명합니다.',[demo])

    p=Page('Overall stats','Bilol',70,'Coverage and error rate: the baseline',
           f'{count} fixed final queries · mean over three training seeds · historical frozen policy');pages.append(p)
    p.text(48,181,290,23,'METHOD',12,MUTED,True)
    p.text(371,181,330,23,'ANSWER COVERAGE',12,MUTED,True)
    p.text(739,181,173,23,'SERIOUS-ERROR RATE',12,MUTED,True)
    for i,(label,cov,risk) in enumerate(rows):
        y=222+i*49;selected=i==3
        p.rect(48,y-8,864,46,WHITE if selected else 'EDF2F5',radius=selected)
        p.text(60,y,284,26,label,17,INK,selected)
        p.rect(371,y+4,232,20,PALE,radius=True)
        p.rect(371,y+4,232*cov,20,TEAL if selected else BLUE,radius=True)
        p.text(620,y,110,27,f'{cov*100:.1f}%',20,TEAL if selected else INK,True)
        p.text(773,y,131,27,f'{risk*100:.1f}%',20,RED,True)
    p.text(48,437,864,29,'Coverage = answered / all queries. Error rate = serious errors / answered.',16,INK)
    p.text(48,472,864,23,'The current chat adds a zero-support rule; these historical rates are not a re-evaluation of that rule.',13,MUTED)
    footer(p,'Final144 snapshot: final_demo_2026-11-26.json. Error limit: relative50%; absolute floors COUNT10, SUM49,368.737 bytes.')
    p.note('The original frozen hybrid answered about 80.8% of the 144 final queries, with about 18.3% serious errors among its answers, averaged over three seeds. Gate alone answered about 72.0%, with 29.2% serious errors. Summary alone answered fewer questions. These are the historical operating points, not equal-coverage comparisons. The current chat adds a zero-support override, so we do not claim that these rates revalidate the newer UI policy.',
           '144개 고정 최종 질의를 세 seed로 평가한 과거 동결 결과입니다. Hybrid는 응답률80.8%, 응답 중 심각 오류율18.3%이고, Gate 단독은72.0%·29.2%였습니다. 각 정책의 자기 운영점 비교이지 응답률을 맞춘 인과 비교가 아닙니다. 현재 채팅에는 지지도0 추가 규칙이 있어 이 수치를 새UI 정책 재평가라고 설명하지 않습니다.',[historical],
           '심각 오류 기준: abs(estimate-truth)>max(0.5*abs(truth),floor). COUNT floor10, SUM floor49,368.737B. 실제 시연 사례와 전체 평가 통계를 구분하세요.')

    p=Page('Overall stats','Bilol',60,'The fine summary answered most checked queries.',
           'Separate 576-query final experiment · fine synopsis · not the chat’s default summary');pages.append(p)
    for y,label,answered in [(219,'Public-grid queries',pub),(320,'Between-grid queries',off)]:
        p.text(48,y-28,500,27,label,19,INK,True)
        p.rect(48,y+10,526,29,PALE,radius=True)
        p.rect(48,y+10,526*answered/total,29,TEAL,radius=True)
        p.text(48,y+50,526,26,f'{answered}/{total} answered  ·  {100*answered/total:.1f}% coverage',17,INK)
    p.rect(626,190,286,232,WHITE,radius=True)
    p.text(648,211,242,66,'0',52,TEAL,True)
    p.text(648,279,242,51,'serious errors\non answered queries',18,INK,True)
    p.text(648,358,242,34,f'{size:,} retained bytes',19,INK,True)
    p.text(48,456,864,29,'Zero serious errors does not mean every answer is exact.',17,MUTED)
    footer(p,'Nov27 final: guard_refinement/evidence.json. Same error tolerance. Storage: compressed summary components, excluding runtime.')
    p.note('We also evaluated a stronger fine summary in a separate frozen 576-query experiment. It answered all 288 public-grid queries and 257 of 288 between-grid queries, with zero serious errors at the same tolerance. Some answers are approximate. The retained summary components occupy 17,337 compressed bytes. This is a different summary experiment, not the summary currently selected in the chat UI.',
           '별도576개 최종 실험에서는 더 강한 fine 요약이 공개 경계288/288, 경계 사이257/288에 답하고 같은 기준의 심각 오류0을 기록했습니다. 일부는 근삿값이며17,337B는 압축된 요약 구성요소만의 용량입니다. 이 fine 요약이 현재 채팅 기본 summary라고 설명하지 않습니다.',[research])

    p=Page('Since midpoint','Yejun',40,'What changed after midpoint?',
           'We moved from separate pilot experiments to a shared, testable pipeline.');pages.append(p)
    p.text(48,190,220,28,'AT MIDPOINT',12,MUTED,True)
    p.text(48,236,220,137,'20k-record pilot\nSeparate experiments\nBasic demonstration',21,INK,True)
    p.arrow(293,287,48,TEAL)
    for i,(label,detail) in enumerate([
        ('Larger evaluation',f'{archive:,} flows; repeated seed comparisons.'),
        ('Stronger methods','Byte prediction, summaries and interval checks.'),
        ('Shared system','Common backend plus bilingual chat interface.'),
        ('Clearer validation','Frozen tests and separate offline scoring.')]):
        y=190+i*66;p.text(383,y,529,27,label,19,TEAL,True)
        p.text(383,y+31,529,29,detail,16,MUTED)
    footer(p,'Midpoint archive: docs/midpoint_2026-11-18/presented. Current evidence: Nov22–Nov30 published result snapshots.')
    p.note('At midpoint we had a smaller pilot, separate experiments and a basic demo. Since then, our team expanded to 100,000 flows, repeated comparisons across seeds, added stronger byte and summary methods, and connected a common backend to a bilingual chat interface. We also separated offline scoring from online decisions.',
           '중간점검 때는 작은pilot과 개인 실험·기본 데모가 있었습니다. 이후100k확장, seed반복, byte·요약 보강, 공통 백엔드와 영어·한국어 채팅을 연결했습니다. 이 장은 팀 전체 진행상황입니다. 데모UI 구현은 Jungu, 자연어 파서는 Sunghyun의 기여임을 구분합니다.',[historical,research,'app/chat/server.py'])

    p=Page('Since midpoint','Yejun',45,'Multiple seeds help check stability.',
           'One primary estimate; other training seeds provide supporting checks.');pages.append(p)
    p.card(48,190,272,167,'Primary model','Generates many batches.\nProvides the main estimate.',BLUE)
    p.card(48,377,272,94,'Other trained seeds','Provide saved reference tables.',TEAL)
    p.arrow(337,274,34);p.line(337,423,355,423);p.line(355,423,355,284)
    p.card(390,219,248,190,'Compare evidence','Matching-row support\nBetween-seed disagreement\nSummary consistency',TEAL)
    p.arrow(654,313,27)
    p.card(698,219,214,190,'GuardTel','Answer, use summary,\nor abstain.',BLUE)
    p.text(390,440,522,33,'Agreement is a signal, not proof of correctness.',18,INK,True)
    footer(p,'Current scale backend: team_scale.py. Training seeds42/43/44 differ from sampling seeds used within one model.')
    p.note('We repeated experiments using training seeds 42, 43 and 44. This differs from drawing many batches from one model. The primary model supplies an estimate; saved outputs from the other training seeds provide disagreement and support checks. We can reuse saved tables without running live GPU inference. Agreement alone is not proof, because all models can share a blind spot.',
           '학습seed42·43·44의 반복과 한 모델에서 여러 표본을 뽑는 것은 다릅니다. 주모델이 추정값을 내고 다른 학습seed의 저장 표본이 불일치·지지도 검사에 쓰입니다. 실시간GPU 없이 저장표를 활용하며, 여러 모델이 함께 틀릴 수 있으므로 합의를 정답 보장으로 설명하지 않습니다.',
           ['app/team_scale.py',contract,'app/bilol_backend.py'])

    p=Page('Since midpoint','Yejun',45,'PrvTel and GuardTel were both strengthened.',
           'The improvements address different problems and use separate evaluation scopes.');pages.append(p)
    p.rect(48,190,414,230,WHITE,radius=True);p.rect(498,190,414,230,WHITE,radius=True)
    p.text(68,210,374,31,'PrvTel: byte prediction',23,BLUE,True)
    p.text(68,258,374,59,'Protocol + destination-port context\nhelp predict generated byte volume.',17,MUTED)
    p.text(68,331,374,43,f'{before:.3f}  →  {after:.3f}',31,BLUE,True)
    p.text(68,383,374,26,f'{100*(1-after/before):.1f}% lower model SUM error · development',15,INK,True)
    p.text(518,210,374,31,'GuardTel: summary bounds',23,TEAL,True)
    p.text(518,258,374,59,'Repair fallback estimates using\nretained summary intervals.',17,MUTED)
    p.text(518,331,374,43,f'{risk_before*100:.2f}%  →  {risk_after*100:.2f}%',31,TEAL,True)
    p.text(518,383,374,26,f'Serious-error rate · same {100*coverage:.2f}% coverage',15,INK,True)
    p.text(48,451,864,32,'More stable or more accurate averages still do not guarantee reliable gating.',17,MUTED)
    footer(p,'Left: Nov27 development, mean3seeds, SUM error / archive total bytes. Right: frozen final576, medium summary + backoff, pooled decisions.')
    p.note('For PrvTel, the context byte method reduced normalized model SUM error from 1.014 to 0.113 on the development queries. For GuardTel, a separate frozen comparison projected model estimates into summary bounds, reducing serious-error rate from 6.03% to 4.38% at the same coverage. These are different evaluations, and neither result establishes that every additional Gate answer is safe.',
           'PrvTel은 context byte 방식으로 개발 질의의 모델SUM 정규화 오차가1.014→0.113으로 줄었습니다. GuardTel은 별도동결 비교에서 구간보정을 통해 같은 응답률로 심각 오류율6.03→4.38%로 줄였습니다. 두 수치는 서로 다른 평가이며 새로운 안전Gate를 완성했다는 뜻은 아닙니다.',[strength,research])

    p=Page('Since midpoint','Yejun',35,'The demo became easier to use and inspect.',
           'Team integration: Jungu’s chat UI, Sunghyun’s rule parser, and the shared backend.');pages.append(p)
    p.rect(48,190,489,263,WHITE,radius=True)
    p.img(ROOT/'docs/final_presentation_2026-11-30/assets/chat_demo.png',57,198,471,245)
    for y,title,body in [(195,'Natural-language input','English / Korean; rule fallback.'),
                         (275,'Visible decisions','MODEL, SUMMARY or ABSTAIN.'),
                         (355,'Inspectable evidence','Executed query, source and reasons.')]:
        p.text(575,y,337,30,title,21,TEAL,True);p.text(575,y+38,337,40,body,16,MUTED)
    p.text(48,471,864,22,'Backend interface: decision + estimate + source + evidence.',15,INK)
    footer(p,'Actual merged chat capture; no Gemini calls during capture. Current chat includes a separate zero-support override.')
    p.note('The team replaced a basic demonstration with a bilingual chat experience. Users can ask a question, see a clear decision and inspect the source and reasoning. The backend returns a common structured response. Jungu implemented the chat UI, Sunghyun contributed the rule parser, and the backend integration connects the parts. This UI improvement should not be confused with a newly measured accuracy gain.',
           '팀은 기본 데모에서 영어·한국어 채팅, 명확한세판단, 근거확인 기능으로 발전했습니다. Jungu가UI를, Sunghyun이규칙파서를 구현했고 공통백엔드가 이들을 연결합니다. 사용성이 좋아진 것과 새정확도 향상 입증은 구분합니다.',
           ['app/chat/server.py','app/chat/router.py','app/chat/render.py'])

    p=Page('Whole architecture','Sunghyun',55,'From a user question to a checked answer',
           'Gemini optionally helps interpret the question; the backend computes the numbers.');pages.append(p)
    boxes=[(48,'1','User question','English / Korean\nnatural language'),
           (224,'2','Query parser','Gemini or rules\ncreate a query plan'),
           (400,'3','Query execution','Validated query\non saved flow tables'),
           (576,'4','GuardTel','Check model signals\nand summaries'),
           (752,'5','Response','Templates build text\nand cards for the user')]
    for x,num,title,body in boxes:
        p.rect(x,192,160,160,WHITE,radius=True)
        p.text(x+12,205,136,23,num,13,TEAL,True)
        p.text(x+12,245,136,26,title,17,INK,True)
        p.text(x+12,288,136,51,body,14,MUTED)
        if x<752:p.arrow(x+164,273,10)
    p.rect(48,386,864,69,'E6EDF1',radius=True)
    p.text(65,398,221,44,'OFFLINE PREPARATION\nOriginal records stay here.',13,MUTED,True)
    p.text(310,398,275,44,'PrvTel → saved synthetic tables\nused by the query executor',14,INK)
    p.text(644,398,250,44,'Retained summaries\nused by GuardTel',14,INK)
    p.line(480,386,480,356,BLUE,1.5);p.line(656,386,656,356,TEAL,1.5)
    p.text(48,474,864,22,'The live demo queries saved PrvTel outputs; it does not retrain or run the generator per question.',13,MUTED)
    footer(p,'Code: chat/router.py → plan.py → worker.py → backend → render.py. Output text is templated, not a second Gemini call.')
    p.note('The user asks in English or Korean. Rules or optional Gemini convert the intent into a structured query plan. We validate it and execute COUNT or SUM on saved PrvTel-generated tables. GuardTel checks the estimate against support, seed disagreement and available summaries. Templates build the final text and card. PrvTel generation happens offline. Gemini does not compute the statistics, and the current implementation does not call Gemini a second time to rewrite the final answer.',
           '사용자질문→규칙/Gemini 해석→구조화질의검증→저장된PrvTel 생성표에COUNT/SUM 실행→GuardTel 검사→템플릿 문장·카드→사용자 순서입니다. PrvTel 생성은offline이며 질문마다재학습하지않습니다. 현재Gemini는 선택적질문해석이고 결과문장변환을위한두번째Gemini 호출은 구현하지않았습니다.',
           ['app/chat/router.py','app/chat/plan.py','app/chat/worker.py','app/chat/render.py'])

    p=Page('Whole architecture','Sunghyun',55,'How GuardTel chooses the result',
           'The decision uses retained evidence; original answers enter only separate offline evaluation.');pages.append(p)
    p.card(48,187,272,121,'Model evidence','Estimate and support;\nbetween-seed disagreement.',BLUE)
    p.card(344,187,272,121,'Summary evidence','Supported aggregates,\nprecision and model conflict.',TEAL)
    p.card(640,187,272,121,'Decision checks','Gate + summary routing;\nextra chat zero-support check.',BLUE)
    p.arrow(305,331,29);p.line(178,312,178,331);p.line(178,331,305,331)
    p.line(478,312,478,340);p.line(778,312,778,331);p.line(631,331,778,331)
    for x,title,body,color in [(48,'MODEL','Accepted model estimate;\nno blocking summary conflict.',BLUE),
                               (344,'SUMMARY','Supported summary passes\nthe routing checks.',TEAL),
                               (640,'ABSTAIN','No accepted answer, or\noutside the validated scope.',RED)]:
        p.rect(x,366,272,101,WHITE,radius=True);p.rect(x,366,272,4,color)
        p.text(x+18,381,236,26,title,17,color,True);p.text(x+18,420,236,42,body,14,MUTED)
    footer(p,'Actual hybrid route: team_hybrid_v2.py; chat override: chat/router.py. No rule certifies every model answer.')
    p.note('GuardTel combines the model estimate and risk signals with retained summary evidence. It may show the model estimate, replace it with a supported summary, or withhold the answer. The chat adds a zero-support check, and its evidence explains any override. These checks reduce specific failures; they do not prove all accepted model answers correct. Original query answers are used only in offline evaluation.',
           '모델의추정·지지도·seed불일치와 보관요약의지원범위·정밀도·충돌을 함께 검사합니다. 모델값을 보이거나 요약으로대체하거나 보류합니다. 채팅의지지도0 추가규칙도근거에표시합니다. 모든모델답변의정확성을보장하는검사는아니며 원본정답은offline평가에만사용합니다.',
           ['app/team_hybrid_v2.py','app/team_scale.py','app/chat/router.py'])

    p=Page('Whole architecture','Sunghyun',45,'One question, end to end',
           'Natural language becomes a structured query, then a readable answer.');pages.append(p)
    p.rect(48,188,864,74,WHITE,radius=True)
    p.text(67,201,210,23,'USER LANGUAGE',11,MUTED,True)
    p.text(310,210,582,37,'“How many TCP flows are there?”',23,INK,True)
    p.rect(48,286,864,74,WHITE,radius=True)
    p.text(67,299,210,23,'VALIDATED QUERY',11,TEAL,True)
    p.text(310,308,582,35,'count where PROTOCOL = 6',24,TEAL,True)
    p.rect(48,384,864,85,WHITE,radius=True)
    p.text(67,397,210,23,'TEMPLATED RESPONSE',11,MUTED,True)
    p.text(310,401,582,36,f'About {model_shown:,} flows.',25,INK,True)
    p.text(310,438,582,24,'MODEL · generated-table estimate · evidence available',13,MUTED)
    footer(p,'Actual current example from demo_examples.json. Numeric estimate comes from the backend, not the language model.')
    p.note('For example, the English TCP question becomes a validated count query with protocol equal to six. The query runs on retained generated tables, GuardTel selects the model answer, and the card displays about 78,591 flows. The structured query bridges natural language and the numeric backend. Rules can handle this example without a Gemini request.',
           'TCP 건수질문은PROTOCOL=6의COUNT질의가됩니다. 생성표조회와GuardTel검사후카드가약78,591flows로표시합니다. 구조화질의가사람의질문과숫자계산백엔드를연결합니다. 이예시는규칙파서만으로처리할수있습니다.',[demo,'app/chat/plan.py','app/chat/render.py'])

    p=Page('Demo','Jungu',240,dark=True);pages.append(p)
    p.text(48,89,864,61,'Live Demo — Jungu',42,WHITE,True)
    p.text(48,167,864,45,'여기서부터 데모 시연',26,LIGHT,True,font=base.KO_FONT)
    p.text(48,246,402,38,'Switch to the local chatbot.',24,WHITE,True)
    p.text(48,307,402,96,'01  Ask a TCP count question\n02  Show a summary answer\n03  Inspect an abstention and evidence',17,LIGHT)
    p.text(48,453,402,28,'Demo budget: 4 minutes',16,TEAL,True)
    p.rect(474,235,438,234,'244657',radius=True)
    p.img(ROOT/'docs/final_presentation_2026-11-30/assets/chat_demo.png',482,242,422,219)
    p.note('Switch to the live chatbot. Show a TCP count model answer, a UDP count summary answer, and the withheld byte query for destination port 443. Expand the evidence so the audience can see the source and executed query. Keep raw estimates separate. Return to the final Conclusion slide at the end of four minutes.',
           'TCP건수MODEL→UDP건수SUMMARY→목적지443의byte합계ABSTAIN을시연합니다. 근거와실행질의를펼칩니다. raw참고값과승인된답변을구분합니다.4분안에마지막Conclusion으로돌아옵니다.',[demo,'app/chat/server.py'],
           '시연질의: count where PROTOCOL = 6 / count where PROTOCOL = 17 / sum IN_BYTES where L4_DST_PORT = 443. 총시간14분(전환전9:20+데모4:00+결론0:40),15분상한에1분여유. 실제Gemini경로는별도확인이필요하며 --no-llm으로도시연가능. 데모팀이최종엔진을바꾸면질의별결과를다시확인하세요.')

    p=Page('Conclusion','Bilol',40,'What we built, learned, and still need');pages.append(p)
    p.card(48,190,272,197,'Built','A bilingual interface\nfor retained-only\nnetwork-statistics queries.',BLUE)
    p.card(344,190,272,197,'Learned','Summaries are strong.\nModels add flexibility.\nEvidence checks matter.',TEAL)
    p.card(640,190,272,197,'Still open','Reliable extra answers\nacross seeds, workloads\nand new datasets.',RED)
    p.text(48,425,864,37,'Our contribution: a working pipeline and measured trade-offs, with visible uncertainty.',18,INK,True)
    p.text(48,476,864,25,'Thank you. Questions?',19,TEAL,True)
    footer(p,'Scope: one archive; fixed COUNT/SUM workloads; non-private. Zero serious errors is not universal correctness.')
    p.note('We built a working bilingual pipeline that answers network-statistics questions from retained evidence. We found that summaries are a strong baseline, while models provide flexibility and additional candidates. Our contribution is the implementation and measured trade-offs, with decisions and uncertainty made visible. Reliable extra answers across seeds and new datasets remain open.',
           '보관근거로네트워크통계에답하는영어·한국어실행파이프라인을구현했습니다. 요약은강한비교군이고 모델은유연성과추가후보를제공합니다. 구현과실제비교,불확실한판단의공개가기여입니다. 다른seed·새데이터에서도신뢰할추가응답을선택하는문제는남아있습니다.',[historical,research])
    assert len(pages)==14 and sum(p.seconds for p in pages)==840
    return pages


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replace-generated',action='store_true')
    args=parser.parse_args();OUT.mkdir(exist_ok=True)
    pptx=OUT/'GuardTel_Final_Presentation_v2.pptx';pdf=OUT/'GuardTel_Final_Presentation_v2.pdf'
    if pptx.exists() and not args.replace_generated:raise FileExistsError('Preserve edited deck; use --replace-generated explicitly')
    pages=make_pages();base.create_pptx(pages,pptx);issues=base.create_pdf_preview(pages,pdf)
    (OUT/'claims.json').write_text(json.dumps(dict(scope='Revised deck: illustrative outputs, historical144 and separate final576 kept distinct',claims=base.CLAIMS),indent=2)+'\n')
    metadata=dict(version='team-presentation-v2',created_local_date='2026-12-01',slides=14,
        planned_seconds=840,demo_seconds=240,slot_seconds=900,
        sections=[dict(section=name,owner=owner,slides=indices) for name,owner,indices in
                  [('Brief introduction','Bilol',[1,2]),('Overall stats','Bilol',[3,4,5]),
                   ('Since midpoint','Yejun',[6,7,8,9]),('Whole architecture','Sunghyun',[10,11,12]),
                   ('Demo','Jungu',[13]),('Conclusion','Bilol',[14])]],
        english_slides=True,bilingual_speaker_notes=True,layout_issues=issues,
        gemini_role='Optional input query planning; output text comes from deterministic templates',
        prvtel_role='Offline generation; live demo reads saved generated tables',
        source_files_sha256=base.SOURCES,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        drawing_helpers_sha256=hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest(),
        git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        new_final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,
        original_draft_preserved=True,preview_renderer='PyMuPDF scene mirror pending native PPTX export')
    (OUT/'provenance.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(dict(pptx=str(pptx),slides=14,layout_issues=issues),ensure_ascii=False))


if __name__=='__main__':main()
