# NF-ToN-IoT source acquisition and schema audit

November 5, 2026. **Acquired and checksum-verified; no real-data query scoring,
traffic profiling or model fitting performed.** Subsequent step 1 validated and
encoded only the development block; see [DEVELOPMENT_LOADER.md](DEVELOPMENT_LOADER.md).

## Provenance

- Official catalog: https://www.cyber.uq.edu.au/project/machine-learning-based-nids-datasets
- Individual V1-linked source: https://rdm.uq.edu.au/files/2ad93cd0-ef9c-11ed-827d-e762de186848
- Public metadata endpoint used by that page:
  https://api.rdm.uq.edu.au/datasets/2ad93cd0-ef9c-11ed-827d-e762de186848/download
- The endpoint indicated OPEN access and returned a download URL. Its temporary
  signed query parameters are not versioned. Renew the URL through that endpoint
  for another acquisition; do not rely on a copied expired signature.
- Archive object (unsigned identity, not necessarily a direct download link):
  `uq-rdm-datasets.s3.ap-southeast-2.amazonaws.com/A4706_MOHANAD/7ca78ae35fa4961a_MOHANAD_A4706.zip`.
- Local ignored archive: `research/runs/nf-ton-iot-v1-source/source.zip`.
- Catalog terms allow academic research with citation; this is not treated as
  permission to redistribute the source archive through Git. Cite Sarhan et al.,
  “NetFlow Datasets for Machine Learning-Based Network Intrusion Detection
  Systems,” DOI https://doi.org/10.1007/978-3-030-72802-1_9.

Archive: **8,676,145 bytes**, SHA-256
`8f580f3ab7e6d6d6b6b297a8d30f4da15c0b96e15e647da8554574e56a2330be`.

Data member: `7ca78ae35fa4961a_MOHANAD_A4706/data/NF-ToN-IoT.csv`,
97,593,229 uncompressed bytes, SHA-256
`43363378f620cfe38fda7c40cd5ef06b14e99715798a982b175d4b197f040567`.
Its publisher BagIt SHA-1 `ee8ee11c7e08bee0fb3d8d196d5c5fd2520a44d2`
was verified, as was the separate feature-description CSV's manifest checksum.

The data has **1,379,274 physical data lines**. This is a newline count after
the header, not a claim that every CSV record has been parsed and validated.
Only the header, feature-description metadata, hashes and physical-line count
were inspected. No sample row values, class proportions or query answers were
read into the modeling/evaluation pipeline.

## Actual schema, including a catalog discrepancy

The catalog's V1 introduction says eight basic features. The actual individual
archive's header and supplied feature-description CSV agree on **12 feature
columns plus `Label` and `Attack`**. Bind to the actual checksum/header rather
than silently assuming the eight-feature summary or substituting V2.

```text
IPV4_SRC_ADDR, L4_SRC_PORT, IPV4_DST_ADDR, L4_DST_PORT, PROTOCOL,
L7_PROTO, IN_BYTES, OUT_BYTES, IN_PKTS, OUT_PKTS, TCP_FLAGS,
FLOW_DURATION_MILLISECONDS, Label, Attack
```

There is no timestamp column. Flow duration is not a timestamp. Retain the
draft's file-order record-index split, with no chronological or independent-
traffic claim. This is the individual ToN-IoT source, not the merged UQ source
that also contains UNSW records; the team NF-UNSW final suite remains separate.

## Draft public encoding

[nf_ton_iot_source_config.json](../../../nf_ton_iot_source_config.json) binds source
identity/header and specifies a **draft**, data-independent encoding:

- Protocol numbers 6/17/1 map to TCP/UDP/ICMP; other valid protocol bytes to OTHER.
- Destination ports 0/22/53/80/443 have explicit categories; other valid ports
  map to OTHER. No source-IP, destination-IP or attack-label features.
- Volume means `IN_BYTES + OUT_BYTES` and `IN_PKTS + OUT_PKTS`, using exact
  nonnegative integers, then clipping each total once at 1,048,576 and 65,536.
  These semantics differ from CIDDS's single Bytes/Packets columns.
- Half-open public powers-of-two bins, with explicit cap-inclusive last cells:
  21 byte bins and 17 packet bins. Domain size 4*6*21*17 = 8,568 cells.
- Invalid/missing/nonintegral units reject the input block; no silent row
  dropping, data-derived bounds or adaptive category selection.

The first 50,000 development records now pass this encoding without changes,
row dropping or replacement. No later record block was parsed. Any schema/encoding change must precede
protocol freeze and be documented; no final-set-driven encoding adjustment.

## Recheck locally

```bash
../.venv/bin/python -m research.nf_ton_iot research/runs/nf-ton-iot-v1-source/source.zip
```

The standard-library inspection command verifies the whole archive and member
checksums, exact header and physical-line count. It exposes no query-scoring
option. Acquisition and inspection sidecars stay beside the ignored archive.
