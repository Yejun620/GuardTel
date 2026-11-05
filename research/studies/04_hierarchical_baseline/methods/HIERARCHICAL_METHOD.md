# Hay-inspired hierarchical private synopsis baseline — November 4, 2026

## Primary source and scope
Michael Hay, Vibhor Rastogi, Gerome Miklau and Dan Suciu, *Boosting the Accuracy
of Differentially Private Histograms Through Consistency*, PVLDB3(1),2010.
[Author-hosted paper](https://people.cs.umass.edu/~miklau/assets/pubs/social/hay2010boosting.pdf).
The paper was opened and Section4.1/Theorem3 inspected. It develops a hierarchy
of interval counts and reconciles noisy observations by a bottom-up weighted
pass followed by a top-down consistency pass. Its consistency estimator is a
minimum-L2/least-squares solution, rather than a new neural architecture.

The implementation here is a **Hay-inspired adaptation**, not exact paper or
published-result reproduction. The following schema, fixed root, padding,
nonnegative simplex step, bounded byte-SUM component and privacy calibration
are explicit project choices. We do not transfer the paper's original workload
accuracy results or unbiasedness guarantees to this adapted estimator.

## Public count strategy
The public histogram has axes(protocol category,port group,byte bin,packet bin).
Flattening is NumPy C-order/lexicographic order; the packet-bin axis varies
fastest. It is not a learned ordering and not a claim that every4D rectangular
predicate is one contiguous1D range. Contiguous tree subintervals can align
well or badly with our predicates; that utility is tested empirically.

Pad public leaf support with zero-valued artificial cells to the smallest
power of branching4 containing all real cells. If padded leaf count is4^L,
the hierarchy has L nonroot levels. Leaves and all internal nonroot counts
are measured. The root is not measured: it is fixed to explicitly public N.
A replacement can affect at most two cells at every measured level, so the
concatenated count vector has L1 sensitivity<=2L. A single independent Laplace
noise vector uses scale(2L)/epsilon_count at EVERY nonroot node. Equivalently,
this can be viewed as uniform count-budget allocation across levels, but the
code adds noise once with the joint-vector calibration. It does not give every
level the entire count budget.

## Reconciliation and nonnegativity
The first pass combines each node's own noisy observation with its children's
combined estimate using inverse variances. Node-observation variance is common
at a level; independent subtree variances add. The top-down pass fixes the root
to N and distributes each parent/children residual among children in proportion
to their bottom-up estimate variances. With equal balanced subtrees, the
correction divides equally. This computes the weighted-L2 tree-constrained
solution. A small independent KKT/linear-system test verifies the recurrence.

Tree reconciliation alone permits negative counts. Afterwards the algorithm
discards artificial padding leaves and Euclidean-projects REAL leaf counts onto
{c>=0,sum(c)=N}. Internal nodes need not be retained; they can be reconstructed
by summing these leaves. Public artificial leaves are then implicitly zero.
This simplex step is an additional nonlinear extension; it is not the global
optimum of one combined nonnegative tree-measurement least-squares objective.
It also breaks a simple linear-unbiased interpretation. We make no claim that
this extension is uniquely optimal or necessarily improves every query.

## Byte sums and total budget
For REAL leaves only, compute clipped original byte sums and add an independent
Laplace vector at scale(2*byte_cap)/epsilon_sum. The replacement sensitivity
bound2*byte_cap is conservative: one bounded flow can leave one cell and enter
another. Afterwards clamp each cell sum to

```
byte_bin_lower * corrected_count <= sum <= (byte_bin_upper_exclusive - 1) * corrected_count
```

Counts and sums remain fractional estimates; this is not integer-record
reconstruction. The explicit count and sum allocations default to1+1, giving
epsilon_total2,delta0 in the ideal fixed-public-size Laplace model. The root
uses public N, not a confidential exact total. No sampling amplification or
user/IP-level privacy is claimed.

Count and sum random generators use separate spawned SeedSequence streams.
The number of tree-count draws differs from a flat-histogram baseline; equal
seed labels do not mean the same count release or paired count noise. The
baseline makes fresh raw measurements and is NOT postprocessing another
method's flat noisy counts. Publishing multiple experimental mechanisms from
one private archive would require accounting for their combined privacy cost.
Fixed seeds, NumPy randomness, floating-point arithmetic, diagnostic files and
offline oracle access remain research-only; this document is not certification
of a hardened private-release implementation.

## API and outputs

```
release, diagnostics = release_hierarchical(
    rows, edges, seed, public_n,
    eps_count=1.0, eps_sum=1.0, byte_cap=1048576, branching=4)
```

Rows must be finite numeric(N,4) arrays in the public schema. Public category
codes are protocol0..3 and port0..5; numeric values must be integer counts.
Recordwise clipping uses the public edge endpoints, with byte endpoint equal
to byte_cap+1. Input rows must match the public fixed N. Neither domains, bounds,
shape, ordering nor branching is selected from observed data. No query answers
are consulted by the release implementation.

The returned release contains counts,sums,byte_edges,packet_edges, compatible
with the existing full-cell query adapter. Diagnostics record depth,public
padding,number of noisy count nodes,sensitivity/noise scales,budget ledger,
mass residuals and bin-constraint violations. They do not include unnoised
private tables. Storage comparisons must count the returned leaf arrays plus
all metadata needed to decode/serve; construction-time tree arrays are not a
serving dependency.

Six tests pass: noiseless identity, independent weighted constrained least
squares, fixed-public-root behavior, deterministic/noisy feasibility, public
zero-size archive and neighboring-vector sensitivity. No utility claims are
made before the parent's frozen baseline experiment is evaluated.
