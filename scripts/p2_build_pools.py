"""P2-1: build the K=20 x 20,000-row pool cache from the deployed bundle (CPU).
Also checks determinism by regenerating pool 0 and comparing it with the cache.
Usage: .conda-inference/bin/python scripts/p2_build_pools.py
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.contract import load_contract  # noqa: E402
from guardtel.generator import PrvTelGenerator  # noqa: E402
from guardtel.pools import MODEL_DIR, build_pools, load_pools  # noqa: E402
from guardtel.query import COLUMNS  # noqa: E402


def main():
    contract = load_contract(require_frozen=True)
    manifest = build_pools(contract)
    pools, _ = load_pools(contract)
    e = contract['estimation']
    rows = PrvTelGenerator(MODEL_DIR / e['deployed_model']).sample(e['pool_seeds'][0], e['pool_rows'])
    again = np.array([[r[c] for c in COLUMNS] for r in rows], dtype=np.int64)
    cached = np.stack([pools.table.arrays[c][:e['pool_rows']] for c in COLUMNS], axis=1)
    manifest['pool0_regenerated_identical'] = bool(np.array_equal(again, cached))
    print(json.dumps(manifest, indent=2))
    sys.exit(0 if manifest['pool0_regenerated_identical'] else 1)


if __name__ == '__main__':
    main()
