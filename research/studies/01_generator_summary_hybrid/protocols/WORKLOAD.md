# Frozen workload v1 — 2026-10-28

Completed public query definitions, split manifest, coverage-only report and
strict synopsis answering. No source records or oracle results were read to
construct the workload or coverage report. Final-test answers remain unscored.

Files: workloads/v1/queries.json, manifest.json, coverage.json.
SHA-256 of queries.json:
ee19d6b58beb4edc8616b53cfef4e4b04a99230b2092da4fe0034838c5b811fb

## Splits
Each predicate instance has separate COUNT and bounded SUM(bytes) queries.
The totals below count aggregate queries, not just predicate instances.

| Split | Queries | Predicate families |
|---|---:|---|
| Development | 92 | Unfiltered; single protocol, port group, byte range, packet range; protocol+port group |
| Allocation validation | 276 | Protocol+bytes, port+bytes, protocol+packets, port+packets, bytes+packets |
| Final test | 1,088 | Protocol+port+bytes, protocol+port+packets, protocol+bytes+packets, port+bytes+packets |

All previously scored protocol/port queries stay in development. Families are
disjoint across splits, not merely different numeric constants. Triple-filter
queries appear only in final test. This is template holdout on the same archive,
not independent-record validation. Related query answers can imply aggregates;
it is not a secrecy guarantee or a claim of statistical independence.

Four public protocol categories and six destination-port categories are used.
OTHER is a grouped category, not an individual port. No source-port, raw-port,
timestamp, joins or exact-flow claims are made.

Public byte ranges (half-open): [0,64), [64,1024), [1024,16384),
[16384,1048577), [0,16), [0,10486), [100,10000).
The last set includes an aligned interval for each candidate layout plus
ordinary operational thresholds and an intentionally unaligned interval.
Packet ranges: [0,2), [2,16), [16,256), [256,65537).

Predicates apply to records after clipping bytes to [0,1048576] and packets to
[0,65536], identically in oracle and approximate evaluation. Port/protocol codes
are public and fixed. Negative or missing values are not silently invented.
COUNT uses public archive N; sampled tables use N/M scaling. SUM uses the same
scaling and byte cap. Within each split, queries have uniform weights; report
COUNT and SUM separately. Relative-error floors remain 1 flow and 1048576 bytes.

Rarity labels are assigned only by the isolated offline evaluator when a split
is scored: zero=0 flows, rare=1..50, common=>50. These public definitions do not
guarantee that each final-test family will contain all strata. Do not select
final queries by inspecting their answers.

## Representation coverage contract
- Group counts/sums: protocol/port filters and their aggregations only.
- Binned counts: protocol/port filters and byte ranges composed of complete
  retained bins. Partial bins return unsupported, with no interpolation.
- Count-derived sums are explicitly labeled reconstructed, even for complete
  bins; they are estimates based on uniform within-bin integer values.
- Group-sum sidecars cannot condition sums on bytes. The current strict adapter
  returns unsupported rather than substituting count-derived sums. A future
  explicit fallback can be evaluated as a separately named configuration.
- All current summaries omit packets; every packet predicate is unsupported.
- The four-field correlation generator and four-field private intermediate
  table can evaluate all these predicates on sampled records. That is schema
  coverage, not accuracy certification. The earlier three-field basic pilot
  cannot evaluate packet predicates.
- The BN expectation adapter currently only handles protocol/port queries;
  numeric-range integration is not implemented and must not be claimed covered.

Coverage-only results (covered queries / total per aggregate):

| Method | Dev COUNT / SUM (each /46) | Validation COUNT / SUM (each /138) | Test COUNT / SUM (each /544) |
|---|---|---|---|
| Uniform or log binned counts | 36 / 36* | 10 / 10* | 24 / 24* |
| Binned counts + group sums | 36 / 35 | 10 / 0 | 24 / 0 |
| Group counts + group sums | 35 / 35 | 0 / 0 | 0 / 0 |

*SUM is reconstructed, not directly stored. Uniform and log methods have equal
coverage counts here but cover different aligned ranges; these counts do not
mean identical supported query sets.

Unsupported values are null with a reason, never zero and never omitted from
coverage totals. A zero answer means a covered query estimated zero. Sum cells
are selected once using disjoint masks, avoiding overlapping-summary counting.

## Evaluation and freeze rules
1. Tune encodings/models and rank summaries with development queries and private
   outputs. Never use final-test oracle answers for selection.
2. Use allocation-validation families to choose a final configuration under
   declared storage caps. Log every configuration considered and its coverage.
3. Freeze model/encoding choices, allocation, privacy accounting, all seeds,
   metrics and support/fallback rules before final scoring.
4. Score final-test once for the frozen comparison. If choices change after
   viewing final results, treat this set as development and define a new test
   plan; never retroactively call the reused set untouched.
5. Report all-query coverage and errors on explicit common-supported query IDs,
   plus each method's supported-subset errors. Do not compare averages over
   different supported sets as though they were the same workload. No numeric
   error is assigned to unsupported queries; report those counts separately.
6. Byte-cap violations are infeasible configurations, not silent exclusions.
   Performance claims require matching source, privacy assumptions and serving
   sample budgets. The known PrivBayes privacy gaps still block such claims.

The v1 files are an append-only research convention, protected by hash checks,
not filesystem-enforced immutable artifacts. New definitions require a new
version/directory and a recorded reason. The generator refuses to overwrite an
existing workload directory.

## Implementation and validation
workload.py defines the public workload and strict summary coverage/answering.
coverage_report.py reads only query definitions and public synthetic schema;
it does not score final-test oracles. Fifteen tests pass, including frozen hash,
unique IDs, family separation, existing-query assignment, half-open bin bounds,
partial-bin rejection, missing packets, sum-coverage rejection, reconstructed-
sum labeling and aggregation without double-counting.

```
.venv/bin/python -m research.coverage_report
.venv/bin/python -m unittest discover -s tests -v
```

Next implementation milestone: evaluate log encoding in the four-field model
pipeline on development queries, using these adapters and complete artifact
accounting. Strengthen summary candidates to cover the intended predicates
before claiming the generator/hybrid improves on the best applicable summary.

## Follow-up completed
The four-field model and full-cell summary development experiment is complete;
see FOUR_FIELD_RESULTS.md. It scores only the frozen development query IDs.
Validation and final-test scoring remain untouched.
