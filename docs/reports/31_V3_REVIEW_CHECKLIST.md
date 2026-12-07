# 31 — V3-6 reviewer checklist (two-person rule before the release freeze)

## 한국어 요약

릴리스 동결 전에 팀원 1명이 30분 정도 검토하는 체크리스트예요. 평가 규칙(계약 §5·§7·§10)과 최종 평가 스크립트가 서로 맞는지, 정답이 서빙으로 새지 않는지를 사람 눈으로 확인해요. 아래 항목에 모두 체크하고 마지막 서명란을 채우면 V3-6 통과예요. 문제가 있으면 체크하지 말고 메모로 남겨 주세요.

---

**Reviewer:** Claude Code (author self-review, at Jungu's request) **Date:** 2026-11-09 **Commit reviewed:** `410dfa5` + the fixes below

> Limitation: the reviewer is also the author of the code, so this is not an independent second pair of eyes. Each contract sentence was checked against the code line by line, and the two findings below were fixed before the freeze. An independent human review can still be added before P5; if it finds a problem in a pinned file, the release must be refrozen.

Time needed: about 30 minutes. You do not need to run anything; the automated V3 checks are summarized in
`32_V3_VERIFICATION.md`. Read the contract sections first, then the code.

## A. Contract (docs/reports/10_EVAL_CONTRACT.md)

- [x] §5: a query is *serious* when `|estimate − truth| > max(0.5·|truth|, floor)`, with floors of
      10 flows (COUNT), 49,369 bytes (SUM) and 10 ms (MEAN). The special cases are clear: zero truth;
      MEAN undefined on either side.
- [x] §7: higher score = riskier. A policy at 70% coverage answers the round(0.7·n) lowest-score
      answerable queries. Forced abstentions come last. Ties at the cutoff are counted fractionally.
- [x] §7: the primary comparator is the simple baseline with the lowest calibration SR@70. It is
      `disagreement_seed` (P2 report §4: it ties variance at 0.160 and wins the AURC tie-break).
- [x] §10: H2 is SUPPORTED only if the 95% CI of Δ = SR_gate − SR_comp is entirely below 0 **and** the
      relative reduction is ≥ 30%. PARTIAL means Δ < 0 otherwise; NOT SUPPORTED means Δ ≥ 0.

## B. Evaluator (scripts/p5_final_eval.py)

- [x] `--suite final` loads the final queries only through `final_guard.load_final_suite`, which
      verifies the release manifest hashes.
- [x] The output directory for the final suite is write-once (`exist_ok=False` and the explicit refusal).
- [x] Serving signals are computed before the oracle is called, and the gate threshold comes from
      `configs/release/gate_v1.json`, not from the final data.
- [x] H2 uses `gate_doc['primary_comparator']`. Δ and the relative reduction are computed as in §10, and
      the bootstrap is stratified by complexity with B = 10,000 and seed 310.
- [x] The outcome logic (SUPPORTED / PARTIAL / NOT SUPPORTED) matches contract §10 exactly.
- [x] H1 compares GuardTel's AUROC with variance-only's on answerable queries.

## C. Labels and metrics (src/guardtel/metrics.py)

- [x] `serious()` implements §5, including the floor lookup per aggregate (`contract.tau_abs`).
- [x] `risk_at()` excludes unanswerable queries and includes a tie group fractionally at the cutoff.
- [x] `answer_count()` rounds half up (96 → 67, 384 → 269).

## D. Serving boundary

- [x] `src/guardtel/serving.py`, `features.py`, `estimate.py`, `pools.py`, `gate.py` and `baselines.py`
      do not import `oracle` or `offline`, and do not open `data/` or `runs/oracle/`
      (also enforced by `tests/test_executor_parity.py` and `tests/test_serving_boundary.py`).
- [x] The gate's inputs (`features.FEATURE_NAMES`) contain no truth or true-support values.

## E. Sign-off

- [x] I found no problem, **or** I listed every problem below and Jungu resolved it before the freeze.

Notes:

```
1. Contract §7 had no tie rule for the primary comparator. P2 broke the exact tie
   (variance-only = disagreement-seed = 0.15985) by calibration AURC without a contract entry.
   Fixed: the tie rule is now written into §7 with a dated changelog entry (calibration data only).
2. The P5 report did not record whether the 70% coverage point was feasible
   (it is not if forced abstentions exceed 29 of 96). Fixed: `coverage_feasible` added per policy;
   dry run and independent recomputation rerun (0 mismatches); 73 tests pass.
Checked and fine:
- serious(): matches §5 including every special case.
- risk_at(): fractional ties.
- answer_count(): rounds half up.
- Guard-only final loading; write-once output.
- Serving runs before the oracle.
- Threshold comes from gate_v1.json.
- H2 outcome logic matches §10.
- Bootstrap B, seed and strata come from the contract.
- Serving modules do not import oracle/offline.
```

Signature: Claude Code (self-review) — independent human review: not performed (Jungu's decision, 2026-11-09)
