# Evaluation verification

November 17, 2026. This is a closed public-benchmark research comparison,
not a private deployment or DP certification.

## Prospective freeze and one execution

- Scientific freeze commit: `fec9f7a7870586915427ad7ccc50385f84b7cdac`.
  The [freeze map](../../../configs/evaluation/ton_count_evaluation_v1/freeze.json)
  binds the catalogue, study, protocol, existing method plan and 19 source files.
  That commit was pushed and its [CI passed](https://github.com/Yejun620/GuardTel/actions/runs/44023335594)
  before the real evaluation started.
- All 180 definitions are unique and exclude 2,264 prior canonical definitions
  across eleven hashed catalogues. Public construction selects 60 definitions
  in each declared slice without target rows, predictions or outcome filtering.
- Exactly one evaluation attempt completed. A permanent marker was spent before
  inference. Six fresh retained-only workers completed, policy replay and common
  resource checks passed, and all six payloads/inputs were sealed before the
  durable oracle marker and one 180-query reference batch.
- The controller completed in 16.58 seconds. No candidate measurement was
  reconstructed and no target calibration, threshold change or seed selection
  occurred. The scored catalogue and snapshot are closed to reruns/retuning.
- Completion seal and stored-file hashes passed. Local chronology places the
  decision seal before the oracle marker and the reference-label file. These
  file checks support the controller's boundary; they are not remote attestation
  or an OS security proof.
- The public [summary](results/summary.json) is byte-identical to the private
  completion record, SHA-256
  `a5eeefc2018fc99dae936b82ed21059d4d7709608e4e87f30754745a85a78716`.
  Reporting reads stored outputs only and does not recompute reference labels.

## Software and preservation

- Full local suite: **312 tests in 66.344 seconds, OK, one optional skip**.
  The new ten tests cover exact error boundaries, public query construction,
  strong-summary criteria, resource eligibility, complete/tamper-checked seals,
  durable oracle failures, spent-attempt refusal and all six workers on invented
  target rows. Tests do not score the real cohort.
- A separate full 180-query invented-data rehearsal produced six complete,
  validated and sealed payloads with no oracle marker. Peak worker RSS was
  105,807,872 bytes and maximum charged retained state 1,702,357 bytes.
- Real worker peak RSS ranged from 44,351,488 to 109,756,416 bytes. Every role
  passed 2 MiB retained, 300 MiB known staged disk and 256 MiB worker RSS caps.
  Learned prior files and conservative source closure are charged; historical
  prior-training compute and complete system-image closure remain unresolved.
- SHA-256 preservation checks cover **5,996 pre-existing files**. Only the CI
  workflow and four editable navigation/index files changed. No baseline file
  disappeared. Existing scientific code, protocols, query definitions, scores,
  ToN cohort/encoding and all four candidate binaries remain byte-identical.
  All newly frozen scientific files also remain byte-identical after scoring.
- Raw records, candidate binaries, private source bindings, prediction/feature
  payloads, reference labels and permanent markers remain under ignored `runs/`.
  Only code, public definitions, protocol, aggregate scores and reading guides
  are packaged for Git. No main/team branch merge is involved.

Safe software check from a clean checkout:

```bash
python3 -B -S -m unittest discover -s tests -p test_ton_count_evaluation.py -v
```

The real evaluator is not a reproduction smoke. Its permanent attempt is spent;
do not remove markers or rebuild measurements to run it again. Reproduce software
behavior with invented-data tests; inspect stored aggregates for the real result.
