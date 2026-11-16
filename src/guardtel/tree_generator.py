"""Nonprivate Chow-Liu baseline on public categorical/logarithmic domains.

Published dependence-tree method adapted to the eight telemetry fields. Not
PrivBayes, a latest-state-of-the-art claim, or a differentially private release.
"""
from collections import Counter, defaultdict
import math
import random

from .query_spec import FIELDS, validate_rows
from .retained_evidence import PORTS


def encode(column, value):
    if column == 'PROTOCOL':
        return value
    if column in FIELDS[:2]:
        return PORTS.index(value) if value in PORTS else len(PORTS)
    return value.bit_length()  # zero singleton; powers-of-two positive bins.


def fit(rows):
    validate_rows(rows)
    encoded = [[encode(c, r[c]) for c in FIELDS] for r in rows]
    n, d = len(rows), len(FIELDS)
    marginal = [Counter(r[j] for r in encoded) for j in range(d)]
    weights = {}
    for a in range(d):
        for b in range(a + 1, d):
            joint = Counter((r[a], r[b]) for r in encoded)
            weights[a, b] = sum(count / n * math.log(count * n / (marginal[a][x] * marginal[b][y]))
                                 for (x, y), count in joint.items())
    root = FIELDS.index('PROTOCOL')
    order, parents, remaining = [root], {root: None}, set(range(d)) - {root}
    while remaining:
        parent, child = min(((a, b) for a in order for b in remaining),
            key=lambda edge: (-weights[tuple(sorted(edge))], edge))
        parents[child] = parent
        order.append(child)
        remaining.remove(child)
    nodes = {}
    for j in range(d):
        distributions = defaultdict(Counter)
        if parents[j] is not None:
            for row in encoded:
                distributions[str(row[parents[j]])][row[j]] += 1
        means = {}
        if FIELDS[j] not in (*FIELDS[:2], 'PROTOCOL'):
            totals = Counter()
            for source, coded in zip(rows, encoded):
                totals[coded[j]] += source[FIELDS[j]]
            means = {str(state): [total, marginal[j][state]] for state, total in sorted(totals.items())}
        nodes[str(j)] = dict(parent=parents[j], marginal=sorted(marginal[j].items()),
            conditional={p: sorted(counts.items()) for p, counts in sorted(distributions.items())}, means=means)
    return dict(version=1, method='nonprivate_chow_liu_public_bins', rows=n,
        fields=list(FIELDS), ports=list(PORTS), order=order, nodes=nodes,
        privacy_guarantee_claimed=False,
        coarsening='Public exact common ports plus OTHER; log bins use fitted marginal bin means, with stochastic integer rounding')


def _draw(distribution, rng):
    total = sum(count for _, count in distribution)
    if not distribution or total <= 0:
        raise ValueError('Nonempty positive categorical distribution required')
    target = rng.randrange(total)
    for state, count in distribution:
        target -= count
        if target < 0:
            return state
    raise AssertionError('Invalid categorical count total')


def sample(model, seed, count):
    if (model['version'] != 1 or model['fields'] != list(FIELDS) or model['ports'] != list(PORTS)
            or type(count) is not int or count < 0 or type(seed) is not int):
        raise ValueError('Wrong tree model or sampling arguments')
    rng = random.Random(seed)
    result = []
    for _ in range(count):
        states = {}
        for j in model['order']:
            node = model['nodes'][str(j)]
            distribution = node['conditional'].get(str(states.get(node['parent'])), node['marginal'])
            states[j] = _draw(distribution, rng)
        row = {}
        for j, column in enumerate(FIELDS):
            state = states[j]
            if column == 'PROTOCOL':
                value = state
            elif column in FIELDS[:2]:
                if state < len(PORTS):
                    value = PORTS[state]
                else:
                    value = rng.randrange(65536)
                    while value in PORTS:
                        value = rng.randrange(65536)
            else:
                numerator, denominator = model['nodes'][str(j)]['means'][str(state)]
                base, remainder = divmod(numerator, denominator)
                value = base + (rng.randrange(denominator) < remainder)
            row[column] = value
        result.append(row)
    if result:
        validate_rows(result)
    return result
