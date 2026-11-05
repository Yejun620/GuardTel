# Topic-first organization audit

November5,2026. The user requested grouping related files by experiment topic.
The branch remains `codex/bilol-query-workload`, HEAD
`5e360e649dc3e1ce2d9ad10d96dd292f20428e57`.

## Current layout

The five groups are listed in [studies/README.md](../../studies/README.md):

1. Generator plus summary retention, including its reproduction/development controls.
2. Consistency-aware postprocessing.
3. Workload-aware privacy allocation.
4. Hierarchical baseline comparison.
5. NF-ToN-IoT and actual Private-PGM comparison, including the recovery history.

Each study has its own README with the research question, result, scope,
ordered reading list and links to code, tests, configs and frozen records.
Study-specific method, protocol, review, result and data documents now live
under that study. Shared background, literature, tools and reproducibility
stay outside the study folders.

Thirty-two Markdown files moved from the earlier purpose-first layout. Empty
former document/result folders were removed; no source or artifact directories
were moved. [FILE_STRUCTURE.md](../../FILE_STRUCTURE.md) records the full tree
and exact32-file move table. The prior directory guide is retained in
[docs/history/FILE_STRUCTURE_BY_PURPOSE.md](../history/FILE_STRUCTURE_BY_PURPOSE.md).
The [first organization audit](FILE_REORGANIZATION.md) remains a historical record.

Frozen source, config, lock, report and metadata files retain their original
canonical paths. Study guides link those files without duplicates, symlinks,
modified wrappers or new seals. Five bound ToN-IoT Markdown records therefore
remain at research's root and are indexed from study05's result folder.

## Verification

- All180 pre-existing candidate files are accounted for at their retained or
  explicitly mapped destination paths. Only mutable Markdown navigation changed.
- All71 protected candidate files retain their original paths and exact bytes.
- All Python source, configs, dependency locks, tests, figures and metadata
  remain byte-identical. No runtime/import implementation changed in this move.
- All4,776 pre-existing local run files are byte-identical; original and amended
  final seals, source/runtime bindings, claim and validation choices verify.
- All47 historical frozen dependency checks pass. The previous purpose-layout
  verification passed107 selected tests and runtime imports; its implementation
  and test bytes are unchanged. That full suite was not repeated for Markdown moves.
- Local Markdown links are resolved after rebasing, including archived guides
  and the study READMEs. No real records were encoded/scored, no model retrained,
  no settings retuned and no selection recomputed from final results.
- Git HEAD, index and branch are unchanged. Team project files and the pinned
  upstream submodule are unchanged. No stage, commit or push was performed.

This is a documentation/layout audit, not another clean-clone installation or
real-data regeneration. Topic grouping does not change the studies' different
datasets, record blocks, estimands, recovery deviation or privacy limitations.

## Review package and local evidence

Current package: `/tmp/guardtel-topic-organization-audit/review-package/`.
The exact path list and per-file/archive hashes reflect the topic-first layout;
older package manifests are historical and are not current staging lists.
Ignored source data, models, per-query truths/predictions and all `research/runs/`
payloads remain excluded. No broad staging command was run.

Local evidence: `/tmp/guardtel-topic-organization-audit/before.json`, `moves.json`,
`protected.json` and `verification.json`. These temporary paths are machine-local.
