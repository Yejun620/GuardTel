# Frozen reliability rule: unused development families

**New-family development check only. The completed96-query final was not evaluated or retuned.**

The existing aggregate-specific score and per-query thresholds were frozen without fitting or threshold adjustment. The180 new public queries use three field combinations absent from all earlier catalogues. All features, scores and answer sets were sealed before raw-reference access.

## Primary: fixed per-query operating rules

| Rule | Answers /180 | Coverage | Serious | Serious-error rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: | ---: |
| answer_all | 145/180 | 80.6% | 50 | 34.5% | 95 |
| v1 | 104/180 | 57.8% | 22 | 21.2% | 82 |
| consensus | 104/180 | 57.8% | 22 | 21.2% | 82 |
| candidate | 116/180 | 64.4% | 22 | 19.0% | 94 |

Prespecified descriptive success criterion met: **True**. It requires>=50% coverage, at least consensus coverage, and strictly lower answered serious-error rate. This is not a significance test. Candidate/consensus coverages are64.4%/57.8%; different operating points must not be described as matched coverage.

## Native error and aggregate behavior

| Aggregate | Consensus answers | Candidate answers | Consensus serious | Candidate serious | Consensus MAE | Candidate MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| count | 58 | 54 | 11 | 7 | 1188.5161637931035 | 956.1630497685185 |
| sum | 45 | 44 | 10 | 8 | 8472437.204861112 | 6357713.017400568 |
| mean | 1 | 18 | 1 | 7 | None | 171512.1843861081 |

MAE units are flows, bytes and milliseconds respectively. Native errors are separate and use each rule’s answered set, so differing coverage/composition also matters within each aggregate. Serious error is absolute error/max(abs(truth),1)>0.5; answered undefined truth is serious. Undefined estimates always abstain.

## Secondary: exact coverage/composition diagnostic

| Rule/ranking | Answers | Serious | Rate | Within tolerance |
| --- | ---: | ---: | ---: | ---: |
| candidate | 104 | 21 | 20.2% | 83 |
| consensus | 104 | 22 | 21.2% | 82 |

The frozen score ranks primary-defined estimates at exactly the consensus per-aggregate quotas. This batch diagnostic was sealed before labels and is separate from the main per-query rule; it is not selected as a replacement policy.

```json
{
  "quotas": {
    "count": 58,
    "sum": 45,
    "mean": 1
  },
  "boundary_ties": {
    "count": {
      "boundary_group": 1,
      "boundary_selected": 1
    },
    "sum": {
      "boundary_group": 1,
      "boundary_selected": 1
    },
    "mean": {
      "boundary_group": 1,
      "boundary_selected": 1
    }
  }
}
```

## Family breakdown for the fixed operating rule

| Family | Queries | Consensus answers | Candidate answers | Consensus serious | Candidate serious |
| --- | ---: | ---: | ---: | ---: | ---: |
| IN_BYTES+L4_DST_PORT+L4_SRC_PORT | 60 | 36 | 40 | 8 | 7 |
| IN_PKTS+PROTOCOL | 60 | 35 | 42 | 5 | 8 |
| L4_DST_PORT+L4_SRC_PORT+PROTOCOL | 60 | 33 | 34 | 9 | 7 |

## Scope, limitations and stopping

The new catalogue has60 COUNT,60 SUM and60 MEAN queries;60 queries have arity2 and120 arity3. Each family contains ten selective and ten range conjunctions, each shared across the three aggregates. These are correlated queries, not180 independent trials. Only three previously unused combinations remain, so these results do not cover the old workload mix.

The same20k reference records were used to train the primary model. This is family transfer within the same data/model, not an independent-record holdout or a new final. Feature/design choices came from earlier development; the new identities were constructed from public constants only and all family exclusions were fixed before new inference or truth.

Five fresh4096-row batches use fixed new sampling seeds; they are not five trained models. Auxiliary seed43/44 CSVs are unchanged saved outputs from the same data/model family. No training, refitting, threshold search, probability calibration, formal risk bound, DP or broad generalization claim is made. Missing support in all outputs remains compatible with shared omissions.

The original final, current API, research report and verified submission remain unchanged. No API promotion or remote action occurred. Preserve this result whether positive, negative or mixed; no new candidate was selected after labels. The attempt marker and outputs forbid repeating this check.

## Provenance

Frozen source revision: `dfdaa11bb97001a5755adc4be3d186fc1bc88654`. Decision seal SHA256: `33adbb3fae27e7f679158b991015b758eac6389c243e778655894f2c9e17be8f`.

The plan binds source/config/workload, old score identity, trusted serving bundle, intended reference identity, pinned upstream revision and runtime. A guarded worker denies raw, oracle, old experiment and final reads. Decisions are revalidated and sealed before opening the reference. Only then are new labels computed once by the offline controller. Private per-query artifacts stay ignored and0600; public exports contain aggregate evidence and hashes.

Recorded one-time command after the freeze commit:

```bash
/tmp/guardtel-calibration-runtime/bin/python -B scripts/run_unseen_development.py
```

Do not repeat this completed command. Read [summary.json](results/reliability_unseen_v1/summary.json) for all frozen aggregates, native errors and source hashes. [Protocol](RELIABILITY_UNSEEN_PROTOCOL.md).
