# PrvTel Studio + port-group experiment (Sunghyun)

Branch `sunghyun/dev`. Nothing here changes the team's frozen GuardTel release, `src/guardtel/`,
the evaluation contract or any query suite. The sealed final suite was never read.

## 한국어 요약
- **PrvTel Studio**: 운영자가 영어 문장으로 질문하고(Ask), 방화벽 규칙의 영향을 미리 보고(Firewall what-if),
  서비스별 트래픽 지도를 보는(Service map) Streamlit 앱이에요. 모든 답에 신뢰 배지가 붙어요.
- **포트 그룹 실험**: 포트를 Word2Vec 대신 "서비스 이름표"(56개 서비스 + 4개 구간)로 학습했어요.
  생성 가능한 서비스가 5–9개 → 29–31개(실제 32개 중)로 늘었지만, 질문별 정확도는 그대로이고
  바이트를 2.4–2.8배 부풀리는 부작용이 있어요. 다음 단계는 바이트 변환 수정이에요.

## 1. What is in this branch

| Path | What | Reads raw data? |
|---|---|---|
| `studio/` | Streamlit app + logic (engine, English question parser, what-if, service map, trust badge, port groups) | **No** (serving-only, checked by a test) |
| `tests/test_studio.py` | 7 tests on invented rows, incl. a serving-boundary check | No |
| `sunghyun_lab/port_group/` | Port-group training + evaluation scripts, results, two synthetic outputs | Offline only (training/evaluation) |
| `docs/SUNGHYUN_STUDIO_PORTGROUP.md` | This file | — |

## 2. Run it (after `git fetch && git switch sunghyun/dev`)

Needs the same CPU environment as `docs/MODEL_INFERENCE.md` plus Streamlit (`pip install "streamlit>=1.46"`).

```bash
PYTHONPATH=src:. python -m unittest tests/test_studio.py          # 7 tests
PYTHONPATH=src:. streamlit run studio/app.py                      # opens the app
```
PowerShell: `$env:PYTHONPATH = "src:."` (macOS) or `"src;."` (Windows), then the same commands.

The sidebar **Model** list shows the live model plus any saved outputs it finds:
`sunghyun_lab/port_group/outputs/*.csv`, `examples/development_evaluation/*.csv`,
`runs/studio_models/<name>/synthetic.csv`. Saved outputs are replayed (seeded subsamples of a fixed
20k-row CSV), and the app says so; they are not fresh model inference.

## 3. Use Studio with your own model

- **Any saved synthetic CSV** with the 8 pilot columns: drop it at `runs/studio_models/<name>/synthetic.csv`
  and pick `<name>` in the sidebar. No code change.
- **A new live model bundle**: `Studio(artifact_dir=...)` in `studio/engine.py` takes any bundle that
  `guardtel.generator.PrvTelGenerator` can load.
- **Jungu's GuardTel gate**: Studio's badge is a simple heuristic. To show the team's calibrated
  ANSWER/ABSTAIN instead, call the frozen gate's serving functions from `studio/app.py` (read-only use;
  do not copy or edit files under `src/guardtel/`).

## 4. Apply port groups to the real training pipeline

The experiment script (`sunghyun_lab/port_group/train_portclass.py`) reuses the pinned upstream modules
and the exact `resolved_config.json` of `native_nonprivate_seed42_v1`; only the port handling differs.
To make it the team's training option, three changes are needed (owner: whoever maintains training):

1. **`scripts/run_prvtel_pilot.py`**: add a config switch (e.g. `"port_encoding": "port_group"`). When set,
   map `L4_SRC_PORT`/`L4_DST_PORT` with `studio/ports.py: port_class()` and pass them, plus `PROTOCOL`,
   as `cat_cols` to `preprocess_large_data` instead of building Word2Vec/Annoy (currently `cat_cols=[]`
   is hard-coded and the first two embedding columns are assumed to be ports).
2. **Generation / `src/guardtel/generator.py`**: decode group labels back to ports with `class_to_port()`
   (listed services → their port; buckets → a seeded port inside the range). This file is pinned by the
   frozen release, so change it only in a **new** release, after the Nov 22 final run.
3. **Bundle manifest**: record `port_encoding` and the port-group vocabulary (`studio/ports.py`
   `CLASS_LABELS`) so serving decodes with the same table.

## 5. Results (offline, non-private, 20k pilot archive)

351 own queries (real top ports + the contract's *calibration* grids + service categories + numeric
grids). Serious = |est − truth| > max(0.5·|est|, floor), as in the team contract. Full table:
`sunghyun_lab/port_group/PORT_GROUP_RESULTS.md`.

| | Baseline seeds 42/43/44 | Port-group seeds 42/43 |
|---|---|---|
| Real services (of 32) the model can produce | 5–9 | **29–31** |
| Service-mix distance, destination / source (TVD) | 0.23–0.45 / 0.25–0.54 | **0.18 / 0.01** |
| Serious-error rate on 351 queries | 31–41% | 38–40% |
| Σ IN_BYTES vs real | 0.6–1.1× | **2.4–2.8×** (over) |

Reading: port groups remove service blind spots but do not improve per-query accuracy on their own;
some rows now reach the GMM_log ceiling (6,553,396 bytes). Next: log_minmax / ceiling-aware clipping,
then re-test with seed 44.

## 6. Limits
- One archive (the 20k training pilot); no held-out rows; non-private; no DP claim.
- Port-group models trained on CPU (20 min/seed); 2 of 3 seeds.
- The trust badge is not the team's gate. "Consistent" does not mean "correct".
