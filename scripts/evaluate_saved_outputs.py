"""Reproduce development scores from bundled model outputs using standard Python."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.saved_evaluation import evaluate_bundle


def main():
    report = evaluate_bundle(ROOT / 'examples/development_evaluation',
                             ROOT / 'configs/evaluation/query_split_v1/development.json')
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
