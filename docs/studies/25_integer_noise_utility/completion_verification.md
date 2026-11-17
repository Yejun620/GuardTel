# Integer-utility completion verification

November 17, 2026. [Machine audit](results/completion_verification.json).
This is separate from the unchanged historical [preparation audit](verification.md).

## One frozen execution

- Freeze commit: `b28c89d2b4fbf1e3411b73d5fcabe38cc639b27a`. Its source,
  definitions, invocation schedule, environment and freeze map were verified
  against committed bytes before any mechanism call. Before the run, 354 of
  355 software tests passed and one optional check was skipped;
  [freeze CI](https://github.com/Yejun620/GuardTel/actions/runs/44074897473) also passed.
- One permanent attempt completed. All 1,230 scheduled native-vector invocations
  have matching ordinal-specific spent records and stored signed-i64 vectors.
  The schedule, ledger, charges and raw invocation metadata agree exactly.
  No seed, replacement draw, retry or float fallback was used.
- Ten fresh retained-only point workers consumed copies of those actual draws.
  Their full vectors were checked against raw records, not just against a
  separate simulator. All 186 IDs, source/input hashes, replayed rules,
  adaptive/projected acceptance, midpoint preservation and paired-shape values
  passed before the complete measurement/prediction seal.
- Local chronology places that seal before the invented-label marker and one
  complete reference batch. Completion, prediction and raw-draw seals verified
  after completion. Stored counters confirm 410 bounded-noise states, zero
  outside-envelope states, zero interval misses and zero serious errors in
  every reported stratum. Reporting did not recompute query truths or decisions.
- Full-budget practical criteria pass 5/5 for SUM and 5/5 for MEAN. All definitions,
  thresholds and outcomes remain those of the frozen experiment. No old
  experiment was rerun or pooled into the new result; the prior split failure
  is retained. Interpretation remains limited to this structured invented mix.
- The public [summary](results/summary.json) is byte-identical to stored
  completion; its SHA-256 is retained in the machine audit. All raw outputs,
  pre-call records, worker inputs, labels and permanent markers remain ignored.

## Preservation and costs

The run-start baseline covers 6,228 pre-existing files. Only four navigation/index
files and this topic's editable README changed. No baseline file disappeared.
All frozen protocols, source/configs, older results, cohorts, noisy vectors and
spent markers retain their original bytes. The immutable zero-call preparation
record remains unchanged as a dated before-run record.

The audit verifies the new freeze and relevant older freeze maps, the complete
stored schedule/charge/draw ledger, all output seals, public-copy identity,
unchanged nonpersonal branch refs and local documentation links. Integrity-only
hashing does not analyze real records or publish their identities. No source,
test, original API, model, submission or main/team branch was changed for reporting.

Component caps passed, including constructor dependencies and raw/serving copies.
The completed experiment's whole storage was measured after all receipts and
seals existed: 164,330,030 bytes in 2,507 files. This is distinct from the 610,133-byte
maximum per-candidate component closure and does not establish a complete OS-image
or deployment measurement.

Safe repeatable software verification remains:

```bash
python3 -B -S -m unittest discover -s tests -p test_integer_utility.py -v
```

Do not invoke the spent run again or delete its marker to generate another
realization. No new testing was needed for these report-only changes; CI uses
manual fixtures and no actual library draws. The actual mechanism's positive
toy utility does not resolve proof/vetting, entropy/build, host/side-channel,
real-ingest or complete privacy/release-accounting gates.
