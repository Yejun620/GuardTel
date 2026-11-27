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
