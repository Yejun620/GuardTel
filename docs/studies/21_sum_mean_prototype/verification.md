# Prototype verification

November 17, 2026. [Machine audit](results/verification.json).

## Freeze and completed execution

- Freeze commit: `b75dd9d562fb3cac4618709813f84d26b32681ed`, on the personal
  branch. Code, case/query definitions, inherited criteria, exact soundness
  evidence and runtime were committed and pushed before the first seeded
  simulation. [Freeze CI passed](https://github.com/Yejun620/GuardTel/actions/runs/44030121506).
- One permanent attempt completed. It simulated400 distinct state/seed/axis
  combinations from public invented factories. All92 case descriptors and186
  queries were included in each of ten batches. Paired shapes and other exact
  duplicate statistics shared noise; they are not independent replications.
- Ten fresh `-B -S` workers received noisy vectors and public query/parameter
  inputs. Opaque batch paths and serialized inputs omit simulation seeds,
  exact vectors, n/theta/shape fields and labels. Public recipes remain
  reconstructible in principle; this is trusted-code isolation, not cryptographic
  blindness or an OS sandbox.
- Complete query IDs, source/input provenance, replayed policies, adaptive
  containment, paired-shape equality and worker memory caps passed before the
  decision seal. All ten batches were sealed before one invented reference
  batch. Completion/decision/input hashes and local seal-before-label chronology
  passed after completion. No simulation, prediction or truth was rerun for
  reporting.
- The public [aggregate](results/summary.json) is byte-identical to the stored
  completion. Its digest and the frozen artifact checks are in the machine
  audit. No source, protocol, case, seed, criterion or scored result was changed
  after this simulation.

## Software checks

- Latest focused suite: **14 tests passed in1.380 seconds**. It includes all
  tiny record states at sizes0,1,2; all public memberships and partial-cell
  qualifying subsets;77 adversarial endpoint/zero noise patterns; exact
  definedness/interval/certificate checks; weighted sensitivity; clipping;
  sub-unit rational arithmetic; spent-attempt/tamper guards; and a fresh worker
  on manually constructed invented inputs.
- The independent truth enumeration covers43 histograms,3,311 bounded-noise
  regions and206,052 decision/truth checks, with zero false certificates or
  missed feasible truths. This exhausts only the stated tiny domain/noise set.
- A broader regression run during implementation passed **324 tests in66.269
  seconds, one optional skip**. The final focused run includes two subsequently
  added guard/sensitivity checks. CI on the exact freeze commit also passed;
  neither the regression suite nor CI invokes the seeded prototype experiment.
- The400 actual simulated states had zero outside-envelope events. Every
  reported stratum had zero interval misses or serious errors. These observations
  do not validate the float simulator's distribution, prove DP or guarantee
  performance on future data. Numerical error remains substantial and is
  reported on matched query sets as well as each policy's answered set.

Safe repeatable software check:

```bash
python3 -B -S -m unittest discover -s tests -p test_sum_mean_prototype.py -v
```

## Preservation and packaging

- Preservation hashes cover **6,065 files existing before prototype work**.
  Only CI and four editable navigation/index files changed. No baseline file
  disappeared. Existing scientific source, configs, scored protocols/results,
  ToN cohort/encoding, candidate vectors, labels, decisions and spent markers
  remain byte-identical. Integrity-only hashing does not parse real records or
  use their values to choose settings; private input identities are not published.
- Newly frozen prototype sources and definitions remain identical to their
  committed bytes. Other local branch refs remain unchanged; no main/team merge
  or original API/submission change is involved.
- Experimental inputs, decisions, invented reference labels, runtime logs,
  completion seals and permanent attempt marker remain in ignored `runs/`.
  Git contains code/tests, public recipes/definitions, protocol, aggregates and
  reading guides. No real-data runner, private sampler or new model was added.
- All component cost caps passed. Maximum per-archive component closure is
  281,717 bytes; known staged disk29,992,142 bytes; full-batch worker peak
  RSS60,850,176 bytes. The entire multi-archive experiment's input files use
  94,731,416 bytes. Component closure is not a production system/deployment image;
  unmeasured OS/shared libraries remain unresolved.

The completed simulation is closed. Do not delete its marker, change its frozen
files, rerun seeds or weaken the failed split-SUM threshold. The next point-
selection diagnostic requires its own prospective definitions/code/seed freeze.
