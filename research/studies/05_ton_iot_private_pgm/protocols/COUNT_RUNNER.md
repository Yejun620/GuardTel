# Step 4: bounded, sealed comparison runner

November 5, 2026. **Implemented and synthetic-tested; the real protocol remains
unfrozen at that step and no real training/evaluation was run.** Step5 has since
[frozen the real plan](COUNT_FREEZE.md), without starting evaluation phases.

Code: [count_runner.py](../../../count_runner.py), default draft grid:
[count_runner_config.json](../../../count_runner_config.json). Reproducible software
acceptance smoke: [count_runner_smoke.py](../../../tools/count_runner_smoke.py).

## State machine and source boundary

`prepare -> freeze -> development -> validation -> select -> final`

Prepare creates a new run directory with a unique ID and explicit candidate
grid. It refuses existing output directories and accepts output only outside
the checkout or under ignored `research/runs/`. A run is not usable until its
freeze files bind the plan, executable sources, dependency locks, exact public
workload/encoding config, all installed package versions, Python/platform,
MBI Git revision and clean PrvTel submodule revision.

Each phase/worker rechecks that seal. Drift fails before row loading. Real mode
allows only the pinned individual ToN-IoT archive; source inspection verifies
its checksum/header. It cannot point at earlier CIDDS runs or the team's suite.
Real block boundaries are fixed: development `[0,50000)`, validation
`[50000,100000)`, final `[100000,150000)`. The later-block loader executes only
after the phase gate, skips earlier physical lines without interpreting them,
and uses the same strict bounded parser on the requested block. Full-source
checksum reads are opaque bytes, not querying/profiling later records.

Synthetic mode generates invented records with fixed, distinct role seeds on
the public domain. It exercises these gates without opening the real archive.
Its reports are explicitly marked synthetic and establish no real-data utility.

## Single attempts and final protection

Later November5 exception: the user explicitly requested “restart it - finish
it as needed.” `COUNT_RECOVERY_PROTOCOL.md` documents a separately frozen
amendment; `count_recovery.py` reuses158 original terminal jobs and runs only62
absent jobs in a separate directory. The original runner/guard below is
unchanged and still rejects ordinary restarts. All220 final outcomes now have
a separate amended recovery seal; original run/claim bytes are preserved.
See `COUNT_RECOVERY_RESULTS.md`. No previously started job was retried.

- A phase writes its exclusive attempt record before workers or data access.
  All candidate/seed jobs are enumerated there; hidden workers must match that
  list and a live controller. Direct worker calls cannot invent a seed or arm.
- Completed/budget-exhausted phases are closed to workers. A failed or interrupted
  phase cannot be restarted in the same run; output files are not overwritten.
- Validation requires a completed development grid. Selection requires a complete,
  integrity-checked validation grid. It writes a separate selection seal once.
- Final requires that selection, at least one eligible choice, unchanged validation
  artifacts and the frozen grid. It never chooses a winner from final errors.
- Real final also writes an exclusive claim under
  `research/runs/ton-count-final-claims/`, keyed by source checksum and rows
  `[100000,150000)`, **independent of run name, seeds and workload**. The first
  attempted real final consumes that block even on failure. A new directory
  cannot reset it. No real claim was created in step4.
- Final reports preserve validation choices and flag final cap/coverage failures
  without replacing those choices. All comparators are predeclared in the grid.

These are software integrity/replay guards, not filesystem access control or
tamper-proof protection against a user who can edit code and delete seal files.
Do not delete claims or label reused final records fresh. Already-scored CIDDS
and team evaluations remain outside this runner entirely.

## Bounded grid, subprocesses and eligibility

Draft defaults, not yet a real frozen experiment:

| Setting | Value |
| --- | --- |
| Epsilon | 1, 2 |
| Seeds | 7,17,27,37,47; every seed required |
| Caps | 16,32,64,128 KiB |
| Generator widths | 8,16 |
| Hybrid policies | uniform, discrepancy; separate configuration per cap |
| Other arms | flat, full-grid PGM control, marginal routing, marginal PGM |
| Marginal strategy | four public triple marginals, uniform epsilon weights |
| Generator settings | latent4, epochs20, training rows2048, batch256, lr0.0005, beta0.01, serving draws1024 |
| PGM iterations | 1000 fixed; no final-driven stopping/tuning |
| Wall limits | 300 seconds per job; 14,400 seconds per phase |

There are **44 candidate configurations and 220 candidate/seed jobs per phase**.
No claim that this full grid fits today's time budget is made; synthetic
acceptance uses a deliberately smaller, separately labeled config.

Each job runs serially in a new subprocess/session. Timeout kills its process
group and records timeout, not a zero-error result. The phase deadline bounds
the entire grid; if it expires before all jobs reach terminal status, the phase
is incomplete and cannot support validation selection. Declared timeouts/
failures are retained as ineligibility evidence; missing seeds never disappear
from the objective. Failed final attempts are not automatically retried.

Complete retained bytes count all serving files, measured after serialization
and reload. A per-epsilon/per-cap eligibility matrix records explicit reasons:
over-cap, unsupported queries, incomplete public-schema coverage, failed/timed
out jobs, missing/duplicate seeds, invalid metrics or a different hybrid target
cap. No cache pruning or storage retuning occurs after seeing errors.

Public-schema eligibility requires support for **all public definitions**, even
though validation scores only validation queries. This uses no final truths.
Triple-only routing therefore remains a diagnostic comparator but cannot win
the full-coverage primary selection, because it cannot answer final four-field
queries. Unsupported predictions are None and remain distinct from zero.

The rule selects one configuration per epsilon/cap using mean count MAE/public N
over every declared seed and every validation query. Ties use maximum complete
retained bytes, then fixed candidate ID. All ineligible means no choice; if
there are no choices at all, final access is blocked.

## Accounting, results and timing

Shared full-grid arms regenerate the same seeded measurement deterministically;
the runner verifies matching original-measurement and encoded-input fingerprints
for each successful axis/epsilon/seed pair. Marginal-route and marginal-PGM jobs
similarly share their own measured strategy. The two axes remain labeled, and
the records carry their full ledgers. This is the seeded research comparison
from `GENERATOR_ADAPTERS.md`, not a certified jointly publishable DP system.

Each job has `retained/` containing only serving state, plus separate ignored
offline answers, result metrics and worker log. True counts and predictions are
never passed to generator training or hybrid selection; they are computed after
the serving archive is built/reloaded. The hybrid selector uses development
definitions and private-input discrepancy only.

Metrics include count MAE, p95 absolute error, stabilized-relative MAE, coverage,
zero/rare/common support and arity strata. Whole-split arity mixtures differ;
report strata instead of treating a development/final mean difference as solely
record-block drift. No confidence intervals or independent-traffic claims are
manufactured by this runner.

Parent process duration includes startup/imports; child build/reload duration
includes lazy model imports/compilation after worker start. Serving calls are
timed separately from offline truth computation, with first-call and subsequent
mean latency recorded. Offline-loop duration is explicitly labeled as such.

Phase reports bind all job file hashes and the attempt/plan; phase seals protect
the report itself. Selection binds the validation report, and final binds the
selection. Mutation of a model, log, offline answer or report invalidates the
later phase. This makes the local result reviewable without publishing raw data.

## Verification and how to use

Use the isolated combined environment from `requirements-count-comparison-lock.txt`.
Safe acceptance command, using invented records only:

```bash
/tmp/guardtel-generator-audit/venv/bin/python -m research.count_runner_smoke --out /tmp/new-count-runner-smoke
```

This creates a synthetic freeze, runs six arms through all three roles, seals
validation selection and performs one synthetic final attempt. The synthetic
debug fixture has been reused during software verification; it is not an
untouched research evaluation. All **18 jobs succeeded** in the final acceptance
run at `/tmp/guardtel-runner-audit/six-arm-acceptance/`. Over-cap and schema-limited
comparators were correctly flagged, with no final reselection. The toy winner
is not evidence of superiority on telemetry.

All **101 selected tests passed**, including ten new runner tests, original
runtime imports and 47 frozen dependency checks. New tests cover the lifecycle,
pre-data guards, consumed attempts, cross-run real-final claims (temporary
fixtures only), subprocess killing, phase deadline exhaustion, plan/artifact/
report mutation, cap/coverage/all-seed eligibility and selection seals.

For the future real run, after step5 review, the CLI phases are:

```text
python -m research.count_runner prepare --run NEW_IGNORED_RUN
python -m research.count_runner freeze --run NEW_IGNORED_RUN
python -m research.count_runner development --run NEW_IGNORED_RUN
python -m research.count_runner validation --run NEW_IGNORED_RUN
python -m research.count_runner select --run NEW_IGNORED_RUN
python -m research.count_runner final --run NEW_IGNORED_RUN
```

None of these real phases was prepared, frozen or executed in step4. Next is
**step5: review and freeze the new real protocol**; execution and reporting are
step6. Existing uncommitted work, original source/run files and Git index are
preserved; no staging, commit or push occurred.
