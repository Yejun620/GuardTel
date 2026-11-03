"""Run the clone-ready CPU demo using only Python's standard library."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.team_demo import CsvReplayGenerator, execute_query


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--rows', type=int, default=512)
    args = parser.parse_args()
    generator = CsvReplayGenerator(ROOT / 'examples/nonprivate_demo')
    rows = generator.sample(seed=args.seed, n_rows=args.rows)
    workload = json.loads((ROOT / 'configs/evaluation/query_split_v1/development.json').read_text())
    results = [execute_query(rows, query, generator.manifest['reference_rows'])
               for query in workload['queries']]
    print(json.dumps(dict(mode='nonprivate_csv_replay_demo', backend='csv_replay',
                         fresh_vae_inference=False, gate_implemented=False,
                         privacy_guarantee_claimed=False, artifact_version=generator.artifact_version,
                         seed=args.seed, sample_rows=len(rows), results=results), indent=2))


if __name__ == '__main__':
    main()
