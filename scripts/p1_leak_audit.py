"""Run the calibration leak audit (contract §3.3). Parses the final suite only.
Usage: python scripts/p1_leak_audit.py [--calibration PATH] [--out PATH]
Exit code 1 on any violation.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.contract import load_contract, sha256_file  # noqa: E402
from guardtel.leak_audit import audit  # noqa: E402


def main():
    contract = load_contract()
    parser = argparse.ArgumentParser()
    parser.add_argument('--calibration', default=str(ROOT / contract['suites']['calibration']['path']))
    parser.add_argument('--out', default=str(ROOT / 'runs/p1/leak_audit.json'))
    args = parser.parse_args()
    suites = {}
    for name in ('development', 'final'):
        path = ROOT / contract['suites'][name]['path']
        if sha256_file(path) != contract['suites'][name]['sha256']:
            raise SystemExit(f'{name} suite hash mismatch')
        suites[name] = json.loads(path.read_text())['queries']
    calibration_path = Path(args.calibration)
    calibration = json.loads(calibration_path.read_text())['queries']
    result = audit(calibration, suites['development'], suites['final'], contract)
    result['calibration_sha256'] = sha256_file(calibration_path)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ('checked_queries', 'final_queries_executed', 'passed')}
                     | {'violations': len(result['violations'])}))
    sys.exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
