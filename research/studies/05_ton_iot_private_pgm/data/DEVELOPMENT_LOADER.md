# Bounded development loader

November 5, 2026. Step 1 complete: the checksum-bound ToN-IoT loader validated
and encoded **exactly 50,000 development records**, with zero drops/replacements.
No query scoring, noise mechanism, model fitting or validation/final record
parsing was performed. The comparison protocol remains a draft.

## API and command

```python
from research.nf_ton_iot import load_development
rows, provenance = load_development('research/runs/nf-ton-iot-v1-source/source.zip')
```

`rows` is an in-memory uint8 array, shape `(50000, 4)`, in the existing public
protocol/port/byte-bin/packet-bin encoding. The loader does not write prepared
rows or a synthetic cache. The caller must keep these input rows out of serving
artifacts. CLI validation prints provenance only:

```bash
../.venv/bin/python -m research.nf_ton_iot research/runs/nf-ton-iot-v1-source/source.zip --development
```

There is no public offset, split, limit or checksum-bypass argument. The only
permitted block is file-order rows `[0,50000)`. This API restriction is a guard
against accidental split access, not filesystem access control.

## Validation and boundary behavior

1. Verify the pinned archive/member SHA-256 values, publisher member SHA-1,
   exact header and physical-line count using opaque-byte source inspection.
2. Require an unambiguous CSV member and parse the exact single-line header.
3. Feed the CSV parser at most the header plus 50,000 physical data lines.
   Even an unterminated quote cannot pull a line from the next block.
4. Reject blank, short, extra-field, NUL-containing and multiline records.
   Embedded newlines are disallowed so record indices match the declared
   physical-line split. CSV parsing is strict; there is no silent skipping.
5. Validate each selected numeric field and apply the unchanged public encoding.
   Missing, negative, nonfinite or fractional quantities fail the whole block;
   protocol/port range errors also fail. Unused columns, including attack
   labels and IPs, are structurally checked but not interpreted as features.
6. Check every encoded category against its declared domain and verify archive
   identity/size/modification time did not change during loading. Return nothing
   on failure. Never fetch an extra CSV record to check end-of-file.

Whole-source hashes necessarily read bytes beyond development, as during the
earlier acquisition audit. They do not parse/encode those later records or
compute distributions/answers. The text stream can buffer bytes; the parser's
line iterator is the enforced boundary.

## Observed result and provenance

- 50,000 accepted, zero dropped, zero replaced; encoded shape `(50000,4)`.
- Public categorical domain **4 x 6 x 21 x 17 = 8,568 cells**.
- Encoded uint8 C-order SHA-256:
  `a286d620e7296cdcfaca666f2e176099555a2ec393a522b967185361ff59ced8`.
- Public encoding SHA-256:
  `f85be9250cf88a00048b2a575bd4da8a6349a62e88bce40ed3ff96661d27f0d3`.
- Source config SHA-256:
  `d6469d64161cf8f89f71bd566b3db46db048cc89f58222f30b5adeb105c0df62`.

The earlier schema note incorrectly counted 18 packet bins; the existing edge
list actually defines 17. That documentation arithmetic is corrected without
changing any encoding edge, cap or source-config byte.

Detailed loader/code/source provenance is local at
`/tmp/guardtel-development-loader-audit/development-validation.json`.
It contains hashes and shape, not row values or workload answers.

## Verification

Eight new fixture tests cover exact 50,000-line termination, quoting at the
boundary, malformed structures/units, insufficient records, schema mismatch,
source tampering before parsing, excluded-label independence, provenance and
rejection of public split/offset overrides.

**All 75 selected tests passed** in the MBI environment. The original research
runtime imports and all 47 frozen dependency checks also passed separately.
All pre-existing run files, source archives and scored evaluations are preserved.

Next is step 2: define the new workload manifest and semantic query compiler.
No new comparison has been frozen, selected or scored by this loader task.
