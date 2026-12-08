# 논문 리뷰 대응 CPU 분석 (2026-12-09, v1)

모의 3인 자체 리뷰가 요청한 CPU 전용 분석 네 가지, (3)·(2)·(4)·(5)의 결과예요.

- 새 학습, GPU 사용, 기존 run 수정, `final_queries.json`/P5 접근은 모두 없었어요.
- `paper/main.tex`와 템플릿도 수정하지 않았어요.
- 모델은 비사설이고, DP나 PrvTel 논문 수치의 재현을 주장하지 않아요.
- 통계적 보장도 주장하지 않아요.

**공통 사항**

- 원자료: `runs/paper_review_cpu_2026-12-09_v1/`
- 공개 요약: 이 폴더(`docs/results/paper_review_cpu_2026-12-09_v1/`)
- 코드: `scripts/paper_review_cpu_{common,rescore,recertify,storage,fresh_split,publish,reproduce_smoke}.py`
- 상태 로그: `runs/paper_review_cpu_2026-12-09_v1/state.log`
- 질문 세트: 논문의 fresh public-broad workload, 즉 `configs/paper_cic_five_seed_2026-12-08_v2/queries.json`이에요. 평가 split은 864문항이고, 표는 정답이 비어 있지 않은 문항 기준이에요(UNSW/ToN 684개, CIC 774개).
- 위험(risk)의 분모는 보여 준 숫자 답이에요. seed 반복 5회를 풀링했고, 반복 답은 독립 시행이 아니에요.

**세션 점검**

- 테스트 324개 통과(skip 7), 계약 해시 정상이에요.
- `verify_release`는 실패해요. 원인은 계약 v1 릴리스의 고정 파일 3개(`runs/oracle/calibration_v1_truth.json`, `runs/pools/native_nonprivate_seed42_v1_k20_n20000.{npz,json}`)가 이 작업 복사본에 없기 때문이에요. 이 작업이 만든 문제는 아니고 논문 파이프라인과도 무관하지만, 런북 체크리스트 기준으로 보고해요.

---

## (3) 더 엄격한 오차 허용치로 다시 채점하기

**방법**

- 봉인된 기존 답(serving npz, seal SHA 검증 완료)을 그대로 두고 판정 기준만 바꿔 다시 채점했어요.
- 상대 허용치 ρ는 0.5, 0.25, 0.10, 0.05의 네 가지예요.
- 절대 하한(floor)은 세 가지예요.
  - primary: 10 / 49,368.737 B / 1 / 0.001
  - strict: 1 / 1,024 B / 1 / 0.0001 (논문의 ρ=0.1 재인증과 같은 값)
  - zero: 하한 없음
- 질문 세트는 fresh 평가 split이에요. 이미 ρ=0.5로 한 번 채점된 세트라서 계약상 다시 채점할 수 있어요. 계약 v1 §5도 ρ 민감도를 보조 분석으로 허용해요.
- 새 질의 실행이나 새 결정은 없어요.
- ρ=0.5에 primary 하한을 쓰면 봉인된 평가 69행(표 III와 그림 4의 근거)과 완전히 같아요.

**표 R1. 보여 준 답의 심각 오차 위험(%), primary 하한, ρ = 0.5 / 0.25 / 0.10 / 0.05**

| 방법 | UNSW | ToN | CIC |
|---|---|---|---|
| PrvTel only | 56.5 / 64.2 / 68.8 / 70.6 | 53.6 / 61.8 / 65.5 / 67.0 | 61.9 / 67.5 / 69.2 / 70.6 |
| TVAE only | 57.2 / 67.5 / 71.3 / 72.4 | 41.1 / 50.2 / 56.8 / 59.0 | 40.4 / 51.3 / 59.5 / 61.7 |
| Copula only | 53.9 / 61.8 / 68.9 / 69.6 | 50.0 / 60.9 / 65.7 / 67.4 | 55.6 / 65.0 / 69.2 / 70.3 |
| Simple gate | 52.3 / 60.1 / 64.4 / 65.9 | 53.0 / 63.6 / 68.4 / 70.4 | 55.7 / 63.3 / 65.6 / 67.1 |
| Cross-seed gate | 48.0 / 56.2 / 61.7 / 63.9 | 48.5 / 60.5 / 65.2 / 68.0 | 54.2 / 63.8 / 66.7 / 68.5 |
| Grid certificate | 0.0 / 4.1 / 15.1 / 28.8 | 0.0 / 4.8 / 9.5 / 9.5 | 0.0 / 10.3 / 19.2 / 28.2 |
| Grid + checks | 4.7 / 10.3 / 20.8 / 31.7 | 3.0 / 11.5 / 16.6 / 17.0 | 0.4 / 9.0 / 16.8 / 24.3 |
| Small histogram | 0.0 / 2.6 / 6.8 / 13.7 | 0.0 / 0.0 / 1.9 / 1.9 | 0.0 / 1.8 / 8.8 / 9.7 |
| Large histogram | 0.0 / 0.9 / 2.7 / 4.1 | 0.0 / 1.4 / 2.8 / 2.8 | 0.0 / 3.0 / 6.0 / 8.2 |
| Large + checks | 0.2 / 1.6 / 3.8 / 5.1 | 0.0 / 1.5 / 2.9 / 2.9 | 0.0 / 3.0 / 6.0 / 8.2 |

- 응답률(coverage)은 같은 답을 쓰므로 표 III와 같아요.
- strict 하한에서 large histogram의 위험은 ρ=0.05일 때 4.6 / 6.0 / 9.9%이고, 모델 단독은 71.9 / 76.9 / 76.2%(PrvTel)예요.
- 원자료: `rescore_summary.json`. 하한 세 가지 × ρ 네 가지 × 방법 전체에 계열별 분해까지 들어 있어요.

**표 R2. 요약 뒤에 추가된 모델 답 중 위험한 답 / 추가된 답 (primary 하한), ρ = 0.5 → 0.25 → 0.10**

| 규칙 | UNSW | ToN | CIC |
|---|---|---|---|
| Grid + calibrated | 23/313 → 42 → 61 | 15/238 → 26 → 41 | 3/250 → 6 → 6 |
| Grid + both | 71/414 → 111 → 149 | 39/335 → 102 → 122 | 5/256 → 9 → 14 |
| Small hist + both | 56/122 → 86 → 108 | 31/96 → 82 → 87 | 5/11 → 6 → 11 |
| Large hist + both | 6/45 → 24 → 36 | 0/5 → 5 → 5 | 0/0 |

**보조 분석 R3. 엄격한 ρ에서 다시 인증하기**

- 보존된 구간을 써서 라벨 없이 재인증했어요. 원자료는 `recertify_summary.json`이에요.
- 재인증한 답은 모든 ρ에서 심각 오차가 0이에요. 보존된 구간이 참값을 모두 포함하기 때문이에요.
- Large histogram의 응답률(primary 하한, ρ=0.5 → 0.25 → 0.10 → 0.05):

| 아카이브 | 응답률(%) |
|---|---|
| UNSW | 96.05 → 93.42 → 89.04 → 84.21 |
| ToN | 94.30 → 91.67 → 89.47 → 87.28 |
| CIC | 90.31 → 86.05 → 83.33 → 80.62 |

- CIC를 strict 하한과 ρ=0.1로 재인증하면 82.17%로, 논문 값과 같아요.

**리뷰 지적에 대한 의미: 대체로 유리, 일부 불리**

- 유리
  - 방법 간 순서는 모든 허용치에서 유지돼요. 요약 계열이 가장 낮고, 모델 단독이 50–77%로 가장 높아요.
  - 결론이 50% 기준에서만 성립하는 것은 아니에요.
  - "보호가 위험을 낮춘다"는 비교도 유지돼요. ToN을 예로 들면 ρ=0.1에서 PrvTel only는 65.5%, grid+checks는 16.6%예요.
- 불리 (본문 수정 필요)
  - "no observed serious errors"는 ρ=0.5에서만 성립해요.
  - 같은 답이라도 ρ=0.25에서는 large histogram에 0.9–3.0%, ρ=0.05에서는 4.1–8.2%의 오차가 생겨요. 인증점이 ρ=0.5 구간 안에서 골라진 값이기 때문이에요.
  - 엄격한 기준에서 오차 0을 유지하려면 재인증이 필요하고, 그 대가로 응답률이 4–10%p 떨어져요.
- 불리: 잔여 모델 답의 위험은 기준이 엄격해질수록 빠르게 커져요(예: UNSW grid+calibrated 7.3 → 19.5%).

**제안 문장 (영어)**

- "Re-scoring the same sealed answers at 25%, 10% and 5% relative tolerance preserves the method ordering: the large histogram's shown-answer risk rises to at most 3.0%, 6.0% and 8.2%, while model-only risk is 50–72% (docs/results/paper_review_cpu_2026-12-09_v1/rescore_summary.json)."
- "Zero observed errors is specific to the primary budget; re-certifying the retained intervals at ρ=0.1 keeps zero errors with 89.04/89.47/83.33% coverage on UNSW/ToN/CIC (recertify_summary.json)."

---

## (2) 같은 저장량 예산에서 비교하기

**구성**

- 바이트 축은 표 IV와 같은 회계예요. 보존된 데이터 파일만 세고, 코드·설정·가중치는 빼요.
- 요약 단독: 기존 synopsis 후보 전부를 썼어요(UNSW 44개, ToN 44개, CIC 43개). original coarse/medium/fine grid와 histogram prefix, refined 1–3 단계가 포함돼요. 문항마다 인증을 계산했어요.
- 모델 단독: 기존 100k 생성 테이블에서 앞쪽 n행(6.25k, 12.5k, 25k, 50k, 100k)을 잘라 썼어요.
  - 생성된 행은 i.i.d.이고, COUNT/SUM은 100k로 스케일했어요.
  - 바이트는 같은 npz 압축 크기예요.
  - PrvTel, TVAE, Copula 각각 5개 seed를 썼어요.
- GuardTel: 요약 후보마다 3개 테이블 크기 n을 조합했어요. 요약이 먼저 답하고, 남은 문항에 both-check(veto≤1)를 적용해요.
  - 바이트 = 요약 + PrvTel + TVAE + Copula 테이블이에요.
  - 새 생성은 하지 않았어요.
  - 100k 행에서 모든 문항을 다시 실행한 점은 봉인된 점과 같다는 것을 확인했어요.
- 예산 맞추기: 상한 32 KiB부터 8 MiB까지에서 계열마다 하나씩 골랐어요.
  - 기준은 상한 이하인 구성 중 calibration split에서 위험 ≤5%이면서 응답률이 가장 높은 것이에요.
  - 5%를 만족하는 구성이 없으면 응답률이 가장 높은 것을 고르고 "MISS"로 표시했어요. 모델 단독은 전부 MISS예요.
  - 값은 평가 split 기준이에요.
- 바이트를 정확히 맞출 수는 없었어요. 구성이 이산적이어서 값은 "상한 이하"이고, 실제 바이트는 JSON에 있어요.
  - 예: UNSW 1 MiB에서 요약은 658,156 B, GuardTel은 904,891 B예요.
  - 세 테이블 바이트는 seed마다 달라서 중앙값을 썼고, 범위는 JSON에 있어요.

**표 S1. 평가 split 응답률 / 위험(%)**

| 상한 | 계열 | UNSW | ToN | CIC |
|---|---|---|---|---|
| 64 KiB | 요약 단독 | 51.3 / 0 | 45.6 / 0 | 43.8 / 0 |
| | PrvTel 단독 | 83.5 / 58.2 | 63.9 / 54.8 | 68.4 / 64.3 |
| | GuardTel | 불가 | 불가 | 불가 |
| 256 KiB | 요약 단독 | 58.3 / 0 | 61.4 / 0 | 72.9 / 0 |
| | 최고 모델 단독 | Copula 100 / 54.6 | TVAE 84.0 / 42.7 | Copula 100 / 55.1 |
| | GuardTel | 27.4 / 4.2 | 47.7 / 1.8 | 43.9 / 0.2 |
| 512 KiB | 요약 단독 | 78.5 / 0 | 75.4 / 0 | 90.3 / 0 |
| | 최고 모델 단독 | Copula 100 / 54.6 | TVAE 87.4 / 41.6 | Copula 100 / 54.7 |
| | GuardTel | 67.0 / 1.8 | 68.5 / 0.5 | 81.4 / 0 |
| 1 MiB | 요약 단독 | 96.1 / 0 | 94.3 / 0 | 90.3 / 0 |
| | 최고 모델 단독 | Copula 100 / 54.6 | TVAE 89.5 / 41.7 | TVAE 94.2 / 40.6 |
| | GuardTel | 97.0 / 0.18 (추가 32 중 위험 6) | 94.3 / 0 (추가 0) | 90.3 / 0 (추가 0) |
| 2–8 MiB | 요약 단독 | 96.1 / 0 | 94.3 / 0 | 90.3 / 0 |
| | GuardTel | 97.1 / 0.24 (추가 36 중 위험 8) | 94.4 / 0 (추가 5) | 90.3 / 0 |

- 그림: `storage_curves.png` / `.pdf`. 선은 상한별로 고른 구성이고, 점은 모든 구성이에요.
- 전체 표: `storage_summary.json`의 `caps`와 `points`. 모델 단독의 6.25k–100k 전 구간도 여기에 있어요.

**의미: 유리하면서 동시에 정직한 결론**

- 모델 단독은 같은 바이트에서 응답률이 가장 높지만 위험이 40–65%예요. 저장량을 늘려도 위험은 거의 줄지 않아요.
- 같은 바이트에서는 바이트를 요약에 쓰는 편이 GuardTel 조합보다 우세하거나 같아요(256–512 KiB). 조합은 테이블 3개 값을 내야 해서 그만큼 요약이 작아지기 때문이에요.
- 모델이 더하는 응답률은 1 MiB 이상에서 UNSW +0.9–1.0%p 정도로 작아요. 논문의 "model contribution limited"를 저장량 측면에서 뒷받침해요. 다만 "모델이 필요하다"는 주장에는 불리해요.
- 리뷰어 지적에 대해서는 같은 예산 비교가 논문의 기존 서술("strong retention baseline", "no universal model necessity")과 일치해요.

**제안 문장 (영어)**

- "At matched retained-byte caps (selection on calibration only), model-only tables reach 64–100% coverage but 40–65% shown-answer risk at every cap, whereas summary-only retention reaches 58.3/61.4/72.9% coverage at 256 KiB and 96.1/94.3/90.3% at 1 MiB with no observed serious errors (docs/results/paper_review_cpu_2026-12-09_v1/storage_summary.json)."
- "Spending bytes on three generated tables instead of a larger summary did not pay off below 1 MiB; above it, gated model additions raise UNSW coverage by about one point (97.0% vs 96.1%) at 0.18% shown-answer risk."

---

## (4) 방법을 고정하고 새 split에서 검증하기 (사전 등록)

**사전 등록**

- 파일: `preregistration.json`, SHA-256 `f1dc9efb40dd6a72e7da1b80483e75d6920cac9abbc1e3d1b85c8ee056844df0`
- 고정 시각은 2026-12-08T15:13:21Z(12-09 00:13 KST)이고, 실행 전이었어요.
- 파일 안의 `written_utc` 텍스트에는 16:05Z라고 잘못 적혀 있어요. 실제 고정 시각은 `state.log`와 `.sha256` 파일 기준이에요.
- 등록 내용: 예측, 결과별 논문 문장, 주 평가지표, 그리고 원래 seed의 cutoff를 쓴다는 매핑이에요.

**held-out 부분 선택과 정직한 범위**

- 완전히 손대지 않은 데이터는 없어요.
  - 8개 필드 스키마에는 시간 창 필드가 없어요.
  - 미사용 raw 행은 있지만, 그 위에 학습된 생성기가 없어요. GPU 학습이 필요해서 범위 밖이에요.
  - UNSW의 disjoint50k/200k는 개발용 100k 아카이브와 행이 겹쳐요(중첩 표본). 그래서 쓸 수 없었어요.
- 가장 방어하기 쉬운 선택은 UNSW `overnight_100k` 아카이브와 기존 reference100k 모델이에요.
  - 아카이브는 gate를 개발·보정·평가한 UNSW 100k와 겹치는 행이 0개예요(smoke 검증 완료).
  - 모델은 PrvTel/TVAE seed 42–44와 Copula 3 draw예요. 12-03에 학습돼서 fresh workload나 gate 규칙보다 먼저 존재했어요.
- 이전에 본 것:
  - 이 아카이브는 초기 프로젝트 아카이브예요. 계약 v1의 pilot 20k 행을 포함하고, 다른 질문(796개 follow-up 등)으로 탐색된 적이 있어요.
  - fresh workload, grid-first calibrated 규칙, cutoff, histogram은 이 아카이브에서 계산·채점·조정된 적이 없어요.
- 결론적으로 이 검증은 gate 개발에서 제외된 행 분리 아카이브예요. 새 네트워크나 새 시간 창은 아니에요.
- 고정된 것: grid-first calibrated cutoff(`cpu_new100k_grid.json`, 모델 seed s에 seed s의 cutoff), 서빙 코드(`select_arrays`), 오차 라벨.
- 순서: 결정을 SHA로 봉인한 뒤에 라벨을 계산했어요. 라벨은 엔진과 독립 SQLite로 교차 검증했고, 보존 구간이 참값을 모두 포함하는 것도 확인했어요.

**표 F1. 결과 (ρ=0.5, primary 하한, seed 42–44 풀링)**

| 지표 | 평가 split 비어 있지 않은 문항 (738) | 전체 2,754 중 비어 있지 않은 문항 (2,196) |
|---|---|---|
| **주 지표: grid+calibrated 추가 답 위험** | **2/196 = 1.02%, 95% CP [0.12, 3.64], 단측 상한 3.18%** | 11/445 = 2.47% [1.24, 4.38] |
| Grid+both 추가 답 위험 | 28/234 = 12.0% [8.1, 16.8] | 56/530 = 10.6% [8.1, 13.5] |
| Small hist + both 추가 답 위험 | 25/46 = 54.3% [39.0, 69.1] | 53/111 = 47.7% |
| PrvTel only 응답률 / 위험 | 92.4 / 58.4% | 85.3 / 56.9% |
| Grid certificate 응답률 / 위험 | 31.7 / 0% | 31.7 / 0% |
| Grid+calibrated 응답률 / 위험 | 40.6 / 0.22% | 38.5 / 0.43% |
| Small histogram 응답률 / 위험 | 53.3 / 0% | 49.5 / 0% |

- seed별 grid+calibrated 위험은 0/57, 0/72, 2/67이에요. seed 42만 보면(질문당 답 1개) 0/57이에요.
- cutoff 민감도: cutoff 세트 5개 × 모델 3개 = 15개 조합에서 평가 split 위험은 0% – 16.7%(14/84)예요. 예를 들어 seed 42의 cutoff 0.8875를 seed 44 모델에 적용하면 16.7%가 돼요.
- 사전 등록 결과 분류는 **O1**이에요. 관측값과 CP 상한이 모두 5%보다 낮아요. 사전 예측은 약 6%였고, 상한이 5%보다 낮을 확률은 약 10%로 봤어요.
- 원자료: `fresh_split_results.json`

**의미: 주 지표는 유리, 민감도는 불리**

- held-out 아카이브에서 고정된 규칙이 5% 목표를 만족했어요. 개발 아카이브에서 목표를 넘었던 7.35%/6.30%와 대조적이에요.
- 하지만 다음 사정 때문에 "목표를 신뢰성 있게 만족한다"고 할 수는 없어요.
  - 결과가 cutoff와 모델의 짝에 민감해요(최대 16.7%).
  - 개발 아카이브에서도 같은 seed 42–44만 보면 6/170 = 3.5%로 낮았어요.
  - CP 구간은 반복과 겹치는 술어를 독립으로 취급해서 낙관적이에요.
- 고정 tolerance인 grid+both는 10–12%, small histogram 뒤의 both-check는 48–54%로, 잔여 위험이 크다는 논문 서술을 재확인해요.
- 보장은 주장하지 않아요. Learn-then-Test 같은 유한 표본 위험 제어는 향후 과제예요.

**제안 문장 (영어)**

- "In a pre-registered check on a row-disjoint UNSW archive held out from gate development (prior exposure disclosed), the frozen grid-first calibrated rule added 196 model answers with 2 serious errors (1.02%; 95% Clopper–Pearson [0.12%, 3.64%], treating pooled answers as independent), but applying other frozen seed cutoffs to the same models gave 0–16.7% (docs/results/paper_review_cpu_2026-12-09_v1/fresh_split_results.json)."
- "This empirical observation is not a finite-sample guarantee; calibrated risk control such as Learn then Test is left for future work."

---

## (5) 재현 경로

- 문서: `docs/REPRODUCE.md` (영어). 데이터 획득, 100k 아카이브, 생성기, 요약과 질문, 평가, 그림과 논문, 테스트 순서예요.
- 실행해서 확인한 단계(`reproduce_smoke.json`):

| 단계 | 결과 |
|---|---|
| raw UNSW 체크섬 | 통과 |
| 3개 아카이브 체크섬 | 통과 |
| UNSW 100k = raw[source_rows] | 통과 |
| 질문 세트 정확 재생성 | 통과 |
| fine grid 재빌드 (배열 동일) | 통과 |
| 봉인 답 재채점 (69행 동일) | 통과 |
| 모든 100k bank 재실행 (점 동일) | 통과 |
| 파이프라인 테스트 | 통과 |
| 그림 빌더 복사본 (plot data 동일) | 통과 |

- 실패 1개: PrvTel 2-epoch CPU smoke는 스크립트가 CUDA를 요구해서 중단됐어요(`CUDA is unavailable`). 학습 재현은 GPU에서 약 30 GPU-시간이 필요하고, 이번에는 검증하지 않았어요.
- 이 결과는 재현 경로 지적에 대해 부분적으로 유리해요. CPU 단계는 재현되고, 학습은 GPU와 외부 산출물에 의존해요.

**제안 문장 (영어)**

- "docs/REPRODUCE.md lists data acquisition, archive construction, generator training, synopsis/question generation and evaluation commands; all CPU stages were re-run to identical outputs on 2026-12-09, while generator training requires a CUDA GPU (~30 GPU-hours) and was not re-run."

---

## 한계

- (3) 같은 답을 다시 채점한 결과예요. 엄격한 ρ용으로 서빙 규칙(인증점, veto tolerance)을 다시 맞추지 않았어요. 재인증은 요약에 대해서만 했어요.
- (2) 작은 모델 테이블은 100k 테이블의 앞쪽 행이에요. 작은 테이블을 새로 생성하거나 가중치를 저장하는 경우는 회계에 넣지 않았어요. 가중치 바이트는 제외했어요.
- (2) GuardTel 조합은 both-check만 평가했고, calibrated 조합은 빼었어요. 구성 선택이 calibration split을 쓰지만, 후보 계열 자체는 이전 탐색 뒤에 정해진 것이에요.
- (4) 데이터셋은 UNSW 하나, 아카이브는 하나, 모델 seed는 3개뿐이에요. 이 아카이브는 이전에 탐색된 적이 있어요. 반복은 독립 시행이 아니라서 CP 구간이 낙관적이에요.
- (4) seed와 cutoff의 매핑은 사전 등록에서 정한 임의 규칙이에요. 민감도 범위가 넓어요.
- 공통: 질문 세트는 이미 조사된 fresh workload예요. `verify_release`는 계약 v1 파일 3개가 없어서 실패해요.
