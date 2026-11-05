# New count workload and semantic compiler

November 5, 2026. Step 2 complete: **1,200 public COUNT definitions**, exact
compiled membership conditions, whole-field-family holdouts and hashed
provenance. No real-data query answers, model fitting or experiment selection.
Definitions are recorded now; the broader comparison protocol remains a draft.

## Files and reproduction

- [ton_workload.py](../../../ton_workload.py): deterministic generator and compiler.
- [queries.json](../../../workloads/ton-count-v1/queries.json): semantic definitions,
  stable content-derived IDs, split and constrained-field family.
- [compiled.json](../../../workloads/ton-count-v1/compiled.json): conditions for the
  count adapters, keyed by the same IDs. No oracle or prediction values.
- [manifest.json](../../../workloads/ton-count-v1/manifest.json): file/compiler/source-
  config/public-encoding hashes, domain, counts, exact split and semantics.

```bash
../.venv/bin/python -m research.ton_workload --verify research/workloads/ton-count-v1
```

`--out NEW_DIRECTORY` reproduces the export; existing outputs are never
overwritten. Verification regenerates the expected bytes and compares all
three files, including compiler/encoding provenance. Neither command opens
telemetry, a source ZIP, an old workload, a model or an evaluation artifact.
Future changes require a new, explicitly versioned definition export rather
than silently rewriting these files.

## Exact split

P = protocol, D = destination-port group, B = clipped total-byte bin,
K = clipped total-packet bin. Every one of the 16 field subsets, including
the empty subset, belongs to exactly one split; all constants/operators within
that field family stay together.

| Split | Complete field families | Queries | Arity counts |
| --- | --- | ---: | --- |
| Development | empty, P, B, PD, BK, PDB | 201 | 0:1, 1:9, 2:51, 3:140 |
| Validation | D, PB, DK, PBK | 135 | 1:7, 2:48, 3:80 |
| Final | K, PK, DB, PDK, DBK, PDBK | 864 | 1:4, 2:48, 3:252, 4:560 |

There is only one four-field combination; it is **final-only**. No claim of
three within-arity-4 field-family splits is made. The split is a fixed design
choice, not an allocation optimized using query answers. Whole-split averages
have different arity mixtures, so report arity strata and do not interpret
their difference as a pure effect of record-block shift.

The Cartesian catalogs are public and data-independent:

- Protocol: TCP, UDP, ICMP, OTHER, plus the union {TCP,UDP}: 5 choices.
- Port: 0,22,53,80,443,OTHER, plus {22,53,80,443}: 7 choices.
- Total bytes: [0,64), [64,1024), [1024,16384), [16384,1048577): 4 choices.
- Total packets: [0,4), [4,32), [32,1024), [1024,65537): 4 choices.

Counts follow directly from these catalogs and family sizes; no support or
attack-label information influenced them. No duplicate semantic definitions,
IDs or equivalent compiled membership sets occur in the export.

This is a new source/workload version with explicit holdouts, **not proof that
every mathematical predicate is unprecedented relative to older CIDDS work**.
The old scored workloads and team suite remain separate and unchanged.

## Compiler contract

```python
from research.ton_workload import compile_query
from research.count_adapters import answer
compiled = compile_query({
    'aggregate': 'count',
    'predicates': [{'field': 'bytes', 'op': 'range', 'value': [64,1024]}],
})
value = answer(retained_state, compiled['conditions']) if compiled['status'] == 'supported' else None
```

Semantics apply **after** the existing clipping and IN+OUT total encoding.
Numeric ranges are half-open. In addition to the exported range predicates,
the compiler accepts numeric lt, ge and eq when exactly expressible with
whole bins; it handles thresholds outside the clipped support as exact empty/
full sets. Category predicates accept eq/in on public labels. Duplicate values
are deduplicated; repeated predicates on a field intersect their choices.

Valid but unrepresentable queries return `conditions=None` and an explicit
unsupported status. For example, bytes<10 cuts a public bin; port=12345 is
only one member of OTHER; port ranges can split that grouped category. None
is approximated or broadened. Explicit `port=OTHER` selects the entire group.
Numeric equality at the byte cap is also unsupported because the final bin
contains other values. Empty ranges/membership sets represent exact zero.

Malformed predicates, invalid types, unknown fields and non-COUNT aggregates
raise ValueError. An unsupported compiler result must not be passed to the
adapter as empty conditions, which would mean the public total count.

Compiler support only establishes exact predicate representation. The routing
backend may still return None if no retained table covers the conjunction;
PGM/model inference can have estimation error despite syntactic support. Report
coverage separately and do not turn unsupported queries into zero answers or
compare covered-only error against another method's full-workload error.

## Verification and remaining boundary

Eight new tests verify all 16 disjoint families, the final-only four-field
family, exact counts, all exported files, tamper/overwrite rejection, boundary
and OTHER behavior, malformed definitions and intersections. All 1,200 queries
are checked through the compiler and flat count adapter against independent
raw semantics on **invented records only**. This validates arithmetic; it does
not score any real final evaluation.

All **83 selected tests** passed in the isolated MBI environment. Original
runtime imports and all 47 frozen dependency hashes also passed separately.

The manifest records uniform per-query weighting within each split, with arity
and eventual support strata reported separately. Real support strata must be
computed only in the authorized offline evaluation phase. Validation selects
one eligible configuration per cap, then final is scored once after the full
new protocol is frozen. No final record loader, oracle, predictor, selector or
scoring routine was added in step 2.

Next: step 3, complete generator/hybrid adapters and the common input-release
and privacy/storage accounting design. Caps, runtime limits and final access
sealing remain experiment-runner work; this manifest does not freeze those.
