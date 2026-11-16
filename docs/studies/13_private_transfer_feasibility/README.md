# Privacy and second-source feasibility

Audit completed November 16, 2026 on `codex/bilol-guardtel-calibration`. This is
the next design gate after the two completed generator/evidence priorities.
**It is not a new accuracy evaluation, private release or execution freeze.**

## Main findings

1. **Current artifacts cannot be called private.** Raw tree structure/counts,
   bin means, exact evidence and observed maxima must be replaced. Private
   summary noise does not sanitize the raw-trained generator or calibration.
2. **A compatible second source is available.** The official NF-ToN-IoT-v2 ZIP
   header and dictionary contain all eight fields, with duration in milliseconds.
   The successful audit read 82,970 archive-range bytes, not the full 168.1 MB
   archive or 2.68 GB data member. No traffic values or outcomes were parsed.
3. **Private weighted-mean certificates may be too conservative at this scale.**
   A public analytical epsilon=2 hybrid split gives a sufficient single-cell
   support requirement 20,107 for a hypothetical mean equal to 1% of the duration
   cap, exceeding N=20,000. At 0.1% of the cap the requirement is 199,714. These are
   conservative bounds, not measured utility or an impossibility theorem.
4. **The next implementation should be COUNT-first and synthetic-only.**
   Establish a private-ingest/count-bound prototype before buying more data
   processing, training or private MEAN experiments. No such real stage started.

## What was checked

| Question | Evidence | Status |
| --- | --- | --- |
| Which retained dependencies expose raw information? | [Full privacy audit](PRIVACY_AUDIT.md) | Audited; current artifacts are nonprivate |
| Are budgets matched across standalone and hybrid methods? | [Public plan](../../../configs/evaluation/private_transfer_feasibility_v1/plan.json) | Epsilon=2 per candidate; composition/shared-release axes explicit |
| Does passing the old veto certify an uncertain answer? | [Public planner](../../../src/guardtel/privacy_feasibility.py) | No; all-feasible-truth acceptance is stricter |
| Is the target header compatible? | [Source audit](DATASET_AUDIT.md), [metadata JSON](data/nf_ton_iot_v2_source_audit.json) | Yes at header/dictionary level; full content unvalidated |
| What can be said before looking at target records? | [Public noise scenarios](results/public_noise_scenarios.json) | Sparse/low-mean ratio bounds are a feasibility concern |
| What exactly is proposed next? | [Draft protocol](NEXT_PROTOCOL_DRAFT.md) | Concrete but not frozen/executable |
| Are parser/arithmetic safeguards checked? | [Invented-data tests](../../../tests/test_privacy_feasibility.py) | 12 passing checks; no proof of privacy by testing |

Reproducible tools:

- [Analytical scenario command](../../../scripts/audit_privacy_feasibility.py)
  reads public parameters only and exposes no dataset/noise/training interface.
- [Official source-header command](../../../scripts/audit_ton_v2_source.py)
  uses bounded ranged GETs, rejects full-body responses, parses only the data
  header plus feature metadata, and omits temporary signed URLs from output.

Do not conflate this V2 source with the separate retention branch's completed
V1 ToN study. The source family has prior project exposure; previous evaluations
remain closed. Public benchmark metrics are separate from a private serving
release, and prior nonprivate/public outputs cannot be privatized retroactively.

See [completion and continuation](verification.md). The next action is the
synthetic COUNT mechanism/uncertainty prototype described in the draft; full
source acquisition, numeric record validation, training and scoring remain
future gated work.
