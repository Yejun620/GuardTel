# Safe Git packaging

November 4, 2026. Prepared for `codex/bilol-query-workload` at base
`5e360e649dc3e1ce2d9ad10d96dd292f20428e57`.

November5 current status: the user explicitly requested committing the research
in smaller steps. It is saved as ten focused local commits on
`codex/bilol-query-workload`; see [GIT_COMMITS.md](GIT_COMMITS.md) for their roles
and IDs. This supersedes the earlier single-commit suggestion. No push or PR.
The pre-commit188-file review archive at
`/tmp/guardtel-topic-organization-audit/review-package/` remains historical;
its HEAD/path checks intentionally stop matching after commits. Git is now the
current durable source. Exact commit-step evidence is under
`/tmp/guardtel-commit-audit/`.

The topic-first layout, frozen source/config/workload/lock bytes, recovery
amendment, selection and bound results are unchanged. Only mutable README,
HANDOFF and packaging status were updated for the committed state, plus the
commit record. All4,776 local run files remain preserved and ignored. Existing
107-test evidence matches unchanged implementation; pre-commit frozen/runtime/
selection/recovery/dependency/import checks pass. No real evaluation was rerun.

The review exporter below remains useful for future uncommitted deltas. After
this complete series, a clean tree has no new candidates to export. Earlier
clean-clone/staging audits and their no-commit statements are dated history,
not descriptions of this later explicit commit request.

## Review package

Run from GuardTel root with Python 3.13.9 (the exporter uses only the standard
library). Choose a new output directory outside the checkout:

```bash
research/.venv/bin/python -m research.package_candidates --out /tmp/guardtel-retention-review
research/.venv/bin/python -m research.package_candidates --verify /tmp/guardtel-retention-review/manifest.json
```

The exporter inspects all changes relative to HEAD plus all nonignored
untracked files, including staged changes if present. It fails on unexpected
paths instead of silently omitting unrelated work. It exports:

- `candidates.tar`: research delta only, deterministic member order/metadata.
- `manifest.json`: base HEAD, branch, pinned upstream ID, file sizes and hashes,
  and the archive hash.
- `paths.nul`: exact NUL-separated candidate paths for later explicit staging.

It never stages, commits, changes branches, initializes submodules, pushes or
opens a PR. It excludes the existing tracked team project from the delta. In
particular, the base repository already contains a team model archive under
`artifacts/models/`; that pre-existing file is outside this research package.

The allowlist admits `.gitignore`, research code/docs, known config/protocol/
workload JSON locations, the research lock, report PNG/SVG figures and research
test files. It rejects runs, hidden research directories, source tables,
model/release arrays, unknown JSON outputs, symlinks, files over 2 MB, malformed
JSON, binary text and a small set of credential signatures. This is a
conservative boundary check, not an exhaustive privacy or secret scanner.
Human review still covers report content and public metadata semantics.

No raw source rows, per-query experimental truth/prediction files or generated
models are needed in the delta. References to local paths and their hashes in
frozen public plans and figure manifests are intentional provenance; those
referenced payloads are omitted. Aggregate reported results and figures remain
research outputs with the documented privacy limitations.

## Committed series and future changes

[GIT_COMMITS.md](GIT_COMMITS.md) records the ten steps: CIDDS foundations,
hybrid evaluation, consistency, allocation, hierarchy, ToN-IoT adapters, the
sealed runner, recovery, results, and shared organization/reproducibility.
Each step is staged from an exact path list and verified against source/blob
hashes. No ignored payload is added. Existing generated SVG/historical-note
whitespace is preserved and logged to keep provenance bytes unchanged.

For a future authorized change, export and verify a new delta, inspect the
manifest, then stage its exact paths:

```bash
python -m research.tools.package_candidates --out /tmp/NEW_REVIEW_DIRECTORY
python -m research.tools.package_candidates --verify /tmp/NEW_REVIEW_DIRECTORY/manifest.json
git --literal-pathspecs add --pathspec-from-file=/tmp/NEW_REVIEW_DIRECTORY/paths.nul --pathspec-file-nul
git diff --cached --stat
git diff --cached --check
git diff --cached --name-only
```

Compare the staged path set and file contents with the verified manifest before
committing. Do not use `git add .`, force-add ignored artifacts, reset, clean,
or switch away from unsaved work. A changed candidate set or hash requires a new
review export. The earlier audit did not stage/commit the source checkout; the
later explicit request created the ten local commits above, with no push/PR.

The staging command was rehearsed in a disposable local clone: all 114 paths
and staged blob hashes matched the manifest. `git diff --cached --check` reports
existing generated-SVG trailing spaces and blank EOF lines in
`research/docs/background/01_PRVTEL_CONTEXT.md` and `research/docs/background/02_RETENTION_RESEARCH_PROPOSAL.md`.
All other candidates pass. The original figures and historical notes remain
byte-identical; these formatting warnings are recorded rather than rewritten.
