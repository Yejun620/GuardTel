# 12 — GuardTel 에이전트 런북 (Claude용 실행 지침)

- 작성일: 2026-11-08. 사람용 설명은 `12_MASTER_PLAN.md`에 있어요. 단계 ID(P/V/G)는 두 문서가 같아요.
- 이 문서는 Claude가 매 세션 따라야 할 **규칙, 파일 지도, 명령, 합격 기준**이에요. 상태가 바뀌면 3장을 갱신해요.

---

## 1. 세션 시작 체크리스트 (매번)

1. `git status --short`와 `git log --oneline -3`으로 커밋 안 된 작업이 있는지 봐요.
2. `.conda-inference/bin/python -B -m unittest discover -s tests`를 돌려요. 전부 통과해야 하고, 실패하면 다른 일보다 먼저 보고해요.
3. 계약 고정 확인: `python3 -B -S -c "import sys; sys.path.insert(0,'src'); from guardtel.contract import load_contract; load_contract(require_frozen=True)"`
4. 릴리스가 있으면: `.conda-inference/bin/python -B -c "import sys; sys.path.insert(0,'src'); from guardtel.final_guard import verify_release; verify_release('configs/release/release_v1.json')"`
5. 3장의 "다음 작업"을 확인하고, 사용자에게 한국어로 한두 줄 보고하고 시작해요.

## 2. 절대 규칙

### 반드시

- 사용자와는 **한국어**로 소통해요. 계획 문서는 한국어로 처음부터 끝까지 써요.
- 평가 규칙은 `10_EVAL_CONTRACT.md` v1.0과 `configs/evaluation/contract_v1.json`만 따라요.
- 모든 발표 숫자는 파일 경로와 JSON 키로 추적할 수 있어야 해요(`docs/reports/claims.json`, V6).
- 새 코드는 **고정되지 않은 위치**에 둬요: `app/`, `src/guardtel_v2/`, `scripts/p4_*`, `scripts/p6_*`, `scripts/v*_*`, `tests/test_app*.py`, `tests/test_v2_*.py` 등. (고정 목록은 `src/guardtel/*.py`만 glob해요.)
- v2 워크로드의 정답(개발 포함)은 워크로드 manifest를 고정하기 전에 계산하지 않아요. 최종 분할 정답은 v2 정책 동결 뒤 한 번만 계산해요.
- `.conda-inference`에 패키지를 추가할 때는 아래 순서를 지켜요.
  1. `pip freeze > $SCRATCH/constraints.txt`로 현재 버전을 고정해요.
  2. `pip install <pkg> --constraint $SCRATCH/constraints.txt`로 설치해요.
  3. `pip check`를 돌려요.
  4. 보정 dry-run을 다시 돌려 숫자가 동일한지 확인해요.
- 비사설 모델이에요. 모든 산출물에 `privacy_guarantee_claimed: false`와 "PrvTel 논문 수치 재현 아님"을 유지해요.

### 절대 금지

- `configs/evaluation/query_split_v1/final_queries.json`을 실행하거나, 그 쿼리의 정답·특징·추정을 계산하는 일.
  - 예외는 두 가지뿐이에요: 누출 감사의 파싱, 그리고 P5의 `final_guard.load_final_suite` 경로.
- P5(`--suite final`)를 두 번 실행하는 일. `runs/p5/final/`은 한 번만 쓰여요.
- 릴리스 동결 후 고정 파일(4장)을 수정하는 일.
- 결과를 보고 τ, 응답률, 비교 대상, 게이트 후보, 격자, 임계값 규칙을 바꾸는 일.
- 사용자 요청 없이 커밋, 푸시, PR을 하는 일.
- GPU 학습 산출물을 릴리스 경로(`runs/pools/`, `configs/release/`, `examples/development_evaluation/`)에 섞는 일.
- 서빙 코드(`src/guardtel/` 중 오라클이 아닌 모듈, `app/`)가 `guardtel.oracle` 또는 `guardtel.offline`을 import하거나, `data/`·`runs/oracle/`·정답 파일을 여는 일.

## 3. 현재 상태와 다음 작업 (갱신 대상)

| 단계 | 상태 | 비고 |
|---|---|---|
| P0–P2 | 완료, 커밋됨 | `fed9061`, `156eaab`, `cca3f70` |
| P3 선택 | 완료, 커밋됨(`410dfa5`) | G2(d_seed, λ=4), t\*=0.27696, 비교 대상 disagreement_seed |
| V3 | 자동 검사 V3-1~5 **통과** (2026-11-08, `32_V3_VERIFICATION.md`), V3-6은 작성자 자가 리뷰로 완료(2026-11-09, 발견 2건 수정) | 다음: 사용자 커밋 → 동결 |
| P3-F 동결 | **완료** 2026-11-09 (UTC 11-08 15:06), 기준 커밋 `2ab0964`, 47개 파일 고정 | `release_v1.json` 커밋 필요. 이제 `10_EVAL_CONTRACT.md` 포함 고정 파일은 오타 수정도 금지 |
| P4 | 1차 완료(2026-11-09): `app/` 서비스·결정 로그·DSL·CLI·대시보드·평가 화면, `scripts/p4_demo_boundary.sh`, 데모 쿼리 고정(`app/demo_queries.json`), Streamlit 1.67.0을 기존 버전 고정으로 설치(dry-run 동일 확인) | 완료 |
| P6-prep | **완료** (2026-11-09): `scripts/p6_make_report.py`(그림 4개 + 보고서 + summary.json, 보정 dry-run으로 검증), 실패 분류 고정 `40_FAILURE_TAXONOMY.md`, `scripts/v6_claims_check.py` + `docs/reports/claims.json`(17개 통과), `scripts/demo_check.sh`(V7, PASS), `scripts/p5_run_once.sh` | 다음: 11-22 P5까지 대기. 그사이 P7 준비(대체 자료 `docs/demo_fallback/`, 슬라이드 초안), 선택 G 트랙 |
| P5 | **보류** (2026-11-17): 본 결과가 통합 제안서 워크로드(v2)로 바뀌었어요. 새 final에 봉인된 96개가 들어가는지 팀 답을 받기 전에는 실행하지 않아요(들어가면 v2 동결 11-25 뒤로) | 6.4절 |
| v2 평가 (통합 제안서) | 시작 2026-11-17, 브랜치 `jungu/v2-eval`. 계약 초안 `50_EVAL_CONTRACT_V2_DRAFT.md` + `configs/evaluation/v2/contract_v2_draft.json`, `src/guardtel_v2/`(contract, metrics, workload, leak_audit, schema, evaluate), `scripts/v2_make_workload.py`, `tests/test_v2_eval.py`(21개). 워크로드는 dry-run만 했고 고정하지 않았어요. 정답 계산은 아직 금지예요 | 다음: 팀 답(50장 10절) → 워크로드 고정 → 개발·보정 정답 → 비용 측정기, 위험 기준선 어댑터, summary-first 고정 정책 |

일정: V3 11-09–13, 동결 11-13–14(최종 기한 11-21), P4 ~12-01, P6-prep 11-15–21, P5 11-22, V5 11-22–23, P6 11-23–29, G 트랙 go/no-go 11-24, P7 11-30–12-06, V7 12-04·12-05, 데모 12-07.

## 4. 파일 지도

### 4.1 동결 후 고정되는 파일 (`p3_release_freeze.py`의 `pinned_paths`, 47개)

- `configs/evaluation/contract_v1.json`과 `.sha256`, `docs/reports/10_EVAL_CONTRACT.md`
- 개발·보정·최종 세트, `configs/evaluation/calibration_v1/manifest.json`, `runs/oracle/calibration_v1_truth.json`
- `runs/pools/native_nonprivate_seed42_v1_k20_n20000.{npz,json}`
- `examples/development_evaluation/manifest.json`과 참조 CSV 5개, `configs/inference/team_model.json`
- `runs/artifacts/native_nonprivate_seed42_v1/*`
- `configs/release/gate_v1.json`
- `src/guardtel/*.py` **전부**. 새 모듈을 `src/guardtel/`에 추가해도 고정 목록이 바뀌니, 동결 후에는 `app/`에만 추가해요.
- `scripts/p5_final_eval.py`, `scripts/p3_select_gate.py`

### 4.2 모듈 역할

| 모듈 | 서빙 가능? | 역할 |
|---|---|---|
| `contract`, `query`, `executor`, `pools`, `estimate`, `features`, `baselines`, `gate`, `serving`, `metrics` | 예 | 계약 로드, 쿼리 대수, 실행기, 풀, 추정, 특징, 점수, 게이트, 서빙 컨텍스트, 지표 |
| `oracle`, `offline` | **아니오** | 원본 정답, 라벨 부여 |
| `leak_audit`, `final_guard` | 해당 없음 | 감사, 최종 세트 가드 |
| `generator`, `team_demo`, `saved_evaluation` | 기존 팀 코드 | 생성기, 참조 실행기, 저장 출력 평가 |

## 5. 핵심 숫자 (보정 세트, 계약 v1.0)

| 항목 | 값 |
|---|---|
| 아카이브 / 풀 | N=20,000 / 20×20,000, seed 1000–1019, sha `8f03a9b0…` |
| 라벨 | τ_rel=0.5; 하한 COUNT 10, SUM 49,368.737 B, MEAN 10 ms |
| 보정 기본 비율 | 26.5% (답변 가능 347개, 강제 기권 37개) |
| 단일 신호 AUROC | 지지도 0.568, 변동 0.859, d_seed 0.846, d_all 0.804 |
| 보정 SR@70 | 지지도 0.321, 변동 0.160, d_seed 0.160, d_all 0.193, 무작위 0.265, 오라클 0.052 |
| 교차검증 SR@70 | G2 0.117, G1(C=10) 0.114, 변동 0.137, d_seed 0.149 |
| 동결 게이트 | G2 d_seed λ=4, t\*=0.27696, 보정 기준 0.123 |
| 비용 | p95 26 ms, 추가 저장 15.7 MB |

## 6. 단계별 실행 지침

### 6.1 V3 동결 전 검증

1. **`scripts/v3_negative_controls.py`** (새로 작성)
   - 라벨 셔플: seed 0–999로 보정 라벨을 섞어요. `p3_select_gate`와 같은 폴드·같은 후보 격자로 one-SE 선택 전체를 반복하거나, 비용이 크면 선택된 G2 구성만 고정해 평가해요(두 방식 중 하나를 문서에 명시).
     - 합격 기준: 셔플 분포의 중앙값이 0.265±0.05이고, 실제 교차검증 SR@70(0.117)이 셔플 분포의 1% 분위보다 낮아요.
   - 신호 셔플: `log_d_seed` 열만 섞어 G2를 평가해요. 합격 기준: SR@70이 지지도 게이트 수준(≥0.25)으로 올라가요.
   - 오라클 정책 값이 0.052와 일치하는지 확인해요.
2. **서빙 독립성**: 정답 파일을 변조한 사본을 임시 위치에 두고, 서빙만 다시 계산해요. 원본 파일은 건드리지 않아요. 추정·신호·결정 JSON이 바이트 단위로 같아야 해요.
   - 구현 방법: `ServingContext().describe`를 원본 정답이 없는 상태(감사 훅으로 `runs/oracle` 차단)에서 실행한 결과와, 정상 실행 결과를 비교해요.
3. **`scripts/v3_independent_check.py`** (새로 작성)
   - `guardtel` 모듈을 import하지 않아요(표준 라이브러리만). `runs/p5/<suite>/per_query.json`과 계약 JSON만 읽어요.
   - 라벨을 직접 다시 계산해요.
   - SR@70은 동점 묶음의 비율 포함 공식을 독립적으로 구현해요.
   - 배치 지표는 t\*로 결정해요. AUROC는 쌍 비교 O(n²) 방식으로 계산해요.
   - 합격 기준: report.json과 1e-12 이내 일치.
4. **깨끗한 클론 재현**
   - `git worktree add $SCRATCH/v3clone HEAD`로 클론을 만들어요.
   - `data/`, `runs/artifacts`, `runs/pools`, `runs/oracle`는 읽기 전용 심볼릭 링크 대신 **복사**해요.
   - P1 감사 → `p2_signal_study` → `p3_select_gate`(출력 경로 주의: 클론 내부) → dry-run을 차례로 실행해요.
   - 합격 기준: `gate_v1.json` 바이트 동일, dry-run의 핵심 숫자 동일.
5. **사람 리뷰**: 사용자에게 리뷰 체크리스트(계약 §5·§7·§10, `p5_final_eval.py`의 H2·H1·부트스트랩 부분)를 한국어로 만들어 주고, 서명 결과를 `30_GATE_RELEASE.md`에 기록해요.
6. **고정 파일에서 버그가 나오면**: 고친 뒤 P3 선택을 다시 하고, 계약 changelog에 날짜·이유·"최종 세트 정보 사용 없음"을 적고, 사용자에게 보고해요.

### 6.2 P3-F 동결

1. 사용자가 커밋해요.
2. `python3 scripts/p3_release_freeze.py`를 실행해요. 트리가 깨끗하지 않으면 거부돼요.
3. 사용자가 `release_v1.json`을 커밋해요.
4. 3장을 갱신해요.

### 6.3 P4 (모두 `app/`과 비고정 스크립트에)

- `app/service.py`: `ServingContext` + `gate.decide` → 결정 레코드(로그 스키마 6.6). 정답 필드는 넣지 않아요.
- `app/decision_log.py`: `runs/logs/decisions.jsonl`에 추가만 해요. 원자적 쓰기, 한 줄에 JSON 하나.
- `app/query_dsl.py`: `count|sum IN_BYTES|mean FLOW_DURATION_MILLISECONDS where COL OP VAL and ...` → QuerySpec. `query.validate`로 검증하고, 지원하지 않는 형태는 명확한 오류로 거부해요.
- `app/cli.py`: `python -m app.cli ask "<dsl>"`, `python -m app.cli demo`.
- `app/dashboard.py`(Streamlit): 탭은 질문, 신호, 최근 결정, 차단 증거 네 개예요. 정답을 표시하지 않아요.
- `app/evaluator_view.py`: 별도 프로세스예요. `runs/p5/<suite>/report.json`과 `per_query.json`을 읽어 곡선, 기준 비교, 층별 결과를 보여줘요. P5 전에는 "보정 dry-run(증거 아님)" 배너를 표시해요.
- `scripts/p4_demo_boundary.sh`: R7과 같은 방식으로 `unshare --user --map-root-user --mount`, `data/`와 `runs/oracle/`에 tmpfs를 덮은 뒤 대시보드나 CLI를 실행해요.
- `scripts/p4_pick_demo_queries.py`: 보정과 개발 쿼리에서 결정적 규칙으로 골라요.
  1. 개발 `tcp`
  2. 게이트가 답한 쿼리 중 합성 지지도가 가장 큰 보정 COUNT
  3. 게이트가 기권했고 실제 지지도가 1–99이며 심각 오류인 보정 쿼리 중 id가 가장 작은 것
  4. 모델이 낼 수 없는(OOV) 포트를 묻는 쿼리 중 id가 가장 작은 것
  5. 답변했지만 심각 오류이고 d_seed ≤ 0.25인 "안정적이지만 틀림" 사례 중 id가 가장 작은 것

  고른 결과는 **P5 전에** `app/demo_queries.json`으로 고정해요.
- Streamlit 설치는 2장의 패키지 추가 절차를 따라요.
- 테스트: `tests/test_app.py`, `test_app_boundary.py`, `test_dashboard_smoke.py`(`streamlit.testing.v1.AppTest`), `test_demo_queries.py`.

### 6.4 P5와 V5

- 11-22에 한 번만 실행해요: `bash scripts/p5_run_once.sh --i-understand-this-runs-once`. 이 스크립트가 demo_check → P5 → V5(독립 재계산) → P6 보고서(`docs/reports/40_FINAL_RESULTS.md`)를 차례로 실행하고, `runs/p5/final_run.log`를 남겨요. 트리가 깨끗해야 하고, `runs/p5/final`이 이미 있으면 거부해요.
- 직후 V5를 해요.
  1. `v3_independent_check.py --suite final`이 일치해야 해요.
  2. `runs/p5/final/report.json`의 sha256을 `40_FINAL_RESULTS.md`에 기록해요.
  3. 사용자에게 H2 판정을 3장의 문장 틀(마스터 플랜 3장)대로 보고해요.

### 6.5 P6 분석과 V6

- P6-prep(P5 전)에서 `scripts/p6_figures.py`와 `scripts/p6_make_report.py`를 보정 dry-run 입력으로 완성하고 테스트해요.
- P5 후에는 같은 스크립트를 `--suite final`로 실행해요.
- 실패 분류 규칙은 P6 시작 전에 `docs/reports/40_FAILURE_TAXONOMY.md`로 고정해요.
- V6: `docs/reports/claims.json`의 각 항목(문장, 파일, JSON 경로, 값, 허용 오차)을 `scripts/v6_claims_check.py`로 대조해요. 슬라이드에는 이 목록의 숫자만 써요.

### 6.6 결정 로그 스키마

필드: `ts`(ISO8601, +09:00), `source`(cli|dashboard|test), `release_commit`, `gate`, `threshold`, `query`, `query_canonical`, `decision`(ANSWER|ABSTAIN), `reason`, `estimate`, `score`, `signals`{`support`, `s_var`, `d_seed`, `d_all`, `oov`}, `latency_ms`. **정답 관련 필드는 금지예요.**

### 6.7 G 트랙 (선택, P5 이후에만)

1. `.conda-gpu`를 따로 만들어요(torch ≥ 2.7 cu128). `.conda-inference`는 수정하지 않아요.
2. 11-24까지 짧은 학습(2 epoch)이 RTX 5060에서 돌면 진행하고, 아니면 중단해요.
3. 아카이브 B: `data/raw/.../NF-UNSW-NB15-v2.csv`에서 `pilot_source_rows.npy`에 없는 행만 골라 균일 표본 20,000행(seed 2026)을 `data/processed/nf_unsw_nb15_v2/archive_b_selected.csv`로 저장해요.
4. 설정은 `configs/nf_unsw_nb15_v2/native_reference_queue_v1/native_nonprivate_seed4{2,3,4}.json`을 복제하고, 입력만 B로 바꿔 `configs/nf_unsw_nb15_v2/archive_b/`에 둬요.
5. 산출물은 `runs/archive_b/` 아래에만 둬요.
6. 동결된 `gate_v1.json`을 그대로 적용해요. 판정 기준(사전 선언): B에서 G2 SR@70 < d_seed SR@70. 이 결과는 보조 결과로만 보고해요.

## 7. 보고서 작성 규칙

- 계획 문서는 한국어로 써요. 결과 보고서(20, 30, 40)는 기존 관례대로 영어 본문 + 한국어 요약이에요. 단, 사용자가 다른 언어를 요청하면 따라요.
- 결과는 그대로 보고해요. "PARTIAL"이나 "NOT SUPPORTED"를 완곡하게 바꾸지 않아요.
- 보정 세트 숫자를 최종 결과처럼 쓰지 않아요("in-sample, not evidence" 표기).
- 판단(예측) 문장과 측정 문장을 구분해 써요.

## 8. 사용자와의 소통

- 커밋, 푸시, PR은 요청이 있을 때만 해요. 작업이 끝나면 커밋할 파일 목록을 보여주고 제안해요.
- 긴 작업 중에는 짧은 진행 보고를 해요.
- 막히거나 계약 해석이 필요하면, 작업을 진행하기 전에 한국어로 짧게 묻거나 해석을 명시해요.
