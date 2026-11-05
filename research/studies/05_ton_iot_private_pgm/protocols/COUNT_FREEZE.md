# Step 5 complete: real count-comparison protocol frozen

November 5, 2026. **Frozen; no development, validation or final phase started.**

Local execution directory: `research/runs/ton-count-real-v1` (ignored).
Run ID: `34692e042ec44dd1b1733c0f757416a5`.

Public metadata copies: [frozen/ton-count-real-v1](../../../frozen/ton-count-real-v1/plan.json).
The [bundle manifest](../../../frozen/ton-count-real-v1/bundle.json) binds the exact
public files and the pre-execution [review](../../../COUNT_FREEZE_REVIEW.md). No raw data,
model, truth or prediction payload is included in these metadata copies.

## Identity and scope

- Plan SHA-256:
  `8651e02c9c24f0d6e39f850c114c11627615f62a96c1e04edab58347f24a2ce9`.
- Freeze SHA-256:
  `a288046321c7c643cd4d28499bb19e8066deca35e66d5eb68b637a04efc681be`.
- Source ZIP SHA-256:
  `8f580f3ab7e6d6d6b6b297a8d30f4da15c0b96e15e647da8554574e56a2330be`.
- Exact public workload, compiled conditions and encoding are the unchanged
  `ton-count-v1` export: 201 development,135 validation,864 final queries.
- Freeze binds 15 executable/config/lock/workload files, all 43 installed
  package versions, Python/platform and pinned upstream/MBI revisions. The
  checksum-bound source config also records the CSV member/header/digest.
- The two epsilon values, five seeds, widths/policies/caps, six arms and their
  **44 configurations / 220 jobs per role** are unchanged from step4.

The review accepts separate shared-full-grid compression controls and the
low-dimensional measurement-strategy axis, while pooling eligible methods for
the practical per-epsilon/per-cap selection. Triple-only routing is diagnostic
because it cannot cover the full public query schema. The neural arm remains
an explicitly labeled categorical VAE adaptation, not full published PrvTel.

The frozen limits remain 300 seconds/job and four hours/phase; an exhausted
incomplete grid blocks progression. These limits do not promise completion of
all jobs at their individual worst-case duration. Failures/infeasibility remain
results, not reasons to silently change a frozen grid after inspecting scores.

Privacy remains ideal primitive accounting for a seeded offline study, not
certified end-to-end DP; in particular exact validation-error selection is not
a private selection mechanism. See the review for all boundaries.

## Verification performed

The 43-package environment exactly matches both unchanged dependency locks and
passes compatibility checking. The current executable/runtime hashes exactly
match the passing six-arm synthetic acceptance seal; the original 101-test
acceptance therefore remains valid evidence. Workload regeneration matches
byte-for-byte. Packaging boundary/integrity tests also pass after adding the
explicit public-freeze-file allowlist.

The real freeze command performed only opaque source checksums/header/line
verification. `plan_at()` validates the actual frozen run. All three worker
roles were checked to reject access before phase intent/predecessor/selection,
with the source access functions mocked to fail if called. Only plan.json,
freeze.json and freeze.sha256 exist in the local run: no job directories,
attempts, scores, selection or final claim. Previous runs/source files and the
Git index remain unchanged. Nothing has been staged, committed or pushed.

Public plan/freeze bytes match the execution copies exactly. A freeze is a
local hash-bound record, not an externally timestamped preregistration or an
access-control guarantee. Preserve it; version any later amendment honestly.

## Resume at step 6

Run from GuardTel root using the same verified combined environment:

```bash
/tmp/guardtel-generator-audit/venv/bin/python -m research.count_runner development --run research/runs/ton-count-real-v1
```

This is the **next phase, not executed in step5**. Inspect its sealed completion
and failures before validation. Then validation, sealed selection, and one final
attempt follow the existing runner sequence; do not run phases concurrently.

Do not edit any hashed source/config/lock/workload file or install packages into
the frozen environment. If the temporary environment is lost, recreate the
same pins/Python/platform and verify `plan_at()` before resuming. If a material
flaw requires changes, keep this freeze as history and explicitly amend/version
the protocol before accessing new truths. Never reuse old CIDDS/team final
evaluations or clear real final-block claims to rerun them.
