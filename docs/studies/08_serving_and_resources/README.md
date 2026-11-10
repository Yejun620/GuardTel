# Opt-in reliability API: completion record

Historical study-completion record; its statements describe that study’s completion.
Use the [study index](../README.md) for the current topic layout.

The frozen reliability rule is now available as an explicit local API mode.
The original consensus bundle/source/defaults remain unchanged; this new bundle
contains a byte-identical copy under `base/` and a small overlay.

- [Launch and HTTP guide](../../OPTIN_API.md).
- [Paired resource report](../../OPTIN_RESOURCE_RESULTS.md).
- [Measurement protocol](../../OPTIN_RESOURCE_PROTOCOL.md).
- [Aggregate measurements](../../results/optin_api_v1/summary.json) and [verification](../../results/optin_api_v1/verification.json).

## Local artifact and launch

The ignored bundle is `runs/serving/reliability_optin_v1`,59 files and44,510,787
logical bytes. Artifact identity: `guardtel-dev-optin-7f692bb1ee7f2b401e03`.
Its unchanged base is44,395,977bytes; the overlay and manifest add114,810bytes.
The compatible inference environment remains external.

From the checkout:

```bash
/tmp/guardtel-calibration-runtime/bin/python -B \
  runs/serving/reliability_optin_v1/scripts/serve_guardtel_optin.py \
  --bundle runs/serving/reliability_optin_v1 --policy reliability --port 8767
```

Omit `--policy reliability` to use consensus. Both bind localhost; Ctrl-C stops
the server. No server was left running by verification. The old independent
`runs/serving/consensus_v1` launcher still works.

Default consensus admits the original360 development definitions. Reliability
admits those plus the180 newly checked definitions,540 total. Unknown or final
definitions remain rejected before sampling, including ID spoofing. The frozen
score/thresholds are unchanged. Reliability responses add explicit mode and
operating-rule-hash metadata; default response fields and identities match the
original engine. Estimates remain synthetic, and abstentions have null estimates.

## Measured cost

Three fresh processes per mode used the same nine common development query
categories and45 timed warm requests per process,135 per mode. Process order was
C/R, R/C, C/R. Both modes used the new outer launcher; this is not a repeat of
the old standalone launcher's startup benchmark.

| Observation | Consensus default | Reliability opt-in |
| --- | ---: | ---: |
| Warm median | 94.35ms | 94.48ms |
| Warm nearest-rank p95 | 98.79ms | 98.49ms |
| First calibration request, median | 7.031s | 6.522s |
| Common two-role sampled peak RSS | 580.36–584.78MiB | 586.08–590.91MiB |

Paired warm-median differences (R minus C) were+3.63ms,-1.04ms,+0.40ms. These
small measurements do not isolate score arithmetic, prove equal performance or
establish an SLO. Cold-request differences include uncontrolled host/OS-cache
effects and are not evidence that the score speeds up generation.

Reliability's additional development role took3.283s for its first request,
median of3, and brought full sampled peak RSS to593.70–600.78MiB. These third-
cache observations are excluded from the common two-role memory comparison.

## Verification and scope

All six servers ran from a copied bundle outside the checkout, with workspace,
raw and oracle reads denied, then stopped successfully. Unknown queries were
rejected before loading the model. Default mode rejected the additional family;
reliability admitted it. Responses repeated identically within each process and
mode. Both copied and local bundle inventories still verify afterward.

All155 software tests ran:154 passed and one opt-in learned-generator test was
skipped. The13 new invented-data tests cover defaults, frozen rules, metadata,
role caches, admission, HTTP handling, tampering and paired resource aggregation.
All5,478 pre-existing protected files, original API/final/results/submission bytes
and other branch refs are unchanged. Source and measurement seals pass, as does
the original standalone submission verifier. Nothing was pushed.

No labels, correctness scores or final evaluations were computed in this step.
The earlier180-query family-transfer evidence remains separate. This is an
opt-in development/demo interface, not automatic promotion, a new accuracy
claim, a production release or a privacy guarantee. The old submission archive
does not contain this later overlay; it remains preserved with its own checksum.

## Original API and implementation map

- [Original consensus API guide](../../SERVING_API.md), [integration record](../../SERVING_API_VALIDATION.md), and [first resource audit](../../RESOURCE_AUDIT_RESULTS.md).
- [Original engine](../../../src/guardtel/query_api.py) and [exact base inventory](../../../src/guardtel/serving_artifacts.py).
- [Opt-in overlay](../../../src/guardtel/optin_api.py), [overlay inventory](../../../src/guardtel/optin_artifacts.py), and [builder](../../../scripts/build_optin_bundle.py).
- [Paired resource controller](../../../scripts/benchmark_optin_resources.py) and [API boundary tests](../../../tests/test_optin_api.py).

The later combined MEAN/cutoff studies are offline research; they have not been
added to this already frozen API bundle.
