# A fresh 200-query backend backtest

This study tests a pinned snapshot of `sunghyun/final` at
`c011dcbb0b898eb29e8c1e4968e64af86a8b9345`, from the personal
`codex/bilol-guardtel-calibration` checkout. It does not switch branches, change
model weights, retune policies, or rerun completed final evaluations.

**Completed and closed, December 1, 2026.** Read [the results](RESULTS.md).
All 200 queries and four methods completed; original final evaluations remain
unchanged. Use the report-only command below for the completed attempt.

The original NF-UNSW-NB15-v2 source was already available locally. The published
sample-selection script reconstructs the exact 100,000-row archive; its SHA-256
must be `106f854f9a3630b311f8151322ce20c0a12b9da4665e38d4567c5ac0c7e6611d`.
This is the same training archive identified by the hybrid and fine synopsis.

## Frozen design

- 100 fresh predicate sets, each asked as COUNT and SUM(IN_BYTES): 200 queries.
- Fixed seed 20261201. Four equally sized strata: public/midpoint numeric
  literals crossed with destination-port/general conditions; 2 or 3 predicates.
- Exclude recognized previously defined predicates and their one-atom complement
  siblings from both pinned source trees. Definitions may be parsed for exclusion;
  old final predictions and truth files are not evaluated or used for selection.
- Four fixed methods: generator alone, frozen hybrid, chat hybrid with the
  existing zero-support override, and fine-summary-only. The override is a
  separate policy; the report does not inherit accuracy claims from another one.
- Serving runs in an audited read-only source snapshot, separated from the
  original archive and controller run files. This is a Python application
  boundary, not an operating-system sandbox or a privacy guarantee.
- Freeze the workload, source, artifact hashes, and reporting rules before
  inference. Seal every prediction before opening original rows for scoring.
- Serious error: absolute error strictly exceeds max(50% of truth, floor).
  Floors are 10 flows for COUNT and 49,368.737 bytes for SUM, unchanged from the
  pinned team contract. Exact matches are reported separately.
- Coverage uses all 200 queries. Runtime failures, unsupported inputs, deliberate
  abstentions, acceptable answers, and incorrect answers remain separate.
- Independently compare every ground truth using NumPy/Python integer execution
  and SQLite. Report paired condition-cluster bootstrap differences (2,000
  resamples, seed 20261201), stratified by the four public query strata.
- Descriptive study, without post-score pass/fail selection or default promotion.

The workload uses no source values, predictions, or labels for selection.
This is a fresh-query **same-training-archive** backtest, not a new untouched
record holdout or evidence of generalization. It bypasses natural-language
parsing. Fine-summary state contains additional raw-derived information; these
methods are not claimed to have equal storage/privacy budgets.

## Run and report

From the repository root, with existing Python/NumPy/pandas:

```sh
python3 -B scripts/run_backend_backtest.py
```

The source commit must already be present in Git, and the matching local archive
must exist. Raw records, copied serving inputs, exact offline labels and per-query
answers stay under ignored `runs/backend_backtest_200_v1/`. The fresh attempt is
write-once; interrupted prediction/scoring stages are not automatically rerun.

After completion, open `runs/backend_backtest_200_v1/report.html`. It contains
coverage/error bars, per-method and per-aggregate tables, and a searchable
per-query ledger. `results.csv`, `summary.json`, `manifest.json`, and
`verification.json` provide downloadable evidence. To rebuild the HTML using only
stored results:

```sh
python3 -B scripts/run_backend_backtest.py --report-only
```

Rebuilding the report does not rerun predictions, labels, or scoring.
