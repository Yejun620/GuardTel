"""Generate the v2 workload (contract v2 §3) and audit it before writing anything.

Data-free: reads the draft contract and the inspected suites (v1 development and
calibration) only. Protected suites listed in the contract are parsed by the audit,
never executed. Truths are NOT computed here; that happens only after the freeze.
Usage: python scripts/v2_make_workload.py --out DIR [--fixed-timestamp TS]
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel_v2.contract import CONTRACT_V2_PATH, load_contract_v2, sha256_file  # noqa: E402
from guardtel_v2.leak_audit import audit  # noqa: E402
from guardtel_v2.workload import generate, load_suite  # noqa: E402


def counts(queries):
    out = {}
    for q in queries:
        k = str(len(q['predicates']))
        out.setdefault(k, {}).setdefault(q['aggregate']['function'], 0)
        out[k][q['aggregate']['function']] += 1
    return dict(sorted(out.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--contract', default=str(CONTRACT_V2_PATH))
    parser.add_argument('--fixed-timestamp', help='testing only: deterministic manifest timestamp')
    args = parser.parse_args()
    contract = load_contract_v2(args.contract)
    workload = contract['workload']
    inspected = [q for path in workload['inspected_suites'] for q in load_suite(path)]
    protected = [q for path in workload['protected_suites'] for q in load_suite(path)]
    splits = generate(contract, inspected)
    report = audit(splits, inspected, contract, protected)
    if not report['passed']:
        print(json.dumps(report['violations'][:20], indent=2))
        raise SystemExit('Leak audit failed; nothing written.')
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    files = {}
    for split, queries in splits.items():
        text = json.dumps({'scope': f'GuardTel v2 workload, {split} split (contract v2 §3). '
                                    'Truths are computed offline only, after the freeze.',
                           'split': split, 'privacy_guarantee_claimed': False, 'queries': queries},
                          indent=2) + '\n'
        (out / f'{split}.json').write_text(text)
        files[split] = {'file': f'{split}.json', 'sha256': hashlib.sha256(text.encode()).hexdigest(),
                        'count': len(queries), 'pairs': len({q['pair'] for q in queries}),
                        'groups': len({q['group'] for q in queries}),
                        'by_complexity_and_aggregate': counts(queries)}
    (out / 'leak_audit.json').write_text(json.dumps(report, indent=2) + '\n')
    manifest = {
        'version': 1, 'status': contract['status'],
        'created_at': args.fixed_timestamp or datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'generator': 'scripts/v2_make_workload.py', 'seed': workload['seed'],
        'contract': {'path': str(Path(args.contract).resolve().relative_to(ROOT)),
                     'sha256': sha256_file(args.contract), 'version': contract['version']},
        'inputs': {p: sha256_file(ROOT / p) for p in workload['inspected_suites'] + workload['protected_suites']},
        'generation_inputs': 'Schema, contract grids/families, inspected and protected suites (parsed only). '
                             'No data rows, truths or synthetic outputs.',
        'splits': files, 'leak_audit_passed': True, 'privacy_guarantee_claimed': False}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({s: {k: v for k, v in f.items() if k != 'file'} for s, f in files.items()}, indent=2))


if __name__ == '__main__':
    main()
