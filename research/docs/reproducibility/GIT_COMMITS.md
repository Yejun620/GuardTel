# Research commit series

November5,2026. The user explicitly requested local commits on
`codex/bilol-query-workload`, divided into reviewable steps. This replaces the
earlier one-commit suggestion. The series starts at
`5e360e649dc3e1ce2d9ad10d96dd292f20428e57` and keeps the existing topic layout.
No remote push or PR is part of this action.

## Commits in order

| Step | Commit | Purpose | Files |
| --- | --- | --- | ---: |
| 1 | `58628cbad43d` | feat(research): add CIDDS retention foundations and public workloads | 43 |
| 2 | `a9f6e3bc57bc` | feat(research): add hybrid retention selection and frozen evaluation | 22 |
| 3 | `e26b2259f0ac` | feat(research): add consistency postprocessing study | 14 |
| 4 | `d3d95b59dd4f` | feat(research): add workload privacy allocation comparison | 10 |
| 5 | `5afa4c08a314` | feat(research): add hierarchical retention baseline | 8 |
| 6 | `0a9f5850b9fc` | feat(research): add ToN-IoT workloads and model adapters | 23 |
| 7 | `1ee1e677fb8d` | feat(research): seal count comparison runner and protocol | 13 |
| 8 | `91b68f1b9bb4` | feat(research): add no-replay recovery for interrupted final | 5 |
| 9 | `86c145aa5a07` | docs(research): publish sealed recovered count results | 19 |
| 10 | This documentation/tooling commit; see Git history | chore(research): organize studies and document reproducibility | 32 |

The final commit contains this record, so its own hash is read from Git rather
than embedded in its content. Use `git log --oneline -10` for all ten IDs.

## Content and verification

The first nine commits save the reviewed implementation, public workloads,
frozen protocols, recovery amendment and aggregate results. The tenth groups
shared navigation/reproducibility/tooling and records the committed state.
It updates only the mutable README, HANDOFF and packaging status and adds this
record; frozen implementation, configs, locks, workloads and bound results are
unchanged from the verified research snapshot.

- Every step uses an explicit NUL-separated path list. Staged and committed
  path sets and blob hashes are checked against the reviewed contents.
- Raw data, models, per-query truths/predictions and every `research/runs/`
  payload remain ignored and are excluded from the commit series. Pre-existing
  tracked team artifacts are outside the research delta.
- The existing107-test selected suite passed on these unchanged implementation
  bytes. Pre-commit checks verify47 historical dependencies, frozen/runtime/
  selection/recovered-final seals, runtime imports and the synthetic state hash.
  No scored final evaluation, fitting or retuning was repeated to make commits.
- Existing generated-SVG whitespace and historical-note EOF notices are logged
  per step, preserving approved artifact bytes instead of rewriting provenance.
- All4,776 existing local run files and the clean pinned upstream are preserved.
  No reset, clean, branch switch, remote push or PR was performed.

Earlier organization/reproduction audits describe the pre-commit state. Their
statements that HEAD/index were unchanged or work was uncommitted are historical;
this file and [HANDOFF](../../HANDOFF.md) describe the later explicit commit action.
The old188-file review package remains a pre-commit snapshot, not a current
staging manifest. Current research is represented by this Git commit series.

Local audit evidence and exact per-step path lists/messages/hashes:
`/tmp/guardtel-commit-audit/`. Temporary evidence is machine-local. Source
packages and real-result reconstruction retain the limitations documented in
[REPRODUCIBILITY.md](REPRODUCIBILITY.md). [Structure guide](../../FILE_STRUCTURE.md).
