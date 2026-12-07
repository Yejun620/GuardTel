"""Steps 1b + 2 (offline, raw data allowed): truth file for grading, and the DP summary table.

  python sunghyun_lab/guard3/offline.py truth     -> runs/guard3/truth.json      (grader only)
  python sunghyun_lab/guard3/offline.py summary   -> runs/guard3/summary_table.json (retained artifact)

The summary table is the ONLY thing derived from raw data that serving may read.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from studio import ports as P  # noqa: E402
from studio.engine import evaluate  # noqa: E402
from studio.guard3 import EDGES, bucket_clip, byte_bucket, proto_group  # noqa: E402

DATA = ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
EXPECTED_SHA = 'f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30'
OUT = ROOT / 'runs/guard3'
EPS_COUNT, EPS_SUM, NOISE_SEED = 0.5, 0.5, 20261116


def load():
    sha = hashlib.sha256(DATA.read_bytes()).hexdigest()
    if sha != EXPECTED_SHA:
        raise SystemExit(f'archive checksum mismatch: {sha}')
    return pd.read_csv(DATA)


def truth(questions='questions.json', out='truth.json'):
    real = load()
    qs = json.loads((ROOT / 'sunghyun_lab/guard3' / questions).read_text())['questions']
    ans = {}
    for q in qs:
        est, n = evaluate(real, q, len(real))
        ans[q['id']] = {'truth': est, 'support': n}
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps({'archive_sha256': EXPECTED_SHA, 'answers': ans})
    (OUT / out).write_text(text)
    print('truth for', len(ans), 'questions; sha', hashlib.sha256(text.encode()).hexdigest()[:16])


def summary():
    real = load()
    rng = np.random.default_rng(NOISE_SEED)
    keys = list(zip(real['PROTOCOL'].map(proto_group), real['L4_DST_PORT'].map(P.port_class),
                    real['IN_BYTES'].map(byte_bucket)))
    df = pd.DataFrame({'key': [f'{a}|{b}|{c}' for a, b, c in keys], 'bucket': [k[2] for k in keys],
                       'bytes': real['IN_BYTES'].to_numpy()})
    df['clipped'] = [min(b, bucket_clip(k)) for b, k in zip(df['bytes'], df['bucket'])]
    g = df.groupby('key').agg(n=('bytes', 'size'), s=('clipped', 'sum'), bucket=('bucket', 'first'))
    # every possible box gets noise, also empty ones, so the set of boxes reveals nothing
    from studio.guard3 import PROTO_GROUPS
    cells = {}
    for pg in PROTO_GROUPS:
        for cl in P.CLASS_LABELS:
            for bk in range(len(EDGES) + 1):
                k = f'{pg}|{cl}|{bk}'
                n, s = (g.loc[k, 'n'], g.loc[k, 's']) if k in g.index else (0, 0)
                n_noisy = n + rng.laplace(0, 1 / EPS_COUNT)   # unclamped (Revision 2)
                s_noisy = s + rng.laplace(0, bucket_clip(bk) / EPS_SUM)
                cells[k] = [round(float(n_noisy), 2), round(float(s_noisy), 1)]
    meta = {'epsilon_total': EPS_COUNT + EPS_SUM, 'epsilon_count': EPS_COUNT, 'epsilon_sum': EPS_SUM,
            'mechanism': 'Laplace, parallel composition over disjoint boxes',
            'boxes': len(cells), 'edges_in_bytes': EDGES, 'archive_rows': len(real),
            'note': 'Only this table is DP. The PrvTel model is non-private.'}
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps({'meta': meta, 'cells': cells})
    (OUT / 'summary_table.json').write_text(text)
    print('summary boxes', len(cells), 'bytes', len(text), 'nonempty real boxes', len(g))


if __name__ == '__main__':
    if sys.argv[1] == 'truth' and len(sys.argv) == 4:
        truth(sys.argv[2], sys.argv[3])
    else:
        {'truth': truth, 'summary': summary}[sys.argv[1]]()
