# Fresh 500-query replication

Frozen design, December 2, 2026. This is a separate larger batch on
`codex/bilol-guardtel-calibration`, using the same source commit, serving methods,
training archive and error tolerance as the completed 200-query backtest.
No model, threshold, summary, chat rule or original controller is changed.

## Design fixed before predictions

- 250 new condition sets, each asked as COUNT and SUM(IN_BYTES): 500 queries.
- Query seed 20261202. Two/three distinct predicate columns; approximately equal
  public/midpoint numeric literals crossed with destination-port/general queries.
  The fixed generator allocates 126/126/124/124 queries to those four strata.
- Exclude all recognized historical conditions and one-atom complement siblings
  from the pinned source trees, plus the completed 200-query batch. Only prior
  definitions are used for exclusion; prior answers cannot guide query selection.
- Separate, namespaced IDs, output directory and manifest. Protect the entire
  earlier attempt and all existing tracked/uncommitted source and documentation
  by hashes. Preserve the original 200-query controller bytes and scored files.
- Same four methods: generator alone, frozen hybrid, unchanged chat zero-support
  override, and fine-summary-only. Snapshot is still
  `c011dcbb0b898eb29e8c1e4968e64af86a8b9345` from `sunghyun/final`.
- Same original 100,000-row NF-UNSW-NB15-v2 archive, SHA-256
  `106f854f9a3630b311f8151322ce20c0a12b9da4665e38d4567c5ac0c7e6611d`.
- Save and seal every prediction before offline truth calculation. Independently
  compare NumPy/Python and SQLite answers for all 500 questions. Score once.
- An accepted answer is incorrect if its absolute error exceeds
  max(50% of truth, floor). COUNT floor is 10 flows; SUM floor is 49,368.737
  bytes. Exactness remains separate from acceptance within tolerance.
- Report all 500 questions in coverage denominators; distinguish deliberate
  abstentions, runtime failures and unsupported inputs. Include per-aggregate,
  zero/nonzero-truth and literal-grid breakdowns. The existing paired bootstrap
  uses 2,000 condition-cluster resamples and the unchanged seed 20261201.
- Descriptive replication without a tuned success threshold or automatic
  promotion. Earlier scored finals and the completed 200 remain closed.

This provides more fresh questions on the same training archive. It is not a
new record holdout, measured deployment query distribution, privacy guarantee,
or natural-language parser evaluation. No new generator training is involved.

## Run and inspect

```sh
python3 -B scripts/run_backend_backtest_batch.py --queries 500 --seed 20261202
```

The private, write-once attempt is `runs/backend_backtest_500_v1/`. Open its
`report.html` for bars, tables and a searchable ledger; `results.csv` provides
all method/query outcomes. Existing attempts are refused rather than rerun.
Results will be recorded in [RESULTS.md](RESULTS.md) after completion.

To rebuild the report from saved outcomes without inference or scoring:

```sh
python3 -B scripts/run_backend_backtest_batch.py --report-only
```
