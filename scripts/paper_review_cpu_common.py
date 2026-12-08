"""Shared paths/helpers for the 2026-12-09 CPU-only review analyses (re-scoring, storage, fresh split).

Read-only with respect to every earlier run: inputs are verified against their seals and never rewritten.
No legacy final_queries.json access. Models are non-private; no DP or PrvTel-number reproduction claim.
"""
import os
for _k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
NAME = 'paper_review_cpu_2026-12-09_v1'
OUT = ROOT / 'runs' / NAME
PUB = ROOT / 'docs/results' / NAME
FIVE = ROOT / 'runs/paper_cic_five_seed_2026-12-08_v2/cpu/final5seed'
QUERIES = ROOT / 'configs/paper_cic_five_seed_2026-12-08_v2/queries.json'
DATASETS = ('new100k', 'ton100k', 'cic100k')
LABEL = dict(new100k='UNSW', ton100k='ToN', cic100k='CIC')
BASES = ('grid', 'histogram', 'large_histogram')
PRIMARY_FLOORS = dict(count=10, sum=49368.737, quantile=1, frequency=0.001)
STRICT_FLOORS = dict(count=1, sum=1024, quantile=1, frequency=0.0001)
FLAGS = dict(privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
             legacy_final_queries_executed=0, statistical_guarantee_claimed=False)


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    with open(path) as f:
        return json.load(f)


def write(path, obj, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if exclusive and path.exists():
        raise FileExistsError(path)
    tmp = path.with_name(path.name + '.partial')
    with open(tmp, 'w') as f:
        json.dump(obj, f, indent=1, default=float)
    tmp.replace(path)


def label_path(dataset):
    if dataset == 'cic100k':
        return ROOT / 'runs/paper_cic_gpu_2026-12-07_v2/offline_labels/transfer/cic100k_all.json'
    return ROOT / f'runs/paper_cpu_extension_2026-12-06_v1/offline_labels/fresh/{dataset}_all.json'


def truth_arrays(qs, rows, floors):
    import numpy as np
    return dict(point=np.asarray([np.nan if rows[q['id']]['point'] is None else rows[q['id']]['point'] for q in qs]),
                support=np.asarray([rows[q['id']]['support'] for q in qs]),
                floor=np.asarray([floors[q['family']] for q in qs], dtype=float))


def wrong_array(point, truth, rho):
    """Serious numeric error on a defined reference (Eq. 1) at relative tolerance rho."""
    import numpy as np
    finite = np.isfinite(point); defined = np.isfinite(truth['point'])
    return finite & defined & (np.abs(point - truth['point']) > np.maximum(rho * np.abs(truth['point']), truth['floor']))


def unsafe_array(point, truth, rho):
    import numpy as np
    finite = np.isfinite(point); defined = np.isfinite(truth['point'])
    return finite & (~defined | (np.abs(point - truth['point']) > np.maximum(rho * np.abs(truth['point']), truth['floor'])))
