"""Time-aware generation + GuardTel-T (research pipeline; runs once a NetFlow v3 file is attached).

NetFlow v3 adds FLOW_START_MILLISECONDS / FLOW_END_MILLISECONDS (Unix ms, PCAP capture time) and
labels (Label, Attack). v2 has no timestamps, so nothing here can run on the current pilot.

  python time_research.py prep  V3.csv [N]   # sample N flows, derive DAY/HOUR -> PRIVATE/time/pilot_time.csv
  python time_research.py train              # time-conditioned generators (copula, tvae, ctgan; 3 seeds)
  python time_research.py questions          # frozen time questions (no data read): window counts, peak hour,
                                             # anomaly hours, attack share per window, "when did X happen?"
  python time_research.py eval               # GuardTel-T verdicts vs truth (OFFLINE, aggregates only)

Design
  Time as a conditioning attribute: DAY (capture day index) and HOUR (0-23, UTC) are added as categorical
  columns, so a time window is an ordinary filter. "When did X happen?" = the distribution of HOUR (and DAY)
  among generated rows matching X; the answer is a RANGE HINT (the smallest set of hours holding 80% of
  the generated mass), shown only when witnesses agree on it.
  "What happened on day D / hour H?" = per-window counts by service and the attack share, compared with
  each model's own baseline over all windows; a window is unusual when it sits beyond the model's own
  mean + 3 sd (a model-relative rule, like R-ROWS).
GuardTel-T rule cards (all model-output or definitional; no truth)
  T-RANGE    the asked window lies outside the generated time range           -> hide
  T-ORDER    asked rows with FLOW_END < FLOW_START                             -> row is broken
  T-DUR      |(END - START) - FLOW_DURATION_MILLISECONDS| > 1,000 ms          -> row is broken
  T-SPLIT    FLOW_DURATION_MILLISECONDS > 120,000 (nProbe exports at most every 2 minutes) -> row is broken
  T-PEAK     witnesses disagree on the peak hour (top-1) or the 80% range     -> hide the hint
  plus every GuardTel-R card on the non-time fields.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PRIVATE = Path('/home/claude/private/time')
BASE = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS']
TIME = ['FLOW_START_MILLISECONDS', 'FLOW_END_MILLISECONDS']
LABELS = ['Label', 'Attack']


def prep(path, n=20000, seed=42):
    head = pd.read_csv(path, nrows=5)
    cols = [c for c in BASE + TIME + LABELS if c in head.columns]
    missing = [c for c in BASE + TIME if c not in head.columns]
    if missing:
        sys.exit(f'not a NetFlow v3 file: missing {missing}')
    df = pd.read_csv(path, usecols=cols)
    df = df.sample(n=min(n, len(df)), random_state=seed).sort_values('FLOW_START_MILLISECONDS')
    ts = pd.to_datetime(df.FLOW_START_MILLISECONDS, unit='ms', utc=True)
    days = sorted(ts.dt.date.unique())
    df['DAY'] = ts.dt.date.map({d: i for i, d in enumerate(days)})
    df['HOUR'] = ts.dt.hour
    PRIVATE.mkdir(parents=True, exist_ok=True)
    df.to_csv(PRIVATE / 'pilot_time.csv', index=False)
    meta = {'source': str(path), 'rows': len(df), 'days': [str(d) for d in days],
            'span_hours': float((df.FLOW_START_MILLISECONDS.max() - df.FLOW_START_MILLISECONDS.min()) / 3.6e6),
            'attack_share': float(df.Label.mean()) if 'Label' in df else None}
    (PRIVATE / 'meta.json').write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))


def time_broken(rows):
    """Temporal row rules (T-ORDER, T-DUR, T-SPLIT)."""
    span = rows.FLOW_END_MILLISECONDS - rows.FLOW_START_MILLISECONDS
    bad = span < 0
    bad |= (span - rows.FLOW_DURATION_MILLISECONDS).abs() > 1000
    bad |= rows.FLOW_DURATION_MILLISECONDS > 120000
    return bad.to_numpy()


def range_hint(hours, mass=0.8):
    """Smallest set of hours holding `mass` of the rows; returned as sorted hours."""
    if len(hours) == 0:
        return []
    vc = pd.Series(hours).value_counts(normalize=True)
    out, acc = [], 0.0
    for h, s in vc.items():
        out.append(int(h))
        acc += s
        if acc >= mass:
            break
    return sorted(out)


def unusual_windows(counts, z=3.0):
    """Windows beyond the model's own mean + z sd (model-relative, no truth)."""
    c = np.asarray(counts, dtype=float)
    if c.std() == 0:
        return []
    return [i for i, v in enumerate(c) if v > c.mean() + z * c.std()]


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'prep':
        prep(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 20000)
    else:
        print(__doc__)
