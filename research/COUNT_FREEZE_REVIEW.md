# Real count-comparison protocol: pre-execution review

November 5, 2026. Review for step5, before any new real-data query scoring.
The review fixes the existing grid/rules without looking at validation/final
answers. Preparation/freezing do not execute the experiment.

## Scope accepted

The contribution is an empirical count-retention comparison on a new individual
NF-ToN-IoT source, not a new DP algorithm, a state-of-the-art claim, or a full
PrvTel reproduction. The neural arm must be called a categorical VAE adaptation
using pinned upstream encoder/decoder architecture, with CE+KL rather than the
published preprocessing/correlation pipeline. AIM is excluded and unexecuted.

The schema/encoding and the 1,200 public query definitions remain unchanged.
Development `[0,50000)` was already validated/encoded, so it is not described
as untouched. Validation `[50000,100000)` and final `[100000,150000)` have not
been parsed, encoded, queried or used to train models. Whole-file checksum/
physical-line inspection has read opaque source bytes, not query answers.
Record-disjoint file-order blocks are not necessarily independent traffic;
there are no timestamps to support a chronological claim. Labels/IPs remain
excluded. This is separate from all old CIDDS scores and the team final suite.

## Comparison and selection decisions

- Keep the six declared arms, two epsilon values, five seeds, two neural widths,
  two hybrid policies and four retention caps: 44 configurations, 220 jobs/role.
- Shared-full-grid flat/generator/hybrid/PGM-control jobs bind the exact same
  noisy-measurement fingerprint for each role/epsilon/seed. The independent
  low-dimensional route/PGM strategy axis has its own shared measurements.
- Pool eligible configurations across these explicitly labeled axes for the
  practical best-retention-per-cap choice. Report paired controls separately;
  do not attribute measurement-strategy changes to neural compression alone.
- Primary eligibility requires full PUBLIC query-schema coverage, all five
  successful seeds, finite complete validation answers and complete stored
  bytes within cap. No final truths enter that schema test. Triple-only routing
  is a supported-subset diagnostic and cannot win this full-coverage selection.
- Choose once per epsilon/cap by mean validation count MAE/public N, then smaller
  maximum complete size, then fixed ID. No best-seed choice. Null means no
  eligible candidate; no choices at all blocks final access.
- Final evaluates predeclared comparators and keeps the validation-selected
  IDs even if their final archive exceeds a cap or their coverage fails. Such
  failures are flagged; no final-driven reselection, pruning or tuning.
- Whole-split arity mixtures differ. Report per-arity/support strata, absolute
  error, stabilized-relative error and coverage; do not interpret a split-level
  change as solely archive shift. No unsupported-as-zero or unjustified CIs.

## Privacy/accounting boundary

Count histograms use ideal replacement sensitivity2 and public fixed N=50000.
Full-grid scale is 2/epsilon; four triple marginals receive equal positive
epsilon shares summing to the chosen total. MBI receives actual noise standard
deviations. Generator training and hybrid selection use only that private input
and public development definitions; summaries require no extra measurement.

Ideal postprocessing accounting does **not** certify this runner as a private
publication system. Release noise is seeded for reproducibility; alternative
strategies/seeds/epsilon values are not jointly publishable at one printed
epsilon. Offline exact truths are retained locally. Configuration selection
uses exact validation error, which itself would need privacy treatment if a
published selection were claimed private with respect to validation records.
There is no user/IP privacy, amplification or full-source protection claim.

## Storage/runtime boundary

Count both metadata.json and state.npz in full. Include domain, public N,
encoding/labels/bins, decoder head order, parameters, routing/selection metadata,
source fingerprints and ledger. PGM includes both potentials and fitted caches.
Do not remove a required cache after reading results. Runtime packages are
shared dependencies, not per-archive hidden model state. Input tables, training
samples, encoders, optimizers and offline truths are not serving dependencies.

Keep the proposed 300-second job and 14,400-second phase limits. At the full
220-job worst-case job cap, not every job could fit in a phase: this is an
explicit resource-limited design, not a completion guarantee. Parent process
timing includes startup; reports distinguish build/reload, serving calls and
offline scoring overhead. Timeouts/failures remain visible. An exhausted phase
with unattempted jobs is incomplete and blocks progression/selection; do not
extend limits after inspecting held-out results or silently drop slow seeds.

Real final claims bind source checksum plus rows100000–150000 across all run
directories, independent of workload/hyperparameters. First attempt consumes
the block, including failure. Do not clear claims to retry or claim freshness.
These are workflow integrity guards, not protection against an owner editing
code/deleting seal files. No real final claim exists at this review.

## Evidence checked before freeze

- All 43 installed distributions exactly match the union of the unchanged
  research and MBI locks; dependency compatibility check passes.
- New workload export regenerates byte-for-byte, including compiler/encoding
  provenance. Its source config and all old frozen experiment hashes are intact.
- The executable sources/runtime match the six-arm synthetic acceptance seal;
  all 18 toy jobs and the original 101-test acceptance remain valid evidence.
  Reused debug fixtures do not establish fresh experimental generalization.
- Review/freeze accesses source only for checksum/header/line verification.
  No model training, query prediction, oracle construction or selection occurs.

The review accepts these boundaries for this empirical study. Step6 must report
negative/infeasible outcomes as such. If a material flaw is found before any
execution, preserve this freeze and explicitly version an amended plan; do not
silently patch hashed implementations. Once final is attempted, tuning requires
an honestly new evaluation protocol/source block, not a new directory name.
