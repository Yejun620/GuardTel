"""V3-3: serving outputs do not depend on any truth source.

Runs the serving side (estimates, signals, gate decisions) for all calibration and
development queries in two fresh processes: (a) unrestricted, (b) with an audit hook
that blocks data/, runs/oracle/, development_truth.json and final_queries.json.
The two JSON outputs must be byte-identical, and (b) must record zero blocked opens.
Usage: .conda-inference/bin/python scripts/v3_serving_independence.py
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

CHILD = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ["GT_ROOT"])
calibration = json.loads((root / "configs/evaluation/calibration_v1/queries.json").read_text())["queries"]
development = json.loads((root / "configs/evaluation/query_split_v1/development.json").read_text())["queries"]
gate = json.loads((root / "configs/release/gate_v1.json").read_text())
blocked = []
if os.environ.get("GT_BLOCK") == "1":
    forbidden = [str(root / p) for p in ("data", "runs/oracle",
                 "examples/development_evaluation/development_truth.json",
                 "configs/evaluation/query_split_v1/final_queries.json")]
    def hook(event, args):
        if event == "open" and isinstance(args[0], (str, bytes)):
            p = os.path.abspath(os.fsdecode(args[0]))
            if any(p == f or p.startswith(f + os.sep) for f in forbidden):
                blocked.append(p); raise PermissionError("serving boundary: " + p)
    sys.addaudithook(hook)
sys.path.insert(0, str(root / "src"))
from guardtel.serving import ServingContext
from guardtel.gate import decide
ctx = ServingContext()
out = []
for q in calibration + development:
    s = ctx.describe(q)
    d = decide(gate["params"], gate["threshold"], s)
    out.append({"id": q["id"], "estimate": s["estimate"], "support": s["support"], "s_var": s["s_var"],
                "d_seed": s["d_seed"], "d_all": s["d_all"], "features": s["features"],
                "references": s["references"], "decision": d["decision"], "score": d["score"]})
sys.stdout.write(json.dumps({"rows": out, "blocked": blocked,
                             "oracle_imported": "guardtel.oracle" in sys.modules}, sort_keys=True))
'''


def run(block):
    env = {**os.environ, 'GT_ROOT': str(ROOT), 'GT_BLOCK': '1' if block else '0'}
    return subprocess.run([sys.executable, '-B', '-c', CHILD], env=env, check=True,
                          capture_output=True, text=True).stdout


def main():
    free, blocked = run(False), run(True)
    a, b = json.loads(free), json.loads(blocked)
    same_rows = json.dumps(a['rows'], sort_keys=True) == json.dumps(b['rows'], sort_keys=True)
    result = {'queries': len(a['rows']),
              'rows_sha256_unrestricted': hashlib.sha256(json.dumps(a['rows'], sort_keys=True).encode()).hexdigest(),
              'rows_sha256_blocked': hashlib.sha256(json.dumps(b['rows'], sort_keys=True).encode()).hexdigest(),
              'identical': same_rows, 'blocked_opens': b['blocked'], 'oracle_imported': a['oracle_imported'] or b['oracle_imported'],
              'answers': sum(r['decision'] == 'ANSWER' for r in a['rows'])}
    result['passed'] = same_rows and not b['blocked'] and not result['oracle_imported']
    (ROOT / 'runs/v3').mkdir(parents=True, exist_ok=True)
    (ROOT / 'runs/v3/serving_independence.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=1))
    sys.exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
