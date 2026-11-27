"""Bilingual midpoint-review content. All results are local development evidence."""

def T(ko, en):
    return {'ko': ko, 'en': en}

def text(ko, en, tone='plain'):
    return {'kind': 'text', 'text': T(ko, en), 'tone': tone}

def columns(items):
    return {'kind': 'columns', 'items': items}

def item(ko_title, en_title, ko_body, en_body):
    return {'title': T(ko_title, en_title), 'body': T(ko_body, en_body)}

def table(headers, rows, **kw):
    return {'kind': 'table', 'headers': headers, 'rows': rows, **kw}

def fig(name, ko, en):
    return {'kind': 'figure', 'file': name, 'caption': T(ko, en)}

def page(id, ko_title, en_title, ko_take, en_take, blocks, ko_notes, en_notes, sources, section='PROGRESS REVIEW'):
    return dict(id=id, title=T(ko_title,en_title), takeaway=T(ko_take,en_take), blocks=blocks,
                notes=T(ko_notes,en_notes), sources=sources, section=section)

PAGES = [
page('overview', '무엇을 했고, 무엇이 남았는가', 'What we built. What the evidence says.',
     'GuardTel 개인 실험 진행 보고 · Yejun · 팀 방향 선택을 위한 중간 점검',
     'Yejun’s GuardTel experiment track · Evidence for the team’s midpoint decision', [
    {'kind':'metrics','items':[
        {'value':'23.7%','label':T('개발 SUM 오차 감소','Lower development SUM error'), 'detail':T('이전 분포 head 대비 · 3개 학습 seed 평균','Versus prior distribution head · Mean over 3 training seeds')},
        {'value':'92–93%','label':T('고정 표본 보관 시 저장량 절감','Less storage with retained draws'), 'detail':T('같은 고정 표본의 답·위험 신호·정책 결정 재현','Same fixed-draw answers, risk evidence and policy decisions')},
        {'value':'144','label':T('아직 채점하지 않은 FINAL 질문','FINAL queries still unscored'), 'detail':T('방법을 고정한 뒤 평가 예정','To evaluate after the method is frozen')}]},
    columns([
        item('구축한 시스템','Implemented system','모델·생성 표·요약 통계의 질의 실행, 정보원 선택·보류, 분리된 정답 평가, 보관 비용 측정을 구현했다.','Implemented queries over models, generated tables and summaries; source selection and abstention; separate reference evaluation; full retained-state accounting.'),
        item('현재 가장 중요한 판단','Most important decision','생성 품질과 저장 비교에는 분명한 개발 결과가 있다. Gate의 유용성은 아직 입증되지 않았으므로 팀 최종안으로 자동 채택하지 않는다.','Generator quality and storage controls yield concrete development findings. Useful Gate reliability remains unproven, so this is a candidate for discussion, not an automatic team choice.')]),
    text('범위: Yejun이 수행한 실험만 정리했다. 다른 팀원의 결과와 비교한 순위는 아니다. 자료 기준 11월 17일 · 교수님 중간 발표 11월 18일.','Scope: Yejun’s experiments only. This does not rank teammates’ alternatives. Prepared November 17 for the November 18 midpoint review.','note')
], '제가 진행한 방향은 원본 없이 네트워크 통계에 답하기 위해 어떤 정보를 남길지, 그리고 언제 답하거나 보류할지 실험하는 것입니다. 구현과 반복 실험은 완료됐습니다. 오늘의 핵심 결과는 byte 생성의 개발 오차 개선과, 같은 생성 표본을 저장하는 강한 비용 비교군입니다. Gate 자체의 효과는 아직 확인되지 않았습니다.',
   'My track studies what to retain for network queries without the raw archive, and when to answer or abstain. We have a working system and repeated experiments. The strongest findings are improved development byte-sum error and a strong retained-draw storage control. The Gate itself has not yet demonstrated reliable utility.', ['S07','S08','S09'], 'MIDPOINT · 18 NOV 2026'),

page('question','주제: 원본 없이 무엇을 남기고 답할까?','Research question: what should we retain?',
     '제한된 저장 공간에서 COUNT와 SUM을 덜 손상시키고, 위험한 답은 구분할 수 있는가?',
     'Under a storage budget, can we preserve COUNT and SUM and identify risky answers?', [
    {'kind':'flow','rows':[
        {'label':T('오프라인','OFFLINE'),'steps':[T('원본 archive + 개발 정답','Raw archive + development labels'),T('모델·표·요약 생성 / 정책 학습','Build models, tables, summaries / fit policy'),T('보관물과 정책 고정','Freeze artifacts and policy')]},
        {'label':T('온라인','ONLINE'),'steps':[T('질문 + 보관한 정보','Query + retained information'),T('정보원별 답·지원·위험 계산','Estimate, support and risk per source'),T('답변(정보원) 또는 보류','Answer(source) or abstain')]}]},
    columns([
        item('COUNT와 SUM은 다른 목표','COUNT and SUM can fail differently','COUNT는 통신 기록 수, SUM(IN_BYTES)는 수신 데이터 총량이다. 드문 큰 기록이 사라지면 건수 오차는 작아도 byte 합계 오차는 커질 수 있다.','COUNT measures flows; SUM(IN_BYTES) measures total incoming bytes. Missing a few large flows can preserve counts while severely distorting traffic volume.'),
        item('온라인에서는 원본 정답을 읽지 않는다','No raw-reference feedback online','모델·고정 표·요약 중 지원 가능한 답을 선택한다. 원본 참값은 별도 평가기가 읽으며, 위험 특징이나 라우팅에 되돌려 넣지 않는다.','Select among supported model, table and summary answers. A separate evaluator reads reference truth; truth never feeds back into risk features or routing.')]),
    text('실제 초기 사례: UDP / 목적지 포트 53의 byte 합계는 모델 약 15.49M, 원본 기준 0.431M이었다. 저장된 요약은 430,535를 반환했다.','Observed early example: UDP / destination port 53 had a model estimate of about 15.49M bytes versus a 0.431M reference. The retained summary returned 430,535.','highlight')
], '처음에는 PrvTel에 Gate를 붙이는 접근이었습니다. 이후 어떤 통계가 사라지는지 분석하고, 모델과 저장 표·요약을 같은 비용 기준으로 비교하는 방향을 합쳤습니다. 이 그림에서 중요한 경계는 원본 정답이 온라인 의사결정으로 들어가지 않는다는 것입니다.',
   'We started with a Gate on top of PrvTel, then combined it with failure diagnosis and model-versus-table-versus-summary retention comparisons. The key boundary is that reference truth stays outside online decisions.', ['S00','S01']),

page('protocol','평가를 읽는 법','How to read the experiments',
     '표본 수·질문 수·평가 단계가 다른 실험의 숫자를 하나의 성능 추세로 합치지 않는다.',
     'Do not combine changing samples, workloads and evaluation stages into one performance trend.', [
    table([T('항목','Item'),T('실험 계약','Experimental contract')],[
        [T('데이터','Data'),T('NF-UNSW-NB15-v2, 동일 8개 필드, 최근 비교는 20,000행 archive','NF-UNSW-NB15-v2, same 8 fields; recent comparisons use a 20,000-row archive')],
        [T('반복','Repetition'),T('최신 비교: 학습 seed 42·43·44, 각각 생성 seed 3개 × 20k행','Latest comparison: training seeds 42/43/44; three generation seeds × 20k rows each')],
        [T('생성 품질 질문','Generator-quality queries'),T('이미 본 v2 개발 질문: COUNT 49개 + SUM 49개, 실제 양수 조건 25개','Previously exposed v2 development set: 49 COUNT + 49 SUM queries, 25 positive predicate groups')],
        [T('새 Gate / FINAL','New Gate / FINAL'),T('DEV 96개 학습, CAL 144개 보정, 개발 확인 48개; 별도 FINAL 144개 미채점','DEV 96 for fitting; CAL 144 for calibration; 48 development assessment queries; separate FINAL 144 unscored')],
        [T('큰 오답','Serious error'),T('smoothed q-error > 2. COUNT smoothing 1건, SUM smoothing 1,024 bytes','Smoothed q-error > 2; smoothing is 1 flow for COUNT and 1,024 bytes for SUM')],
        [T('SUM 평균오차','Mean SUM error'),T('질문별 절대오차 ÷ 전체 archive IN_BYTES 합계의 평균. MAPE가 아니다.','Mean absolute query error divided by the archive’s total IN_BYTES. This is not MAPE.')]
    ]),
    text('모든 제시 성능은 non-private 개발 결과다. 독립 최종 성능·보지 않은 레코드 일반화·통계적 위험 보장을 주장하지 않는다. 원본 삭제와 검증된 DP는 별개다.','All reported performance is non-private development evidence. Independent final performance, record-held-out generalization and statistical risk guarantees are not established. Raw-data removal alone does not establish DP.','note')
], '큰 오답의 개수와 평균 SUM 오차는 다른 지표입니다. 전자는 질문마다 두 배 이상 틀리는지를 보고, 후자는 전체 byte 규모 대비 절대 손실을 봅니다. 서로 반대 방향으로 움직일 수 있습니다. 지금까지 사용한 개발 질문과 아직 열지 않은 FINAL도 구분했습니다.',
   'Serious-error counts and mean normalized SUM error measure different things. One counts query-level errors beyond a factor of two; the other measures absolute loss relative to total traffic. They can move in opposite directions. We also separate repeatedly inspected development queries from the unscored FINAL set.', ['S04','S06','S07']),

page('timeline','지금까지의 실험 지도','The experiment trail',
     '실패를 관찰하고, 원인을 좁히고, 하나의 변경을 비교한 뒤 세 seed로 확장했다.',
     'Observe failures, narrow the mechanism, compare a bounded change, then repeat across seeds.', [
    table([T('시기 / ID','Date / ID'),T('질문과 변경','Question and intervention'),T('결과와 다음 판단','Result and decision')],[
        ['10/27–11/03 · E0',T('PrvTel 연결, 학습·저장·재로딩·팀 모델 제공','Integrate PrvTel; train, save, reload and package a team model'),T('실행 기반 확보; 인증된 DP 경로는 미해결','Working runtime and model handoff; certified DP path unresolved')],
        ['11/12 · E1',T('모델·표·요약과 첫 선택/보류 Gate','First integrated model/table/summary Gate'),T('Gate가 요약보다 추가 답변을 제공하지 못함','Gate added no coverage beyond exact summaries')],
        ['11/13 · E2',T('질문 균형, COUNT에 byte 불일치 신호 추가','Balanced development questions; add byte-disagreement evidence'),T('같은 응답 수에서 추가 이득 없음; 생성 support 부족','No incremental gain at matched coverage; missing support')],
        ['11/14 · E3',T('단계별 support 손실과 semantic-CE 추가 학습','Stage diagnosis and paired semantic-CE continuation'),T('보정 채택 기준 실패; 후속 seed 반복 중단','Calibration criterion failed; further seed continuations skipped')],
        ['11/15 · E4',T('범주형 출력과 조건부 byte head','Categorical outputs and conditioned byte head'),T('누락·큰 오답 감소; SUM 평균오차 악화','Less missing support and fewer serious errors; worse mean SUM error')],
        ['11/16 · E5',T('byte 분포 head 복원, 3개 seed 반복','Repair the byte distribution head; repeat 3 seeds'),T('SUM 평균오차 12.1% 감소; 전체 채택 기준 모두 실패','12.1% lower mean SUM error; all seeds failed full admission')],
        ['11/16 · E6–E7',T('context-only head, 요약 보정, Gate·동일 draw 보관 비교','Context-only head, summary correction, Gate and matched-draw storage'),T('SUM 23.7% 감소; 같은 고정 표본으로 저장량 92–93% 절감','23.7% lower SUM error; 92–93% less storage for the same fixed draws')]
    ]),
    text('12.1%는 이전 조건부 방식 → 분포 head, 23.7%는 분포 head → context-only head의 서로 다른 비교다. 서로 더하거나 최종 성능 개선으로 표시하지 않는다.','12.1% compares the prior conditioned head to the distribution head; 23.7% compares that distribution head to the context-only head. These are separate comparisons, not additive gains or final-test results.','note')
], '이 표가 제가 한 일의 전체 흐름입니다. 단순히 학습 시간을 늘린 것이 아니라, Gate의 실패에서 시작해서 support 손실을 진단하고 출력 방식과 byte 분포를 단계적으로 바꿨습니다. 각 단계의 질문과 데이터가 달라서 숫자를 하나의 곡선으로 합치지 않았습니다.',
   'This is the full sequence of my work. Rather than simply adding training time, we diagnosed support loss after the Gate failed, then changed categorical outputs and byte modeling in stages. Because workloads and conditions changed, we do not present these numbers as one continuous benchmark curve.', ['S01','S02','S03','S04','S06','S07']),

page('early-gate','초기 Gate: 작동했지만 추가 가치는 없었다','Early Gate: operational, with no added utility',
     '보류 기능은 구현됐다. 안전한 답을 더 많이 제공한다는 가설은 확인되지 않았다.',
     'Abstention worked mechanically. The hypothesis of more useful safe answers was not confirmed.', [
    table([T('11월 12일 정책','November 12 policy'),T('응답 /123','Answered /123'),T('큰 오답','Serious errors'),T('응답 중 위험률','Risk among answers')],[
        ['Model only','89','18','20.2%'],['Summary only','12','0','0.0%'],
        ['Fixed summary → model','90','13','14.4%'],['Selection only','90','13','14.4%'],['GuardTel','12','0','0.0%']
    ]),
    columns([
        item('11월 13일 byte 신호 절제','November 13 byte-feature ablation','같은 25개 응답에서 COUNT 신호만 쓴 정책과 byte 신호를 더한 정책 모두 큰 오답 9개였다. 49개 응답에서는 둘 다 17개였다.','At the same 25 answered requests, count-only evidence and count-plus-byte evidence each had 9 serious errors; at 49 answers, each had 17.'),
        item('왜 개선이 없었나','Why no gain appeared','요약 미지원 94개 질문 중 82개에서 모델과 표 모두 생성 support가 0이었다. 새 위험 신호를 쓰기 전에 support 차단이 작동했다.','Both synthetic sources had zero support on 82 of 94 summary-unsupported requests. The support guard fired before the new risk evidence could help.')]),
    text('위 표는 응답률이 다른 정책 비교다. 오답 수만 보고 우열을 정할 수 없다. 다음 분석은 실제 존재하는 조건이 생성 과정에서 사라지는 이유로 이동했다.','The table compares different coverage levels; serious-error counts alone do not rank these policies. The next step was to diagnose why genuinely present conditions disappeared during generation.','note')
], 'Gate는 위험한 후보를 모두 보류해서 요약만큼만 답했습니다. 이 결과는 구현 성공과 연구 가설 성공을 구분하게 해줬습니다. byte 신호를 추가해도 생성 표본에 해당 조건이 없으면 신호를 활용할 수 없어서, 생성 support의 원인을 분석했습니다.',
   'The Gate abstained on approximate answers and answered only what the summary supported. This separated an implementation milestone from a successful research hypothesis. Adding byte evidence could not help when the relevant condition was missing from the samples, so we moved to support-loss diagnosis.', ['S01','S02']),

page('support','어디서 정보가 사라졌는가?','Where did the support disappear?',
     'Codec 범주는 보존됐지만 모델을 지난 후 조건이 사라졌다. 명시적 범주 출력이 개발 support를 개선했다.',
     'Codec categories survived; conditions disappeared after the model. Explicit categorical outputs improved development support.', [
    fig('output_heads.svg','11월 15일 동일 seed42 backbone · 각 모드 생성 3×20k행 · 낮을수록 좋음','November 15, same seed42 backbone · 3×20k rows per mode · Lower is better'),
    columns([
        item('단계별 진단','Stage diagnosis','세 학습 seed에서 codec roundtrip의 양수 조건 누락은 0/25였다. 새 생성에서는 18/25, 14/25, 14/25가 누락됐고 대부분 protocol/port context 자체가 없었다.','Codec roundtrip missed 0/25 positive groups for all three seeds. Fresh generation missed 18/25, 14/25 and 14/25, mostly from missing protocol/port contexts.'),
        item('개선과 남은 상충','Improvement and remaining tradeoff','seed42의 조건부 byte 방식은 누락 18→2, COUNT 큰 오답 21→8, SUM 22→9로 줄었다. 그러나 SUM 평균 정규화 절대오차는 약 20.8% 악화됐다.','For seed42, conditioned bytes reduced missing groups 18→2, serious COUNT errors 21→8 and SUM errors 22→9. Mean normalized absolute SUM error still worsened by about 20.8%.')]),
    text('단일 학습 seed의 개발 절제 실험이다. 제한된 destination 어휘만 쓰는 대조군은 누락을 줄이지 못했다. 범주형/조건부 head 자체를 새로운 알고리즘이라고 주장하지 않는다.','This is a single-training-seed development ablation. Restricting destination vocabulary alone did not recover support. Categorical and conditional heads are standard tools, not claimed as new algorithms.','note')
], 'Codec를 통과했을 때는 양수 조건이 모두 남아 있었습니다. 모델 이후 범주 context가 사라지는 현상이 핵심이었습니다. 명시적 범주 출력은 이를 줄였고 조건부 byte head도 큰 오답 개수를 줄였습니다. 하지만 큰 TCP byte 합계가 더 낮아져 평균 SUM 오차는 악화됐습니다.',
   'All positive conditions survived the codec roundtrip. The main loss appeared after the model, where category contexts disappeared. Explicit categorical outputs recovered much of that support, and the conditioned byte head reduced serious-error counts. However, large TCP sums became more underestimated, worsening mean SUM error.', ['S03','S04']),

page('distribution','큰 byte 값과 분포를 복원하는 실험','Repairing byte magnitude and distribution',
     '큰 오답이 줄어도 총량을 보존하지 못할 수 있다. 여러 지표를 채택 조건에 함께 넣었다.',
     'Fewer serious-error queries need not preserve total traffic. Admission checked multiple objectives.', [
    table([T('11월 16일 1차 방식','November 16 first repair'),T('COUNT 큰 오답 /49','COUNT errors /49'),T('SUM 큰 오답 /49','SUM errors /49'),T('SUM NAE 평균 ± SD','Mean SUM NAE ± SD')],[
        ['Native dense','17.33','18.67','0.018412 ± 0.005052'],
        ['Previous conditioned','11.00','12.67','0.018825 ± 0.008342'],
        ['Matched mean control','11.00','11.00','0.017695 ± 0.008578'],
        ['Mixture mean','10.33','11.33','0.018539 ± 0.008468'],
        ['Mixture sample','9.67','10.00','0.016549 ± 0.008203']
    ]),
    columns([
        item('실험 변경','Intervention','범주 생성기는 고정하고 IN_BYTES만 변경했다. GMM 성분별 location/scale과 경계 likelihood를 학습하고 분포에서 샘플링했다. 세 학습 seed로 반복했다.','Kept the categorical generator fixed and changed only IN_BYTES: per-component location/scale, boundary likelihood and distribution sampling, repeated over three training seeds.'),
        item('판단','Decision','이전 조건부 방식보다 평균 SUM 오차가 12.1% 감소했다. 그러나 전체/TCP/UDP 총량 보호 조건까지 모두 통과한 seed는 없어서 기본 채택은 거부했다.','Mean SUM error fell 12.1% versus the previous conditioned head. No seed passed every guardrail, including all/TCP/UDP totals, so default adoption was rejected.')]),
    text('표의 평균·SD는 세 학습 seed의 기술통계다. 이 단계의 Gate는 채택 기준 탈락 때문에 기존 조건부 프로필로 평가됐다.','Means and sample SDs summarize three training seeds descriptively. At this stage the Gate used the older conditioned profiles because the repair failed admission.','note')
], '여기서는 byte 평균 하나를 예측하는 방식에서 분포 자체를 복원하는 방식으로 바꿨습니다. 평균 오차는 개선됐지만 전체와 TCP, UDP의 중요한 총량을 동시에 지키지는 못했습니다. 그래서 좋은 평균값 하나만 보고 채택하지 않았습니다.',
   'We changed byte prediction from a shared mean to a repaired distribution. Average error improved, but important all/TCP/UDP totals were not protected simultaneously. We therefore did not adopt it based on one favorable mean.', ['S06']),

page('context','Context-only byte head의 개선','Context-only bytes improve SUM error',
     '같은 학습량에서 byte head의 latent 의존성을 제거하자 세 seed 모두 raw SUM 평균오차가 줄었다.',
     'At matched training effort, removing latent dependence reduced raw mean SUM error in all three seeds.', [
    fig('context_sum.svg','보정·요약 라우팅 전 모델 출력만 비교 · 낮을수록 좋음','Model outputs before correction or summary routing · Lower is better'),
    table([T('학습 seed','Training seed'),T('이전 → 새 SUM NAE','Prior → new SUM NAE'),T('큰 SUM 오답 /49','Serious SUM errors /49'),T('전체 채택 기준','Full admission')],[
        ['42','0.025971 → 0.020171','11 → 10',T('실패','Fail')],
        ['43','0.012681 → 0.008895','12 → 10',T('통과','Pass')],
        ['44','0.010995 → 0.008820','7 → 8',T('실패','Fail')]
    ]),
    text('초기값·30 epoch·순서·optimizer·likelihood를 맞췄다. 학습/생성 모두 latent=0, destination/protocol 조건만 사용했다. 평균 raw SUM NAE 0.016549→0.012629 (−23.7%).','Matched initialization, 30 epochs, order, optimizer and likelihood. Training and generation both use latent=0 and destination/protocol context only. Mean raw SUM NAE: 0.016549→0.012629 (−23.7%).','highlight'),
    text('범주 head는 그대로라 건수 붕괴는 남는다. 이 비교만으로 prior/posterior shift의 인과적 증명이나 최종 성능을 주장하지 않는다.','The categorical head is unchanged, so count collapse remains. This comparison does not establish a causal prior/posterior-shift explanation or final-test performance.','note')
], '가장 반복성이 있는 생성 결과입니다. byte head가 encoder posterior 특징에 의존하던 경로를 제거하고 context만 쓰게 했더니 세 seed 모두 평균 SUM 오차가 줄었습니다. 다만 seed44는 큰 SUM 오답이 하나 늘었고 전체 기준은 seed43만 통과해서 최종 모델이라고 부르지는 않습니다.',
   'This is our most repeatable generator finding. Removing the byte head’s dependence on encoder-posterior features and using context only reduced mean SUM error in all three seeds. But seed44 gained one serious SUM error, and only seed43 passed full admission, so this is not a selected final model.', ['S07']),

page('correction','저장한 요약으로 단순 보정하면?','What can simple retained-summary correction do?',
     '새 학습만 비교하지 않고, 같은 행에 빈도·총량 보정을 적용한 강한 기준선을 만들었다.',
     'We compared new learning against simple frequency and moment corrections over the same rows.', [
    table([T('Seed','Seed'),T('보정','Correction'),T('SUM 큰 오답 /49','Serious SUM errors /49'),T('SUM NAE','SUM NAE'),T('ESS /60k','ESS /60k')],[
        ['42','None','9','0.010315','60,000'],['42','KL moments','10','0.012749','43,463'],
        ['43','None','10','0.007400','60,000'],['43','KL moments','8','0.006743','772'],
        ['44','None','7','0.005301','60,000'],['44','KL moments','7','0.003335','46,787']
    ]),
    columns([
        item('이 표의 평가 경로','Route used in this table','context_sample + summary-first의 보정 전/후 비교다. 요약이 직접 지원하면 요약을 쓴다. 앞 페이지의 raw 모델 오차와 같은 경로가 아니다.','Context-sample before/after correction with summary-first routing. Directly supported queries use the summary. This is a different route from the preceding raw-model errors.'),
        item('한계가 드러난 부분','What the control reveals','KL은 행을 새로 생성하지 않고 저장된 요약에 맞춰 질의 가중치를 조절한다. seed43의 ESS 772/60k는 극심한 가중치 집중을 보여준다. 총량 일치가 조건부 분포 복원을 보장하지 않는다.','KL changes query weights to match retained summaries; it does not generate new rows. Seed43’s ESS of 772/60k shows severe weight concentration. Matching totals does not ensure correct conditional distributions.')]),
    text('빈도만 보정, 빈도+byte 배율도 비교했다. 어느 보정도 모든 seed와 지표를 일관되게 개선하지 않았다. ESS는 정보량 진단이며 정확성 보증이 아니다.','Frequency-only and frequency-plus-byte-scaling were also tested. No correction improved every seed and objective consistently. ESS diagnoses weight concentration; it is not an accuracy guarantee.','note')
], '저장된 요약만으로도 할 수 있는 간단한 보정과 비교했습니다. KL 보정은 일부 seed의 SUM 오차를 줄였지만 모든 경우에 유리하지 않았습니다. 특히 seed43에서는 아주 소수의 행에 가중치가 집중돼서, 건수 붕괴 문제가 보정만으로 해결되지 않는다는 것을 확인했습니다.',
   'We also compared simple corrections that use retained summaries only. KL helped some seeds but not all. In seed43, weights concentrated on a very small effective sample, showing that correction alone does not resolve missing categorical support.', ['S07']),

page('gate-now','새 Gate의 응답률과 오답률','The revised Gate: coverage and risk',
     '답변 수가 늘어난 경우도 있지만, 안전하고 유용한 답변을 일관되게 제공하지는 못했다.',
     'Some configurations answered more, but useful safe coverage was still inconsistent.', [
    table([T('Seed','Seed'),T('구성 · context + KL','Profile · context + KL'),T('응답 /48','Answered /48'),T('응답률','Coverage'),T('큰 오답','Serious errors'),T('응답 중 위험률','Risk among answers')],[
        ['42',T('모델 + 표','Model + table'),'4','8.3%','1','25.0%'],
        ['42',T('표 전용','Table only'),'2','4.2%','0','0.0%'],
        ['43',T('모델 + 표','Model + table'),'0','0.0%','0','N/A'],
        ['43',T('표 전용','Table only'),'0','0.0%','0','N/A'],
        ['44',T('모델 + 표','Model + table'),'17','35.4%','3','17.6%'],
        ['44',T('표 전용','Table only'),'18','37.5%','3','16.7%']
    ]),
    columns([
        item('실제로 바꾼 것','What changed','정보원×COUNT/SUM별 위험 모델에 질의 값·불일치·ESS·보정 전 편향을 추가했다. DEV96/CAL144, 목표 10%·최소 8개는 유지했다.','Source×COUNT/SUM risk models add query values, disagreement, ESS and raw bias. DEV96/CAL144 and the 10% / minimum-8 rule are unchanged.'),
        item('결과의 해석','Interpretation','0개 응답은 성공이 아니다. 48문항은 이미 본 개발 질문이며 적은 응답의 0오답도 안전 보장이 아니다. CAL 10%는 새 family의 위험 보증이 아니다.','Zero answers is not success. These 48 questions were already inspected; a few error-free answers do not guarantee safety. CAL 10% does not guarantee new-family risk.')]),
    text('별도 순위 진단: 12/48 응답에서 KL 모델+표 큰 오답은 2/5/1개(seed42/43/44). 실제 cutoff 성과가 아니다.','Separate ranking diagnostic at 12/48 answers: KL model+table had 2/5/1 serious errors (seeds42/43/44). This is not actual-cutoff performance.','note')
], 'Gate에는 더 구체적인 질의 정보와 보정 진단을 넣었습니다. 그러나 실제 threshold로 실행했을 때 seed43은 전부 보류했고, seed42와44도 목표 위험을 안정적으로 달성하지 못했습니다. 그래서 이 부분을 성공한 기여라고 주장하지 않고 해결 과제로 보고합니다.',
   'We added richer query information and correction diagnostics to the Gate. At the actual frozen threshold, seed43 abstained on everything, and seeds42 and44 did not consistently achieve the intended risk level. We report this as an open problem, not a successful reliability contribution.', ['S07','S10']),

page('storage','가장 강한 비용 결과: 같은 표본을 저장하기','Strongest cost result: retain the same draws',
     '현재 고정된 표본으로 답하는 서비스에서는 생성모델 없이 같은 결과를 훨씬 작게 보관했다.',
     'For the current fixed-draw service, the same results fit in much less storage without the generator.', [
    fig('storage_bank.svg','context + KL 프로필 · MB = 1,000,000 bytes · 전체 persistent 파일 계수','Context + KL profiles · MB = 1,000,000 bytes · All persistent profile files counted'),
    table([T('Seed','Seed'),T('모델 포함 bytes','Model-profile bytes'),T('동일 draw bank bytes','Matched draw-bank bytes'),T('절감','Reduction')],[
        ['42','17,262,861','1,233,535','92.9%'],['43','17,298,918','1,376,573','92.0%'],['44','17,306,159','1,362,229','92.1%']
    ]),
    text('세 draw를 합치지 않고 각각 보관하고, 독립 표·요약·같은 정책을 포함했다. 6개 bank에서 48개 질문 × 5개 mode의 답·source evidence·위험 특징·정책 결정이 동일했다. 모두 2 MiB에 들어갔다.','Retained all three draws separately plus the independent table, summary and unchanged policy. Across 6 banks, answers, source evidence, risk features and decisions matched for 48 queries × 5 modes. Every bank fit within 2 MiB.','highlight'),
    text('Bank는 새 seed·다른 행 수·다른 mode의 독립 데이터를 생성하지 않는다. 이 결과는 임의 생성 API 대체나 더 큰 archive에서의 보편적 우월성을 입증하지 않는다. 학습·공통 런타임·임시 RAM은 디스크 예산과 별도다.','The bank cannot generate new independent data for other seeds, row counts or modes. This does not replace arbitrary generation APIs or establish dominance at larger archive sizes. Training, common runtime and temporary RAM are separate from disk budget.','note')
], '모델 프로필은 세 draw를 쓰고 표 전용은 한 draw를 써서, 그 차이를 공정하게 통제할 필요가 있었습니다. 같은 세 draw를 그대로 저장하고 정책도 바꾸지 않았더니 현재 답과 위험 신호가 같았습니다. 저장량은 약 92~93% 줄었습니다. 새 독립 생성 기능까지 대체한다는 주장은 하지 않습니다.',
   'The model profile used three draws whereas table-only used one, so we added a matched control. Storing exactly the same three draws with the unchanged policy reproduced current answers and risk evidence, with about 92–93% less storage. We do not claim this replaces fresh independent generation.', ['S07','S08']),

page('system','지금 실제로 동작하는 것','What works in the implementation',
     '학습·생성·서빙·평가·비용 측정을 연결했고, 반복 실행 가능한 결과를 남겼다.',
     'Training, generation, serving, evaluation and cost accounting are connected and reproducible.', [
    {'kind':'metrics','items':[
        {'value':'59','label':T('관련 검사 통과','Relevant tests passed'),'detail':T('11월 16일 저장된 검증 기록','Recorded in the November 16 validation')},
        {'value':'12 + 6','label':T('신경망 프로필 + draw bank','Neural profiles + draw banks'),'detail':T('별도 서빙 프로세스에서 경계 검사','Boundary checks in separate serving processes')},
        {'value':'48','label':T('생성 CSV checksum 확인','Generated CSV checksums verified'),'detail':T('native 원본 artifact 변경 없음','Native source artifacts unchanged')}]},
    columns([
        item('모델 경로','Model path','CPU에서 모델을 로딩하고 새 3×20k행을 생성한다. 세션 내 후속 질문은 이 표본을 재사용한다. summary 지원 질의는 저장된 요약으로 답한다.','Load the model on CPU and generate three fresh 20k-row draws. Later session queries reuse these draws. Summary-supported questions use the retained summary.'),
        item('모델 없는 경로','Model-free path','고정 draw bank는 신경망 없이 저장 행을 읽는다. 원본·정답·FINAL·신경망 가중치 읽기를 차단한 상태에서 실행했다.','The draw bank reads retained rows without a neural model. It ran with raw/reference/FINAL/neural-weight reads blocked.')]),
    {'kind':'flow','rows':[{'label':T('3분 데모','3-MIN DEMO'),'steps':[T('질문 선택','Choose a query'),T('모델·표·요약의 답과 비용','Compare source answers and cost'),T('선택/보류 + 개발 정답 비교','Show routing/abstention + separate reference')]}]},
    text('11월 17일 bank CLI도 다시 실행해 정상 응답을 확인했다. 저장된 59개 검사 전체를 재실행한 것은 아니다. 경계 검사는 해당 프로세스의 읽기 차단이며 OS 수준 격리 증명은 아니다.','The bank CLI was rerun successfully on November 17; the full 59-test suite was not rerun. Read-denial checks validate these serving paths, not OS-level isolation.','note')
], '코드가 제안서 수준에 머물러 있지는 않습니다. 실제 CPU 새 생성, 모델 없는 서빙, 저장물 검증, 분리된 평가가 동작합니다. 데모에서는 같은 질문에 각 정보원이 어떻게 답하고 어떤 비용을 쓰는지를 보여줄 수 있습니다. 응답이 보류되면 그 이유도 보여줄 수 있습니다.',
   'This is beyond a proposal: fresh CPU generation, model-free serving, artifact validation and separate evaluation work. A demo can show how each retained source answers the same question, what it costs, and why the Gate answers or abstains.', ['S09','S11']),

page('decision','팀에서 어떤 방향을 선택할까?','Which direction should the team consider?',
     '개인 실험에서 가장 근거가 있는 결과와, 팀 최종안으로 삼기 위한 미해결 조건을 분리한다.',
     'Separate the strongest evidence in this track from the conditions for a team-level choice.', [
    table([T('후보 방향','Candidate direction'),T('현재 가장 좋은 근거','Best current evidence'),T('팀 채택 전 확인','Before team adoption')],[
        [T('A · 보관 방식 비교','A · Retention tradeoffs'),T('같은 고정 draw의 답·위험·정책 동일, 저장 92–93% 절감','Identical fixed-draw answers/risk/policy with 92–93% less storage'),T('20k 범위를 명시하고 100k·새 생성 요구의 가치를 확인','State the 20k scope; test 100k and the value of fresh-generation requirements')],
        [T('B · 생성 출력 개선','B · Generator output repair'),T('context-only head: 세 seed 모두 raw SUM 평균오차 감소','Context-only head: lower raw mean SUM error in all three seeds'),T('전체 기준은 1/3 seed만 통과; protocol·TCP tail 해결 필요','Only 1/3 seeds passed full admission; protocol and TCP-tail issues remain')],
        [T('C · 신뢰성 Gate','C · Reliability Gate'),T('동작하는 선택/보류 시스템과 실패 진단 확보','Working source selection/abstention and failure diagnosis'),T('같은 응답률에서 강한 단순 정책보다 이득을 입증해야 함','Must beat strong simple policies at matched coverage')]
    ]),
    text('제안: 오늘은 A를 가장 명확한 실증 결과로 설명하고, B를 제한된 개선 후보로 연결하자. C는 구현과 열린 연구 질문으로 보고하자. 이는 Yejun 실험만으로 한 판단이며 팀 최종 선택은 다른 팀원 결과와 비교해 정한다.','Suggested framing: lead with A as the clearest empirical result, connect B as a bounded improvement candidate, and report C as implemented but unresolved. This judgment covers Yejun’s track only; the team should compare it with teammates’ results before choosing.','highlight'),
    text('Contribution 후보는 조건부 통계 손실의 재현, 통제된 출력 변경의 효과·상충, 전체 비용을 센 보관 의사결정이다. 기존 head·KL·UI 자체의 novelty는 주장하지 않는다.','Potential contributions are reproducible conditional-statistic failure analysis, controlled output changes and their tradeoffs, and retention decisions with full-state costs. Standard heads, KL correction and the UI are not claimed as novel algorithms.','note')
], '오늘 팀에서 제 안을 설명한다면 저장 방식 비교를 가장 강한 실증 결과로 먼저 보여주겠습니다. 그 다음 context-only head의 반복 가능한 개발 개선을 보여주되, 채택 기준과 Gate의 한계를 함께 말하겠습니다. 다른 팀원의 결과를 아직 비교하지 않았으니 이것이 팀 전체에서 가장 좋다고 말할 수는 없습니다.',
   'For the team discussion, I would lead with retention comparisons as the clearest empirical finding, then show the repeated context-only improvement with its admission and Gate limitations. I have not evaluated teammates’ alternatives, so I cannot claim this is the best direction for the whole team.', ['S04','S07','S08']),

page('next','내일 설명할 내용과 이후 실행 계획','What to say tomorrow, and what comes next',
     '중간 발표의 목표는 최종 성공 선언보다, 완료한 일과 다음 판단을 근거로 설명하는 것이다.',
     'The midpoint should explain completed work and evidence-based next decisions, not declare final success.', [
    columns([
        item('지금 보고할 수 있는 것','Ready to report','실행 가능한 비교·선택 시스템, 단계별 실패 진단, seed 반복 결과, 고정 표본 저장 대조군, 아직 열지 않은 FINAL 평가를 확보했다.','A working comparison/selection system, stagewise failure diagnosis, seed repetitions, a matched-draw storage control and an unscored FINAL evaluation set.'),
        item('교수님께 확인할 질문','Question for the professor','생성모델 자체 개선과, 같은 비용에서 모델·표·요약을 비교하는 실증 연구 중 어느 범위를 과목 프로젝트의 중심으로 삼는 것이 적절한가?','For this course, should the project center on improving the generator itself or on an empirical model/table/summary comparison under matched retention costs?')]),
    table([T('시점','When'),T('다음 완료 기준 · 계획','Next exit criterion · planned')],[
        [T('11월 17일 · 팀 논의','Nov 17 · Team discussion'),T('각 팀원의 결과를 같은 데이터·지표·비용·재현성 기준으로 비교해 주 방향 선택','Compare teammates’ outputs on data, metrics, costs and reproducibility; choose a main direction')],
        [T('11월 18일 · 중간 발표','Nov 18 · Midpoint'),T('연구 질문, 완료 실험, 좋은 결과와 한계, 다음 계획 보고','Report the question, completed experiments, strongest findings, limitations and next steps')],
        [T('11월 19–24일','Nov 19–24'),T('선택한 방향의 20k/100k·3 seed·비용 비교, 데모 연결','Complete the chosen 20k/100k, 3-seed and cost comparisons; connect the demo')],
        [T('11월 25일 이후','From Nov 25'),T('방법·정책·지표 동결 → FINAL 144 평가 → 12월 7일 발표·데모 준비','Freeze method/policy/metrics → evaluate FINAL144 → prepare the Dec 7 presentation and demo')]
    ]),
    text('계획 항목은 아직 완료 결과가 아니다. 과목 일정은 11월 18일 midpoint라는 사용자 안내와 기존 proposal의 12월 7일 최종 발표를 기준으로 했다.','Planned items are not completed results. Dates follow the user’s November 18 midpoint date and the existing proposal’s December 7 final presentation date.','note')
], '다음 단계는 팀 방향 선택입니다. 방향을 정한 다음 필요한 규모와 세 seed의 비교를 끝내고 설정을 고정한 뒤 FINAL을 평가하겠습니다. 교수님께는 생성모델 개선과 비용을 포함한 보관 비교 중 어느 쪽을 과목 프로젝트의 중심으로 두는 것이 적절한지도 여쭙고 싶습니다.',
   'Our next step is to select the team direction. We will finish the necessary scale and three-seed comparisons, freeze settings, then evaluate FINAL. We would also like feedback on whether the course project should center on generator repair or on retention comparisons with full cost accounting.', ['S00','S07','S09']),

page('sources','근거 자료와 예상 질문','Evidence and likely questions',
     '모든 결과는 기존 보고서와 저장된 수치에 연결했다. 이 자료를 만들며 새 학습이나 FINAL 채점은 하지 않았다.',
     'Results trace to existing reports and saved metrics. Preparing this review did not run new training or score FINAL.', [
    columns([
        item('이게 PrvTel 전체 재현인가?','Is this a complete PrvTel reproduction?','아니다. NF-UNSW-NB15-v2 8필드 적응과 특정 실행 경로의 비교다. 원 논문의 데이터·수치 전체를 동일 재현했다고 주장하지 않는다.','No. This is an eight-field NF-UNSW-NB15-v2 adaptation and comparison of specific execution paths, not a reproduction of every paper result.'),
        item('DP나 안전 보장이 있는가?','Is there a DP or safety guarantee?','현재 주 실험은 non-private다. CAL 10%는 경험적 기준이며 새로운 질문의 위험 보장이 아니다.','The primary experiments are non-private. The CAL 10% target is an empirical rule, not a risk guarantee for new questions.'),
        item('모델이 쓸모없다는 결론인가?','Does this show generators are useless?','아니다. 동일 20k archive와 고정 draw 서비스에서 보관 이득이 없었다. 새 seed·행 수·큰 규모에서는 별도 비교가 필요하다.','No. Retaining a generator showed no advantage for this 20k archive and fixed-draw service. New seeds, row counts and larger scales need separate controls.'),
        item('23.7%는 최종 성능인가?','Is 23.7% a final-test gain?','아니다. 이미 본 개발 질문의 raw SUM NAE, 세 학습 seed 평균이다. 전체 채택 기준은 seed43만 통과했다.','No. It is mean raw SUM NAE on previously inspected development queries over three training seeds. Only seed43 passed full admission.')]),
    {'kind':'source-list'},
    text('기준 코드: yejun/integrated-retention-pilot @ 711bec8 · 결과 기준 2026-11-16 · 문서 준비 2026-11-17. 발표자 노트와 정확한 수치는 함께 제공한 파일에 있다.','Code: yejun/integrated-retention-pilot @ 711bec8 · Results through 2026-11-16 · Prepared 2026-11-17. Speaker notes and exact metrics are included in the package.','note')
], '모든 숫자는 기존 보고서와 저장된 수치로 연결했습니다. 최종 평가나 새로운 데이터에 대한 보장으로 과장하지 않았습니다. 추가 질문이 나오면 이 페이지의 범위와 근거를 기준으로 설명하면 됩니다.',
   'Every number is traceable to an existing report and saved metrics. We do not present development findings as final performance or guarantees on new data. This page summarizes the scope and evidence for follow-up questions.', ['S00','S01','S02','S03','S04','S06','S07','S08','S09','S10','S11'], 'APPENDIX · EVIDENCE')
]

OPENING = T(
    '저는 원본 네트워크 기록 없이 통계 질문에 답할 때, 학습 모델과 생성된 표, 요약 통계 중 무엇을 보관해야 하는지 실험했습니다. 처음 Gate는 요약보다 더 많은 안전한 답을 주지 못했습니다. 원인을 분석해보니 전처리보다 생성 단계에서 protocol과 port 조건이 사라지는 문제가 컸습니다. 명시적 범주 출력은 누락을 줄였지만 큰 byte 합계의 손실이 남았습니다. 이후 context-only byte head를 같은 조건으로 세 seed에서 비교해 개발 SUM 평균오차를 23.7% 줄였습니다. 다만 전체 채택 기준은 한 seed만 통과했고 Gate도 여전히 불안정합니다. 가장 명확한 비용 결과는 같은 세 생성 표본을 저장하면 현재 답과 위험 신호를 재현하면서 저장량을 약 92~93% 줄일 수 있다는 점입니다. 팀에서는 이 보관 비교와 제한된 생성 개선 중 어떤 방향을 중심으로 할지 논의하고, 방법을 고정한 뒤 아직 채점하지 않은 FINAL144를 평가하려 합니다.',
    'My experiments study what to retain for network queries when the raw records are unavailable: a learned model, generated tables, or small summaries. The first Gate did not add safe coverage beyond summaries. Diagnosis showed that many protocol and port conditions disappeared during generation, rather than in the codec. Explicit categorical outputs recovered support, but large byte sums remained distorted. A matched context-only byte-head experiment across three training seeds then reduced development mean SUM error by 23.7%. However, only one seed passed every admission check, and the Gate is still inconsistent. The clearest cost result is that retaining the same three generated draws reproduces current answers and risk evidence with about 92–93% less storage. We now want to choose between a retention-comparison focus and a bounded generator-improvement focus, freeze the method, and evaluate the still-unscored FINAL144 set.'
)
