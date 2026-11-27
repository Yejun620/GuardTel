"""Query algebra shared by generator, audit, executor and gate (standard library only).

All archive columns are integers, so `le v` is `lt v+1` and `gt v` is `ge v+1`.
Canonical operators are therefore eq, ne, lt and ge.
"""
import json
import math

COLUMNS = ('L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES',
           'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS')
OPERATORS = ('eq', 'ne', 'lt', 'le', 'gt', 'ge')
AGGREGATES = ('count', 'sum', 'mean')
COMPLEMENT = {'eq': 'ne', 'ne': 'eq', 'lt': 'ge', 'ge': 'lt'}


def validate(query):
    aggregate = query['aggregate']
    function, column = aggregate['function'], aggregate.get('column')
    if function not in AGGREGATES:
        raise ValueError('Unsupported aggregate: ' + str(function))
    if (function == 'count') != (column is None):
        raise ValueError('COUNT uses column=null; SUM/MEAN need a column.')
    if column is not None and column not in COLUMNS:
        raise ValueError('Unknown aggregate column: ' + str(column))
    seen = set()
    for p in query.get('predicates', []):
        if p['column'] not in COLUMNS or p['operator'] not in OPERATORS:
            raise ValueError('Invalid predicate: ' + json.dumps(p))
        if type(p['value']) is not int or not math.isfinite(p['value']):
            raise ValueError('Predicate values must be integers: ' + json.dumps(p))
        if p['column'] in seen:
            raise ValueError('A column may appear at most once per query.')
        seen.add(p['column'])
    return query


def normalize_atom(predicate):
    """Return (column, operator, value) with le/gt rewritten for integer columns."""
    column, operator, value = predicate['column'], predicate['operator'], predicate['value']
    if operator == 'le':
        operator, value = 'lt', value + 1
    elif operator == 'gt':
        operator, value = 'ge', value + 1
    return column, operator, value


def atoms(query):
    return tuple(sorted(normalize_atom(p) for p in query.get('predicates', [])))


def complement(atom):
    column, operator, value = atom
    return column, COMPLEMENT[operator], value


def canonical(query):
    """Canonical identity; equal to freeze_query_split_v1.canonical for eq/ne/lt/ge queries."""
    predicates = [{'column': c, 'operator': o, 'value': v} for c, o, v in atoms(query)]
    return json.dumps({'aggregate': query['aggregate'], 'predicates': predicates},
                      sort_keys=True, separators=(',', ':'))


def column_set(query):
    return tuple(sorted(p['column'] for p in query.get('predicates', [])))


def complexity(query):
    return len(query.get('predicates', []))


def template_key(query):
    """Contract §8: complexity 1 -> column + operator; complexity 2-3 -> column set."""
    normalized = atoms(query)
    if len(normalized) == 1:
        return f'c1:{normalized[0][0]}:{normalized[0][1]}'
    return f'c{len(normalized)}:' + '+'.join(column_set(query))


def complement_siblings(atom_tuple):
    """Predicate sets that differ from atom_tuple by complementing exactly one atom."""
    for i, atom in enumerate(atom_tuple):
        yield tuple(sorted(atom_tuple[:i] + (complement(atom),) + atom_tuple[i + 1:]))
