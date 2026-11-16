# Second-source metadata audit — NF-ToN-IoT-v2

Checked November 16, 2026. **Header/feature-metadata compatibility verified;
full content unacquired and unvalidated. No traffic values, oracle labels,
model fitting or query scoring were performed.**

## Official availability and provenance

The [authors' catalogue](https://staff.itee.uq.edu.au/marius/NIDS_datasets/)
links the individual [NF-ToN-IoT-v2 record](https://rdm.uq.edu.au/files/a4ad7080-ef9c-11ed-a964-b70596e96ad5).
The official API reported OPEN access and packaging ready. Its license title is
“Permitted Re-Use with Commercial Use Restriction”; cite the source for academic
research and do not infer unrestricted redistribution permission.

The publisher reports 16,940,496 flows. That is catalogue metadata, not a row
count verified by this audit. This is the individual ToN source, not merged
NF-UQ-NIDS-v2, which would include UNSW records from our first source.

| Item | Verified metadata |
| --- | --- |
| Source UUID | `a4ad7080-ef9c-11ed-a964-b70596e96ad5` |
| Archive size | 168,120,179 bytes, from an exact ranged GET response |
| Data member | `9bafce9d380588c2_MOHANAD_A4706/data/NF-ToN-IoT-v2.csv` |
| Member uncompressed size | 2,676,491,000 bytes, from the ZIP central directory |
| Header | 45 columns: 43 features plus Label/Attack |
| Required eight fields | All present by exact field name |
| Duration unit | Supplied dictionary confirms milliseconds |
| Successful audit transfer | 82,970 archive bytes, below a 1 MiB hard budget |
| Full archive SHA-256 | Not acquired; the multipart ETag is not a SHA-256 |

The successful audit used bounded ZIP ranges, parsed only the data CSV's first
line, and read the small supplied feature dictionary. A compressed prefix can
contain record bytes, but no traffic records were parsed, displayed, profiled
or retained. The feature metadata's CRC and SHA-256 were checked; the full data
member CRC and archive hash remain unverified. Temporary signed download query
parameters were never retained in output or Git. An initial HEAD request was
invalid for the GET-signed link; exact ranged GETs worked. An encoding alias
error in the metadata script was fixed and tested before the successful pass.

[Machine-readable audit](data/nf_ton_iot_v2_source_audit.json) records exact
header, feature-file identity, unsigned origin, size, fields and audit flags.
Header SHA-256 is
`be4ff8ef10528e4e7f0ea3c5b5f877842c4477e8d36067f339577e4184d50c18`.
Feature dictionary SHA-256 is
`f20e86a939f9eb53b06ace15de4cc977ed61c02e538c6465efe72b635448e939`.

## Field alignment

| Current selected field | Target V2 field | Planned interpretation |
| --- | --- | --- |
| L4_SRC_PORT / L4_DST_PORT | Same names | Integer port fields; public 0..65535 domain |
| PROTOCOL | Same name | Integer protocol ID; public 0..255 domain |
| IN_BYTES / OUT_BYTES | Same names | Keep directions separate; SUM target remains IN_BYTES |
| IN_PKTS / OUT_PKTS | Same names | Keep packet counts separate |
| FLOW_DURATION_MILLISECONDS | Same name | MEAN duration in milliseconds, not timestamps |

Select by name into the existing eight-field order, rather than assuming raw
CSV positions match it: the source places IN_PKTS between IN_BYTES and OUT_BYTES.
Discard IP addresses, attack labels and other nonselected fields from the
mechanism input. Do not silently change SUM(IN_BYTES) to bidirectional volume.
Header/dictionary compatibility does not establish numeric validity, missingness,
range compliance, clipping bias or acceptable model utility; those need a later
fixed-scope source-validation/ingest protocol.

No validated absolute event timestamp appears in this V2 header. Duration and
row order must not be described as chronological separation. Distinct sources
or record IDs do not by themselves prove independent users/flows.

## Earlier ToN work and remaining gates

The separate `codex/bilol-query-workload` branch already completed a count-only
retention study on **V1**, a different 1,379,274-line, 12-feature source archive.
That archive and its scored evaluations remain closed. This V2 source is a new
file/version for the GuardTel gate comparison, but the ToN family is not wholly
unseen by this project and related packet provenance may overlap. Do not reuse
or relabel the V1 archive as V2, rerun its finals, or claim a brand-new source
family to the entire project.

Before real-data training/scoring: acquire the full archive in ignored storage,
record its complete hash, verify member CRC and any publisher checksums, validate the fixed header and
record-count claim, then seal source identity, recordwise mapping, selection
positions and protocol. The approximately 2.68 GB member can be streamed rather
than retained as a second full CSV. No full acquisition or traffic validation
has started here.

Reference: Sarhan et al., “Towards a Standard Feature Set for Network Intrusion
Detection System Datasets,” [DOI](https://doi.org/10.1007/s11036-021-01843-0).
