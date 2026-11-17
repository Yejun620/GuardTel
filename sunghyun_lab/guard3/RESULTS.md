# GuardTel-3 results (test pile, graded once on 2026-11-16)

Rules: `RULES.md` (incl. Revisions 1–2, made before grading). Model: native_nonprivate_seed42_v1
(non-private). Archive: 20k pilot (= training data). 425 own questions (108 templates); practice 214 /
test 211 split by template. The team's sealed final suite was never read.

## Frozen settings (chosen on the practice pile)
- Spread-only and 2-way: threshold 0.157 on `spread` (λ = 0 was best; anchor_gap did not help on practice).
- 3-way: λ = 0, threshold 0.143; SUMMARY when risky and the question fits the summary table.
- Summary table: 1,200 boxes, ε = 1 (0.5 count + 0.5 byte sum), 38 KB.

## Test pile (211 questions)

| Policy | Shown | Serious among shown | Phantom (0 → >0) | Missed (≥10 → 0) | Stable-bias errors avoided* |
|---|---|---|---|---|---|
| Answer all | 91.0% | 38.0% | 7 | 9 | 0 / 59 |
| Spread only (2-way, like the team's best single signal) | 76.3% | 28.6% | 3 | 9 | 13 / 59 |
| Summary only (DP table baseline) | 8.1% | 23.5% | 1 | 1 | (abstains on 92%) |
| 2-way with anchor | = spread only (λ = 0) | | | | |
| **3-way GuardTel-3** | **75.8%** | **26.9%** | **2** | 9 | **17 / 59** |

*Stable-bias error = the model's answer is seriously wrong while its batches agree (spread ≤ 0.25).
Avoided = abstained, or replaced by a correct summary answer. "Summary only" avoids them mainly by
abstaining on almost everything, so that column is not comparable for it.

SUMMARY was used 4 times on the test pile (2 of them still seriously wrong).

## What this tells us
1. **The checker works.** Hiding the riskiest answers cuts serious errors from 38.0% to 28.6% while still
   answering ~3 in 4 questions. Batch spread in tolerance units is the strongest sign (practice AUROC 0.87),
   in line with the team's signal study.
2. **The summary route helps a little, not a lot.** 3-way vs 2-way: 28.6% → 26.9% serious, phantoms 3 → 2,
   stable-bias errors avoided 13 → 17, at about the same coverage. The gain is small because only ~9% of
   questions fit the table's boxes.
3. **The summary itself is fairly accurate where it fits** (practice: 16/21 correct after the noise fix),
   so the bottleneck is coverage of the table, not its noise.
4. **anchor_gap (model vs summary on a relaxed question) is weak** (practice AUROC 0.59). Questions relaxed
   to one condition are too far from the original question to judge it.
5. **"Missed" answers (real traffic, model says 0) are untouched (9 → 9).** These are blind spots with
   agreeing batches of zero; only a summary that covers the question can fix them.

## Next (if continued)
- Grow table coverage: add boxes for OUT_PKTS/OUT_BYTES ranges or source-port groups (costs ε or noise).
- Use the table whenever a question fits, not only when the model looks risky (needs a new practice run).
- Port-group model as the generator (fewer blind spots → fewer "missed").

## Limits
One small archive that is also the training data; non-private model, so the system has no DP guarantee
(only the table is ε-DP); 211 test questions from one generator; the table's byte sums under-count flows
above 262,144 bytes.

---

# Version 2: R1 "direct cheat-sheet check" (fresh test pile, graded once on 2026-11-17)

Rule (RULES.md, Version 2): if the exact question fits the cheat sheet and the model differs from it by
more than the serious-error tolerance **and** more than 2× the cheat sheet's noise, show the cheat-sheet
answer. No tuned numbers; v1 settings reused. New question set (seed 20261117), 382 questions after
removing 39 that duplicated v1 questions; test pile 196.

| Policy (same 196 test questions) | Shown | Serious among shown | Missed | Phantom | Stable-bias avoided |
|---|---|---|---|---|---|
| Answer all | 91.8% | 37.2% | 8 | 11 | 0 / 52 |
| Spread only | 77.6% | 27.6% | 8 | 3 | 10 / 52 |
| v1 3-way | 78.1% | 26.8% | 8 | 3 | 11 / 52 |
| **v2 3-way + R1** | **78.1%** | **26.8%** | **7** | 3 | **12 / 52** |

R1 fired on 3 of 196 test questions; the cheat-sheet answer was right on 2.
(Practice pile, sanity only: missed 13 → 11, serious 28.7% → 27.9%.)

## Reading
- **R1 is correct when it fires, but it fires rarely** (≈1.5% of these questions). The success criterion
  in RULES.md is met (fewer missed, more stable-bias errors avoided, no loss in error rate), but the
  gain is one question.
- Why so small: in this generated workload most blind spots involve packet counts, outgoing bytes or
  source ports, which the cheat sheet does not cover (design analysis: 85 of 121 blind spots had no
  port condition).
- For **user-style questions about a whole service** ("how many web / SSH flows?", "flows to port
  5190?"), R1 changes the answer from a confident 0 or a 6× over-count to the cheat-sheet value.
  This is shown in the demo, but it is an illustration, not graded evidence.
- Next step for real gains: R2, more cheat-sheet "pages" for packets / outgoing bytes / reply.

---

# Operator question set (Sunghyun's types; test pile of 80, graded once on 2026-11-17)

Types: F1 traffic per service (SUM), F2 count per service/protocol, F3 big/tiny flows by incoming bytes,
F6 average size per service (MEAN). All questions fit the cheat sheet by design.

| Policy (same 80 test questions) | Shown | Serious among shown | Missed | Stable-bias avoided |
|---|---|---|---|---|
| Answer all (model only) | 83.8% | 52.2% | 16 | 0 / 27 |
| Spread only | 70.0% | 42.9% | 16 | 3 / 27 |
| v1 3-way | 93.8% | 42.7% | 17 | 2 / 27 |
| **v2 3-way + R1** | **93.8%** | **24.0%** | **5** | **18 / 27** |
| Summary only (cheat sheet = DP histogram baseline) | 93.8% | 21.3% | 1 | 22 / 27 |

R1 fired on 28 of 80; the cheat-sheet answer was right on 22. (Practice, sanity only: v2+R1 13.2%,
summary-only 19.7%, v1 28.9%.)

Per type (test, wrong answers shown): model-only vs v2+R1 —
F1 traffic sums 10 → 8 of 17 · F2 counts 11 → 1 of 23 · F3 size counts 11 → 2 of 23 ·
F6 averages 3 → 7 of 17 (5 abstained).

## Reading
1. On operator-style service/protocol/size questions, **R1 halves the wrong answers** (52% → 24%) while
   answering 94%, and fixes most blind spots (missed 16 → 5).
2. **Counts (F2, F3) are where it shines** (22 → 3 wrong of 46).
3. **Sums and averages are weak or worse**: the cheat sheet's byte sums carry large noise and are clipped
   at 262,144 bytes, so for averages (F6) R1 replaced several correct model answers with worse ones.
4. **The cheat sheet alone is as good** on these questions (21.3% vs 24.0%; practice showed the reverse).
   For questions it covers, a 38 KB DP table matches or beats the 43 MB model — an honest and important
   finding. GuardTel's value is in combining: the model covers all question shapes, the table checks it.
5. Caveat: this set is favourable by construction (all questions fit the table); the random v1/v2 sets
   are the fair general picture.
