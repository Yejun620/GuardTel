"""Generate calibration_v1 from schema, contract grids and free column sets only.

No data rows, oracle answers or synthetic outputs are read. The final suite is
parsed only to exclude its canonical identities (Rule D). Contract §3.
Usage: python scripts/p1_make_calibration.py [--out DIR]
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.contract import load_contract  # noqa: E402
from guardtel.query import atoms, canonical, complement_siblings, template_key  # noqa: E402

AGG_ORDER = [('count', None), ('sum', 'IN_BYTES'), ('mean', 'FLOW_DURATION_MILLISECONDS')]
MAX_TRIES = 10000


def agg_key(function, column):
    return 'count' if function == 'count' else f'{function}:{column}'


def make_query(identifier, function, column, atom_tuple):
    return {'id': identifier, 'aggregate': {'function': function, 'column': column},
            'predicates': [{'column': c, 'operator': o, 'value': v} for c, o, v in atom_tuple]}


def generate(contract):
    cal = contract['calibration']
    rng = random.Random(cal['seed'])
    grids, numeric, ports = cal['grids'], cal['numeric_columns'], cal['port_columns']
    probs = cal['complexity23_operator_probabilities']
    taken = set()
    for suite in ('development', 'final'):
        for q in json.loads((ROOT / contract['suites'][suite]['path']).read_text())['queries']:
            taken.add(canonical(q))
    predicate_sets = set()
    queries = []

    def accept(identifier, function, column, atom_tuple):
        q = make_query(identifier, function, column, atom_tuple)
        key = canonical(q)
        if key in taken or any(s in predicate_sets for s in complement_siblings(atom_tuple)):
            return False
        taken.add(key)
        predicate_sets.add(atom_tuple)
        queries.append(q)
        return True

    def draw_atom(column):
        if column in numeric:
            operator = 'ge' if rng.random() < probs['numeric']['ge'] else 'lt'
        else:
            operator = 'eq' if rng.random() < probs['categorical']['eq'] else 'ne'
        return column, operator, rng.choice(grids[column])

    for k in (1, 2, 3):
        pointer = 0
        sets = [tuple(s) for s in cal['free_column_sets'] if len(s) == k]
        for function, column in AGG_ORDER:
            quota = cal['per_complexity'][agg_key(function, column)]
            got = 0
            if k == 1:
                pool = [(c, cal['complexity1_operators']['numeric'], v) for c in numeric for v in grids[c]]
                pool += [(c, cal['complexity1_operators']['port'], v) for c in ports for v in grids[c]]
                rng.shuffle(pool)
                for atom in pool:
                    if got == quota:
                        break
                    if accept(f'cal_c1_{function}_{got + 1:03}', function, column, (atom,)):
                        got += 1
            else:
                while got < quota:
                    columns = sets[pointer % len(sets)]
                    for _ in range(MAX_TRIES):
                        atom_tuple = tuple(sorted(draw_atom(c) for c in columns))
                        if accept(f'cal_c{k}_{function}_{got + 1:03}', function, column, atom_tuple):
                            break
                    else:
                        raise RuntimeError(f'Could not fill column set {columns}')
                    got += 1
                    pointer += 1
            if got != quota:
                raise RuntimeError(f'Insufficient queries for complexity {k}, {function}')
    return queries


def summary(queries):
    counts, templates = {}, {}
    for q in queries:
        k = len(q['predicates'])
        name = agg_key(q['aggregate']['function'], q['aggregate']['column'])
        counts.setdefault(str(k), {}).setdefault(name, 0)
        counts[str(k)][name] += 1
        t = template_key(q)
        templates[t] = templates.get(t, 0) + 1
    return counts, dict(sorted(templates.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(ROOT / 'configs/evaluation/calibration_v1'))
    parser.add_argument('--fixed-timestamp', help='testing only: deterministic manifest timestamp')
    args = parser.parse_args()
    contract = load_contract()
    queries = generate(contract)
    assert len(queries) == contract['suites']['calibration']['size']
    assert len({canonical(q) for q in queries}) == len(queries)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    payload = {'scope': 'Calibration workload v1 (contract §3). Used for the P2 signal study, gate fitting, '
                        'selection and thresholds. Truths are computed offline only.',
               'privacy_guarantee_claimed': False, 'queries': queries}
    text = json.dumps(payload, indent=2) + '\n'
    (out / 'queries.json').write_text(text)
    counts, templates = summary(queries)
    manifest = {
        'version': 1,
        'created_at': args.fixed_timestamp or datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'generator': 'scripts/p1_make_calibration.py',
        'seed': contract['calibration']['seed'],
        'generation_inputs': 'Schema, contract grids, free column sets (R6) and canonical identities of '
                             'development/final (parsed only). No data rows, oracle answers or synthetic outputs.',
        'queries_sha256': hashlib.sha256(text.encode()).hexdigest(),
        'count': len(queries), 'by_complexity_and_aggregate': counts, 'by_template': templates,
        'contract': 'docs/reports/10_EVAL_CONTRACT.md §3'}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({k: manifest[k] for k in ('queries_sha256', 'count', 'by_complexity_and_aggregate')}, indent=2))


if __name__ == '__main__':
    main()
