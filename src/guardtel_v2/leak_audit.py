"""Leak audit for the v2 workload (contract v2 §3.4). Standard library only.

Written independently of guardtel_v2.workload: group keys are recomputed here from the
contract. Protected suites (e.g. a sealed final) are parsed, never executed.
"""
from guardtel.query import atoms, canonical, complement_siblings, validate

from .contract import in_scope

CANONICAL_OPERATORS = {'eq', 'ne', 'lt', 'ge'}


def _family(column, value, families):
    for name, upper in families[column]:
        if upper is None or value < upper:
            return name
    return None


def _group(atom_tuple, families):
    return 'c%d:%s' % (len(atom_tuple), '+'.join(sorted(
        '%s=%s' % (c, _family(c, v, families)) for c, _, v in atom_tuple)))


def audit(splits, inspected, contract, protected=()):
    workload = contract['workload']
    families = workload['families']
    violations = []

    def flag(rule, qid, detail):
        violations.append({'rule': rule, 'query': qid, 'detail': detail})

    inspected_sets = {atoms(q) for q in inspected if q.get('predicates')}
    protected_keys = {canonical(q) for q in protected}
    protected_sets = {atoms(q) for q in protected if q.get('predicates')}
    seen_keys = {}
    group_splits = {}
    pairs = {}
    set_split = {}
    for split, queries in splits.items():
        if split not in workload['split_order']:
            flag('V0', None, f'unknown split {split}')
        for q in queries:
            qid = q.get('id')
            try:
                validate(q)
            except ValueError as error:
                flag('V1', qid, str(error))
                continue
            a = atoms(q)
            if not 1 <= len(a) <= 3:
                flag('V1', qid, f'complexity {len(a)} outside 1-3')
            if not in_scope(contract, q['aggregate']):
                flag('V1', qid, 'aggregate outside the contract scope')
            if any(o not in CANONICAL_OPERATORS for _, o, _ in a):
                flag('V1', qid, 'non-canonical operator')
            if q.get('split') != split:
                flag('V1', qid, f'split field {q.get("split")} != file {split}')
            key = canonical(q)
            if key in seen_keys:
                flag('V2', qid, f'canonical duplicate of {seen_keys[key]}')
            seen_keys[key] = qid
            g = _group(a, families)
            if q.get('group') != g:
                flag('V5', qid, f'group field {q.get("group")} != recomputed {g}')
            group_splits.setdefault(g, set()).add(split)
            pairs.setdefault(a, []).append((split, q['aggregate']['function'], qid))
            if a in set_split and set_split[a] != split:
                flag('V3', qid, f'predicate set split across {set_split[a]} and {split}')
            set_split.setdefault(a, split)
            if split in ('calibration', 'final') and (a in inspected_sets or any(
                    s in inspected_sets for s in complement_siblings(a))):
                flag('V6', qid, 'equal to or complement sibling of an inspected query')
            if key in protected_keys or a in protected_sets or any(
                    s in protected_sets for s in complement_siblings(a)):
                flag('V7', qid, 'overlaps a protected suite (identity, predicate set or complement)')
    if workload['pairs']:
        for a, members in pairs.items():
            functions = sorted(f for _, f, _ in members)
            if functions != ['count', 'sum']:
                flag('V3', members[0][2], f'predicate set has aggregates {functions}, expected count+sum')
    sets = set(pairs)
    for a in sets:
        for s in complement_siblings(a):
            if s in sets and a < s:
                flag('V4', pairs[a][0][2], f'complement sibling of {pairs[s][0][2]}')
    for g, where in group_splits.items():
        if len(where) > 1:
            flag('V5', None, f'group {g} appears in {sorted(where)}')
    counts = {s: len(qs) for s, qs in splits.items()}
    total = sum(counts.values())
    return {'checked_queries': total, 'by_split': counts,
            'split_shares': {s: round(n / total, 4) if total else None for s, n in counts.items()},
            'groups': len(group_splits), 'inspected_parsed': len(inspected),
            'protected_parsed': len(protected), 'protected_executed': 0,
            'violations': violations, 'passed': not violations}
