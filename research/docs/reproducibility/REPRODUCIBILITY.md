# Clean-checkout reproducibility audit

November 4, 2026. Scope: retention research on `codex/bilol-query-workload`,
base `5e360e649dc3e1ce2d9ad10d96dd292f20428e57`. GuardTel's team inference
environment and Answer/Abstain final suite are separate.

Organization update: [FILE_STRUCTURE.md](../../FILE_STRUCTURE.md) and the
[study index](../../studies/README.md) document the current topic-first folders.
The [topic move audit](TOPIC_ORGANIZATION.md) verifies all source/config/test/
artifact bytes and frozen paths unchanged after32 Markdown moves. The earlier
purpose-layout verification of the reorganized working checkout passed107 selected
tests, runtime imports and47 historical frozen dependency checks;71 protected
candidates and all4,776 existing run files remain byte-identical. See the
[move audit](FILE_REORGANIZATION.md). This is local verification in the existing
combined environment, not a repeat of the earlier clean-clone installation audit.
Tools now use `research.tools`; old module/CLI names remain compatible.

November5 reporting note: the count-only ToN-IoT additions use the separate
43-package `requirements-count-comparison-lock.txt`, including pinned MBI.
Their pre-execution acceptance passed101 selected tests and synthetic lifecycle
checks; this does not extend the earlier61-test clean-clone audit below into a
new full-result regeneration claim. Step6 later completed under a separate,
explicitly authorized [recovery amendment](../../COUNT_RECOVERY_PROTOCOL.md):158
original terminal jobs reused,62 absent jobs executed, all220 final outcomes
sealed in a separate amended report. Six recovery tests including a synthetic
no-replay lifecycle and three packaging tests pass. Original frozen code/run/
claim/selection bytes are unchanged; original parent timings are unavailable.
[Final reporting](../../COUNT_RECOVERY_RESULTS.md) consumes saved metrics only.
The prior [reporting-only closeout](../../COUNT_CLOSEOUT.md) remains history. Rebuilding the report
requires the ignored local artifacts; a fresh clone alone cannot reproduce it.

## Safe setup and verification

From the GuardTel root, initialize the pinned upstream and use a separate
research environment. The tested interpreter is CPython 3.13.9 on macOS arm64.
These commands use `uv`; the research lock is not the root team requirements.

```bash
git submodule update --init --recursive
uv venv --python 3.13.9 research/.venv
uv pip install --python research/.venv/bin/python -r research/requirements-lock.txt
uv pip check --python research/.venv/bin/python
research/.venv/bin/python -m research.smoke --tests --runtime-imports
```

Alternatively, create a standard venv with Python 3.13.9 and install the same
lock with that environment's pip. That installer alternative was not exercised
in this audit. The parent machine's existing `../.venv` has no pip module.

`research.smoke` uses three invented rows, fixed tiny public bins and seed 7.
It checks hierarchy determinism, consistency constraints, retained-only NPZ
reload, four frozen plan digests, recorded implementation/config/query hashes
and the selected regression suite. `--runtime-imports` also checks both upstream
VAE imports, the pinned DataSynthesizer adapter and runner imports. It never
calls runner training, construction, selection, prediction or scoring functions.
Only public query definitions and local test fixtures are read. Temporary
synthetic releases are deleted automatically.

## Dependency inventory

| Component | Runtime / input dependencies | Clean checkout status |
| --- | --- | --- |
| Workload, evaluator, BN expectations, summaries, consistency, hierarchy, allocation | Primarily NumPy; Python standard library | Synthetic behavior checked without CIDDS or local runs |
| CPU VAE and PrivBayes runners / serving | Full research lock; `external/PrvTel` at `87750339670b63a9568036fdc607df623b47bf71`; DataSynthesizer 0.1.13 external library extension | Imports checked; no model training or historical scoring repeated |
| Pilot / initial reproduction | Official CIDDS ZIP; external-week1 first 50,000 rows | Input deliberately absent from clean export |
| Four-field / marginals / hybrid chain | Initial reproduction's `offline/source.csv`; four-field releases/private tables; hybrid-v1 models, then hybrid-v2 selections | Ignored prerequisites deliberately absent |
| Consistency follow-up | ZIP, weeks 2/3/4 rows `[0,50000)` | Historical frozen experiment only |
| Allocation follow-up | ZIP, weeks 2/3/4 rows `[50000,100000)` | Historical frozen experiment only |
| Hierarchy follow-up | ZIP, weeks 2/3/4 rows `[100000,150000)` | Historical frozen experiment only |
| Report figure builder | matplotlib plus ignored final/validation/attribution JSON inputs | Existing PNG/SVG files included; builder not rerun |

The original dependency order is: initial CPU reproduction → four-field
training → hybrid-v1 → hybrid-v2 → validation → final. Representation and
marginal studies branch from the initial source table. The three later
follow-ups read ZIP blocks directly rather than requiring the hybrid chain.
This inventory documents dependencies, not a request to repeat those phases.

The lock contains 34 exact version pins, without wheel hashes or a platform
marker matrix. It installed successfully in a fresh isolated venv using a new
temporary cache; `uv pip check` found no incompatibilities. This demonstrates
installation on this host, not Linux/CUDA portability, cross-platform numeric
identity, supply-chain verification or a separate physical machine.

## Evidence and boundaries

The initial isolated source audit exports committed HEAD, overlays the audited
uncommitted research delta and expands the pinned submodule's committed tree.
The final code check additionally uses a new local Git clone (no hardlinks),
clones/checks out the pinned submodule and overlays the same research delta.
It copies no working-directory data, parent environment packages, local models
or oracle outputs. A newly installed temporary environment supplies packages.
The interpreter executable comes from the existing CPython installation; its
site packages are not inherited.

Audit evidence and exact commands are recorded under
`/tmp/guardtel-repro-audit/` on the audit machine. Temporary evidence is local;
regenerate it before relying on it after edits. The portable verification
entry point is `research.smoke`, not the existence of that temporary directory.

Observed audit results:

- Fresh environment: all 34 locked packages installed; dependency check passed.
- Clean source export: 61 selected tests passed (the previous 58 plus three
  packaging boundary/integrity tests), full runtime imports passed, and 47
  recorded dependency hashes matched. All four plan digests and public query
  hashes matched; no final scoring function was called.
- A separate clean local clone passed the same 61 tests and runtime imports,
  with the same synthetic state hash. All installed distribution versions
  exactly matched the 34 lock entries; site packages came only from the new venv.
- Local provenance audit: all four public plan copies exactly matched their
  ignored originals; all 11 figure-input hashes matched existing files. Those
  input files were hashed only, without regenerating figures or scores.
- Candidate inventory: 114 files, including four PNG and four SVG report
  figures. The source export includes the unchanged tracked team base; the
  candidate archive contains only the research delta. SVG inspection found
  no script/image elements or external resource references.
- Candidate JSON was inspected recursively for truth/answer/prediction payload
  keys; none were present. In the disposable clone, the exact staging path list
  produced 114 staged files whose Git blobs matched the review manifest.
  The full whitespace check warns on the four pre-existing generated SVGs and
  blank EOF lines in the two historical proposal/context notes; every other
  candidate passes. Those original files were preserved byte-for-byte.
- Preservation check: source index and base HEAD/branch unchanged; all 1,632
  existing local run files unchanged. Existing candidate content changed only
  in README, MIGRATION and HANDOFF documentation as recorded by this audit.

The expected synthetic numeric-state SHA-256 on the tested runtime is
`af60ae9539aa77ace510001bfe12f61bd51b8c53f140df10c35806fd30f9cffb`.
It hashes ordered numeric array bytes, not ZIP timestamps. It is diagnostic
evidence for this runtime, not a cross-platform promise.

Full end-to-end reconstruction of published results from a fresh clone is
**not demonstrated**. A clone lacks `research/runs/`, and report provenance
hashes do not reconstruct the omitted raw tables, models or per-query answers.
Configs still contain historical relative input paths, including
`../data/raw/CIDDS-001.zip`; those are not portable auto-download instructions.
Frozen plans intentionally bind historical paths and hashes. Do not edit
hashed modules/configs/requirements or re-freeze plans to make an old run appear
new. A future portability change must preserve and label historical provenance.

All reported final query sets and record blocks have already been scored.
This audit performs no new evaluation or retuning and establishes no fresh
held-out claim. Aggregate results, figures and public protocol hashes may be
versioned; raw records, offline truths and retained experimental releases stay
local. Seeded research outputs do not establish a deployable private release.
