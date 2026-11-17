# Individual NF-ToN-IoT-v2 source ingest contract

Date: November 17, 2026. Scope: public-source acquisition, integrity/schema
validation and preparation of a local research cohort. **No training, noise
release, query catalogue reservation, oracle answers or scientific scoring.**
The private-release conditions in [study 15](../15_count_mechanism_review/README.md)
remain open. Prior studies and source versions remain closed.

## Input binding before record access

The [public contract](../../../configs/evaluation/ton_v2_ingest_v1/source_contract.json)
binds the individual ToN V2 UUID, exact archive/member sizes and earlier ETag,
member CRC, exact 45-column header and the byte identity of the prior header
audit. The official OPEN dataset API supplies a fresh temporary signed GET URL;
only the unsigned origin is retained. A changed origin, size, ETag or schema
requires review rather than silently substituting another source/version.

The download uses an exclusive partial file and a bounded full response. Partial
or completed files are not overwritten. A successful download records a local
SHA-256. This is reproducible source identity and transport-integrity evidence,
not a publisher's independent SHA-256 signature. The publisher's BagIt payload
and tag SHA-1 manifests are verified separately; SHA-1 is not treated as modern
cryptographic authenticity assurance. All ZIP member CRCs are checked.

No uncompressed full CSV is written. Both passes stream from the ignored ZIP.
Names, counts and total uncompressed sizes are bounded, duplicate/unsafe/
encrypted member names are rejected, and the exact named CSV is required.

## Pass 1: whole-source validation

Hash exact uncompressed member bytes below UTF-8/BOM/newline decoding, computing
SHA-256, SHA-1, legacy MD5 and CRC. Parse strict CSV, require the exact header and
field width, and count all data records. The declared 16,940,496-row publisher
count must match before a cohort is admitted. Blank/short/long CSV records are
not silently skipped or shifted. Structural corruption stops admission and
preserves the attempt; it is not a data-cleaning filter.

Inspect every value of the eight selected query fields for missing/malformed/
nonfinite/negative/fractional/over-range values and fixed-cap changes. Keep these
diagnostics and observed ranges in ignored researcher-private files. No range,
category, cap, topology or bin is fitted from the results. Nonselected values
are not semantically validated: all 45 fields are parsed for structural width,
but IPs and attack labels are not profiled or used for selection/modeling.

## Pass 2: fixed positions and recordwise mapping

A private selection seed is generated and saved **before any source-record
access**, alongside the public contract and encoder hashes. Once pass 1 confirms
the full source count, the stored seed selects 20,000 pseudorandom data-record
positions without replacement using Python's declared version. Restore source
order by sorting positions. Selection never filters by support, labels,
encoding changes or outcomes. No sampling-amplification or independent-user
claim is made. The seed is for cohort selection, not privacy-mechanism noise.

Stream the source again and write only the eight selected fields into a local
raw-text cohort and the corresponding fixed encoded cohort. Do not retain IPs,
attack labels or unused fields in these cohort files. Verify the second pass's
member hash and count against the first pass; recheck the archive hash before
completion. Only then finalize the cohort files. Keep selected positions, seed
and cohort hashes in ignored storage.

The [study 15 encoder](../../../src/guardtel/count_privacy_contract.py) is reused
without modification: ASCII decimal strings have a fixed length limit, are
parsed exactly, floored and clipped; malformed/nonfinite/missing/negative
fields map to zero. Each selected position contributes exactly one encoded row.
Public caps are the previously declared protocol/port domains and engineering
byte/packet/duration caps. No observed maxima or exact statistics enter a
retained private serving artifact. This is still raw/encoded research input,
not a DP release.

The encoded archive can have different answers from the original raw source.
Future frozen evaluation must declare the estimand and use the matching
reference encoding. It must separately report original-versus-encoded effects,
rather than interpreting clipping as a model improvement. Validation findings
cannot be used to retune old outcomes or alter this cohort after selection.

## File and publication boundaries

Ignored `runs/nf_ton_iot_v2_ingest_v1/` contains the source ZIP, sanitized download
receipt, private pre-access selection plan and validation folder. That folder
holds start/completion records, source positions, raw/encoded eight-field
cohorts and private numeric diagnostics. Files are owner-only; failures preserve
their partial files and reason class without printing traffic or signed URLs.
Full raw CSV, model checkpoints and per-query oracle labels are never created.

The public completion export is an explicit allowlist: fixed public source
identity, full-source checksum/count/schema results and completion flags. It
excludes selection seed, selected IDs, cohort hashes and numeric diagnostics.
Full public-source hashes are research provenance, not metadata admitted into
a private serving bundle. This output is not a privacy-certified publication.

Recreating the identical cohort requires the preserved ignored private plan and
source. A new download directory with a new seed is not the same cohort. A
future experiment must bind the existing selection before training; it cannot
silently resample. Clean-checkout tests use invented ZIPs and no network access.

## Remaining scientific boundaries

Distinct ToN V2 records do not establish independent traffic, users, devices or
chronology. V2 contains duration rather than a validated absolute timestamp.
The separate retention branch already studied ToN V1; the family is not wholly
unseen to this project. No merged NF-UQ data or old scored V1 source is used.

After source admission, the next stage is development of the archive's own
sanitized generator/summary and matched comparison controls. Whole-pipeline
privacy/side-channel conditions, cost budgets, fresh queries, success criteria
and one-attempt decisions-before-labels execution all require their separate
gates. This ingest contract does not authorize or execute them.
