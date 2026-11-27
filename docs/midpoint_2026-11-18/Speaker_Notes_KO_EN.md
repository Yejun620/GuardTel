# GuardTel midpoint — 발표자 노트 / Speaker notes

Prepared 2026-11-17 · Midpoint 2026-11-18 · Yejun’s individual track · Development evidence only.

## 사용 / Use

- HTML은 한국어·English·한영 병기 전환, 전체 15장·핵심 8장, 발표 모드, ←/→ 이동을 지원한다.
- The HTML supports KO / EN / bilingual, all 15 pages / core 8, presentation mode and arrow navigation.
- 짧게 설명할 때: 1 → 2 → 6 → 8 → 10 → 11 → 13 → 14. 필요하면 3~7·9·12·15를 펼친다.
- Short route: 1 → 2 → 6 → 8 → 10 → 11 → 13 → 14. Use the remaining pages for details.

## 약 2분 도입 / Approximately two-minute opening

### 한국어

저는 원본 네트워크 기록 없이 통계 질문에 답할 때, 학습 모델과 생성된 표, 요약 통계 중 무엇을 보관해야 하는지 실험했습니다. 처음 Gate는 요약보다 더 많은 안전한 답을 주지 못했습니다. 원인을 분석해보니 전처리보다 생성 단계에서 protocol과 port 조건이 사라지는 문제가 컸습니다. 명시적 범주 출력은 누락을 줄였지만 큰 byte 합계의 손실이 남았습니다. 이후 context-only byte head를 같은 조건으로 세 seed에서 비교해 개발 SUM 평균오차를 23.7% 줄였습니다. 다만 전체 채택 기준은 한 seed만 통과했고 Gate도 여전히 불안정합니다. 가장 명확한 비용 결과는 같은 세 생성 표본을 저장하면 현재 답과 위험 신호를 재현하면서 저장량을 약 92~93% 줄일 수 있다는 점입니다. 팀에서는 이 보관 비교와 제한된 생성 개선 중 어떤 방향을 중심으로 할지 논의하고, 방법을 고정한 뒤 아직 채점하지 않은 FINAL144를 평가하려 합니다.

### English

My experiments study what to retain for network queries when the raw records are unavailable: a learned model, generated tables, or small summaries. The first Gate did not add safe coverage beyond summaries. Diagnosis showed that many protocol and port conditions disappeared during generation, rather than in the codec. Explicit categorical outputs recovered support, but large byte sums remained distorted. A matched context-only byte-head experiment across three training seeds then reduced development mean SUM error by 23.7%. However, only one seed passed every admission check, and the Gate is still inconsistent. The clearest cost result is that retaining the same three generated draws reproduces current answers and risk evidence with about 92–93% less storage. We now want to choose between a retention-comparison focus and a bounded generator-improvement focus, freeze the method, and evaluate the still-unscored FINAL144 set.

## 01. 무엇을 했고, 무엇이 남았는가 / What we built. What the evidence says.

### 한국어

제가 진행한 방향은 원본 없이 네트워크 통계에 답하기 위해 어떤 정보를 남길지, 그리고 언제 답하거나 보류할지 실험하는 것입니다. 구현과 반복 실험은 완료됐습니다. 오늘의 핵심 결과는 byte 생성의 개발 오차 개선과, 같은 생성 표본을 저장하는 강한 비용 비교군입니다. Gate 자체의 효과는 아직 확인되지 않았습니다.

### English

My track studies what to retain for network queries without the raw archive, and when to answer or abstain. We have a working system and repeated experiments. The strongest findings are improved development byte-sum error and a strong retained-draw storage control. The Gate itself has not yet demonstrated reliable utility.

Evidence: S07, S08, S09

## 02. 주제: 원본 없이 무엇을 남기고 답할까? / Research question: what should we retain?

### 한국어

처음에는 PrvTel에 Gate를 붙이는 접근이었습니다. 이후 어떤 통계가 사라지는지 분석하고, 모델과 저장 표·요약을 같은 비용 기준으로 비교하는 방향을 합쳤습니다. 이 그림에서 중요한 경계는 원본 정답이 온라인 의사결정으로 들어가지 않는다는 것입니다.

### English

We started with a Gate on top of PrvTel, then combined it with failure diagnosis and model-versus-table-versus-summary retention comparisons. The key boundary is that reference truth stays outside online decisions.

Evidence: S00, S01

## 03. 평가를 읽는 법 / How to read the experiments

### 한국어

큰 오답의 개수와 평균 SUM 오차는 다른 지표입니다. 전자는 질문마다 두 배 이상 틀리는지를 보고, 후자는 전체 byte 규모 대비 절대 손실을 봅니다. 서로 반대 방향으로 움직일 수 있습니다. 지금까지 사용한 개발 질문과 아직 열지 않은 FINAL도 구분했습니다.

### English

Serious-error counts and mean normalized SUM error measure different things. One counts query-level errors beyond a factor of two; the other measures absolute loss relative to total traffic. They can move in opposite directions. We also separate repeatedly inspected development queries from the unscored FINAL set.

Evidence: S04, S06, S07

## 04. 지금까지의 실험 지도 / The experiment trail

### 한국어

이 표가 제가 한 일의 전체 흐름입니다. 단순히 학습 시간을 늘린 것이 아니라, Gate의 실패에서 시작해서 support 손실을 진단하고 출력 방식과 byte 분포를 단계적으로 바꿨습니다. 각 단계의 질문과 데이터가 달라서 숫자를 하나의 곡선으로 합치지 않았습니다.

### English

This is the full sequence of my work. Rather than simply adding training time, we diagnosed support loss after the Gate failed, then changed categorical outputs and byte modeling in stages. Because workloads and conditions changed, we do not present these numbers as one continuous benchmark curve.

Evidence: S01, S02, S03, S04, S06, S07

## 05. 초기 Gate: 작동했지만 추가 가치는 없었다 / Early Gate: operational, with no added utility

### 한국어

Gate는 위험한 후보를 모두 보류해서 요약만큼만 답했습니다. 이 결과는 구현 성공과 연구 가설 성공을 구분하게 해줬습니다. byte 신호를 추가해도 생성 표본에 해당 조건이 없으면 신호를 활용할 수 없어서, 생성 support의 원인을 분석했습니다.

### English

The Gate abstained on approximate answers and answered only what the summary supported. This separated an implementation milestone from a successful research hypothesis. Adding byte evidence could not help when the relevant condition was missing from the samples, so we moved to support-loss diagnosis.

Evidence: S01, S02

## 06. 어디서 정보가 사라졌는가? / Where did the support disappear?

### 한국어

Codec를 통과했을 때는 양수 조건이 모두 남아 있었습니다. 모델 이후 범주 context가 사라지는 현상이 핵심이었습니다. 명시적 범주 출력은 이를 줄였고 조건부 byte head도 큰 오답 개수를 줄였습니다. 하지만 큰 TCP byte 합계가 더 낮아져 평균 SUM 오차는 악화됐습니다.

### English

All positive conditions survived the codec roundtrip. The main loss appeared after the model, where category contexts disappeared. Explicit categorical outputs recovered much of that support, and the conditioned byte head reduced serious-error counts. However, large TCP sums became more underestimated, worsening mean SUM error.

Evidence: S03, S04

## 07. 큰 byte 값과 분포를 복원하는 실험 / Repairing byte magnitude and distribution

### 한국어

여기서는 byte 평균 하나를 예측하는 방식에서 분포 자체를 복원하는 방식으로 바꿨습니다. 평균 오차는 개선됐지만 전체와 TCP, UDP의 중요한 총량을 동시에 지키지는 못했습니다. 그래서 좋은 평균값 하나만 보고 채택하지 않았습니다.

### English

We changed byte prediction from a shared mean to a repaired distribution. Average error improved, but important all/TCP/UDP totals were not protected simultaneously. We therefore did not adopt it based on one favorable mean.

Evidence: S06

## 08. Context-only byte head의 개선 / Context-only bytes improve SUM error

### 한국어

가장 반복성이 있는 생성 결과입니다. byte head가 encoder posterior 특징에 의존하던 경로를 제거하고 context만 쓰게 했더니 세 seed 모두 평균 SUM 오차가 줄었습니다. 다만 seed44는 큰 SUM 오답이 하나 늘었고 전체 기준은 seed43만 통과해서 최종 모델이라고 부르지는 않습니다.

### English

This is our most repeatable generator finding. Removing the byte head’s dependence on encoder-posterior features and using context only reduced mean SUM error in all three seeds. But seed44 gained one serious SUM error, and only seed43 passed full admission, so this is not a selected final model.

Evidence: S07

## 09. 저장한 요약으로 단순 보정하면? / What can simple retained-summary correction do?

### 한국어

저장된 요약만으로도 할 수 있는 간단한 보정과 비교했습니다. KL 보정은 일부 seed의 SUM 오차를 줄였지만 모든 경우에 유리하지 않았습니다. 특히 seed43에서는 아주 소수의 행에 가중치가 집중돼서, 건수 붕괴 문제가 보정만으로 해결되지 않는다는 것을 확인했습니다.

### English

We also compared simple corrections that use retained summaries only. KL helped some seeds but not all. In seed43, weights concentrated on a very small effective sample, showing that correction alone does not resolve missing categorical support.

Evidence: S07

## 10. 새 Gate의 응답률과 오답률 / The revised Gate: coverage and risk

### 한국어

Gate에는 더 구체적인 질의 정보와 보정 진단을 넣었습니다. 그러나 실제 threshold로 실행했을 때 seed43은 전부 보류했고, seed42와44도 목표 위험을 안정적으로 달성하지 못했습니다. 그래서 이 부분을 성공한 기여라고 주장하지 않고 해결 과제로 보고합니다.

### English

We added richer query information and correction diagnostics to the Gate. At the actual frozen threshold, seed43 abstained on everything, and seeds42 and44 did not consistently achieve the intended risk level. We report this as an open problem, not a successful reliability contribution.

Evidence: S07, S10

## 11. 가장 강한 비용 결과: 같은 표본을 저장하기 / Strongest cost result: retain the same draws

### 한국어

모델 프로필은 세 draw를 쓰고 표 전용은 한 draw를 써서, 그 차이를 공정하게 통제할 필요가 있었습니다. 같은 세 draw를 그대로 저장하고 정책도 바꾸지 않았더니 현재 답과 위험 신호가 같았습니다. 저장량은 약 92~93% 줄었습니다. 새 독립 생성 기능까지 대체한다는 주장은 하지 않습니다.

### English

The model profile used three draws whereas table-only used one, so we added a matched control. Storing exactly the same three draws with the unchanged policy reproduced current answers and risk evidence, with about 92–93% less storage. We do not claim this replaces fresh independent generation.

Evidence: S07, S08

## 12. 지금 실제로 동작하는 것 / What works in the implementation

### 한국어

코드가 제안서 수준에 머물러 있지는 않습니다. 실제 CPU 새 생성, 모델 없는 서빙, 저장물 검증, 분리된 평가가 동작합니다. 데모에서는 같은 질문에 각 정보원이 어떻게 답하고 어떤 비용을 쓰는지를 보여줄 수 있습니다. 응답이 보류되면 그 이유도 보여줄 수 있습니다.

### English

This is beyond a proposal: fresh CPU generation, model-free serving, artifact validation and separate evaluation work. A demo can show how each retained source answers the same question, what it costs, and why the Gate answers or abstains.

Evidence: S09, S11

## 13. 팀에서 어떤 방향을 선택할까? / Which direction should the team consider?

### 한국어

오늘 팀에서 제 안을 설명한다면 저장 방식 비교를 가장 강한 실증 결과로 먼저 보여주겠습니다. 그 다음 context-only head의 반복 가능한 개발 개선을 보여주되, 채택 기준과 Gate의 한계를 함께 말하겠습니다. 다른 팀원의 결과를 아직 비교하지 않았으니 이것이 팀 전체에서 가장 좋다고 말할 수는 없습니다.

### English

For the team discussion, I would lead with retention comparisons as the clearest empirical finding, then show the repeated context-only improvement with its admission and Gate limitations. I have not evaluated teammates’ alternatives, so I cannot claim this is the best direction for the whole team.

Evidence: S04, S07, S08

## 14. 내일 설명할 내용과 이후 실행 계획 / What to say tomorrow, and what comes next

### 한국어

다음 단계는 팀 방향 선택입니다. 방향을 정한 다음 필요한 규모와 세 seed의 비교를 끝내고 설정을 고정한 뒤 FINAL을 평가하겠습니다. 교수님께는 생성모델 개선과 비용을 포함한 보관 비교 중 어느 쪽을 과목 프로젝트의 중심으로 두는 것이 적절한지도 여쭙고 싶습니다.

### English

Our next step is to select the team direction. We will finish the necessary scale and three-seed comparisons, freeze settings, then evaluate FINAL. We would also like feedback on whether the course project should center on generator repair or on retention comparisons with full cost accounting.

Evidence: S00, S07, S09

## 15. 근거 자료와 예상 질문 / Evidence and likely questions

### 한국어

모든 숫자는 기존 보고서와 저장된 수치로 연결했습니다. 최종 평가나 새로운 데이터에 대한 보장으로 과장하지 않았습니다. 추가 질문이 나오면 이 페이지의 범위와 근거를 기준으로 설명하면 됩니다.

### English

Every number is traceable to an existing report and saved metrics. We do not present development findings as final performance or guarantees on new data. This page summarizes the scope and evidence for follow-up questions.

Evidence: S00, S01, S02, S03, S04, S06, S07, S08, S09, S10, S11

