# PrvTel PrivBayes dependency repair — October 30, 2026

The missing dependency is resolved through a project-local launcher. The pinned
PrvTel submodule and installed conda packages remain unchanged. This validates
dependency compatibility and execution, not a whole-system DP guarantee.

## Original failure and source audit

Running the upstream script directly fails before argument parsing:

```text
ModuleNotFoundError: No module named 'DataSynthesizer.lib'
```

PrvTel commit `87750339670b63a9568036fdc607df623b47bf71` includes 14 Python
files under `scripts/privbayes/DataSynthesizer/` but omits the `lib/` package they
import. The installed, already-pinned `DataSynthesizer==0.1.13` provides it.

Comparing all 14 bundled files against that distribution found exactly one
customization: `DataDescriber.__init__` uses **100 histogram bins**, whereas the
installed package defaults to **20**. Simply importing the installed package
would silently lose this PrvTel setting.

`scripts/prvtel_privbayes_runtime.py` therefore loads:

| Component | Provider |
|---|---|
| Package initializer, DataDescriber, DataGenerator, datatypes | Pinned PrvTel bundle |
| Missing `lib/__init__.py`, `lib/PrivBayes.py`, `lib/utils.py` | Installed DataSynthesizer 0.1.13 |
| Noise/preprocessing entry function | Unchanged PrvTel `privbayes_noise.py` |

The adapter verifies the package version and SHA256 hashes of all 14 bundled
and 17 corresponding installed files, plus the upstream entry point, against
`configs/prvtel_privbayes_compat.json`. It also checks the intentional source
difference and the actual loaded module paths. A previously imported stock
DataSynthesizer package is rejected; use a fresh Python process.

The whole installed package is never added as a fallback for bundled modules.
Only the explicitly missing `lib` subpackage is supplied. No files are copied
into the upstream submodule or site-packages.

## Compatibility launcher

From an activated `cse310` environment:

```bash
python scripts/check_environment.py --out runs/environment/validation_privbayes.json
python -B -m unittest discover -s tests -p test_privbayes_runtime.py -v
```

The environment check now resolves DataSynthesizer through the same audited
adapter. Its default device is CPU; `--gpu` is optional. It does not execute
the noise mechanism or train on a dataset.

To run the native CPU stage on a selected dataset:

```bash
python scripts/run_prvtel_privbayes.py \
  --input data/processed/nf_unsw_nb15_v2/pilot_selected.csv \
  --out runs/nf_unsw_nb15_v2/privbayes_e2_cpu \
  --epsilon 2 --workers 1
```

This command processes the full selected input; the recorded compatibility
check below used only 256 rows. The output directory must be new and inside
local, Git-ignored `runs/`. Existing outputs are never overwritten.

The selected eight-column schema contains no IP fields, so `--ip-cols` defaults
to an empty list. The upstream CLI instead defaults this argument to `None`
and attempts to iterate it. The wrapper normalizes the argument without changing
the upstream function. For datasets with IPv4 strings, explicitly pass e.g.
`--ip-cols IPV4_SRC_ADDR IPV4_DST_ADDR`.

The upstream script's other defaults remain: Bayesian degree 1, categorical
threshold 10, histogram bins 100, and describer/generator seed 0. The underlying
`Pool()` factory is scoped to one CPU worker by default (up to four explicitly),
preserving the worker algorithm and ordered `Pool.map` results while avoiding
a process for every shared-server CPU. BLAS threads are limited to one.

## Verification actually performed

- Five CPU regression tests passed: positive-epsilon generation at two settings
  with different outputs, correct provider and histogram setting, preservation
  of existing outputs, IPv4 roundtrip, rejection of epsilon 0, rejection of mixed
  package imports, and rejection of unapproved source hashes.
- The first 256 rows of the existing eight-field NF-UNSW-NB15-v2 development
  input passed the unchanged native preprocessing, positive-epsilon noise and
  generation path. Output: 256 rows, all eight fields, no missing/non-finite
  values. This was a compatibility check, not a query-fidelity evaluation.
- `python -m pip check` passed. No package install or upgrade was necessary.
- The PrvTel submodule remained clean. No GPU training or final query evaluation
  was started, and the non-private pilot launcher was not changed.

Machine-readable summary: `docs/privbayes_compatibility_validation_2026-10-30.json`.
Local artifacts: `runs/privbayes_compat_2026-10-30/`, including native stdout/stderr,
input provenance, generated CSV and module/file provenance in `native/manifest.json`.

## Remaining privacy work

`--epsilon` is recorded as an **upstream mechanism argument**, not an audited
total system budget. Successful execution does not establish DP for this
pipeline. Budget composition, adjacency, public versus data-derived domains,
ranges, row counts, metadata, native fixed seeds/release randomness, and retained
artifacts still need review. The wrapper records `privacy_guarantee_validated=false`.

The local output contains an input copy, processed raw-derived CSV, description
JSON and synthetic data. It is an experiment directory, not an approved serving
bundle. Do not publish it or treat every file as DP-safe. The next milestone is
an explicitly audited small DP-to-VAE-to-generation experiment.

Run through the project launcher above; the unchanged upstream CLI invoked
directly still has its original missing-package behavior.
