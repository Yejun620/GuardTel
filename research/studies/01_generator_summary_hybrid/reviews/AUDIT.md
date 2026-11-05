# Initial reproduction audit — 2026-10-28

Official repository cloned into the initially empty workspace.
Commit: 87750339670b63a9568036fdc607df623b47bf71.
No AGENTS.md was found in the workspace tree. Upstream source is unchanged.

## Local hardware
Apple M2 Pro, 10 CPU cores, 16 GPU cores, 16 GB unified memory; macOS arm64.
System Python 3.13.1 and uv are available. No nvidia-smi executable.
PyTorch/MPS runtime compatibility has not yet been tested. Remote GPU server
access is not established; these observations apply only to this Mac.

## Reproduction gaps established by source inspection
- README refers to experiments/, but scripts/configurations are in examples/.
- Example paths are placeholders; no flow dataset is included in this checkout.
- prvtel.yml includes Linux and CUDA dependencies and cannot be used unchanged
  as the native macOS environment specification.
- scripts/privbayes/DataSynthesizer imports DataSynthesizer.lib, but that
  directory is absent. The repository's ignore pattern lib/ may be relevant;
  the reason for its omission is not established. Installing the external
  package alone may still be shadowed by this local package.
- privbayes_noise.py defaults ip_cols to None but iterates it. The wrapper
  needs an explicit no-IP case for a reduced field subset.
- The current distributed training path computes world_size from CUDA device
  count and accesses results[0]. With no CUDA devices this has no CPU fallback.
- Inference likewise derives a potentially zero world_size; the single-file
  route still calls torch.cuda.set_device. A CPU/MPS pilot requires adaptation.

## Retained state and privacy findings
Model save methods serialize the full state_dict. generate.py also requires
preprocessor state and model initialization parameters. Preprocessor metadata
includes row count, column order and partition information. Count all artifacts
required for serving, including any external port embeddings or inverse lookup
state. No claim that weights alone suffice is justified. This is an initial
trace, not a completed retention dependency audit.

The PrivBayes wrapper derives categorical status from raw unique counts.
AbstractAttribute can derive numeric bounds and categorical domains from raw
values and writes bins into the description. Public domains, bounds and
selection must be specified and audited before claiming end-to-end DP.

## Work completed and validation
Added dependency-free research/evaluator.py for scaled counts and bounded byte
sums, equality and half-open range predicates. Exact oracle and synthetic sample
use the same implementation; synthetic estimates scale by archive_rows / M.
Four unittest checks pass: scaling/clipping, zero results/range boundaries,
sample-size invariance and invalid input. These are correctness checks using
fixtures, not telemetry accuracy experiments.

## Next execution steps
1. Establish a small accessible flow dataset and document schema/units/access.
2. Resolve missing PrivBayes library and create a minimal native environment.
3. Adapt a single-device training/generation runner, documenting deviations.
4. Run one archive through private release, model training and generation;
   freeze configuration, record runtimes, manifests and stage-query results.
5. Add representation baselines and measured byte budgets before hybrids.

No training, private release or real-data accuracy experiment has completed.
No dataset access or privacy guarantee has yet been validated. The later
histogram allocation experiments remain pending stage attribution.

## Update after first pilot
The original status above is historical. A baseline-variant CPU pilot has now
completed; see PILOT_RESULTS.md and README.md for results and deviations. The
PyPI DataSynthesizer dependency imports; the partial upstream copy remains
unchanged. The official CIDDS archive was downloaded and adapted. Full PrvTel
reproduction and the hybrid allocation study remain incomplete.

## PrivBayes/correlation reproduction update
The local DataSynthesizer package now extends its search path to resolve lib/
from pinned DataSynthesizer 0.1.13. A 50k-row VAE_corr CPU run completed and
passed artifact/evaluator checks. See REPRODUCTION.md. This supersedes the
missing-library execution blocker, but not the documented privacy concerns.
