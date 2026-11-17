# Design verification and preservation

November 17, 2026. [Machine audit](results/verification.json).

## What is frozen

The cohort rule and private reservation commitment, 360 public queries, 17 prior
query-catalogue hashes, mathematical policy/source identities, confidence/noise
parameters, primary/secondary scopes, success criteria and resource caps are
bound in the design freeze. The reservation is exactly 20,000 unique positions
with zero overlap against the previous 20,000-row ToN V2 cohort. This is verified
using source-position metadata only; no new cohort row has been extracted.

All 360 canonical queries and 180 paired predicate patterns are distinct within
the intended pairing rules. None of those patterns is among the 2,031 excluded
patterns, regardless of earlier aggregate. The public catalogue regenerates
exactly from the frozen ordering recipe. Complements/related queries and the
same source family remain correlated; definition freshness is not independence.

The reservation and its salt live in ignored owner-private files. A salted
integrity commitment binds those exact private bytes into the public design;
it is not a privacy mechanism or a claim about source secrecy. Neither positions
nor salt are copied into Git, serving data or public audit output.

## Software checks

Seven focused tests pass without site packages. They check cross-aggregate
predicate exclusion, workload balance/determinism, source-position rules,
signed-integer input rejection, exact convex KKT conditions across negative/zero/
tied cases, permutation/identity cases and certified public-empty/undefined
handling. A complete temporary metadata-only preparation/verification fixture
checks write-once refusal, commitment tamper rejection and absence of CSV inputs.

The full prepared Python 3.12 environment ran 362 tests in 70.725 seconds:
361 passed, one optional test skipped. An initial broad run with system Python 3.13
and `-S` failed legacy NumPy/DataSynthesizer/Opacus dependency checks (353 tests,
four failures, three errors, one skip). No scientific code was changed to hide
those failures; rerunning in the existing dependency-complete project environment
passed. No package was installed. Focused and CI design tests remain dependency-free.

Actual design preparation then read only public definitions and preserved
selection/source-admission metadata, created the reservation and zero-execution
records, and verified its frozen bytes. It imported no sampler or target record
reader and made no real predictions, reference queries or mechanism calls.

Safe repeatable checks:

```bash
python3 -B -S -m unittest discover -s tests -p test_ton_sum_mean_design.py -v
python3 -B -S scripts/freeze_ton_sum_mean.py --phase verify
```

After the design commit, add `--frozen-commit FULL_DESIGN_COMMIT` to bind the
freeze map to committed Git bytes. There is no `run` or `score` phase. Preparation
must not be repeated or its private reservation replaced.

## Preservation and remaining implementation

The baseline covers 8,757 existing files. Only the four navigation/index guides
and CI workflow changed. All prior source, tests, configs, protocols, reports,
noise draws, attempt markers, cohorts and scored artifacts are byte-identical;
no baseline file disappeared. Older frozen maps and nonpersonal branches remain
unchanged. Integrity hashing treats pre-existing source/data files as opaque bytes.

The design does not pretend to supply an admitted OCI image, reviewed Linux
wheel, record-framing adapter, OS boundary, full-lifetime resource supervisor,
durable real-measurement ledger or final scoring controller. Those require
invented-fixture validation and a separate committed execution manifest without
changing this design. No private deployment, real construction or evaluation
has occurred or been admitted by this step.
