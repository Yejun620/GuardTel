# Completion, verification and continuation

Completed November 16, 2026 on `codex/bilol-guardtel-calibration`.
Starting commit: `24d1c7d9beb62d7a73e239c015ae9bb4d4e28ad2`.
The starting checkout was clean. No agents were delegated and no earlier final
or scored development attempt was reopened.

## Checks and evidence

- **12 new dependency-free tests passed.** They cover replace-one sensitivity,
  full support, public-domain membership, fabricated-record validation, seeded
  simulation, projection, raw-measurement intervals, conditional certificates,
  indistinguishable source-port archives, infeasible confidence regions,
  serving without truths, decision sealing and output preservation.
- **268 regression tests completed in 68.415 seconds**, with one optional
  dependency skip and no failures. Lifecycle tests use temporary fabricated
  records; their console messages do not indicate real final reruns.
- The fixed public diagnostic generated **320 simulated synopses and 4,480
  decisions** before opening the invented oracle once for 56 query truths.
  There were no prescribed noise-envelope failures, infeasible regions, missed
  truth intervals or certified serious errors. All fixtures/axes/seeds/slices
  remain in the aggregate report; no best seed was selected.
- A second run in the compatible research Python environment reproduced the
  full synthetic summary and decision artifact byte for byte. This is a
  repeatable public simulation, not a repeat of a scientific final.
- SHA-256 preservation checked **5,789 pre-existing files**. The only existing
  changes are the CI workflow and four navigation/index files. No baseline file
  disappeared; all previous source/config/protocol/result and ignored run/data
  files in the scope remained byte-identical. Other local branch refs were
  unchanged before personal-branch commits.
- Local links, JSON, source/result hashes and whitespace checks passed. Only
  invented-data outputs, source, public parameters, tests and docs are packaged.
  No raw traffic, new real oracle labels, model or temporary environment is added.

The full local synthetic artifacts are under ignored
`runs/synthetic_count_prototype_v1/`: `decisions.json`, `seal.json`, and
`summary.json`. The [public aggregate](results/summary.json) records source hashes,
parameter hash and decision SHA-256
`9bb310a575fe1cda320cd415975c4f5ddb4531a5d0e668bce70364450b3d13fb`.

Reproduction (choose a new output directory):

```bash
python3 -B -S -m unittest discover -s tests -p test_synthetic_count.py -v
python3 -B -S scripts/run_synthetic_count.py --out /tmp/guardtel-public-count-check
```

The CLI has no dataset/model input or training/scoring option for real traffic.
It always constructs the named invented archives. Existing output directories
are refused rather than overwritten. Public simulation noise seeds must never
be repurposed as private-release randomness.

## What remains

This completes **step 1: the synthetic COUNT prototype**, including a basic
in-process labels-last boundary. It does not finish the privacy implementation
review or second-dataset comparison.

1. Select/review a vetted noise implementation, finite-precision assumptions,
   randomness, and a total recordwise encoding for real input. Audit every
   retained dependency and output channel. The current sampler is synthetic-only.
2. Acquire/validate the complete NF-ToN-IoT-v2 source, including full integrity,
   numeric schema and fixed selection. Header compatibility alone is insufficient.
3. Implement the archive's own sanitized generator and summary. Finalize matched
   privacy/storage controls and cost accounting for generator alone, summary
   alone, simple plus summary, and learned plus summary.
4. Freeze fresh query definitions and success criteria before scoring, then
   execute the separately declared comparison once with decisions before labels.
5. Report every arm's useful coverage, errors and complete storage/compute/
   calibration costs, including failures and abstentions. Do not infer a private
   end-to-end guarantee from public benchmark accuracy outputs.

SUM/MEAN remain deferred until clipping, weighted-sum and denominator uncertainty
are resolved. All previous evaluations remain closed. The next bounded task is
the mechanism/retained-state review, not a real private accuracy run.
