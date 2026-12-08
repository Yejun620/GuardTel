# Published-portfolio audit extension

December 8, 2026. This extends the retrospective audit at pinned commit
`34e1f7eed5288f85a579a7f32fcf623724812696`. It does not alter the initial
CIC audit or create a prospective experiment.

Scope: the three published aggregate manifests for the December 5 paper,
December 5 submission portfolio and December 6 CPU extension; the 18-cohort
CPU protocol; local/remote GPU job registrations and completion records;
Draft5's evidence, claim ledger, plot values and selected TeX tables; and the
published reference resource measurements. All inputs are pinned Git blobs.

Independent checks:

1. SHA256 verification for every manifest-listed published file. Treat missing
   files and mismatched hashes as findings, not successful checks.
2. Recursively identify complete modern/legacy aggregate metric records.
   Recompute ratios with each schema's explicit denominators. Defined and
   empty counts need not partition requests: COUNT/SUM on an empty subset are
   defined. Do not treat numbers on undefined queries as valid numerical
   answers. Record recognized row counts and skipped schema classes explicitly.
3. Check aligned/fresh query IDs, declared splits and parent/group/signature
   separation. Verify all registered cohort × workload × base result files,
   seed counts, primary-generator identity and archive scope where exposed.
4. Cross-check paper evidence against the corresponding exported metric rows;
   resolve every ledger JSON pointer, recompute its rendered value and compare
   plot values. Check numerical placement in selected main and supplement
   tables, rather than just searching for a number somewhere in the text.
5. Recompute reported resource medians and byte units from saved repeat
   measurements. Preserve the distinction between retained-data costs and
   complete deployment costs, and between old reference timings and untimed
   newer representations.
6. Check registered versus completed GPU job sets, profile/full-fit counts,
   shared encoded-input hashes across environments, and the limits of
   checkpoint-trajectory and shared-control comparisons. Do not infer actual
   execution/timing correctness solely from metadata.

No teammate evaluator, training routine, model bank, original record, oracle or
private per-query label is executed or opened. No new scoring, tuning or
promotion occurs. Saved aggregate arithmetic may be rechecked. Passing these
checks supports internal consistency of available public evidence, not full
per-query correctness, absence of leakage, historical freeze timing, statistical
independence, formal risk control, DP, or a matched-budget SOTA claim.

Earlier audit outputs remain unchanged. Any discrepancy will be reported with
its source and scope. Editorial recommendations belong in the audit report;
the pinned teammate manuscript/results are not overwritten.
