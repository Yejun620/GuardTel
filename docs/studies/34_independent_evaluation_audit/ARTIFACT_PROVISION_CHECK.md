# Are the verification artifacts already provided?

Checked December 8, 2026 against the live GitHub head of
`yejun/team-integration-2026-11-21`:
`34e1f7eed5288f85a579a7f32fcf623724812696`.

**Partly. The branch provides extensive public evidence, but not the original
per-query verification packet for the fresh CPU-reference workload.**

| Item | Provided? | Evidence / qualification |
|---|---|---|
| Frozen protocols, questions and implementation | Yes | Registered configuration and public query JSON files. |
| Aggregate coverage/error results and manuscript evidence | Yes | Published result manifests and aggregate tables; already audited. |
| Calibration diagnostics and selected cutoffs | Yes, partial | `analysis/03_gate_diagnosis.json` includes chosen cutoffs, counts and rejection summaries; Draft5 evidence includes fresh calibration diagnostics. These are not the exact frozen rule files with query-ID/hash linkage and all attempts. |
| Original resource-measurement source | **Yes** | The renamed `paper/results/resource_measurement_v2_results.json` exactly matches SHA256 `b41c620faeb17f2c2ffeb0ffc85319e74cf649cc1a34dcd30c66df7d85b23937`. The earlier unresolved classification was an audit lookup-order mistake. |
| Saved prediction arrays for fresh `cpu_new100k` / `cpu_ton100k` | No matching payload found | Required arrays contain points/status/sources/methods/seeds. No tracked or packaged NPZ candidate had that complete schema. |
| Matching original prediction-seal JSON files | No matching file found | Aggregate `decision_seal_sha256` fields refer to seals; they are not the seal files or the underlying arrays. |
| Saved per-query offline truth for the fresh workload | No matching file found | No label map with the fresh question IDs and point/support values was found. Older development truth examples are a different workload. |
| Full frozen fresh calibration files | No matching file found | No full record tied to the fresh query hash was found; the four exact source hashes remain unresolved. |
| Fresh per-query synopsis-feature records | No matching file found | No matching full-workload feature document was found. Aggregate interval-check counts are not those per-query records. |

## Search coverage

* Live branch head rechecked through GitHub; it has not advanced from the pinned
  target.
* All 1,470 tracked files were inventoried. The 748 tracked JSON files were
  checked for exact hashes and relevant full-artifact structures.
* All 16 distinct tracked ZIP/TAR package blobs were inspected, including
  Overleaf, research-support and portable-serving packages. JSON members were
  checked by content/hash; NPZ member names were inspected without loading
  arrays or unpickling models.
* All eleven previously unresolved exact source hashes were searched. One
  renamed public resource file matched, leaving **ten unresolved**.
* GitHub currently lists zero releases and zero Actions artifacts; no separate
  download was located there. This does not inspect unpublished machines,
  private storage or expired/deleted artifacts.

The [machine-readable search record](results/provided_artifact_check.json)
contains package inventories, query identity and exact-hash matches. The
corrected [portfolio audit v3](results/portfolio_audit_v3.json) indexes all
pinned public JSON before resolving source hashes; it resolves **161/171**
paper source hashes. Experimental metrics are unchanged.

## Why public reports do not include the packet

The pinned `scripts/paper_cpu_extension_publish.py` exports completed aggregate
analysis and evaluation summaries. Its `export` helper rejects per-question
scored data, and its manifest scope explicitly excludes raw records, weights,
banks and per-question scored outputs. It does not export the serving arrays,
offline-label directories or full calibration rule files. The root `.gitignore`
also ignores `runs/`.

This is an explicit publication boundary, not evidence that Yejun never created
the files. A completion report or a filename/hash reference cannot substitute
for the original bytes when independently recomputing individual scores.
Request a separate copy of the existing packet identified in
[ARTIFACT_REQUIREMENTS.md](ARTIFACT_REQUIREMENTS.md); regeneration is unnecessary.
