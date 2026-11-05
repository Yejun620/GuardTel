# Workload-aware privacy allocation — November 4, 2026

## Frozen question
Under a total ideal privacy budget epsilon2, does publicly routing workload
importance to lower-dimensional measurement tables improve utility relative
to uniform allocation? This tests fixed public heuristics, not AIM or a private
adaptive workload mechanism. No novelty or universal utility claim is assumed.

## Fresh records and archive roles
The preceding consistency experiment scored first50k rows of external weeks
2/3/4. This experiment instead uses CSV row indices[50000,100000), in file
order, of the same three members, with week2 development,week3 validation and
week4 test. Each has public fixed N50,000 and verified at least100,001 rows.
Only the timestamp column was inspected to verify availability; no new query
truths were used to define allocations or this plan.

| Role | Member suffix | Observed new-block timestamp span |
|---|---|---|
|Development|external-week2.csv|2017-03-24 00:09:12.337 to2017-03-26 10:59:25.274|
|Validation|external-week3.csv|2017-04-08 14:42:35.571 to2017-04-10 15:17:24.097|
|Test|external-week4.csv|2017-04-12 17:22:59.283 to2017-04-15 17:13:01.317|

These row-index blocks are disjoint from the prior first50k blocks, but files
are not strictly chronological: timestamp spans overlap the preceding blocks.
Do NOT call the new data temporally disjoint, independent users, independent
networks or a wholly new external benchmark. CIDDS is partly emulated and
multiple flow records may describe related traffic. No sampling amplification
is claimed. All1,456 existing public query templates are reused on every block;
this is archive replication, not an unseen-query-identity claim.

## Public schema and measurements
Use the existing protocol/port categories, byte cap1,048,576 and packet
cap65,536. Public log bins use16 base bins plus endpoints from original public
development query templates. The catalog consists of all four three-field
marginals, so every one-to-three-field query has a covering table. Query routing
uses one fully covering table with fewest public cells, then lexical tie-break;
never add overlapping tables or interpolate unsupported partial cells.

Policies are uniform, public_workload and workload_cells. Policy weights must
be determined solely from public query definitions, routed query counts and
public table dimensions. Positive pseudocounts avoid zero-budget tables. Exact
weight formulas and source/config hashes must be frozen before oracle scoring.
No raw data, private support, old final truths or current oracle may influence
weights. They are not learned from a private pilot without composition treatment.

For allocation weights w_j>0 summing1, each table receives epsilon_count,j=w_j
and epsilon_sum,j=w_j. Count sensitivity is2 and bounded-sum sensitivity is
2*byte_cap under replace-one adjacency. Independent ideal Laplace scales are
2/w_j and(2*byte_cap)/w_j, respectively. Sequential composition over four
count and four sum measurements gives epsilon2,delta0. Different tables read
related rows, so there is no parallel-composition discount. Alternative
allocation policies are alternative releases, not jointly publishable at cost2.

Project each table's signed counts onto the public-N simplex. If its schema
includes bytes, clamp sums to its byte-bin integer bounds times counts; otherwise
clamp sums to[0,byte_cap*count]. This is free postprocessing in the ideal model.
Independently measured marginals may disagree on overlapping totals; this
experiment does not enforce or claim full global consistency. A full4D corrected
release, if included, is a separately budgeted epsilon2 reference.

Use five fixed research seeds for paired common random numbers by table across
allocation policies. Fixed seeded randomness and reused noise across alternative
releases are NOT a hardened or jointly certified private publication. Public
weights avoid raw-dependent allocation but do not resolve floating-point/RNG
privacy implementation issues.

## Selection, scoring and reporting
Freeze code/config/workload/archive hashes before new oracle scoring. Construct
measurements and predictions before the separate offline oracle phase. Select
one policy on validation, averaging all five seeds under equal aggregate
stabilized-relative MAE: count denominator floor1, sum floor1,048,576 bytes.
Require full coverage and feasible finite outputs. Tie-break by maximum complete
retained bytes then policy name. Keep the selected policy unchanged on test;
report all predetermined policies and seeds, including negative findings.

Report COUNT/SUM MAE, median,p95, individual stabilized-relative components,
zero/rare/common strata, coverage, complete serialized size, cap feasibility,
construction/projection time and retained-only query timing where measured.
Model-free summaries count every table, public bin map and serving metadata.
Unsupported outputs are null, never zero. Never compare errors over different
supported query subsets as though they were one workload.

The new test block becomes scored once evaluated; do not retune against it and
call it untouched. Previous hybrid/consistency results remain unchanged and
must not be retroactively described as workload-allocation gains.
