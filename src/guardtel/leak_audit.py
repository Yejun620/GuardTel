"""Leak audit for the calibration workload (contract §3.3). Standard library only.

The final suite is parsed, never executed. This module deliberately does not
import any executor. Each check is written independently of the generator.
"""
from .query import atoms, canonical, column_set, complement_siblings, validate


def audit(calibration, development, final, contract):
    cal = contract['calibration']
    numeric = set(cal['numeric_columns'])
    ports = set(cal['port_columns'])
    ratio = cal['min_threshold_ratio']
    final_values = {}
    for q in final:
        for c, _, v in atoms(q):
            final_values.setdefault(c, set()).add(v)
    final_sets = {column_set(q) for q in final}
    free_sets = {tuple(sorted(s)) for s in cal['free_column_sets']}
    other = {canonical(q) for q in development + final}
    violations = []

    def flag(rule, query, detail):
        violations.append({'rule': rule, 'query': query['id'], 'detail': detail})

    seen = set()
    by_predicates = {}
    for q in calibration:
        validate(q)
        a = atoms(q)
        k = len(a)
        for c, o, v in a:
            if c == 'PROTOCOL':
                if k == 1:
                    flag('B', q, 'PROTOCOL atom at complexity 1')
                continue
            if v in final_values.get(c, set()):
                flag('A', q, f'{c}={v} is a final-suite value')
            if c in numeric:
                close = [f for f in final_values.get(c, set()) if max(v, f) < ratio * max(min(v, f), 1e-12)]
                if close:
                    flag('A', q, f'{c} threshold {v} within factor {ratio} of final {sorted(close)}')
        if k == 1:
            c, o, _ = a[0]
            if (c in numeric and o != 'lt') or (c in ports and o != 'ne') or c not in numeric | ports:
                flag('template', q, f'complexity-1 atom {a[0]} not lt(numeric)/ne(port)')
        else:
            s = column_set(q)
            if s in final_sets:
                flag('template', q, f'column set {s} is used by the final suite')
            if s not in free_sets:
                flag('template', q, f'column set {s} not in the contract free list')
        key = canonical(q)
        if key in other:
            flag('D', q, 'canonical overlap with development/final')
        if key in seen:
            flag('D', q, 'duplicate within calibration')
        seen.add(key)
        by_predicates.setdefault(a, []).append(q['id'])
    for a, ids in by_predicates.items():
        for sibling in complement_siblings(a):
            if sibling in by_predicates and a < sibling:
                violations.append({'rule': 'C', 'query': ids[0],
                                   'detail': f'complement sibling of {by_predicates[sibling][0]}'})
    return {'checked_queries': len(calibration), 'final_queries_parsed': len(final),
            'final_queries_executed': 0, 'violations': violations, 'passed': not violations}
