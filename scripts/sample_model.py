"""Generate new rows from the team checkpoint; CPU is the default."""
import argparse
import csv
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel.generator import PrvTelGenerator

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact-dir', type=Path, default=ROOT/'runs/artifacts/native_nonprivate_seed42_v1')
    p.add_argument('--device', choices=['cpu','cuda'], default='cpu')
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--rows', type=int, default=2000)
    p.add_argument('--batch-size', type=int, default=512)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    if a.out.exists():
        p.error('Output already exists; choose a new --out')
    g = PrvTelGenerator(a.artifact_dir, a.device, a.batch_size)
    rows = g.sample(a.seed, a.rows)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=g.columns)
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({'artifact_version':g.artifact_version, 'rows':len(rows), 'columns':g.columns,
                      'fresh_vae_inference':True, 'privacy_guarantee_claimed':False, 'output':str(a.out)}))
if __name__ == '__main__':
    main()
