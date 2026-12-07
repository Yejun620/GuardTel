"""P3-7: write configs/release/release_v1.json, pinning every input of the P5 run.

Requires a clean git tree (commit the P3 code and gate_v1.json first). After this
runs, commit release_v1.json; P5 refuses if any pinned file changes.
Usage: python3 scripts/p3_release_freeze.py [--allow-dirty-for-test --out PATH]
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.contract import load_contract, sha256_file  # noqa: E402


def pinned_paths(contract):
    e = contract['estimation']
    model = ROOT / 'runs/artifacts' / e['deployed_model']
    refs = json.loads((ROOT / 'examples/development_evaluation/manifest.json').read_text())['runs']
    paths = [
        'configs/evaluation/contract_v1.json', 'configs/evaluation/contract_v1.json.sha256',
        'docs/reports/10_EVAL_CONTRACT.md',
        contract['suites']['development']['path'], contract['suites']['calibration']['path'],
        'configs/evaluation/calibration_v1/manifest.json', contract['suites']['final']['path'],
        'runs/oracle/calibration_v1_truth.json',
        f"runs/pools/{e['deployed_model']}_k{e['pools']}_n{e['pool_rows']}.npz",
        f"runs/pools/{e['deployed_model']}_k{e['pools']}_n{e['pool_rows']}.json",
        'examples/development_evaluation/manifest.json', 'configs/inference/team_model.json',
        'configs/release/gate_v1.json', 'scripts/p5_final_eval.py', 'scripts/p3_select_gate.py']
    paths += [f'examples/development_evaluation/{r["file"]}' for r in refs if r['id'] in e['reference_outputs']]
    paths += [str(p.relative_to(ROOT)) for p in sorted(model.iterdir())]
    paths += [str(p.relative_to(ROOT)) for p in sorted((ROOT / 'src/guardtel').glob('*.py'))]
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--allow-dirty-for-test', action='store_true')
    ap.add_argument('--out', default=str(ROOT / 'configs/release/release_v1.json'))
    args = ap.parse_args()
    contract = load_contract(require_frozen=True)
    dirty = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if dirty and not args.allow_dirty_for_test:
        raise SystemExit('Git tree is not clean; commit P3 first:\n' + dirty)
    out = Path(args.out)
    if out.exists() and not args.allow_dirty_for_test:
        raise SystemExit(f'{out} already exists.')
    gate = json.loads((ROOT / 'configs/release/gate_v1.json').read_text())
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    manifest = {
        'version': 1, 'frozen': not args.allow_dirty_for_test,
        'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'git_commit': commit, 'contract': 'docs/reports/10_EVAL_CONTRACT.md v1.0',
        'gate_family': gate['params']['family'], 'gate_threshold': gate['threshold'],
        'primary_comparator': gate['primary_comparator'],
        'files': {p: sha256_file(ROOT / p) for p in pinned_paths(contract)},
        'policy': 'P5 runs once: scripts/p5_final_eval.py --suite final --release configs/release/release_v1.json',
        'privacy_guarantee_claimed': False}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'files'} | {'pinned_files': len(manifest['files'])}, indent=2))


if __name__ == '__main__':
    main()
