"""P2-3: serving computes estimates and signals for every calibration query while
raw data, oracle outputs, development truths and the final suite are blocked."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
POOLS = ROOT / 'runs/pools/native_nonprivate_seed42_v1_k20_n20000.npz'
MODEL = ROOT / 'runs/artifacts/native_nonprivate_seed42_v1'

CHILD = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ["GT_ROOT"])
forbidden = [str(root / p) for p in ("data", "runs/oracle",
             "examples/development_evaluation/development_truth.json",
             "configs/evaluation/query_split_v1/final_queries.json")]
calibration = json.loads((root / "configs/evaluation/calibration_v1/queries.json").read_text())["queries"]
blocked = []
def hook(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        p = os.path.abspath(os.fsdecode(args[0]))
        if any(p == f or p.startswith(f + os.sep) for f in forbidden):
            blocked.append(p); raise PermissionError("serving boundary: " + p)
sys.addaudithook(hook)
sys.path.insert(0, str(root / "src"))
from guardtel.serving import ServingContext
ctx = ServingContext()
rows = [ctx.describe(q) for q in calibration]
print(json.dumps({"described": len(rows), "blocked": blocked,
                  "oracle_imported": "guardtel.oracle" in sys.modules}))
'''


@unittest.skipUnless(POOLS.exists() and MODEL.exists(), 'pool cache or model bundle not available')
class ServingBoundary(unittest.TestCase):
    def test_no_forbidden_reads(self):
        run = subprocess.run([sys.executable, '-B', '-c', CHILD], capture_output=True, text=True,
                             env={**os.environ, 'GT_ROOT': str(ROOT)}, check=True)
        result = json.loads(run.stdout.strip().splitlines()[-1])
        self.assertEqual(result['described'], 384)
        self.assertEqual(result['blocked'], [])
        self.assertFalse(result['oracle_imported'])


if __name__ == '__main__':
    unittest.main()
