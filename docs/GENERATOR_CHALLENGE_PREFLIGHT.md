# Generator/evidence preflight — November16,2026

The personal branch was clean at `08eae05` before this work. Existing scientific
files and local artifacts were snapshotted by SHA-256 for preservation checks.
No previous final or per-query truth was opened to choose this study.

## Implementation and checks

- Added a nonprivate Chow–Liu baseline, fixed-grid aggregate evidence,
  generator-independent policy composition and one-attempt controller.
- Reserved360 definitions using public constants, excluding1,544 earlier
  canonical identities. Three declared evidence-compatibility slices are equally
  represented within COUNT/SUM/MEAN. This intentionally structured workload is
  not representative production traffic; numeric thresholds favor the tree's
  power-of-two representation.
- Fifteen new dependency-free tests pass. They include exact and conservative
  evidence semantics, shared synthetic omissions, indistinguishable archives
  for an unretained predicate, serial reload, integer limits, reproducible
  sampling, standalone-summary comparison and complete invented-data lifecycle.
- Full regression in the replacement runtime:230 tests,229 passed and one
  optional learned-generator test skipped. The new suite was rerun after adding
  reporting strata. A separate opt-in learned-generator test passed with actual
  verified checkpoint inference and raw-data access denied; it is a component
  test, not new query-accuracy evidence.

## Replacement runtime

The original `/tmp/guardtel-calibration-runtime` is incomplete: its interpreter
and numerical extension files are unavailable. It was not repaired or modified.
The parent environment has different package versions and was not used to score
the new experiment.

The new isolated prefix is `/tmp/guardtel-generator-challenge-conda-v1`:
Python3.12.16, Torch2.5.1, NumPy1.26.4, pandas2.2.3, SciPy1.12.0, gensim4.3.2,
Annoy1.17.3 and the repository's remaining pinned runtime packages.

Pip-only installation failed because Annoy required unavailable C++ headers.
Conda supplied prebuilt numeric/gensim/Annoy packages; repository requirements
were then installed with `build-constraints.txt` so visdom's legacy build uses
the required setuptools. An initial libc++23/llvmlite incompatibility was fixed
inside the new prefix by selecting libc++18.1.8 and compatible prebuilt Annoy.
Fresh inference and `pip check` then passed. No failed compatibility test was a
scientific attempt or an accuracy result. The separate failed pip-only prefix
and package caches remain temporary, outside the repository.

Exact interpreter, distribution versions, model identity, parameters, source and
workload hashes are bound in [the study config](../configs/evaluation/generator_challenge_v1/study.json).
Do not install into or change the frozen replacement runtime during execution.

## Claims and release boundaries

All models/evidence are nonprivate; exact evidence is not a DP-safe release.
The new comparator is an adapted classical method, not the strongest available
generator or a reproduced PrvTel successor. Frozen GuardTel is not refitted for
it. Historical generator training and oracle-calibration costs are disclosed as
unavailable, rather than zero. Every gate arm is charged for auxiliary outputs
and parameters, and the summary competes alone.

The next scientific action is the one separately frozen development comparison
in [the protocol](GENERATOR_CHALLENGE_PROTOCOL.md), after committing all source
and reserved inputs. Its controller rejects an existing permanent attempt or
output. No earlier final, API default or submission archive changes.
