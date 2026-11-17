# Source admission verification and continuation

Completed November 17, 2026 on `codex/bilol-guardtel-calibration`.
Starting commit: `6942ec697af2157cff53d2865d21b5431e66ee1c`.
The initial checkout was clean. No sub-agent was delegated.

## Completed checks

- The full official individual V2 ZIP was downloaded once with pinned origin,
  size and ETag checks. Temporary signed URL query strings were not retained.
  The source archive and all validation/cohort files are ignored and owner-only.
- Two streaming passes checked the full 2,676,491,000-byte CSV. Both agreed on
  its SHA-256 and **16,940,496 records**. All seven archive members passed CRC;
  all five supplied BagIt payload/tag SHA-1 entries matched. The full raw CSV
  was never extracted to disk.
- The exact header and every record's CSV width passed. All eight selected
  numeric fields passed nonnegative integral/raw-i64 validation, and protocol/
  port domains passed. Nonselected fields were not semantically validated.
- A seed saved before record access selected **20,000 distinct positions**
  without value/outcome filtering. Recomputed positions matched the preserved
  private plan; source order and cohort hashes matched. Every raw-to-encoded
  selected-row mapping and the existing eight-field query schema passed.
- The fixed encoder changes some other numeric source values. Caps were not
  retuned. Exact change counts and ranges remain researcher-private. Protocol/
  port COUNT semantics are preserved; SUM/MEAN implications remain future work.
- **10 new dependency-free tests passed** on invented ZIPs/CSV rows and mocked
  delivery. They cover byte hashing, numeric diagnostics, fixed selection,
  payload checksums, input/output identity, structural corruption, tampering,
  signed-URL omission, wrong origin, private export and overwrite protection.
- **288 regression tests completed in 63.782 seconds**, with one optional
  dependency skip and no failures. Lifecycle tests use temporary invented
  records; their messages do not indicate reruns of real scored jobs.
- The read-only reporter regenerated the public receipt **byte for byte**,
  without rerunning source scans or any query evaluation. Source/contract/
  encoder identities, preserved cohort hashes and mapping were rechecked.
- SHA-256 preservation checked **5,810 pre-existing files** in the tracked,
  ignored-run and processed-data baseline scope. Only the CI workflow and four
  navigation/index files changed. No baseline file disappeared; prior scientific
  files remained byte-identical. Other local branch refs were unchanged before
  the personal-branch commits.
- Local Markdown links, JSON, report/source identities, public export boundaries
  and whitespace checks passed. No ZIP, CSV, selected IDs, seed, cohort hash,
  numeric profile, checkpoint or real oracle label is staged.

## Commands and local structure

Dependency-free software verification:

```bash
python3 -B -S -m unittest discover -s tests -p test_ton_v2_ingest.py -v
```

The completed acquisition commands were:

```bash
python -B -S scripts/acquire_ton_v2.py --phase download
python -B -S scripts/acquire_ton_v2.py --phase validate
```

Do not rerun validation over its completed output. To verify the preserved
cohort and regenerate a receipt, choose an unused output path:

```bash
python -B -S scripts/report_ton_v2_ingest.py --out /tmp/guardtel-ton-v2-receipt.json
```

The actual source/cohort workflow used Python 3.12.16. Reproducing identical
positions requires the preserved private plan and compatible sampling behavior;
a new seed/directory would be a different cohort.

```text
runs/nf_ton_iot_v2_ingest_v1/       # All ignored; raw research input, not DP state
├── source.zip
├── download.json                 # Sanitized delivery receipt + source hash
├── private_plan.json             # Pre-access seed and contract/encoder binding
└── validation/
    ├── started.json
    ├── selected_source_positions.json
    ├── selected_raw.csv          # Eight fields only; no IPs/attack labels
    ├── selected_encoded.csv      # Same positions, fixed public mapping
    ├── numeric_profile.json      # Exact diagnostics/ranges; never serving input
    ├── completion.json           # Private source/cohort identities
    └── cohort_verification.json
```

The [public completion record](results/completion.json) includes only fixed
public-source facts and status booleans. Full-source hashes are research
provenance, not a private serving manifest. Selected identifiers/seed/hashes
and exact numeric diagnostics are excluded.

## What remains

**Step 3 is complete.** No model, sanitized generator/summary release, learned
gate calibration, query predictions, oracle answers or accuracy comparison was
created. The previous private-release gate is still open; source admission
does not settle component vetting, isolation or whole-pipeline accounting.

Next develop the archive's own sanitized generator/summary and four-arm
comparison runner with complete matched-budget/cost controls. Then separately
freeze fresh queries, success criteria and decisions-before-labels one-attempt
execution before scoring. Keep this cohort and all previous evaluations fixed.
