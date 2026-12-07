"""Cached synthetic pools from the deployed model, and reference outputs (contract §4).

Serving-safe: reads only the model bundle, the pool cache and the saved
reference outputs. Never reads the raw archive or any truth file.
"""
import json
from pathlib import Path
import resource
import time

import numpy as np

from .contract import ROOT, sha256_file
from .executor import ColumnarTable
from .query import COLUMNS

MODEL_DIR = ROOT / 'runs/artifacts'
POOL_DIR = ROOT / 'runs/pools'
REFERENCE_DIR = ROOT / 'examples/development_evaluation'


class PoolSet:
    """K pools stored as one concatenated table plus a pool index per row."""

    def __init__(self, arrays, pool_index, k):
        self.table = ColumnarTable(arrays)
        self.pool_index = np.asarray(pool_index, dtype=np.int64)
        self.k = k
        counts = np.bincount(self.pool_index, minlength=k)
        if len(set(counts.tolist())) != 1:
            raise ValueError('Pools must have equal sizes.')
        self.pool_rows = int(counts[0])

    def per_pool(self, query, mask=None):
        """(support_k, total_k) arrays; total_k is None for COUNT."""
        m = self.table.mask(query) if mask is None else mask
        idx = self.pool_index[m]
        support = np.bincount(idx, minlength=self.k).astype(np.int64)
        column = query['aggregate'].get('column')
        if column is None:
            return support, None
        values = self.table.arrays[column][m]
        total = np.zeros(self.k, dtype=np.int64)
        np.add.at(total, idx, values)
        return support, total


def pool_path(contract):
    e = contract['estimation']
    return POOL_DIR / f"{e['deployed_model']}_k{e['pools']}_n{e['pool_rows']}.npz"


def build_pools(contract, out=None):
    from .generator import PrvTelGenerator
    e = contract['estimation']
    out = Path(out or pool_path(contract))
    if out.exists():
        raise FileExistsError(str(out))
    started = time.perf_counter()
    generator = PrvTelGenerator(MODEL_DIR / e['deployed_model'])
    blocks = []
    for seed in e['pool_seeds']:
        rows = generator.sample(seed, e['pool_rows'])
        blocks.append(np.array([[r[c] for c in COLUMNS] for r in rows], dtype=np.int64))
    data = np.concatenate(blocks)
    if data.min() < 0 or data.max() > np.iinfo(np.int32).max:
        raise ValueError('Pool values outside int32 range.')
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, **{c: data[:, i].astype(np.int32) for i, c in enumerate(COLUMNS)})
    release = json.loads((ROOT / 'configs/inference/team_model.json').read_text())
    manifest = {'model': e['deployed_model'], 'model_manifest_sha256': release['manifest_sha256'],
                'artifact_version': generator.artifact_version, 'pools': e['pools'],
                'pool_rows': e['pool_rows'], 'seeds': e['pool_seeds'], 'file': out.name,
                'sha256': sha256_file(out), 'bytes': out.stat().st_size,
                'build_seconds': round(time.perf_counter() - started, 1),
                'peak_rss_mib': round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                'privacy_guarantee_claimed': False}
    out.with_suffix('.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def load_pools(contract, path=None):
    path = Path(path or pool_path(contract))
    manifest = json.loads(path.with_suffix('.json').read_text())
    if sha256_file(path) != manifest['sha256']:
        raise ValueError('Pool cache checksum mismatch.')
    e = contract['estimation']
    if manifest['seeds'] != e['pool_seeds'] or manifest['pool_rows'] != e['pool_rows']:
        raise ValueError('Pool cache does not match the contract.')
    with np.load(path) as data:
        arrays = {c: data[c].astype(np.int64) for c in COLUMNS}
    index = np.repeat(np.arange(e['pools']), e['pool_rows'])
    return PoolSet(arrays, index, e['pools']), manifest


def load_references(contract):
    manifest = json.loads((REFERENCE_DIR / 'manifest.json').read_text())
    runs = {r['id']: r for r in manifest['runs']}
    tables = {}
    for name in contract['estimation']['reference_outputs']:
        path = REFERENCE_DIR / runs[name]['file']
        if sha256_file(path) != runs[name]['sha256']:
            raise ValueError('Reference output checksum mismatch: ' + name)
        tables[name] = ColumnarTable.from_csv(path)
    return tables


def load_vocabulary(contract):
    """Port and protocol values the deployed model can emit (bundle metadata)."""
    root = MODEL_DIR / contract['estimation']['deployed_model']
    vocab = {}
    for kind in ('PORT', 'PROTOCOL'):
        files = list(root.glob(f'{kind}_dim*_idx_map.json'))
        if len(files) != 1:
            raise ValueError('Expected one vocabulary file for ' + kind)
        vocab[kind] = set(json.loads(files[0].read_text()).values())
    return vocab
