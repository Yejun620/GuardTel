# Fixed serving-cost audit

November 9, 2026. This measures the unchanged development API after the final
study closed. It performs no oracle/accuracy scoring and never sends final
queries. No model, threshold, sample budget, source artifact or final result
changes in response to these measurements. Work stays on the user's branch.

Before execution, bind this protocol, measurement code, public definitions,
runtime and exact serving inventory in a new ignored plan. Preserve all earlier
artifacts. The serving bundle remains `guardtel-dev-consensus-5c10d3f5a60c77e10111`.

## Prespecified process/request schedule

Use three fresh local single-process servers, sequentially, with the existing
Python3.12 CPU environment. Each runs a copied bundle outside the original
workspace, from an empty working directory. A Python audit hook blocks the
original workspace and raw/offline-truth filenames, including final truth.
The installed dependencies and operating-system libraries remain available.
This is not an OS sandbox or a public-service deployment.

For each process, in order:

1. Time process creation through successful `/health`, with model not yet loaded.
2. Time the first approved calibration COUNT/arity1 request, including lazy model
   initialization, five4096-row batches, feature/gate execution and localhost HTTP.
3. Warm up nine calibration queries once each, excluded from warm latency stats.
   Select the first public query in each COUNT/SUM/MEAN x arity1/2/3 category,
   ordered arity then aggregate. Selection reads definitions only, never labels.
4. Run the same nine queries in that order for five cycles:45 timed warm requests
   per process,135 total. Include Answer and Abstain equally in timing; do not
   drop slow requests or select queries by their errors/decisions.
5. Time the first validation-role COUNT/arity1 request. This fills the second
   role's five-batch cache with the model already loaded. It is development only.
6. Sample a short idle period with both role caches populated, then stop the
   server. Preserve partial output if a repetition fails; do not silently retry.

All response schemas/versions and null abstentions must remain correct. Check
that repeated logical queries have identical response hashes, without storing
or comparing truth values. Do not fit or judge gate accuracy in this audit.

## Measurements and limits

- Use client wall-clock HTTP round trips. Report each process plus median and
  nearest-rank p95; for warm requests also report all nine aggregate/arity groups.
  Medians use the ordinary average of two center values for even sample sizes.
- Sample server main-process RSS and summed descendant-process RSS every20ms
  with psutil6.1.0 `memory_info().rss`, which reports bytes. Record sample counts,
  maximum gaps, process counts and phase maxima. Report observed peaks, not an
  exact kernel high-water mark, Python-heap size, private memory or system RAM
  uniquely attributable to the application. Shared pages may be double-counted
  in process-tree sums. Observer/host/environment costs are not included in RSS.
- Count every byte in the verified49-file serving directory, broken down into
  model, auxiliary CSVs, code/config/docs and manifest. Separately scan the current
  environment prefix without following symlinks: logical regular-path bytes,
  unique-inode content/allocated bytes and link counts. Hardlinks can be shared
  with conda caches outside the prefix; allocations are not exclusively owned
  deployment bytes. OS libraries and external symlink targets are outside this
  prefix accounting. Do not add these measures into one misleading storage total.
- A new process is process-cold, not a reset OS/filesystem page cache. No CPU
  affinity, thermal state, power mode or hardware isolation is controlled. Warm
  requests reuse sample caches but recompute answers/features/auxiliary support;
  the API has no result cache. This is a small sequential descriptive benchmark,
  not throughput, concurrent-load, production-SLO or statistical portability proof.
- Do not attribute all latency/RAM to consensus or claim a matched-cost comparison
  with v1; no separate baseline server is measured. Environment footprint is
  measured separately and may include development dependencies.

Keep individual request timings and logs under ignored runs. Export aggregated
statistics, per-process resource totals, figures and provenance hashes. Reporting
reads sealed measurements only. The completed96-query final and its seals must
remain byte-identical throughout.
