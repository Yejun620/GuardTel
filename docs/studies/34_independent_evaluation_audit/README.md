# Bilol's independent evaluation audit

Started December 8, 2026 on `codex/bilol-evaluation-audit`.

**Latest:** [the public-portfolio audit report](AUDIT_REPORT.md) covers 349
manifest-listed files, all 18 configurations, the 658-entry Draft5 claim ledger,
84 plot values and saved resource summaries. Scoped consistency checks pass;
161/171 source hashes resolve to exact public content. Per-query verification
still needs the [existing sealed artifacts](ARTIFACT_REQUIREMENTS.md).

**Initial result: 1,509 scoped checks passed, zero discrepancies in the checked
hashes, arithmetic and cross-file values.** This does not certify the complete
experiment or independently reproduce its original per-query scores.

The implementation/results under review are pinned to Yejun's integration
commit `34e1f7eed5288f85a579a7f32fcf623724812696`; they are read directly
from Git without merging into this branch or executing the published evaluator.
The audit uses a separate standard-library implementation.

## Deliverables

* [Audit and future-evaluation protocol](AUDIT_PROTOCOL.md): scope, metric
  denominators, freeze requirements, evidence levels and prohibited reruns.
* [Initial comparison fairness review](FAIRNESS.md): paired controls, training
  budgets, storage/information differences, sampling units and claim limits.
* [Machine-readable initial audit](results/initial_audit.json): each check,
  recomputed values, input hashes and unavailable dependencies.
* Independent verifier: `scripts/audit_team_evaluation.py`.
* Five regression checks: `tests/test_team_evaluation_audit.py`.
* [Cross-branch peer search](peer_search/README.md): all 11 published branches,
  imported five-seed comparison evidence and 752 additional scoped checks.
* [Public-portfolio report](AUDIT_REPORT.md), [claim boundaries](CLAIMS_REVIEW.md)
  and [portfolio protocol](PORTFOLIO_PROTOCOL.md).
* [Corrected machine-readable checks](results/portfolio_audit_v3.json): the
  original eight seed-order flags are preserved in `portfolio_audit.json`;
  they are the same seeds in a different order, not missing runs.
* [Artifact provision check](ARTIFACT_PROVISION_CHECK.md): full current branch
  and 16 packages checked; one renamed resource source recovered, while the
  fresh per-query packet is excluded from the published export.

## What was checked

The audit read 128 public files in the pinned parent repository. It checked
published CIC/CPU-closeout manifests and available registered code/protected
hashes, protocol hashes, 2,754 query IDs, the 1,890/864 calibration/evaluation
split, parent-block/group and exact-predicate split separation, 68 CIC metric
rows, all 17 CSV method rows against JSON, six richer-synopsis rows and the
51 frozen-answer / 24 recertification sensitivity rows. Repeated checks of a
file are not independent experiments; the 1,509 count is a verification-work
count, not a statistical sample size.

There are 281 unavailable inventory entries across the registrations, including
local artifacts and submodule dependencies not directly present in the parent
Git tree. Entries can repeat across manifests. These are explicitly listed,
not silently passed. No private banks, original data or per-query labels were
opened, and no final inference or scoring was run.

## Important findings

1. **Cross-seed comparator is ineligible by construction.** The three-seed
   setup supplies at most two other-seed estimates, but the preserved gate
   requires three defined other peers. Its zero-answer result cannot support
   a broad claim that feasible cross-seed verification fails. Preserve the
   historical result and disclose the configuration limitation.
2. **Training recipes are not matched for compute.** PrvTel uses 200 epochs
   and TVAE 300, with different preprocessing/architectures. Their results
   compare those complete recipes; they do not isolate architecture or prove
   superiority under an equal-compute budget.
3. **Aggregate reliability can hide risky additions.** On the CIC nonempty
   workload, histogram-plus-both adds seven query-seed answers beyond the
   small histogram, with one unsafe addition: 14.29% residual risk. Its pooled
   service risk is much lower because summary answers dominate the denominator.
4. **The stronger summary changes the story.** The richer 492,842-byte
   histogram answers 699/774 nonempty requests under the original tolerance,
   and 636/774 under the strict contract, without observed serious errors.
   This is a storage tradeoff and post-hoc diagnostic, not a blind confirmation
   or proof that all answers are exact.

## Remaining work for the team assignment

* Public hashes/aggregate arithmetic and registered/result consistency for the
  UNSW/ToN and submission portfolios are now checked. Go beyond that layer to
  verify actual per-query outputs, training execution and full retained state
  if the corresponding existing artifacts become available.
* The [manuscript claim review](CLAIMS_REVIEW.md) now checks scope and all ledger
  numbers plus selected TeX tables. Full semantic proof, visual PDF review and
  a matched-budget SOTA comparison remain outside this audit.
* Inspect original sealed predictions, matching saved offline labels and
  timing/boundary evidence if those dependencies become available. Independently
  recompute scores from the existing sealed artifacts; do not regenerate model
  outputs or reopen consumed final workloads.

The public aggregates alone cannot establish the truth of individual answers,
absence of label leakage, historical freeze timing or runtime isolation. The
audit's tests passed; the teammate's full training and test suite were not rerun.

## Reproduce this analysis

From the GuardTel repository root, in Terminal:

```bash
python3 -B -m unittest discover -s tests -p test_team_evaluation_audit.py -v
python3 -B scripts/audit_team_evaluation.py \
  --ref 34e1f7eed5288f85a579a7f32fcf623724812696 \
  --out runs/evaluation_audit_2026-12-08/recheck.json
```

Use a fresh output filename. This rechecks saved public aggregates; it does
not rerun an evaluation. The required Git commit must already be fetched.

For the latest expanded audit, fetch the reference objects without switching
branches, then run the independent verifier:

```bash
git fetch origin yejun/team-integration-2026-11-21
python3 -B -m unittest discover -s tests -p test_published_portfolio_audit.py -v
python3 -B scripts/audit_published_portfolio.py \
  --ref 34e1f7eed5288f85a579a7f32fcf623724812696 \
  --out runs/evaluation_audit_2026-12-08/public_check.json
```

The verifier reads the pinned commit's published Git blobs. It does not need
the uncommitted demo/research work, raw archives, models or private labels.
Git and Python 3.10+ are sufficient for these public-evidence checks. The full
per-query verification still requires the separately listed existing artifacts.

## Publication history

Original working-tree files were snapshotted before branch creation in the
ignored `runs/evaluation_audit_2026-12-08/setup_before.json`. Initial setup used
no stash, reset or merge. Existing unrelated uncommitted work remains in place.
The audit is packaged separately on `codex/bilol-evaluation-audit` as verifier,
peer-provenance and findings commits. Verification JSON records describe their
creation-time state; `committed:false` / `pushed:false` flags in those historical
snapshots are not a live statement of publication status. Git is authoritative
for current commits and remote availability.
