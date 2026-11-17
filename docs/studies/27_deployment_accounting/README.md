# Deployment boundary and cost accounting — audit complete, deployment incomplete

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The trusted boundary and complete accounting categories are now specified.**
Read-only inspection adds 13,083,488 bytes of previously excluded non-OS native
dependencies. The expanded known candidate/runtime subtotal is 281,199,569 bytes.
Complete image size and full-lifetime/process-tree memory remain unmeasured;
they are explicit gaps, not zero-cost items or passed deployment gates.

- [Trusted ingest/serving boundary](DEPLOYMENT_BOUNDARY.md)
- [Retained-state, resource and privacy ledger](COST_AND_PRIVACY_LEDGER.md)
- [Machine contract](data/deployment_contract.json)
- [Cost inventory](results/cost_inventory.json) and [runtime inventory](results/runtime_inventory.json)
- [Exact accounting checks](results/accounting_checks.json)
- [Verification and preservation](verification.md)

The current path uses only count/byte-sum/duration-sum vectors and fixed public
point policies. It uses no generator, learned gate, target calibration or hidden
auxiliary model. Any later addition requires its own cost/provenance/privacy
entry. Raw state, input identities, exact labels, seeds and ingest-specific
diagnostics are excluded from the proposed serving release.

The old worker RSS receipt was taken before result serialization. It cannot
establish complete worker lifetime or constructor/controller memory. Likewise,
the current Python file hook is not OS isolation. These findings preserve the
closed experiment's original results while narrowing deployment interpretation.

Conditional budget arithmetic is explicit: one full summary 2, one split 1, five
independent pairs on one archive 15. Reusing one sanitized release across point
policies adds no measurement budget. Unknown overlap, fresh releases, target
calibration and exact-score publication cannot be silently omitted.

This step made no mechanism calls, predictions, query scores or source-record
parses. It did not install packages, modify native binaries or rerun any final.
The inventory reads package metadata/file sizes and Mach-O load commands; the
bookkeeping checks use public fixtures only. Integrity hashing preserves old
files as opaque bytes.

Next: implement and validate the separated ingest/release/serving lifecycle on
manual invented fixtures, including full-lifetime resource instrumentation and
a durable release ledger. Resolve or explicitly scope the remaining vetting,
build, framing and output-channel requirements before a fresh real-data protocol.
**Private deployment and real-data comparison remain unapproved by this audit.**
