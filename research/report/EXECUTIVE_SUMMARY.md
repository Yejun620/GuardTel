# Executive summary: conditional telemetry retention

**Updated November 5,2026 · Bilol's research branch**

**Current result.** Step6 is complete for the count-only NF-ToN-IoT study under
an explicitly authorized recovery amendment. Each phase has220 terminal jobs:
200 successful and20 cap-infeasible. The fixed validation choices remained
eligible on final; there was no final reselection.

| Fixed validation choice | Selected caps | Final MAE, epsilon1 | Final MAE, epsilon2 |
| --- | --- | ---: | ---: |
| Corrected flat synopsis | 16/32/64KiB | 8.8901 | 4.7849 |
| Marginal Private-PGM | 128KiB | 7.1845 | 3.8332 |

Marginal PGM used about71.2KiB, versus5.5–5.7KiB for flat. It uses a different
measurement strategy, so the difference does not isolate inference alone.
The shared-full-grid PGM control scored9.0727 /4.9587. No tested generator or
hybrid beat flat on this frozen final grid. This is a fixed small categorical
adaptation and empirical tradeoff, not full PrvTel reproduction or new algorithm.

The initial final controller stopped after158 jobs. The user later explicitly
requested “restart it - finish it as needed.” A separate sealed amendment
reused all158 terminal outputs unchanged and executed only62 previously absent
jobs; no started job reran. The combined220-job final has its own recovery seal.
Original continuous elapsed/parent timings are unavailable, and this disclosed
post-interruption recovery is not an uninterrupted original attempt or new
untouched final. Read the [final results](../COUNT_RECOVERY_RESULTS.md) and
[recovery protocol](../COUNT_RECOVERY_PROTOCOL.md). Earlier interruption and
reporting-only closeouts remain history. Pinned MBI was actually used; AIM
remains unexecuted. No certified end-to-end DP or broad SOTA claim follows.

**Earlier CIDDS findings.** The remainder describes the completed November4
COUNT/SUM studies. They use different data blocks/estimands and are kept
separate from the new recovered count study and the team GuardTel gate.

**What we learned.** The original generator-plus-summary hybrid did not beat
simpler retained representations. Its apparent count improvements came with
worse byte sums, and its final routing reduced to generator-only at the smaller
cap or summary-only at the larger cap. There is no established hybrid win.

**What worked.** Standard consistency-aware postprocessing is effective in this
telemetry setting. Enforcing public N and each byte cell's feasible sum bounds
cut count MAE from313.76 to19.36 and byte-sum MAE from84.88MB to0.627MB on a
fresh archive block. Both private methods used the same noisy release; this
step measured no additional original records. Large gains against weak clamping
are useful evidence, but not algorithmic novelty.

**What did not work.** Splitting the privacy budget among public-workload-weighted
triple marginals did not beat the corrected full4D baseline. Our fixed heuristics
are not AIM or an optimized matrix mechanism. Their failure cannot refute the
broader workload-aware privacy literature.

**Stronger comparison added.** A Hay-inspired hierarchical count strategy, with
explicit privacy accounting and separately budgeted byte sums, was implemented
and tested on another unused50k-row block. Corrected flat summaries achieved
18.11 count MAE and0.483MB sum MAE versus76.09 and1.270MB for the hierarchy. The
hierarchy was smaller:5.5–6.1KB versus7.4–7.9KB. Both fit16KiB. A compressed exact
reduced table used86.8KB with zero error but is explicitly non-private.

**Novelty assessment.** The primary-source review confirms that constrained
histogram inference, simplex projection, workload-aware measurements and hybrid
learned AQP all predate this project. Our strongest current contribution is a
reproducible telemetry case study with error attribution, full retained-state
accounting and negative/mixed results. A new DP algorithm or publication-level
novelty has not been established. The hierarchical implementation is an adapted
published-family comparator, not a complete state-of-the-art evaluation suite.

**Evidence boundaries.** Results use one partly emulated CIDDS external-server
dataset, public field grouping/clipping, record-disjoint blocks with potentially
overlapping timestamps, and three or five predetermined seeds. The experiments
use seeded research randomness and do not establish deployable end-to-end DP.
All reported test blocks have now been scored; new tuning needs a new protocol.
GuardTel's Answer/Abstain gate and its evaluation are separate.

**Immediate decision.** Present an empirical case study with the negative/mixed
findings and the disclosed recovery limitation. The earlier clean-checkout
software audit and the latest research-only review package are documented in
[reproducibility](../docs/reproducibility/REPRODUCIBILITY.md) and [packaging](../docs/reproducibility/PACKAGING.md).
They do not establish full real-result regeneration or certified end-to-end DP.
No state-of-the-art claim or fresh independent evaluation claim is justified.

[Consolidated report](REPORT.md) · [Literature review](../literature/WORKLOAD_PRIOR_ART.md)
· [Baseline results](../studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md)
