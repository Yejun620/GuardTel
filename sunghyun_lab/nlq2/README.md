# nlq2 — English → query IR, and GuardTel without original data

Pure Python, no new libraries, no internet. Nothing here changes `studio/` or `src/guardtel/`.

## 1. English → query IR (rule-based translator)

| File | What |
|---|---|
| `ir.py` | The query IR (one JSON format for every question), its validator and the "Read as" line |
| `nlparse.py` | The translator: English → IR. Refuses (never guesses) when a word is not understood or the data cannot answer (time, IPs, hosts, apps) |
| `make_tests.py` → `parse_tests.json` | 144 English questions with the IR they must become: 93 dev, 51 test (different wording) |
| `score.py` | Scores a translator: exact / refused / WRONG. The test pile is graded once (`graded_*_test.json`) |

Result (test pile, graded once): old `studio/nlq.py` 41% exact, 59% WRONG · new `nlparse.py` 98% exact, 2% refused, **0% WRONG**.
Caveat: both piles were written by the same author; questions written by someone else are the real test.

```
python sunghyun_lab/nlq2/nlparse.py "Top 5 services by traffic"
python sunghyun_lab/nlq2/score.py new dev --show
```

## 2. Running any IR on a table

`execute.py` runs an IR (count, sum, mean, min, max, median, percentile, distinct, share; group by; top N; ratio)
on a PrvTel batch or, offline only, on the real pilot.

## 3. GuardTel without original data (knowledge anchor)

`knowledge.py`: service tiers (A almost always present, B common, C special), protocol rules R-1…R-8
(R-4 TCP replies and R-8 UDP size only warn), optional operator hints (off by default). Written from general
networking knowledge and standards, not from the data.

| File | What |
|---|---|
| `exp/questions.py` → `exp/questions.json` | 518 IR questions, 14 families, inside / outside the Anchor's reach, dev / test |
| `exp/signals.py` → `exp/signals.json` | Model-only signals (PrvTel batches only): spread, rank overlap, support, unseen values, impossible rows |
| `exp/labels.py` → `exp/labels.json` | OFFLINE answer key from the real pilot. **Not committed** (holds real per-question values) |
| `exp/decide.py` | Compares model alone / spread only / knowledge anchor (no data) / real Anchor. Test graded once → `exp/graded_test.json` |

Test pile, graded once (222 answerable):

| Policy | Needs original data or Anchor? | Shown | Serious among shown |
|---|---|---|---|
| model alone | no | 100% | 45.0% |
| spread only | no | 82% | 35.2% |
| **knowledge anchor** | **no** | 46% | **23.5%** |
| real Anchor (R1) | Anchor | 89% | 29.8% |

To rebuild: `exp/batches/` (PrvTel batches, regenerated on first run of `signals.py`) and `exp/labels.json`
(needs the real pilot, offline) are local only.

## 4. Rounds 2–9: searching for rules without the original data

Every round froze its rules and questions in a file first, then graded once offline against the real 20k pilot
(scripts refuse a second grading). Labels (`exp/labels.json`) and per-question pattern tables are not committed.

| Round | Script | Idea | Result file |
|---|---|---|---|
| 2 | `exp/round2.py` | + ports listed in the model file, + public UNSW-NB15 service list | `exp/graded_round2.json` |
| 3 | `exp/newmodel.py` | same rules on Yejun's 100k model (seed 42 pools) | `exp/graded_newmodel.json` |
| 4–5 | `exp/round4.py`, `exp/round5.py` | finer physics rules (`knowledge2.py`); repair broken rows instead of hiding | `exp/graded_round5.json` |
| 6 | `exp/round6.py` | wider questions (26 new services) | `exp/graded_round6.json` |
| 7 | `exp/round7.py` | every threshold from principles (no tuning on real data) | `exp/graded_round7.json` |
| 8 | `exp/round8.py` | rule U (unrealistic UDP sizes), rule F (documented service barely generated) | `exp/graded_round8.json` |
| 9 | `exp/round9.py` | compare four PrvTel models (K9), new question shapes | `exp/graded_round9.json` |
| – | `exp/ladder.py` | every round's rules on the same round-9 questions | `exp/ladder.csv` |
| – | `exp/patterns.py` | search for right/wrong patterns (rows file stays local) | – |

Round 9 generated 280 new-shape questions; **255 rows enter the saved evaluation**. Among the research-shown
values, one model alone was 30–34% seriously wrong; K9 was **16/165 (9.7%)**. Those 165 include **13 unconfirmed
non-zero warnings**, eight of which were seriously wrong. Research-shown coverage is **165/255 (64.7%)** on
evaluated rows, or **165/280 (58.9%)** of all generated questions. The current chat withholds those 13 warnings;
9.7% and 64.7% are historical research metrics, not freshly measured chat performance.

The zero group had eight serious errors among 152 verdicts (5.3%). Its actual rule requires at least three
defined estimates, all available estimates within tolerance of their median, and median zero. It does **not**
require four exact zeros and does not verify absence in the original records. Disagreement hid 78 values,
about 74% of which would have been seriously wrong. Non-zero agreement alone was unreliable.

These historical errors use `max(50% of abs(estimate), aggregate floor)`, unlike the team's truth-relative
contract. Do not directly compare the rates with the team's 144/576-query results. Original graded files and
numerical K8/K9 rules are preserved; integration clarifies wording and validates retained-input hashes.

## 5. The engine, as one file: `app/witness_engine.py`

Rounds 7–9 packed into one file that reads PrvTel output only (no raw data, no truth, no summary table).
The upstream author reports verdict parity with `exp/round8.py` + `exp/round9.py` on 1,126 graded questions.
Integration checks numerical function/constant AST parity against upstream commit `c011dcb` without rerunning
those closed evaluations. Grouped queries remain in the selected witness engine and explicitly abstain.
The default chat engine remains **hybrid**; witness is opt-in, and `/mode hybrid` switches back.

```
python -B -m app.witness_engine                       # terminal demo
python -B -m app.witness_engine "how many dns flows"
python -B -m app.witness_engine --report
python -B -m app.chat.server --port 8890 --no-llm      # chat: engine menu → "GuardTel · witness", or /mode witness
python -B -m unittest tests.test_app_witness
```

Inputs: `artifacts/witness_v1/old20k_batches.npz` (our 20k model, 10 × 4,000 rows) and the 100k outputs already in
`artifacts/serving/final_demo_v1/` (seed 42 pools, seed 43/44 draws). The four generated-output files are pinned
in `artifacts/witness_v1/retained_manifest.json`; a missing or changed file fails closed before loading.
Seed 43/44 each use one 20k draw split into five batches and reuse it for the extra-support check. They are
not five additional independent draws, nor four independent real datasets. The chat displays counts and sums
per 100,000 flows (×5); the verdict is still computed per 20,000 flows. This is not a new 100k accuracy test.
Non-private prototype: no privacy guarantee, no PrvTel paper reproduction. Integration evidence is in
`docs/results/witness_integration_2026-12-01/`; no original grading or GPU training is rerun.
