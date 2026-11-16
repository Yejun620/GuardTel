# COUNT prototype method and boundaries

This is public synthetic development, not a new private mechanism or novelty
claim. Full source files are new; old scientific implementations remain fixed.
The 14 software-test queries are not the future fresh 180-query catalogue.
They can reuse logical predicates on invented rows without revisiting any old
archive, labels, predictions or scored attempt.

## Fixed representation and accounting

Each fabricated row has protocol 0..255 and destination/source ports 0..65535.
The retained grid has 256 protocol values times the historical 16 public port
singletons plus OTHER: K=4,352 cells. The full grid is allocated independently
of observed support. Input validation refuses a malformed invented archive;
this is not a production total mapping for arbitrary real traffic.

Replacing one flow changes two histogram coordinates by at most one, hence
L1 sensitivity at most 2. For an ideal continuous Laplace release with count
epsilon e, scale is b=2/e. A coordinate union bound yields

`r = (2/e) * log(K / beta_count)`.

Here beta_count=0.05/3, giving r=24.9454707 for e=1 and r=49.8909414 for e=0.5.
These are applications of the Laplace tail and union bound in
[Dwork and Roth, Theorems 3.6/3.8](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf).
The book's general principles do not certify this particular software.

The fixed allocation plan reserves the remaining candidate budget for future
generator and weighted-sum measurements, which are **not constructed here**.
No epsilon=2 privacy claim attaches to the simulated pipeline. Common seeded
noise supports a paired public diagnostic only. It is not jointly publishable
private randomness; publishing a measurement's noise seed can expose its input.

## Raw intervals, public total and partial membership

From raw noisy coordinates y and public N, form

`l_i = max(0, y_i-r)` and `u_i = min(N, y_i+r)`.

If any l_i>u_i or sum(l)>N or sum(u)<N, decline all data-dependent answers.
Let A be the cells entirely matching a query and B the cells possibly matching
it, including partial OTHER or source-port membership. On the simultaneous
noise event, a conservative count interval is

`L = max(0, sum(l over A), N - sum(u outside A))`

`U = min(N, sum(u over B), N - sum(l outside B))`.

This follows because query mass is at least the mass in A and at most the mass
in B, while the mass in every cell sums to public N. It is our straightforward
application of those constraints, not a new sketch or confidence theorem.
The software adds a small outward arithmetic guard; that is not a rigorous
finite-precision error proof. All operators and partial-domain cardinalities
are determined by public integer domains, including holes in OTHER.

Public-domain tautologies and impossibilities return N or zero without noisy
evidence. They are reported separately so they cannot inflate the primary
coverage claim. Unretained source-port predicates generally leave wide intervals;
two archives with the identical synopsis can have contradictory exact answers.

## Point estimates and acceptance

For point estimates only, project y onto nonnegative counts summing to N using
the standard sorted simplex algorithm, as described by
[Wang and Carreira-Perpinan](https://arxiv.org/abs/1309.1541).
For partial cells, distribute that point mass uniformly over the public domain.
This uniformity assumption is not used to narrow intervals.

**Never recenter the original radius on projected counts.** Projection can move
a cell farther than r from its true count even when all raw noises are within r.
A test explicitly exercises this case. The intervals always use raw y.

For nonnegative truth in [L,U], the prototype requires

`U - 0.5*max(U,1) <= point <= L + 0.5*max(L,1)`.

This is the intersection of tolerance regions for every feasible truth, unlike
the historical compatibility veto's union. COUNT is always defined, including
empty groups. Conditional on a valid truth interval and exact arithmetic, this
criterion excludes a >50% stabilized relative error. It does not independently
establish the interval's validity or make a population risk guarantee.

## Implementation and serving boundary

`prepare` and `decide` consume only the noisy synopsis and public query. They
do not call the invented oracle or inspect fabricated rows. Stored synopsis
metadata includes public N, schema version, count epsilon/beta and the full raw
noisy vector. It contains no exact-zero mask, raw fitted statistic or noise seed.
Projection and interval arrays are derived at serving time.

The driver creates invented archives internally. It offers **no dataset or
model input option**. It builds all decisions, writes `decisions.json`, and
writes a seal containing decision, source and parameter hashes. Only then does
it verify the decision hash and evaluate invented query truths. A tampered seal
refuses the oracle; an existing output directory is never overwritten. This
is an in-process development boundary, not OS process isolation or a hardened
one-attempt scientific controller.

The raw noisy double vector is 34,816 bytes; observed complete synopsis JSON
was 82,818..84,437 bytes. The JSON figure includes public synopsis metadata but
excludes code, Python/runtime, cached query memberships and derived working
arrays. Neither figure is a complete serving cost or storage-matched comparison.
No generator, calibration state, neural auxiliaries or model-training cost was
hidden in this result: none was built. Full deployment accounting remains open.

## What this does not establish

Seeded ordinary inverse-CDF float noise is for **invented records only**. A
vetted randomness/precision implementation is still required; see
[Mironov's finite-precision analysis](https://www.microsoft.com/en-us/research/wp-content/uploads/2012/10/lsbs.pdf).
No proof of DP follows from these tests or the empirical noise envelope.
The study does not establish real-traffic utility, private zero detection,
SUM/MEAN validity, an end-to-end private pipeline, storage fairness, or improved
accuracy of the historical GuardTel models. All earlier scored studies remain
closed; there was no target-data acquisition or scoring.
