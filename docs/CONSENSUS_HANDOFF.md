# Frozen consensus: team handoff

November 9, 2026. Work is on `codex/bilol-guardtel-calibration`, separate from
the completed retention-study branch. The model, decision rule and study
results stay fixed. The original96 final queries remain unscored.

## What is ready

A small local HTTP API now wraps the frozen consensus candidate. It returns
Answer/Abstain, estimate/null, reason and artifact versions. It accepts only
the360 approved public development queries; final and new query identities are
rejected before sampling, even if the caller spoofs an existing query ID.
The earlier ungated replay demo remains a separate example.

The serving builder creates an explicit, hash-verified directory with the
trusted seed42 model, two saved synthetic CSVs, approved parameters, public
definitions and required Python/upstream code. It copies no raw data, offline
labels, evaluator/report bundle, research runs or final-query catalogue.
The package can run outside the checkout with only its compatible Python
environment. See [API runbook](SERVING_API.md) and
[verification scope](SERVING_API_VALIDATION.md).

## Evidence to present

All serious-error rates below use the original stabilized relative error >0.5
with floor1; answered undefined truth is serious. Coverage includes every query.

| Phase and fixed policy | Answered /180 | Coverage | Serious /answered | Serious-error rate |
| --- | ---: | ---: | ---: | ---: |
| Calibration, v1 | 104 | 57.8% | 28/104 | 26.9% |
| Calibration, zero-support v2 | 34 | 18.9% | 6/34 | 17.6% |
| Calibration, saved-output consensus | 94 | 52.2% | 20/94 | 21.3% |
| Development-validation, v1 | 107 | 59.4% | 34/107 | 31.8% |
| Development-validation, frozen consensus | 99 | 55.0% | 28/99 | 28.3% |

Zero-support abstention alone removed22 serious errors but also48 exact correct
zeros, failing the50% calibration coverage target. The fixed consensus signal
uses full20k saved outputs from each of training seeds43 and44 to recover zeros
only when both auxiliary outputs also have no matches. It removed eight serious
errors and two exact correct zeros on calibration; it removed six serious errors
and two exact correct zeros on development-validation.

Both fixed descriptive validation criteria passed: >=50% coverage and answered
serious-error rate strictly below v1. The exact candidate and decision sets were
sealed before validation label values were parsed. The baseline was checked
against its archived metrics; no thresholds were refitted. This does not compare
equal coverages or equal storage/latency budgets, select a new best model, or
justify a production accuracy guarantee.

Sources: [calibration probe](SAVED_ZERO_CONSENSUS_RESULTS.md),
[frozen validation](SAVED_CONSENSUS_VALIDATION_RESULTS.md),
[zero-support ablation](ZERO_SUPPORT_GATE_V2_RESULTS.md), and
[initial failure analysis](GATE_FAILURE_ANALYSIS.md).

## Limits that travel with the handoff

- Fifteen serious primary-zero validation answers survive agreement across all
  three models. MEAN still has4/8 serious validation answers. Shared absence
  and low sampling uncertainty do not establish correctness.
- Calibration guided the candidate, and validation was previously inspected.
  These are adaptive development findings, not untouched final evidence,
  independent trials, confidence intervals or broad generalization results.
- Only seed42 weights are installed. Seed43/44 are fixed saved outputs, read
  without resampling. They are not fresh checkpoint inference or a fresh model
  variability study; all models share the training data and model family.
- The model and saved outputs are nonprivate. Exact-label calibration is also
  outside a private-system claim. Native-DP preprocessing/accounting remains
  unresolved and separate. The API explicitly reports no privacy guarantee.
- The two auxiliary CSVs add1,170,534 bytes. The directory also contains the
  retained model, runtime code and definitions. Environment and memory-cache
  costs are additional; the measured directory size is not a full deployment
  resource bound. The API is a local single-process development interface.

## File map and next decision

| Topic | Entry point |
| --- | --- |
| Build, launch and request/response contract | `docs/SERVING_API.md` |
| Offline-free integration checks and exact limits | `docs/SERVING_API_VALIDATION.md` |
| Reviewed serving specification | `configs/serving/consensus_development_v1.json` |
| Explicit file inventory and trusted-artifact checks | `src/guardtel/serving_artifacts.py` |
| HTTP handler and role-specific sample cache | `src/guardtel/query_api.py` |
| Original decision function, unchanged | `src/guardtel/saved_zero_consensus.py` |
| Approved-only bundle construction | `scripts/build_serving_bundle.py` |
| Bundle launcher | `scripts/serve_guardtel.py` |
| Bounded isolated learned-inference check | `scripts/smoke_serving_bundle.py` |
| Invented-record API and boundary tests | `tests/test_query_api.py` |

Hand the API contract and bundle inventory to the serving owner for integration
review. Before any final release, agree on the retained artifacts/resource
budget and intended scope, complete the model/gate/API freeze and resolve what
privacy claim is supportable. Final scoring needs separate explicit authorization.
Do not keep searching thresholds on these scored development queries. No push,
default-policy promotion or final evaluation is part of this integration step.
