# PrivBayes and correlation-aware CPU reproduction

Completed 2026-10-28 against upstream commit
87750339670b63a9568036fdc607df623b47bf71.

## What now runs
The repository's DataDescriber and DataGenerator use the missing lib subpackage
from installed DataSynthesizer==0.1.13 through pkgutil.extend_path. The adapter
checks package version and verifies the describer's local origin. No replacement
PrivBayes algorithm is silently substituted. The installed describer differs
from the repository version only in default histogram_bins (20 versus 100);
this runner uses the repository's 100 bins explicitly.

The CPU runner trains the unmodified prvtel.models.VAE_corr.VAE on one sampled
PrivBayes intermediate table. It uses two categorical fields (protocol and
public destination-port groups) and two continuous fields (bytes, packets), so
the continuous covariance loss has a meaningful off-diagonal term. Training
uses the upstream mean-reduced loss without an extra batch-size division.

## Reproduce
From the project root, using the existing locked environment and CIDDS archive:

```
.venv/bin/python -m research.reproduce --zip data/raw/CIDDS-001.zip --out research/runs/privbayes-corr-new --rows 50000 --epochs 20 --seed 7
.venv/bin/python -m research.summarize research/runs/privbayes-corr-new
.venv/bin/python -m research.verify_archive research/runs/privbayes-corr-new/retained
.venv/bin/python -m research.validate_reproduction research/runs/privbayes-corr-new
.venv/bin/python -m unittest discover -s tests -v
```

Do not reuse an existing output directory. Original reduced records are stored
under offline/, separate from retained/. This directory separation is not an
access-control guarantee. Fixed seeds and oracle results are research-only.

## Configuration and measured run
Run directory: research/runs/privbayes-corr-7.
50,000 flows from CIDDS-001/traffic/ExternalServer/CIDDS-001-external-week1.csv;
same source hash as the earlier pilot. The source is partly emulated; this first
contiguous subset is not representative of all traffic.

PrivBayes: k=1, epsilon argument=2, 100 uniform bins per numerical field.
Public protocol domain: TCP, UDP, ICMP, OTHER. Public ports: 0,22,53,80,443,OTHER.
Bytes clipped to [0,1048576], packets to [0,65536]. Explicit integer types,
categorical flags and candidate-key=false for every field. Archive row count
is assumed public and fixed at 50,000; intended adjacency is replace-one flow.

VAE: hidden=32, latent=4, lr=0.0005, beta=0.01, batch=512, 20 epochs, CPU.
One-hot categoricals; log1p(value)/log1p(cap) for continuous fields. Generated
continuous values are clipped to those normalized bounds before inverse mapping.
100,000-row direct PrivBayes and VAE draws, plus five 5,000-row VAE serving draws.
All 24 queries are development diagnostics. No held-out scoring or tuning.

Measured construction/sampling stage 9.20 s; training 7.46 s; total in-run
17.41 s excluding imports. Parent-process peak RSS 434,061,312 bytes; this does
not include aggregate memory of the PrivBayes multiprocessing workers.

| Retained representation | Bytes including metadata | Median count absolute error | p95 count absolute error |
|---|---:|---:|---:|
| Direct PrivBayes (100k evaluation draw) | 199,502 | 5.0 | 131.35 |
| Compressed intermediate table | 259,057 | 5.5 | 189.95 |
| Correlation VAE (100k evaluation draw) | 72,474 | 26.25 | 519.70 |

The directories contain alternative representations, not one combined serving
archive. Generator accounting includes full model state and decoding metadata;
it does not require the intermediate table or PrivBayes JSON. Summaries and
per-query results are in summary.json and results.json. These are not matched
byte-budget comparisons, and differ from the first pilot's architecture and
input fields, so they cannot isolate a causal improvement over that pilot.

## Early diagnostic finding
TCP/port-80 oracle byte sum is 414,520; direct PrivBayes large-sample estimate is
101,413,208; VAE estimate is 16,146,689. Large distortion exists before neural
training. Uniform byte bins span about 10,486 bytes, so uniform within-bin
sampling can badly distort small flows. Noise, BN approximation and sampling
also contribute; a no-noise control and exact BN expectations are needed to
attribute this finding. Lower VAE sum error here may reflect cancellation.

## Privacy audit: no end-to-end epsilon=2 claim
- Explicit domains/types/clipping avoid raw-driven preprocessing choices in
  this runner, but do not repair all internal DataSynthesizer behavior.
- Correlated mode first creates noisy independent marginals using epsilon,
  then learns the BN at epsilon/2 and creates conditionals at epsilon/2.
  Exported marginals and their fallback use mean the epsilon argument cannot
  simply be treated as the total budget. A naive composition would already
  count 2+1+1=4, even before auditing each component's assumptions.
- The external lib derives conditional support from observed encoded maxima
  and chooses a sensitivity branch from observed binary status. Public domains
  supplied to the describer do not eliminate these internal dependencies.
- JSON includes raw num_tuples and missing rates. This run's count is explicitly
  public and input has no missing entries; general inputs need treatment.
- Seeded research randomness and released oracle results are not a private
  release. A secure production mechanism and formal accounting are pending.

## Model limitations preserved for faithful inspection
Categorical correlation penalty constructs predictions with argmax and one-hot,
so that penalty has no gradient through the predictions. Cross entropy still
trains categorical outputs. Continuous covariance loss is differentiable.
Generation computes a Cholesky factor but returns means without adding the
correlated noise. The covariance head is regularized, not used to sample the
intended full conditional distribution. These are source findings, not fixes.

## Scope and remaining deviations
This is a successful reduced PrvTel-family reproduction, not reproduction of
the paper's reported results: CIDDS adaptation, public grouped ports, compact
network, log scaling instead of GMM, no port2vec embeddings, single CPU runner,
and final-epoch saving rather than the distributed best-checkpoint procedure.
The original distributed CUDA entry points remain unchanged.

Validation passed: retained-only reload/generation; domains and clipping;
24 independent evaluator checks against the saved intermediate table; file
sizes and finite training losses; four evaluator unit tests.

Next: isolate binning/BN/noise distortion before model changes; establish exact
BN query expectations and richer held-out query templates. Resolve privacy
accounting/support issues before claiming a valid privacy-matched comparison.

## Follow-up
The exact-expectation and no-noise attribution controls are now complete for
this workload/seed. See ATTRIBUTION.md. They identify substantial uniform-bin
reconstruction and noisy-table distortion before training; further seeds and
representation remedies remain pending.
