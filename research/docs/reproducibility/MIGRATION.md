# Migration to GuardTel — November 4, 2026

**Current continuation:** use [REPRODUCIBILITY.md](REPRODUCIBILITY.md) for the
audited setup and synthetic-only verification, and [PACKAGING.md](PACKAGING.md)
for Git preparation. Commands below document the earlier migration; their local
input dependencies are not present in a fresh checkout. All retention final
evaluations have since been scored; do not rerun or retune them in this audit.

Active repository: GuardTel. Branch: codex/bilol-query-workload.
The parent PrvTel workspace is preserved as a historical copy; continue new
retention work in this repository's research/ directory.

Included for version control: research code, configurations, frozen retention
query definitions, reports, dependency lock and tests. These remain distinct
from GuardTel's src/guardtel, NF-UNSW dataset, configs/evaluation and risk gate.
Both studies share the same pinned PrvTel commit but have different hypotheses.
Historical reports retain their original dates and describe earlier execution.

Local-only: the research/runs tree was copied for continuity (about 29 MB at
the reproducibility audit, larger than the original migration copy). It contains
raw reduced CIDDS input, offline oracle results and generated models/releases.
/research/runs/ is ignored. It must not be staged or included in serving.
The 384 MB CIDDS source ZIP remains in the parent workspace's data/raw folder;
it was not duplicated. The original .venv remains there too.

## Run now on this machine
From GuardTel root:

```
../.venv/bin/python -m research.run_marginals --out research/runs/marginals-next
../.venv/bin/python -m research.verify_archive research/runs/four-field-v1/log-7
```

Use a new output directory for every run. To rerun source-ZIP pilots, pass
`--zip ../data/raw/CIDDS-001.zip`. Other runners use the copied local source
path defined in their configs. These relative parent paths are local convenience,
not portable runtime assumptions in the research modules.

## Set up on another machine
Initialize submodules, then create an isolated environment for this research;
do not install its newer lock into GuardTel's pinned team inference environment:

```
git submodule update --init --recursive
python3 -m venv research/.venv
research/.venv/bin/python -m pip install -r research/requirements-lock.txt
```

The lock was exercised on macOS arm64/Python 3.13.9; other platforms are not
validated. Full experiment reruns require acquiring the official CIDDS archive
and regenerating the ignored research/runs dependencies in documented order.
A fresh Git clone will have configs/tests/reports, not local experimental data.
Pure workload/evaluator tests do not require those data files.

research/upstream.py resolves external/PrvTel. The PrivBayes adapter extends the
package search path at runtime to use the pinned DataSynthesizer library; the
submodule itself is unmodified. No upstream source copy is vendored again.

## Branch state
Migration changes are local and uncommitted; no push or PR was made. The frozen
retention final-test query hash is unchanged; retention final answers are now scored.
The team GuardTel final suite remains separate and unscored by this work.
