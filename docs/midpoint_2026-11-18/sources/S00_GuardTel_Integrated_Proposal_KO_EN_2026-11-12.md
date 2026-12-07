# GuardTel: Budgeted Retention and Evidence-Guided Querying

## 보관 방식 분석과 정보원 선택·보류를 결합한 네트워크 통계 시스템

한영 통합 연구제안서 / Bilingual integrated proposal — 2026-11-12
Discussion draft v1.0; final presentation 2026-12-07.

## 1. 연구 개요 / Project overview

### 한국어

**연구 목적**

네트워크 기록을 생성모델로 보관할 때 어떤 통계가 왜곡되는지 분석하고, 제한된 저장 공간에서 모델·합성 표·통계 요약을 어떻게 구성하고 사용할지 연구한다. GuardTel은 보관된 근거만으로 정보원을 선택해 답변하거나 보류한다.

**핵심 연구 질문**

> 같은 전체 보관 예산에서, 원본 기록을 조회하지 않는 정보원 선택·보류 정책이 단순한 고정 정책보다 더 많은 질문에 신뢰할 만한 답을 제공할 수 있는가?

**하나의 프로젝트로 연결**

- 분석: 전처리·변환·생성 단계의 오류와 실제 보관 비용을 확인한다.

- 시스템: 사용할 정보원과 답변·보류를 결정하는 GuardTel을 구현한다.

- 추가 실험: 작은 decoder 변경이 전체 관계를 개선하는지 시험한다.

**현재 확인됨:** 학습 모델, CPU 생성·질의 실행, 단계별 개발 분석. **구현 예정:** 통합 선택 정책, 요약 비교군, 비교 UI, 최종 평가. 주 실험은 non-private이며 새 방법의 성과나 DP 보장 완료를 주장하지 않는다.

### English

**Objective**

We study how generative retention distorts historical network statistics and how a limited storage budget should be allocated across models, synthetic tables, and statistical summaries. GuardTel uses only retained evidence to select an answer source or abstain.

**Central research question**

> At the same total retained-state budget, can evidence-based source selection and abstention answer more archive queries reliably than simple fixed policies, without query-time access to raw records?

**One integrated project**

- Diagnose preprocessing, codec, and generation errors and measure complete retention costs.

- Build GuardTel to select a retained source and answer or abstain.

- Test one small decoder intervention as an optional extension.

**Verified:** trained models, CPU generation/query execution, and exploratory stage analysis. **Planned:** integrated policy, summary baselines, comparison UI, and final evaluation. The primary track is non-private; improved performance and end-to-end DP are not established.

## 2. 실제 관찰과 연구 질문 / Evidence and research questions

Development observation / 개발용 관찰 — native non-private seed42, 20,000 flows

| Stage / 단계 | COUNT | SUM(IN_BYTES) |
| --- | --- | --- |
| Reference / 원본 | 3,063 | 430,535 |
| Codec roundtrip / 변환·복원 | 3,063 | 430,696 |
| Model generation / 모델 생성 | 3,415 | 15,140,694 |

### 한국어

UDP·목적지 포트 53의 개수는 약 **11.5%** 차이지만 byte 합계는 **35.17배**였다. 다른 seed에서는 전체 합계가 약 6.08% 차이인데도 같은 조건의 합계는 18.45배였다. 개발 관찰이며 원 논문 전체의 성능으로 일반화하지 않는다.

**세 가지 핵심 질문**

- **RQ1 / 진단:** 어떤 질의가 어느 단계에서 왜곡되는가?

- **RQ2 / 보관:** 어떤 구성의 정확도·지원 범위·전체 비용이 유리한가?

- **RQ3 / 선택:** 같은 artifact를 쓰는 단순 정책보다 GuardTel이 나은가?

기존 네 신호 평균 게이트는 support-only보다 좋았지만 강한 변동성·모델 불일치 기준보다 우수하지 않았다. 따라서 결합 자체를 성과로 가정하지 않고 강한 비교군을 사용한다.

### English

For UDP and destination port 53, count error was about **11.5%**, but the byte sum was **35.17 times** the reference. Another seed had only 6.08% global-sum error yet an 18.45-times conditional sum. These exploratory results do not characterize every PrvTel configuration.

**Three core questions**

- **RQ1 / Diagnosis:** Which queries distort at which stages?

- **RQ2 / Retention:** Which profiles offer better fidelity, coverage, and full-state cost?

- **RQ3 / Selection:** Does GuardTel beat simple policies using the same artifacts?

The earlier four-signal gate beat support-only but did not outperform stronger variance/disagreement baselines. Combining signals is therefore a hypothesis to test, not an established improvement.

## 3. 통합 구조와 정보 경계 / Integrated architecture and boundary

```text
OFFLINE: Archive + labels -> Build profiles / fit policy -> Frozen artifacts + policy
ONLINE: Query + retained artifacts -> GuardTel -> Answer(source) / Abstain
Reference evaluator remains separate; no raw-oracle feedback to online decisions.
```

### 한국어

**오프라인: 무엇을 보관할지 결정**

원본 archive D로 후보 모델·표·요약을 만들고, 개발·보정 질의로 구성과 정책을 정한다. 보관 예산 B를 넘는 구성은 허용하지 않는다. 선택한 profile과 위험 정책을 최종 평가 전에 고정한다.

**온라인: 어느 답을 사용할지 결정**

질문과 보관된 artifact만으로 지원 여부, 추정값과 위험 신호를 얻는다. GuardTel은 허용 가능한 정보원을 선택하거나 보류한다. 평가 oracle의 참값·미보관 원본 support·최종 평가 오차는 온라인 입력으로 사용하지 않는다.

평가 oracle은 별도로 원본을 읽을 수 있다. 데모의 정답 비교 패널은 이 격리된 평가 결과를 표시하며, 정책의 입력으로 되돌려 보내지 않는다.

### English

**Offline: choose what to retain**

Build candidate models, tables, and summaries from archive D. Use development/calibration queries to select a profile and policy within budget B. Freeze both before final evaluation; profiles exceeding B are infeasible.

**Online: choose which answer to use**

Use the query and retained artifacts to obtain support status, estimates, and risk signals. GuardTel chooses an eligible source or abstains. Oracle truth, unretained raw support, and final-test errors are never online features.

A separate evaluator may read the original archive. A demo reference panel displays isolated evaluation results and does not feed truth back into the policy.

## 4. 정보원 선택·보류 정책 / Source selection and abstention

### 한국어

**최소 정책의 처리 순서**

- **1. 지원 여부:** 각 정보원이 정확 지원·근사 지원·미지원 중 어디에 해당하는지 확인한다.

- **2. 근거 수집:** 질의 구조, 생성 support, 반복 생성 변동, bin 경계·해상도, 관련 요약과 모델의 차이를 계산한다.

- **3. 위험 추정:** 정보원별 로지스틱 회귀 위험 모델을 개발 질의로 학습하고 보정 집합에서 기준을 정한다.

- **4. 선택:** 기준을 통과한 정보원 중 예상 실행 비용이 낮은 것을 선택한다. 모두 미지원이거나 위험하면 보류한다.

정확 지원은 보관된 통계에서 연산이 정확하다는 뜻이다. noisy Q에서 만든 요약이라면 원본 D에 대한 정확성을 보장하지 않는다.

**무엇이 실제 연구 대상인가**

요약이 정확히 지원하는 질문은 직접 답할 수 있다. 더 어려운 실험은 요약이 직접 답하지 못하는 복합 질의에서, 관련 저차 통계의 불일치가 모델 오류의 근거가 되는지 확인하는 것이다.

Zero-support는 별도 신호로 처리하며, 전부 0인 표본의 CV=0을 신뢰 근거로 해석하지 않는다.

점수는 경험적 위험 추정이며 정확성 보장이 아니다. 모델과 요약이 같은 전처리 결과에서 왔다면 둘의 일치도 정답을 보장하지 않는다. 전 질의의 순위를 다시 계산하는 방식이 아니라 질의마다 실행 가능한 고정 정책을 사용한다.

### English

**Minimum decision procedure**

- **1. Support:** classify each source as exact-support, approximate-support, or unsupported.

- **2. Evidence:** compute query structure, synthetic support, repeated-generation variation, bin resolution/boundaries, and model-versus-summary residuals.

- **3. Risk:** fit a small source-specific regularized logistic risk scorer on development queries and set thresholds on calibration queries.

- **4. Decision:** choose the lowest expected-cost eligible source below threshold; abstain when all sources are unsupported or risky.

Exact support means exact computation over retained statistics, not zero error against D when those statistics come from noisy Q.

**What is being tested**

A fully supported summary can answer directly. The harder question is whether discrepancies on related low-order statistics identify model errors on conjunctions that the summary cannot answer directly.

Treat zero support explicitly; CV=0 across all-zero batches is not evidence of reliability.

Scores are empirical, not correctness guarantees. Agreement between sources sharing the same preprocessing does not prove accuracy. The frozen policy operates per query rather than reranking the entire test workload.

## 5. 비교군과 보관 예산 / Baselines and retention budget

Two comparisons / 두 종류의 공정한 비교

| Comparison / 비교 | Required controls / 필수 기준 |
| --- | --- |
| Same artifacts / 같은 보관물 | Summary-first -> model; source selection; source selection + abstention |
| Same budget B / 같은 예산 | Model-only; retained table; summary-only; GuardTel profile |
| Risk baselines / 위험 기준 | Support-only; variance-only; disagreement-only with full ensemble cost |

### 한국어

**같은 정보로 정책만 비교**

요약이 지원하면 요약을 쓰고 나머지는 모델로 답하는 고정 정책을 반드시 넣는다. 선택만의 효과와 보류의 효과를 분리한다. 추가 정보를 더 가진 시스템이 단일 모델보다 좋다는 결과만으로 정책의 우위를 주장하지 않는다.

**전체 비용을 센다**

모델·변환·사전·인덱스·요약·정책·persistent cache를 모두 포함한다. 모델 불일치 기준은 모든 모델과 생성 비용을 센다. 예산을 넘으면 infeasible로 표시하고 비용 곡선에 별도로 제시한다. encoder 제거 같은 일반 최적화는 공통 적용한다.

기존 20k 내부 noise-v2의 같은 합성 입력 Q를 보관하는 기준도 별도 비교한다. Q=D인 non-private 경우는 원본 참조로 표시한다. 요약의 미지원 질의를 0으로 처리하지 않는다.

### English

**Compare policies on identical evidence**

Include a fixed summary-first router with model fallback. Separate routing gains from abstention gains. Merely supplying more information than a single-model baseline does not establish a better policy.

**Count the complete state**

Include model, transforms, vocabulary, indices, summaries, policy, and persistent caches. Disagreement pays for every model and its generation cost; over-budget profiles are marked infeasible and shown separately on cost curves. Apply common optimizations equally.

Separately compare retaining the identical 20k internal noise-v2 surrogate Q used for VAE training. When non-private Q equals D, label it a raw reference. Unsupported summary queries are not zero answers.

## 6. 데이터·질의·평가 지표 / Data, workloads, and metrics

### 한국어

**필수 실험 범위**

NF-UNSW-NB15-v2의 동일 8필드, 20k·100k archive, 학습 seed 3개를 사용한다. 학습 seed와 생성 seed를 분리한다. 더 큰 규모와 두 번째 데이터셋은 확장 항목이다.

**개발·보정·최종 평가**

1~3개 조건의 COUNT·SUM 쌍을 포함한 약 200개 질문을 목표로 한다. field 조합과 threshold family를 묶어 약 40/20/40으로 분리하고 정답 계산 전에 manifest를 고정한다. 기존 관찰 조건은 개발용이다.

**주요 성능**

- 같은 답변률에서 큰 오류율, 또는 같은 큰 오류율에서 답변률.

- COUNT·SUM 정규화 오차, zero/low-support, false-zero, 정보원 선택 비율과 미지원 비율.

- 전체 bytes, peak RAM, cold/warm CPU p50/p95, 전처리·학습·생성 시간.

실행 비용은 선택한 답의 계산뿐 아니라 근거 수집·비선택 정보원의 실행·정책 판단을 모두 포함한다. 공통 계산은 한 번만 센다.

q-error는 max((추정+s)/(참값+s), (참값+s)/(추정+s))다. 큰 오류의 초안 기준은 q-error > 2다. COUNT smoothing은 1건, SUM은 1 KiB로 두고 민감도를 별도 보고한다. 최종 평가 전에 확정한다. 항상 보류하는 정책은 성공으로 보지 않는다.

### English

**Minimum experiment scope**

Use the same eight NF-UNSW-NB15-v2 fields, 20k/100k archives, and three training seeds. Separate training and generation seeds. Larger scales and another dataset are extensions.

**Development, calibration, and final**

Target about 200 COUNT/SUM queries with one to three predicates. Group field combinations and threshold families into roughly 40/20/40 splits and freeze identities before truth evaluation. Previously inspected conditions remain development data.

**Primary outcomes**

- Serious-error rate at matched answer coverage, or coverage at matched serious-error rate.

- Normalized COUNT/SUM error, zero/low-support and false-zero cases, source shares, and unsupported rate.

- Full bytes, RAM, cold/warm CPU p50/p95, and preprocessing/training/generation time.

End-to-end latency includes evidence collection, unselected-source work, and policy decisions, not only the selected answer. Count shared work once.

q-error = max((estimate+s)/(truth+s), (truth+s)/(estimate+s)). Draft serious error: q-error > 2, with smoothing of one flow for COUNT and 1 KiB for SUM; report sensitivity and freeze definitions before final testing. All-abstain is not a successful policy.

## 7. 과학적 타당성과 개인정보 범위 / Validity and privacy scope

### 한국어

**정답과 정책의 경계**

큰 오류 label은 오프라인에서만 참값을 사용해 만든다. 주 실험에서 이 label로 정책을 학습하는 것은 non-private 연구 track이다. 그 정책의 공개가 자동으로 DP 후처리가 되지는 않는다.

**현재 주장하지 않는 것**

- 원 논문 전체 재현, 검증된 end-to-end DP, 모든 질의의 정확성 보장.

- 단계별 절대오차를 빼서 얻은 인과 기여율 또는 COUNT·SUM의 필연적 상충.

- 전체 workload의 percentile로 만든 탐색 순위를 배포 가능한 보정 정책이라고 부르는 것.

**평가 무결성**

기존 봉인 파일은 유지한다. 초기 탐색에 노출된 final identity 1개는 별도 표시하고, 원래 96개 전부를 미관찰 최종 평가라고 부르지 않는다. identity 분리만으로 template 독립성을 주장하지 않는다.

검증된 DP 입력만 사용하는 후처리 확장은 선택 사항이다. 원본에서 새 요약·보정 label을 얻는 경우의 privacy 비용은 별도 검토한다. 원본 삭제만으로 DP가 성립하지 않는다.

### English

**Truth and policy boundary**

Create error labels using truth offline only. A policy fitted from those labels belongs to the non-private primary track; releasing it is not automatically DP post-processing.

**Claims not established**

- Complete paper reproduction, verified end-to-end DP, or correctness guarantees for every query.

- Causal error shares obtained by subtracting absolute errors, or an inevitable COUNT/SUM tradeoff.

- Treating exploratory whole-workload percentile ranks as a deployable calibrated policy.

**Evaluation integrity**

Preserve the original sealed file. Mark the one final identity exposed in preliminary exploration separately; do not describe all 96 as untouched test evidence. Disjoint identities alone do not imply independent templates.

A verified DP-input extension is optional. New raw-derived summaries or calibration labels require separate privacy accounting. Deleting raw files alone does not establish DP.

## 8. 제한된 생성구조 개선 실험 / A limited decoder intervention

Controlled ablation / 통제된 절제 실험

| Variant / 비교군 | Change / 변경점 |
| --- | --- |
| V0: Existing adaptation | Original protocol embedding/decoding |
| V1: Categorical control | Explicit protocol head; other outputs independent of sampled protocol |
| V2: Conditional decoder | Same protocol head; other outputs conditioned on protocol |

### 한국어

관측한 protocol/port별 byte 왜곡에 맞춘 작은 개입이다. V1·V2는 encoder 입력, categorical loss, codec과 주요 학습 설정을 맞춘다. V2는 학습 시 실제 protocol을 조건으로 쓰고, 생성 시 head에서 샘플링한 protocol을 사용한다.

8필드 출력과 질의 범위를 유지한다. 추가 parameter·상태·지연을 모두 센다. 먼저 gate 없이 출력 품질을 보고, 그다음 통합 시스템에서 비교한다.

**중단 기준**

**11월 18일**까지 개발 실험에서 설득력 있는 신호가 없으면 구조 탐색을 중단한다. 단일 seed나 학습한 질의에서만 좋아지면 일반화 성과로 보지 않는다. 이 실험이 실패해도 주 비교와 GuardTel 검증은 완료한다.

Categorical/conditional generation 자체는 새로운 기법이라고 주장하지 않는다. 이 실험은 관측한 실패에 대한 통제된 개입이다.

### English

This small intervention targets observed protocol/port-conditioned byte distortion. V1/V2 share encoder representation, categorical objective, codec, and principal training settings. V2 uses teacher forcing in training and its sampled protocol in generation.

Preserve all eight fields and query scope. Charge every added parameter, artifact, and latency cost. Evaluate generator quality without a gate before integrated-system comparisons.

**Go/no-go**

Stop architecture exploration by **November 18** if development evidence is weak. A single-seed or training-query gain is not generalization. Complete retention comparisons and GuardTel evaluation even if this intervention fails.

Categorical or conditional generation is not claimed as a new algorithm. This is a controlled intervention on an observed failure mode.

## 9. 구현·라이브 데모·일정 / Implementation, live demo, and schedule

Delivery plan / 구현·평가 일정 — final presentation: December 7, 2026

| Dates / 기간 | Milestone / 완료 기준 |
| --- | --- |
| Nov 12-15 | Baselines, supported-query contract, source-selection skeleton |
| Nov 16-18 | Risk-policy calibration; optional decoder go/no-go |
| Nov 19-24 | 3 seeds; 20k/100k cost, coverage, and fidelity experiments |
| Nov 25 | Freeze artifacts, policy, workload, and metrics |
| Nov 26-Dec 1 | Final evaluation and independent crosschecks |
| Dec 2-7 | Presentation, reproducible live demo, and backup recording |

### 한국어

**3분 데모**

- 질문을 바꾸고 모델·합성 표·요약의 추정값·지원 여부·비용을 비교한다.

- GuardTel의 선택 정보원 또는 보류 사유를 확인한다.

- 새 seed로 실제 생성을 실행한다. 저장 표·cache와 명확히 구분한다.

- 별도 평가 패널에서 개발 질의의 참값·오차를 표시한다.

학습은 미리 완료한다. source adapter, 위험 정책, 평가 oracle, 비용 profiler를 분리하고 artifact version을 기록한다. 핵심 산출물은 실행 가능한 비교·선택 시스템이다.

### English

**Three-minute demonstration**

- Change a query and compare estimates, support status, and costs across sources.

- Inspect GuardTel's selected source or reason for abstention.

- Generate fresh rows with a new seed; label saved tables and caches separately.

- Show development references/errors in a separate evaluation panel.

Train beforehand. Separate source adapters, risk policy, evaluation oracle, and cost profiler; record artifact versions. The central deliverable is a runnable comparison-and-decision system.

## 10. 기대 기여와 선행연구 / Contributions and related work

### 한국어

**검증할 기여**

- 평균이 가리는 조건부 통계 왜곡을 단계별로 재현한다.

- 전체 비용과 지원 범위를 포함한 보관 방식 선택 근거를 제시한다.

- 동일한 artifact를 쓰는 고정 정책보다 선택·보류가 유리한지 검증한다.

Answer/Summary/Abstain은 초기 GuardTel에도 있었다. 결합·UI·COUNT+SUM loss 자체의 최초성을 주장하지 않는다. 개선이 없으면 해당 범위의 부정적 결과와 단순 정책의 충분성을 보고한다.

**직접 관련된 근거**

- [[1] PrvTel — NSDI 2026](https://www.usenix.org/system/files/nsdi26-zhou-yajie.pdf)

- [[2] DP-PQD — PVLDB 2023](https://www.vldb.org/pvldb/vol17/p65-patwa.pdf)

- [[3] AIM — PVLDB 2022](https://www.vldb.org/pvldb/vol15/p2599-mckenna.pdf)

- [[4] RAP++ — NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/7428310c0f97f1c6bb2ef1be99c1ec2a-Abstract-Conference.html)

- [[5] GEM+ — arXiv preprint, 2025](https://arxiv.org/abs/2511.09672)

- [[6] Synthetic-data post-processing — NeurIPS 2023](https://papers.nips.cc/paper_files/paper/2023/file/ca6980a3dba7fb3e4e66925656dba68b-Paper-Conference.pdf)

- [[7] NetShare — SIGCOMM 2022](https://github.com/netsharecmu/NetShare)

- [[8] Privacy/quality tradeoffs — PoPETs 2026](https://petsymposium.org/popets/2026/popets-2026-0085.php)

### English

**Contributions to test**

- Reproduce stage-specific conditional distortions hidden by global averages.

- Provide retention guidance accounting for full costs and supported workload coverage.

- Test whether selection/abstention beats fixed policies using identical artifacts.

Answer/Summary/Abstain already appeared in the original GuardTel plan. Integration, UI, and joint COUNT/SUM loss are not claimed as firsts. Report negative results and sufficient simple policies when improvements are absent.

**Closest evidence**

- [[1] PrvTel — generative telemetry retention](https://www.usenix.org/system/files/nsdi26-zhou-yajie.pdf)

- [[2] DP-PQD — per-query quality decisions using raw D](https://www.vldb.org/pvldb/vol17/p65-patwa.pdf)

- [[3] AIM — adaptive measurements and error bounds](https://www.vldb.org/pvldb/vol15/p2599-mckenna.pdf)

- [[4] RAP++ — mixed statistical-query synthesis](https://proceedings.neurips.cc/paper_files/paper/2022/hash/7428310c0f97f1c6bb2ef1be99c1ec2a-Abstract-Conference.html)

- [[5] GEM+ — adaptive measurement + neural generation](https://arxiv.org/abs/2511.09672)

- [[6] Post-processing — reweighting selected measures](https://papers.nips.cc/paper_files/paper/2023/file/ca6980a3dba7fb3e4e66925656dba68b-Paper-Conference.pdf)

- [[7] NetShare — network-specific synthetic generation](https://github.com/netsharecmu/NetShare)

- [[8] PoPETs — representation and network-data quality](https://petsymposium.org/popets/2026/popets-2026-0085.php)
