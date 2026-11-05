# Private-PGM CPU feasibility: November 5, 2026

**Result: pinned installation and synthetic count-only inference work.**
This is an integration check, not an AIM reproduction, real-data evaluation,
equal-storage benchmark, or end-to-end DP certification.

## Source and environment

Authors' repository: https://github.com/ryan112358/mbi

Pinned revision: `501b613142644e68eb2f80193dc034ea2d84045c` (MBI 2.0.0).
This is the current JAX implementation of the Private-PGM lineage; it is not
the original paper's exact experimental implementation. The installed Python
source files were checked against the clean pinned source checkout.

Separate lock: [requirements-pgm-lock.txt](../../../requirements-pgm-lock.txt), with
14 runtime packages, a full Git source pin, and no wheel/build-tool hashes.
Both a local-source install and a second direct Git-pin lock install succeeded.
The original 34-package research lock and team environment were not changed.

Tested platform: macOS arm64, CPython 3.13.9; CPU, JAX/JAXlib 0.12.0.1,
NumPy 2.5.4, SciPy 1.18.1. Double precision enabled, persistent JAX compilation
cache disabled. No other OS/GPU platform is validated.

## Reproduce from GuardTel root

Use a new temporary directory; this does not modify the pinned PrvTel submodule.

```bash
PGM_CHECK_DIR=$(mktemp -d /tmp/guardtel-pgm-check.XXXXXX)
git clone https://github.com/ryan112358/mbi.git "$PGM_CHECK_DIR/upstream"
git -C "$PGM_CHECK_DIR/upstream" checkout --detach 501b613142644e68eb2f80193dc034ea2d84045c
uv venv --python 3.13.9 "$PGM_CHECK_DIR/venv"
uv pip install --python "$PGM_CHECK_DIR/venv/bin/python" -r research/requirements-pgm-lock.txt
uv pip check --python "$PGM_CHECK_DIR/venv/bin/python"
"$PGM_CHECK_DIR/venv/bin/python" -m research.pgm_smoke --upstream "$PGM_CHECK_DIR/upstream" --out "$PGM_CHECK_DIR/result"
```

Config: [pgm_feasibility_config.json](../../../tools/pgm_feasibility_config.json).
Code: [pgm_smoke.py](../../../tools/pgm_smoke.py). Output must be new and outside the checkout
or under ignored `research/runs/`; overwrite is refused. No telemetry input
path, old workload, scored evaluation, training runner or offline oracle is used.

## Checks and observed results

The invented domain has three binary attributes, public N=48, and two measured
marginals AB and BC. The noiseless reference joint is AB*BC/B, the chain's
maximum-entropy/conditional-independence completion. This example does not
establish recovery of arbitrary unmeasured higher-order interactions.

- Noiseless fitted joint: maximum absolute difference from analytical reference
  **2.9204e-7** after the fixed 1,000-iteration UAM setting.
- Noisy inference: finite nonnegative marginals, public mass 48, agreeing shared
  B margins. Weighted squared measurement loss **5.9281**, versus **11.0195**
  for the feasible uniform reference. This tests fitting behavior, not true-error
  superiority over another retention mechanism.
- Noise ledger: synthetic fixed-size replacement sensitivity 2 per marginal;
  ideal epsilon shares 0.6 and 0.4, total 1; Laplace scales 10/3 and 5.
  Actual noise standard deviations sqrt(2)*scale are passed to MBI's loss.
  Seeded synthetic debugging makes no deployable privacy claim.
- Trusted local checkpoint reload passed in a **fresh subprocess**, requiring
  neither original invented marginals nor measured vectors at reload time.
- Checkpoint 1,693 bytes; checkpoint plus public metadata 2,010 bytes for this
  tiny case. This is not a benchmark storage result or stable serving format.
- Both isolated installs produced numeric-state SHA-256
  `51861dc65f24eb7aff4cb68144f1388199321c50993f42dd4352990110fa25d4`.
  Timed computation/compilation/reload was about 1.6–1.9 seconds, excluding imports
  and installation. No cross-platform identity or performance claim follows.

An initial smoke assertion incorrectly compared two fitted tables with only one
uniform-reference table. This reference bug was fixed, strict length checking
was added, and the same configuration was rerun. No estimator settings, seed or
real/scored evaluation was changed in response.

Local detailed evidence: `/tmp/guardtel-pgm-audit/smoke-2/smoke_result.json` and
`/tmp/guardtel-pgm-audit/locked-smoke/smoke_result.json`. Temporary checkpoints
and result JSON stay out of Git. This report preserves the small diagnostic
results needed to understand the feasibility decision.

## Boundaries and next work

The native checkpoint contains a pickled tree descriptor and is version-bound;
only self-generated trusted files were loaded. A benchmark needs explicit,
stable serving serialization and complete archive accounting before comparing
bytes. Runtime packages are shared environment dependencies, not per-archive
model payload; all required per-archive schema/state must still be counted.

AIM's source was inspected but **not executed**. It imports pandas outside this
minimal MBI runtime, performs private adaptive selection, uses different privacy
accounting, assumes bounded-cardinality preprocessing, and warns that defaults
can take hours. Its debug size setting is not a valid default-method benchmark.

[PGM_NEXT_PROTOCOL.md](../protocols/PGM_NEXT_PROTOCOL.md) specifies the proposed next study.
NF-ToN-IoT V1 is the candidate new real dataset; downloading/schema inspection,
exact workload generation, all arm adapters and privacy alignment remain open.
The protocol is explicitly a draft, not a frozen or already-scored experiment.

The existing selected suite still passes **61 tests**, including 47 recorded
frozen dependency checks and original runtime imports. No historical scores,
frozen implementation/config/query hashes or original run files were modified.
