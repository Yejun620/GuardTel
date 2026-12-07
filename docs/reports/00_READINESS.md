# 00 — GuardTel readiness report (Phase 0)

- Date: 2026-11-08 (run `runs/readiness/20261108T071742Z`, UTC 07:17)
- Author: Jungu (with Claude Code)
- Machine: Windows 11 + WSL2 Ubuntu 26.04, Intel Core Ultra 7 255H (8 WSL CPUs), 15 GB RAM
- Code: GuardTel `main` 5e360e6 + `scripts/readiness/readiness.py` (branch `jungu/readiness`), PrvTel pin 8775033
- Runtime: Python 3.12.16, torch 2.5.1+cpu, model `native_nonprivate_seed42_v1`
- Re-run: `.conda-inference/bin/python scripts/readiness/readiness.py [--only R1,R6]`

## 한국어 요약
R1–R7 전부 통과. **GuardTel MVP는 CPU만으로 진행 가능 (GO).** GPU(R8)는 새 모델 학습에만 필요하므로 보류.
구현 방향에 영향을 주는 발견 4가지: (1) 쿼리는 numpy 열 기반으로 실행해야 함(50배 빠름),
(2) 같은 모델에서 샘플만 바꾼 변동은 매우 작아 variance 신호는 약할 가능성이 큼 → 모델 간 불일치 신호가 중요,
(3) 보정 쿼리의 단일 컬럼 템플릿은 최종 쿼리와 겹치므로 연산자(lt/le/ne)로 분리,
(4) 오라클 원본이 모델 학습 입력과 해시 단위로 동일함을 확인.

## Verdict

**GO for the CPU-only GuardTel MVP.** All seven readiness checks passed. A GPU is not on the
critical path; it is needed only to train new models (DP model, extra seeds, calibration-block model).

| ID | Check | Result | Key measurement |
|---|---|---|---|
| R0 | Install, imports, CPU inference (2026-11-05) | pass | see `runs/verification/2026-11-05/` |
| R1 | CPU throughput and memory | pass | ~5,000 rows/s; K=20 x 20k pool in **1.3 min**; peak RSS 647 MiB |
| R2 | Cross-process determinism | pass | seed 42 twice -> identical CSV SHA-256; seed 43 differs |
| R3 | Model identity vs reported results | pass | fresh dev score 0.332 vs saved seed42 0.336 (gap 0.004); max KS 0.007 |
| R4 | Dataset acquisition and oracle | pass | ZIP 33,877,423 B and CSV SHA match docs; 5/5 dev truths reproduced exactly |
| R5 | Executor cross-check (independent numpy reference) | pass | 0 mismatches / 800 checks (synthetic + raw, 2 scales, ~16% empty selections) |
| R6 | Final-suite integrity (parsed, never executed) | pass | hashes match; 96 valid; 0 overlap with dev; 44 column sets free |
| R7 | Serving raw-access boundary | pass | audit hook: 0 blocked opens; mount namespace: data/ invisible, sampling works |
| R8 | Local GPU (RTX 5060, needs torch>=2.7 cu128) | not run | optional; not required for the MVP |

## Findings that change the implementation plan

1. **Use a columnar (numpy) executor for the synthetic pool.** The list-of-dicts `execute_query`
   takes ~4.3 ms per query on 20k rows; the numpy reference takes ~0.08 ms (about 50x faster) and
   agreed exactly on 800 checks. A K=20 pool x 500 calibration queries is ~43 s with the list
   executor vs <1 s with numpy. Keep `execute_query` as the reference oracle semantics.
2. **Sampling variation is tiny compared with model variation.** Three fresh sample seeds from the
   same model scored 0.3318–0.3321 on the development queries, while the three saved model seeds
   (42/43/44) scored 0.297–0.354. Batch-to-batch variance therefore captures almost none of the
   model's error on these queries ("stable is not correct"). Expect the variance-only baseline to be
   weak; **cross-model disagreement is likely the more informative signal**. The saved seed43/44
   outputs (`examples/development_evaluation/`) provide this without a GPU; fresh seed43/44 model
   bundles from Yejun would be better.
3. **Calibration templates must be separated by operator at complexity 1.** All 8 single-column
   sets are used by the final suite (final uses only `eq`/`ge`). Free sets: 0 at complexity 1,
   11 at complexity 2, 33 at complexity 3 (`R6_calibration_template_space.json`). Calibration queries
   at complexity 1 should use `lt`/`le`/`ne` only; complexity 2–3 should use the 44 free column sets.
4. **The oracle archive is exactly the training input.** `pilot_selected.csv` SHA-256
   `f88246d6…` equals the `training_source_sha256` recorded for the seed42 model, so offline truths
   are computed on the same archive the generator learned.
5. **Serving boundary is enforceable without Docker.** Under an audit hook blocking `data/`,
   `examples/` and `configs/evaluation/`, generation touched only the environment, PrvTel source,
   `configs/inference`, `src/guardtel` and the model bundle. Docker Desktop's WSL integration is
   disabled on this machine; a container is a later demo step, not a blocker.

## Method notes and limits

- R1 timings are single-threaded (the generator pins thread pools to 1) and include no warm-up.
- R3 compares five already-inspected development queries and per-column KS only; it does not test
  joint distributions or final queries.
- R4 downloaded the official open NF-UNSW-NB15-v2 release (academic use with citation:
  Sarhan, Layeghy and Portmann 2022, doi:10.1007/s11036-021-01843-0). Raw data stays in ignored `data/`.
- R5 fuzzed 200 queries per dataset (seed 310) over all six operators, COUNT/SUM/MEAN and 0–3 predicates.
- R6 parsed final-query definitions only. No final query was executed; no final answer exists.
- R7(b) uses an unprivileged user + mount namespace with a tmpfs over `data/`; it is evidence of
  isolation on this machine, not a hardened sandbox.
- No privacy guarantee is claimed: the model is non-private (`privacy_guarantee_claimed: false`).

## Artifacts

`runs/readiness/20261108T071742Z/`: `summary.json`, `SUMMARY.md`, `R1.json`–`R7.json`,
`R2_samples/`, `R4_acquire.log`, `R5_fuzz_queries_sample.json`, `R6_calibration_template_space.json`.
