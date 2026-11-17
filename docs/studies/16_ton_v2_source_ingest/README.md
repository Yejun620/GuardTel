# NF-ToN-IoT-v2 full-source admission

Completed November 17, 2026 on `codex/bilol-guardtel-calibration`.
**Step 3: source acquisition/validation and cohort preparation is complete.**
No model training, privacy-noise release, oracle answers or query scoring was
performed. The [private-release conditions](../15_count_mechanism_review/README.md)
remain open; source admission does not certify the pipeline.

## What was verified

| Item | Result |
| --- | --- |
| Official source | Individual NF-ToN-IoT-v2, matching the earlier UUID/header audit |
| Full ZIP | **168,120,179 bytes**, acquired into ignored owner-only local storage |
| Streamed data member | **2,676,491,000 bytes**; no full extracted CSV retained |
| Records | **16,940,496**, matching the publisher's count |
| CSV structure | Exact 45-column header; every record has the expected width |
| Integrity | All seven member CRCs checked; five publisher BagIt payload/tag SHA-1 entries verified; full ZIP/member SHA-256 computed |
| Eight selected numeric fields | All source values parse as nonnegative integers within raw i64; protocol/port domains pass |
| Research cohort | **20,000 positions**, selected independently of values and preserved in source order |
| Cohort encoding | Every selected raw-to-encoded row mapping and eight-field query schema checked |

The official [dataset record](https://rdm.uq.edu.au/files/a4ad7080-ef9c-11ed-a964-b70596e96ad5)
and [author catalogue](https://staff.itee.uq.edu.au/marius/NIDS_datasets/) supply
provenance and the published count. Access remains OPEN under “Permitted Re-Use
with Commercial Use Restriction”; this work keeps raw files local and cites the
authors rather than redistributing the dataset.

Full-source archive SHA-256:
`69dd3b8bd59e23f0718dfc69b2757cb6ca08fe2c4c1d4fd126b8bbd204bbbad2`.

Full data-member SHA-256:
`7751fb955ca50a2c113ec455eddd39ca23fcfa99eb1ab488c4526c43c2a20081`.

These SHA-256 values are locally computed source identities, not independent
publisher attestations. The supplied SHA-1 manifests and ZIP CRCs provide
additional integrity checks; none is described as a signature or a privacy proof.

## Encoding implications

The previously fixed engineering caps **change some numeric source values**.
No cap was adjusted after observing them. Exact counts, ranges and per-field
diagnostics remain local. Because the source protocol/ports already satisfy the
declared integer domains, the fixed encoder preserves those three fields;
initial COUNT predicates on protocol/ports retain their original semantics.
SUM/MEAN and numerical-predicate questions need explicit original-versus-encoded
estimands and clipping analysis in a later protocol.

Only the eight query fields are numerically validated. The remaining fields
are checked for CSV width but not full semantic correctness. IPs and attack
labels are not retained in the cohort, profiled, used to select records or fed
to a model. Different source positions do not establish independent flows,
users, devices or chronological separation. The ToN family was already used
in the separate retention branch's V1 study; that study remains closed.

## Files and reproducibility

- [Fixed source/selection/encoding contract](INGEST_PROTOCOL.md)
- [Machine-readable source contract](../../../configs/evaluation/ton_v2_ingest_v1/source_contract.json)
- [Allowlisted public completion record](results/completion.json)
- [Acquisition/streaming implementation](../../../src/guardtel/ton_v2_ingest.py)
- [Download/validate CLI](../../../scripts/acquire_ton_v2.py)
- [Read-only cohort verification/public reporter](../../../scripts/report_ton_v2_ingest.py)
- [Invented-ZIP tests](../../../tests/test_ton_v2_ingest.py)
- [Verification and continuation](verification.md)

All raw data, selected positions, selection seed, cohort hashes and numeric
diagnostics live under ignored `runs/nf_ton_iot_v2_ingest_v1/`. No full raw CSV
was extracted; only the 168 MB ZIP and small cohort/receipt files are retained.
The public report excludes those private cohort details and can be regenerated
byte for byte from the preserved inputs without repeating source scanning.

## Next task

Develop the new archive's own sanitized generator/summary and the four-arm
comparison implementation: generator alone, summary alone, simple plus summary,
and learned plus summary. Finalize full privacy/storage accounting and fixed
success criteria, then freeze fresh queries and a decisions-before-labels
controller before scoring. Keep the existing cohort fixed; do not silently
resample or modify an earlier evaluation. Source admission alone does not pass
the remaining private-release or scientific execution gates.
