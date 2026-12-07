"""Versioned helpers for the December 2 paper experiments (never old finals)."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'runs/paper_benchmark_2026-12-02'
DEFS = ROOT/'configs/paper_benchmark_2026-12-02'
PYTHON = '/home/yjlee/miniforge3/envs/cse310/bin/python'
BASELINE_PYTHON = '/tmp/guard-paper-baselines-20261202/bin/python'
SEEDS = [42, 43, 44, 48, 49]
CPU_ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='',
               OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
               MPLBACKEND='Agg', MPLCONFIGDIR='/tmp/guard-paper-mpl-20261202')
FLAGS = dict(privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
             legacy_final_queries_executed=0, automatic_promotion=False)


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for b in iter(lambda: stream.read(2**20), b''):
            h.update(b)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value, exclusive=False):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(value, indent=2, allow_nan=False)+'\n'
    if exclusive:
        with path.open('x') as stream:
            stream.write(body)
    else:
        tmp = path.with_suffix(path.suffix+'.tmp')
        tmp.write_text(body); tmp.replace(path)


def protected_snapshot():
    from scripts.guard_automation_common import protected_files
    result = protected_files()
    release = read(ROOT/'configs/release/release_v1.json')
    missing = []
    for name, expected in release['files'].items():
        path = ROOT/name
        if path.exists():
            if sha(path) != expected:
                raise ValueError('Frozen release input changed: '+name)
            result[name] = expected
        else:
            missing.append(name)
    return result, missing


def verify(files):
    for name, expected in files.items():
        path = Path(name)
        path = path if path.is_absolute() else ROOT/path
        if sha(path) != expected:
            raise ValueError('Pinned input changed: '+name)


def native_config(seed, epochs=200):
    import copy
    base = read(ROOT/'runs/team_experiment_sequence_2026-11-24/stage1_seed_extension/configs/seed45.engine.json')
    cfg = copy.deepcopy(base)
    cfg.update(name=f'paper_native_seed{seed}', seed=seed,
               scope='New non-private paper benchmark; NF-UNSW 8-field adaptation, not full paper reproduction.')
    cfg['training'].update(epochs=epochs, gpu_memory_gib=0.5)
    cfg['generation']['rows'] = 20000
    return cfg
