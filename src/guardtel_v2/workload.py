"""Data-free v2 workload generation and grouped split (contract v2 §3). Standard library only.

Inputs: schema, contract grids/families, and the predicate sets of already-inspected
suites (to exclude identities and complement siblings). No data rows, truths, synthetic
outputs or sealed final suites are read here.
"""
from itertools import combinations
import json
import random

from guardtel.query import COLUMNS, atoms, canonical, complement_siblings, validate

from .contract import ROOT, in_scope

AGGREGATES = {'count': {'function': 'count', 'column': None},
              'sum': {'function': 'sum', 'column': 'IN_BYTES'}}


def family_of(column, value, workload):
    for name, upper in workload['families'][column]:
        if upper is None or value < upper:
            return name
    raise ValueError(f'No family for {column}={value}')


def group_key(atom_tuple, workload):
    parts = sorted(f'{c}={family_of(c, v, workload)}' for c, _, v in atom_tuple)
    return f'c{len(atom_tuple)}:' + '+'.join(parts)


def load_suite(path):
    return json.loads((ROOT / path).read_text())['queries']


def blocked_predicate_sets(inspected):
    """Predicate sets equal to, or one complement away from, any inspected query."""
    blocked = set()
    for q in inspected:
        a = atoms(q)
        if a:
            blocked.add(a)
            blocked.update(complement_siblings(a))
    return blocked


def carried_predicate_sets(contract):
    """COUNT development queries with 1-3 predicates (contract v2 carry rule)."""
    path = contract['workload'].get('carry_development')
    if not path:
        return []
    out = []
    for q in load_suite(path):
        if q['aggregate']['function'] == 'count' and 1 <= len(q['predicates']) <= 3:
            out.append((q['id'], atoms(q)))
    return out


def _draw_atom(rng, column, workload):
    probs = workload['operator_probabilities']
    if column in workload['numeric_columns']:
        operator = 'ge' if rng.random() < probs['numeric']['ge'] else 'lt'
    else:
        operator = 'eq' if rng.random() < probs['categorical']['eq'] else 'ne'
    return column, operator, rng.choice(workload['grids'][column])


def generate_predicate_sets(contract, blocked):
    """Return [(complexity, index, atom_tuple)] in generation order."""
    workload = contract['workload']
    rng = random.Random(workload['seed'])
    accepted, out = set(), []
    for k in (1, 2, 3):
        column_sets = list(combinations(COLUMNS, k))
        rng.shuffle(column_sets)
        exhausted, pointer = set(), 0
        quota = workload['predicate_sets_per_complexity'][str(k)]
        while sum(1 for c, _, _ in out if c == k) < quota:
            if len(exhausted) == len(column_sets):
                raise RuntimeError(f'Column sets exhausted at complexity {k}')
            columns = column_sets[pointer % len(column_sets)]
            pointer += 1
            if columns in exhausted:
                continue
            for _ in range(workload['max_tries']):
                t = tuple(sorted(_draw_atom(rng, c, workload) for c in columns))
                if t in accepted or t in blocked or any(s in accepted for s in complement_siblings(t)):
                    continue
                accepted.add(t)
                out.append((k, sum(1 for c, _, _ in out if c == k) + 1, t))
                break
            else:
                exhausted.add(columns)
    return out


def assign_splits(predicate_sets, forced_development, workload):
    """Greedy deficit assignment of whole groups, per complexity, in a seeded group order."""
    names = workload['split_order']
    targets = workload['split_targets']
    rng = random.Random(workload['seed'] + 1)
    sizes = {}
    for k, _, t in predicate_sets:
        g = group_key(t, workload)
        sizes[g] = sizes.get(g, 0) + 1
    split_of = {}
    for k in (1, 2, 3):
        keys = sorted(g for g in sizes if g.startswith(f'c{k}:'))
        rng.shuffle(keys)
        n_k = sum(sizes[g] for g in keys)
        have = {s: 0 for s in names}
        for g in keys:
            if g in forced_development:
                split_of[g] = 'development'
                have['development'] += sizes[g]
        for g in keys:
            if g in split_of:
                continue
            s = max(names, key=lambda s: (targets[s] * n_k - have[s], -names.index(s)))
            split_of[g] = s
            have[s] += sizes[g]
    return split_of


def _query(identifier, aggregate, atom_tuple, split, group, pair):
    return {'id': identifier, 'aggregate': dict(AGGREGATES[aggregate]),
            'predicates': [{'column': c, 'operator': o, 'value': v} for c, o, v in atom_tuple],
            'split': split, 'group': group, 'pair': pair}


def generate(contract, inspected):
    """Return {split: [query]} for the v2 workload (generated sets plus carried development queries)."""
    workload = contract['workload']
    blocked = blocked_predicate_sets(inspected)
    carried = carried_predicate_sets(contract)
    forced = {group_key(t, workload) for _, t in carried}
    sets = generate_predicate_sets(contract, blocked)
    split_of = assign_splits(sets, forced, workload)
    aggregates = ('count', 'sum') if workload['pairs'] else ('count',)
    splits = {s: [] for s in workload['split_order']}
    for k, i, t in sets:
        g = group_key(t, workload)
        pair = f'v2_c{k}_{i:03}'
        for a in aggregates:
            splits[split_of[g]].append(_query(f'{pair}_{a}', a, t, split_of[g], g, pair))
    for source_id, t in carried:
        g = group_key(t, workload)
        pair = f'v2_carry_{source_id}'
        for a in aggregates:
            splits['development'].append(_query(f'{pair}_{a}', a, t, 'development', g, pair))
    for queries in splits.values():
        for q in queries:
            validate(q)
            if not in_scope(contract, q['aggregate']):
                raise ValueError('Aggregate out of scope: ' + q['id'])
    keys = [canonical(q) for qs in splits.values() for q in qs]
    if len(set(keys)) != len(keys):
        raise RuntimeError('Duplicate canonical identities in the generated workload')
    return splits
