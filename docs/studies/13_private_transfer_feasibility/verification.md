# Feasibility audit completion and continuation

Completed November 16, 2026 on `codex/bilol-guardtel-calibration`.
Starting commit: `ce9ab8ff9e53165f59c1d36df286e35f6bbbefc3`.
This record covers a public design/metadata audit, not a new scientific final.

## Validation

- The new dependency-free suite passed all **12 tests** using Python with site
  packages disabled. Tests use fabricated records, mocked HTTP responses and
  an in-memory ZIP; they do not query source records or prove privacy by testing.
- The compatible existing research environment passed **256 regression tests**
  in 63.159 seconds, with one optional dependency test skipped. Lifecycle tests
  use temporary invented-data attempts; no completed real attempt was reopened.
- The public analytical command reproduced
  [the committed scenarios](results/public_noise_scenarios.json) byte for byte.
  It has no archive input, model fitting or random noise-release interface.
- The successful official metadata audit read **82,970 archive-range bytes**.
  The data header and small feature dictionary were inspected, not traffic
  values. Full acquisition, full-data CRC/hash and record count remain unchecked.
- A SHA-256 preservation check covered **5,777 pre-existing files**, including
  tracked files and local run/data artifacts in the baseline scope. Only five
  existing files changed: the CI workflow and four navigation/index files.
  No baseline file disappeared; prior scientific files stayed byte-identical.
  Other local branch refs were unchanged. The checkout was clean initially.
- Local Markdown links, JSON parsing and whitespace checks passed. New tracked
  evidence contains public metadata/arithmetic, without signed download tokens,
  raw traffic, new oracle labels or private artifacts.

Commands for the new software check and analytical reproduction:

```bash
python3 -B -S -m unittest discover -s tests -p test_privacy_feasibility.py -v
python3 -B -S scripts/audit_privacy_feasibility.py --out /tmp/public_noise_scenarios.json
```

Choose a fresh output path; both audit tools preserve existing output files.
The source-header command additionally requires network access and can fail if
the publisher changes its delivery format. A repeat of that metadata check is
not a repeat of a scientific accuracy evaluation.

## Next action

Implement the **synthetic-only COUNT measurement and uncertainty prototype**
from [the draft protocol](NEXT_PROTOCOL_DRAFT.md). Exercise full public support,
budget composition, confidence intervals, consistency handling and all-truth
answer acceptance on invented neighboring archives. Review randomness and
finite precision before any real private release.

The real-data phase has **not** begun: no full second-source acquisition,
numeric-record validation, target training, new private measurements or query
scoring occurred. Real execution needs a separately reviewed and frozen
protocol after the draft's gates. All previous scored studies remain closed.
