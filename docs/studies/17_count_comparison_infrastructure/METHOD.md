# COUNT comparison method and limits

This is new infrastructure with an invented-target integration check. It is not
an update to a scored scientific study or a certified private release. The
COUNT-only allocation is an explicit revision of an unspent draft, not retuning
against a previous result.

## Public generator representation

The star is rooted at PROTOCOL over all 256 public values. Each of the seven
children has a full protocol/child histogram: 17 states for either port, 21 for
either byte field, 17 for either packet field, and 25 for duration. These yield
34,560 total coordinates. Ports use 16 fixed singletons plus OTHER; other numeric
fields use the previously declared clipped powers-of-two bins, including zero.

Replacing one encoded row changes at most two coordinates per table, so the
concatenated L1 sensitivity is 14. The entire vector is measured once per
generator allocation. The summary histogram has sensitivity 2. No observed-only
sparsification, empirical structure choice or raw within-bin statistic is used.

After sanitization, negative generator counts are clamped for sampling weights.
The public designated protocol/destination-port table supplies root weights;
each table supplies its child weights conditional on protocol. An all-zero
conditional/root uses its full public uniform domain. Numeric decode values
are public integer bin midpoints. OTHER ports are sampled uniformly from the
public complement. Sampling seeds are fixed only after measurement; no noise
seed is supplied or retained. All raw noisy coordinates remain in a strict
signed-i64 binary format with fixed, allowlisted public metadata.

This is a fixed-star baseline, not Chow-Liu fitting, a PrvTel reproduction or a
state-of-the-art claim. The eight-field generator is not optimized for this
COUNT-only catalogue. A future comparison must disclose that asymmetry and
either justify it or introduce a port-only generator control.

## Summary and policy semantics

The summary retains 4,352 raw noisy integer counts. Point estimates use standard
simplex projection onto nonnegative counts summing to public N, implemented
with an exact rational threshold. For unresolved OTHER/source-port predicates,
point mass is distributed uniformly over the **public** domain, without narrowing
the uncertainty interval using that assumption.

Confidence intervals use raw noisy coordinates, fixed public N and partial-cell
membership, following the integer contracts from study 15. No projected-point
recentring is allowed. For count epsilon 2 or 1, geometric scale b=1 or 2, and
beta=1/20, choose m=18 from `2K/2^m <= beta`, then integer radius R=b*m. This is
a conservative dyadic union bound, not a new theorem. It deliberately differs
from study 15's beta=1/60 reservation for three vectors.

- **Generator alone:** answers the pooled synthetic COUNT point at full
  generator epsilon=2. It does not gain a summary certificate for free.
- **Summary alone:** at summary epsilon=2, answers its projected/uniform point
  only when every feasible count is within 50% stabilized relative error.
- **Simple plus summary:** at generator/summary epsilon 1+1, first uses a
  certified summary fallback; otherwise requires relative sampling SE<=0.02
  and a certified generator point.
- **Learned plus summary:** uses the identical hybrid releases and sample
  batches. Its fallback is identical; remaining predictions require the frozen
  historical learned COUNT rule and the same certificate.
- **Adaptive summary diagnostic:** uses that exact hybrid summary at epsilon=1
  but chooses a point from the certificate's feasible answer set, without a
  generator, auxiliary outputs or learned weights.

All accepted values are serialized as rational numerator/denominator pairs;
there is no unaccounted float rounding at the acceptance boundary. Features for
the historical learned score retain their original implementation and floating
logit arithmetic, but final interval certification uses exact rational counts.
No target labels or target calibration are admitted to any policy.

## Why the adaptive diagnostic matters

For a nonnegative count interval [L,U], all-truth acceptance requires

`U - max(U,1)/2 <= x <= L + max(L,1)/2`, with x>=0.

Intersect those constraints. If the intersection is nonempty, the diagnostic
chooses its midpoint (or the exact count when L=U); otherwise it abstains. Any
generator point passing the same certificate proves the intersection nonempty.
Thus the adaptive diagnostic can answer every query accepted by either hybrid
on the same interval. This is a direct consequence of the criterion, not
novelty or a result inferred from real accuracy labels.

The statement concerns certificate answerability, not actual error magnitude.
It does not compare independent full-budget versus split-budget summary draws.
A generator may still matter for other estimands, additional information,
different assurance goals or point accuracy, but those require a separately
declared research question. The current certificate alone cannot justify a
claim that learned gating adds certified coverage beyond this diagnostic.

## Lifecycle and privacy accounting

The constructor durably charges each unique measurement before invocation.
A failed draw remains spent and is not retried in the existing output directory.
The schedule is full-generator 2, full-summary 2, hybrid-generator 1 and
hybrid-summary 1. Publishing the independent releases composes to nominal 6;
two gates and the diagnostic on shared releases are postprocessing.

The actual smoke uses the pinned OpenDP 0.16.0 binary reviewed in study 15.
Every constructor checks its map at sensitivity 14 or 2 before invocation.
Its geometric scales are integers exactly representable as floats. It requires
`contrib`; no idealized-numerics flag or deterministic mechanism seed is used.
Component vetting, side-channel and integration conditions remain as documented
by [OpenDP](https://docs.opendp.org/en/stable/api/user-guide/limitations.html).

Fresh `-B -S` serving workers receive only per-role retained artifacts, public
software queries and a hashed source closure. Python file auditing denies
unallowlisted project data, old results, other run files and additional outputs;
workers cannot launch subprocesses. The simple role cannot open learned prior
files and summary-only roles cannot read generator files. This is trusted-code
separation plus an executable file boundary, **not OS isolation**.

The controller verifies identical hybrid batch hashes and summary identities,
checks the diagnostic containment invariant, then seals every measurement,
input and decision payload plus source hashes. A test-only invented label
loader is invoked only after seal verification and a durable spent marker.
Tampering, repeat scoring and incomplete invented label batches are refused.
The CLI never calls that helper, takes no dataset path, and cannot reserve or
score a real scientific workload.

## Cost accounting and what remains unmeasured

Before any measurement, preflight public payload sizes, frozen prior files,
source closure and known runtime/constructor installs against common caps.
After serialization, enforce actual file sizes again. Record measurement
construction times, aggregation time, full pipeline wall time, combined
constructor peak RSS and per-role serving wall time/peak RSS. All policies use
the same five postprocessing seeds and 4,096 rows per seed in the actual smoke.

The 2 MiB retained-input cap includes release binaries, public rule/auxiliary
files, manifests, software queries/plan and a conservative 14-file source
closure. Response payloads and construction logs are not serving inputs. All
roles additionally pay for the measured interpreter/stdlib and installed
OpenDP/Deprecated/wrapt packages under a 300 MiB known staged-disk cap. Serving
workers have a common 256 MiB peak RSS cap. Runtime source inventory excludes
site-packages/bytecode because the constructor packages are separately counted.

This is a declared set of equal constraints, not forced equal storage, an
optimized minimal package, or an attested whole OS image. System dynamic-library
closure is not certified. Historical NF-UNSW prior-training compute is unknown
and must remain unknown in comparisons, not silently zero. No overall lifecycle
efficiency claim or production latency benchmark follows from this smoke.

## Before real ToN construction or scoring

Keep the study-16 cohort, fixed encoding and all prior results unchanged.
Resolve component/threat-model and controller conditions; justify generator
scope; include the adaptive summary diagnostic; bind complete cost limits and
predeclared success criteria. Reserve the fresh query catalogue excluding the
2,264 old canonical definitions. Only a separate scientific freeze may bind
those choices to real measurement construction and decisions-before-labels
evaluation. No such freeze or real artifact construction occurred here.
