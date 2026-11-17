# Specification verification

November 17, 2026. [Machine record](results/verification.json).

This stage produced a specification, a public parameter plan and a deterministic
arithmetic checker. It did **not** build or run the proposed invented-data
prototype, invoke any sampler, construct candidate state, parse archive records,
train/refit models, produce query predictions or open reference labels.

## Checks completed

- The public checker validates stage guards, target caps/units, grid size,
  native-integer representation, equal-total candidate ledgers, shared hybrid
  accounting, confidence allocations and prototype hurdle denominators.
  Six deliberate invalid-plan variants were refused: enabling real access,
  changing tolerance, overspending the ledger, accepting all-abstention, changing
  a target cap and expanding a resource cap.
- Public grid, singleton ports, encoding identifier and caps match the existing
  encoding definition. That code and all scientific COUNT source remain unchanged.
- The [arithmetic JSON](results/public_arithmetic.json) reproduces byte for byte
  from the command below. Ten sufficient-support values were checked with exact
  rational arithmetic: each stated integer support satisfies the planning bound
  and one fewer does not. This does not test a serving certificate or a sampler.
- m=19, per-vector failure bound17/1024, per-summary bound51/1024 and the wider
  two-summary union bound51/512 were checked exactly. Native sum radii and
  signed-i64 true-aggregate limits were verified independently of data.
- Preservation hashes cover **6,058 existing files**. Only CI and four editable
  navigation/index files changed; no baseline file disappeared. This scope
  includes existing tracked scientific artifacts and preserved local cohorts,
  candidate vectors, COUNT decisions/labels/seals and permanent markers.
  Integrity checks hash preserved file bytes without parsing records or using
  their values to set the plan; private input identities are not published.
  All study19 frozen files/source still match their freeze map. Local branch
  refs were unchanged before the specification commit.
- No existing scientific config, scored catalogue, result, frozen protocol,
  source or original submission was edited. New files are confined to the
  new topic/config and public checker; no real-data runner was added.

Reproduce public arithmetic safely, without third-party packages:

```bash
python3 -B -S scripts/check_sum_mean_spec.py
```

Its only input file is the fixed public plan. It prints JSON to stdout and has
no source-data path, noise/seed option, subprocess call or output-file writer.
CI runs this same check. No full accuracy suite or real study needs rerunning
to verify this specification; the completed COUNT attempt remains spent.

## Next boundary

Step1 is complete. Step2 is to implement and separately freeze the invented-data
prototype before simulation, including exact interval/certificate tests and
all predefined cases/seeds. No feasibility-coverage pass, weighted-sum library
review, deployment approval or new real-data success is claimed here.
