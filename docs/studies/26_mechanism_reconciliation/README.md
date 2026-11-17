# Mechanism proof reconciliation — review complete, vetting incomplete

November 17, 2026. Personal branch `codex/bilol-guardtel-calibration`.

**The normalization-sign discrepancy is reconciled mathematically, and the
known rounding fix is confirmed in the pinned source.** The selected component
still requires `contrib`; independent vetting and full application privacy are
not established. This step performed no new scoring, mechanism invocation or
source-record parsing. Preservation checks hash existing files as opaque bytes.

Read the [analysis and open obligations](RECONCILIATION.md),
[pinned-source/issue evidence](data/source_evidence.json),
[exact public checks](results/math_checks.json) and
[preservation audit](results/verification.json). See also the
[verification notes](verification.md).

| Question | Answer |
| --- | --- |
| Is the printed negative factor a valid PMF? | No. Its scalar masses are negative and sum to minus one. |
| What is the correct factor? | For q=exp(-1/s), `(1-q)/(1+q)`. It agrees with signed geometric sampling after rejecting one zero sign. |
| Does that correction change the intended privacy bound? | No. The corrected positive masses yield epsilon=Delta/s by the usual L1 likelihood-ratio argument. |
| How many pinned places contain the sign error? | Three: distribution comment, sampler comment and privacy-map proof. Local errata are recorded; upstream files were not changed. |
| Was the closed rounding issue's fix included? | Yes in source: the pin is 18 commits after the identified fix and contains the dependency upgrade. Exact wheel build provenance is still unverified. |
| Is the component fully vetted now? | No. The pinned constructor and its proof chain retain `contrib`; this local audit does not complete upstream or independent vetting. |

The review checked 19 pinned source files and rechecked 12 prior source hashes.
The [dependency-free checker](verify_math.py) uses exact rational arithmetic for
public examples, including endpoint tail mass after saturation. It makes zero
noise calls and computes zero query scores. Its finite checks support the written
general argument; they are not a native sampler audit or statistical experiment.

```bash
python3 -B -S docs/studies/26_mechanism_reconciliation/verify_math.py
```

Studies 24–25 and all earlier finals remain closed and byte-identical. This is
a separate follow-up; dated statements in their frozen review/setup records are
not rewritten. The positive utility result in study 25 remains invented-data
evidence against the original adaptive rule, with the same scientific limits.

Next: define the trusted ingest/serving boundary and complete retained-state,
dependency, failure-channel and release accounting. Record vetting/build items
as unresolved conditions instead of treating this mathematical correction as
private deployment approval. No new real-data evaluation starts in this step.
