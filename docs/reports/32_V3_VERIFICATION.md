# 32 — V3 pre-freeze verification

- Date: 2026-11-08. Author: Jungu (with Claude Code). Commit verified: `410dfa5`.
- Plan: `12_MASTER_PLAN.md` §5.2; runbook `12_AGENT_RUNBOOK.md` §6.1.
- Scripts: `scripts/v3_negative_controls.py`, `v3_independent_check.py`, `v3_serving_independence.py`
  and `v3_clean_clone.sh`. Outputs are in `runs/v3/`.
- Scope: calibration and development suites only. **The final suite was not read or executed.**

## 한국어 요약

**자동 검사 5개 모두 통과했어요. V3-6은 Jungu의 결정에 따라 Claude가 작성자 자가 리뷰로 했어요(독립 리뷰 아님). 발견 2건은 모두 수정했어요.**

| 검사 | 결과 |
|---|---|
| V3-1 라벨 셔플 | 1,000번 섞으면 SR@70 중앙값이 0.261로 무작위 수준이에요. 실제 0.117은 1,000번 중 최고 셔플(0.218)보다도 낮아요(p ≈ 0.001). |
| V3-2 신호 셔플 | seed 간 불일치만 섞으면 0.261로 무너져요. 이득이 실제로 이 신호에서 나와요. |
| V3-3 서빙 독립성 | 원본·정답·최종 세트를 막고 돌려도 출력이 바이트 단위로 같아요(392개 쿼리). 차단된 열기는 0번이에요. |
| V3-4 독립 재계산 | guardtel 코드를 쓰지 않는 별도 구현으로 라벨, SR@70, AURC, AUROC, 배치 지표, 게이트 점수를 다시 계산했어요. 불일치는 0이에요. |
| V3-5 깨끗한 클론 재현 | 새 worktree에서 풀과 정답을 처음부터 재생성해도 해시가 같아요. 게이트 파일과 dry-run 결과도 바이트 단위로 같아요. |

발견한 문제는 하나였고, 검증 스크립트 쪽 문제예요. git worktree가 PrvTel 서브모듈을 자동으로 받아 오지 않아서, 고정 커밋을 확인한 뒤 복사하도록 고쳤어요. GuardTel 코드에서는 버그가 발견되지 않았어요.

## V3-1 / V3-2 / V3-3 negative controls (`runs/v3/negative_controls.json`)

**V3-1 label shuffle.** The serious labels were permuted 1,000 times among the 347 answerable
calibration queries (seed 20261109). Each time, the **full** selection was rerun: all 16 G1/G2
configurations, the same template folds and the same one-SE rule. Selection bias is therefore part of
the null distribution.

| | value |
|---|---|
| Real CV SR@70 (chosen G2) | **0.1170** |
| Shuffled: median / 1% quantile / minimum | 0.2615 / 0.2316 / 0.2179 |
| Random base rate | 0.2651 |
| Permutation p-value | 0.001 (no shuffle reached the real value) |

Under shuffled labels the selection mostly picks G2 with λ = 0 (support-only, 752/1000), which is what
noise should produce. **V3-2 signal shuffle:** permuting only `log_d_seed` under the frozen G2
configuration gives a median CV SR@70 of 0.2608 (minimum 0.2170), so the gain comes from the
disagreement signal. **V3-3 oracle:** 0.05204 matches the P2 value exactly.

## V3-3 serving independence (`runs/v3/serving_independence.json`)

The serving side (estimates, signals, references, gate scores and decisions) was run for 384
calibration + 8 development queries in two fresh processes. In the second process an audit hook
blocked `data/`, `runs/oracle/`, `development_truth.json` and `final_queries.json`. Both outputs hash to
`7d8486b7…`. There were zero blocked opens, and the oracle was never imported. 276 of the 392 queries
are ANSWERed.

## V3-4 independent recomputation (`runs/v3/independent_check_calibration.json`)

`v3_independent_check.py` uses only the standard library and no `guardtel` import. From the dry run's
`per_query.json` it recomputed, for all five policies:
- the labels;
- SR@70 with fractional ties;
- AURC; AUROC (by O(n²) pair counting); false reassurance;
- deployment coverage and risk at the frozen thresholds;
- the H2 Δ and relative reduction.

It also re-derived the G2 score from the support and d_seed signals. It found **0 mismatches**
(tolerance 1e-12). Bootstrap CIs are not recomputed because they depend on numpy's RNG stream. The same
script will run on the final output in V5.

## V3-5 clean-clone reproduction (`runs/v3/clean_clone.json`, `runs/v3/clean_clone.log`)

A detached worktree of `410dfa5` received only the archive CSV, the model bundle, and the PrvTel
submodule (copied after verifying it is exactly the pinned commit `8775033`, with no local
modifications). In it, the following were run in order: the P1 calibration regeneration (byte-identical),
the leak audit (0 violations), the oracle with executor parity, a pool **rebuild from the model**, the
P2 signal study, P3 gate selection, the P5 calibration dry run, and the test suite (73 tests OK).

| Check | Result |
|---|---|
| Calibration truth SHA = contract `truth_sha256` | ✓ |
| Rebuilt pool SHA = main checkout (`8f03a9b0…`) | ✓ |
| `gate_v1.json` byte-identical | ✓ |
| P2 signal study identical | ✓ |
| Dry-run report identical (excluding timestamps and latency) | ✓ |
| Dry-run per-query output identical | ✓ |

**Issue found and fixed (verification script only):** worktrees do not initialise submodules, so the
first attempt failed at `import prvtel`. The script now copies the PrvTel checkout only after checking
it matches the submodule commit pinned by HEAD.

## Status

| Gate | Status |
|---|---|
| V3-1 … V3-5 | **passed** |
| V3-6 review | done as an **author self-review** (2026-11-09, at Jungu's request): 2 findings, both fixed (comparator tie rule written into contract §7; `coverage_feasible` added to the P5 report). Dry run and independent check rerun after the fixes: 0 mismatches. |
| Next | after V3-6: commit → `python3 scripts/p3_release_freeze.py` → commit `configs/release/release_v1.json` |
