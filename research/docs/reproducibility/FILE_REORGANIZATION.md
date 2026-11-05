# File organization audit

November5,2026. Branch `codex/bilol-query-workload`, base HEAD
`5e360e649dc3e1ce2d9ad10d96dd292f20428e57`.

The user requested purpose-specific subfolders and a Markdown structure guide.
[FILE_STRUCTURE.md](../../FILE_STRUCTURE.md) provides the tree, folder purposes,
stable-path exceptions and the exact old-to-new mapping.

## Changes

- Moved42 files:35 Markdown documents,6 Python utilities and1 synthetic config.
- Grouped context, data, methods, protocols, reviews and reproducibility notes
  under `research/docs/`;12 individual CIDDS results now live in
  `research/report/cidds/`.
- Added `research/report/ton_count/README.md` as a common entry point to the
  bound ToN-IoT records. Those records retain their original paths/content.
- Moved five verification/packaging utilities into `research/tools/`, the PGM
  synthetic config beside its tool, and supplementary consistency analysis into
  `research/report/`.
- Rebased Markdown links and explicit repository-relative file references in
  mutable documents. Archived the former long README in
  `research/docs/history/RESEARCH_PROGRESS.md`; replaced it with a short index.
- Added a small package initializer so old utility imports and module commands
  resolve to the relocated files. Frozen modules still resolve at their exact
  original locations. Updated root calculations only in the movable utilities.
- Research root now contains61 files versus101 before. Most remaining files
  are frozen source/default configs/locks or bound report records; moving them
  would invalidate existing path/hash contracts.

## Verification

The existing combined43-package environment on macOS arm64 / Python3.13.9 ran:

```bash
/tmp/guardtel-generator-audit/venv/bin/python -m research.tools.smoke --tests --runtime-imports
```

All107 selected tests passed. These include invented/synthetic lifecycle checks,
not reruns of the real final evaluations. Runtime imports passed,47 historical
frozen dependency checks matched, and the synthetic state hash remains
`af60ae9539aa77ace510001bfe12f61bd51b8c53f140df10c35806fd30f9cffb`.

Additional checks:

- Original and new utility module names resolve to the same files; packaging
  still resolves GuardTel as its root. The moved PGM config retains its bytes.
- All71 identified protected candidate files retain their original paths and
  bytes, including bound sources, configs, locks, report exporters and records.
- All4,776 pre-existing local run files are byte-identical. Original and recovered
  final seals, source/runtime bindings, claim, validation selection and private
  measurement fingerprints verify.
- The pinned PrvTel submodule is clean. Git HEAD, branch and index are unchanged;
  existing uncommitted work was preserved through moves and documented edits.
- Markdown links are checked after relocation. Frozen/public JSON manifests,
  workload definitions, report PNG/SVG files and bound report contents were not
  rewritten. No real records were encoded/scored or model settings changed.

This is a local reorganized-checkout verification using the existing environment,
not a new dependency installation, clean-clone audit, cross-platform guarantee
or full real-result regeneration.

## Review package and local evidence

Latest review package: `/tmp/guardtel-organization-audit/review-package/`.
It contains the organized research delta, per-file/archive hashes and an exact
staging path list. Source data, models, per-query truths/predictions and ignored
`research/runs/` payloads stay excluded. No staging, commit or push was performed.

Local evidence is under `/tmp/guardtel-organization-audit/`: `before.json`,
`moves.json`, `protected.json`, `verification.json` and `smoke-tests.log`.
Temporary evidence paths are machine-local and may not survive cleanup.
Older review packages remain historical snapshots of earlier file layouts;
they are not current staging manifests.
