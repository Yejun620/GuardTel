# Review verification and continuation

Completed November 16, 2026 on `codex/bilol-guardtel-calibration`.
Starting commit: `b290ad8e30cf985c7ee4ccabdec40c21376ec4fc`.
The checkout was initially clean. No agent was delegated.

## Checks

- **10 new dependency-free tests passed.** They cover fixed parsing/flooring/
  clipping/fallback, one contribution per input position, replacement sensitivity,
  exact dyadic confidence radii, integer intervals, exact rational acceptance,
  inconsistent-region abstention, strict metadata, i64 limits and wrong-version
  rejection before library sampling.
- **278 regression tests completed in 61.184 seconds**, with one optional
  dependency skip and no failures. Lifecycle tests use invented temporary
  attempts; no real scored job was rerun.
- OpenDP 0.16.0 and its two required Python dependencies were installed under
  `/tmp/guardtel-count-mechanism-review-v1/venv` from wheels verified against
  official PyPI SHA-256 metadata, using a hash-required, offline install.
  The research environment and project requirements were unchanged.
- The actual library smoke constructed two full integer-vector mechanisms on
  internally invented input. Map/check results at L1 distance 2 were 1.0 and
  0.5. Output shape, integer types and candidate contracts passed. No seed was
  supplied or retained. No utility/coverage scoring occurred.
- The OpenDP source tag resolved to
  `813ce5fa6efbeeda93e775aa7880e1a91207cfc9`. Eleven source/build/proof files
  were inspected and hashed. Wheel/library hashes, linked crypto-symbol evidence,
  official known-issue triage and explicit limits are retained as public evidence.
- SHA-256 preservation covered **5,800 pre-existing files**. Only five existing
  navigation/CI files changed; no baseline file disappeared and previous
  scientific source/config/protocol/result and ignored run/data files in scope
  remained byte-identical. Other local branch refs were unchanged before commits.
- Local Markdown links, JSON, source/result integrity and whitespace checks
  passed. No private source, selected IDs, new real labels, checkpoints, wheel
  binaries or temporary environments are packaged.

Dependency-free verification:

```bash
python3 -B -S -m unittest discover -s tests -p test_count_privacy_contract.py -v
```

Optional library smoke in a separate compatible environment:

```bash
python -m pip install --only-binary=:all: --require-hashes -r docs/studies/15_count_mechanism_review/dependencies/requirements-macos-arm64-review.txt
python -B scripts/review_count_mechanism.py --out /tmp/guardtel-new-count-review.json
```

The supplied lock is only for macOS arm64 CPython 3.12; another platform needs
separately verified wheels. Choose an unused output path. Fresh library draws
are random, so no byte-identical noise-output claim is made. The smoke reports
configuration/types and does not publish sampled count vectors.

## Status and next action

**Step 2 review is complete. Real private release is not approved.** Required
component/threat-model and full-pipeline conditions are listed in the
[retained-state review](RETAINED_STATE_REVIEW.md). Tests and a valid library map
do not independently certify DP. The legacy float prototype remains unchanged.

Next: acquire and fully validate the public NF-ToN-IoT-v2 archive in ignored
storage, with fixed source integrity, schema and record-selection rules. This
does not start training, create private artifacts, reserve/score final queries,
or satisfy the outstanding private-release conditions. The later four-arm
comparison still needs its own generator/summary, matched privacy/storage costs,
frozen success criteria and decisions-before-labels controller. SUM/MEAN remain
deferred. Keep every prior scored evaluation closed.
