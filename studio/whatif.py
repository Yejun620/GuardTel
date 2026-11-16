"""#2 Firewall what-if: "if we block X, how much past traffic would that have hit?"

A rule blocks flows by port (either direction or one side), by service category
and/or by protocol. Several rules combine with OR (a flow is blocked if any rule hits).
Answers come from the retained model, with per-batch spread and a trust badge.
"""
import statistics

import numpy as np

from . import ports as P
from .engine import mask
from .trust import assess

PROTO = {'TCP': 6, 'UDP': 17, 'ICMP': 1}


def rule_predicates(rule):
    """rule = {'ports': [..], 'category': str|None, 'side': 'any'|'dst'|'src', 'protocol': str|None}"""
    preds = []
    side = rule.get('side', 'any')
    if rule.get('ports'):
        col = {'any': 'ANY_PORT', 'dst': 'L4_DST_PORT', 'src': 'L4_SRC_PORT'}[side]
        preds.append({'column': col, 'operator': 'in', 'value': [int(p) for p in rule['ports']]})
    if rule.get('category'):
        cols = ['DST_CATEGORY'] if side == 'dst' else ['SRC_CATEGORY'] if side == 'src' else ['DST_CATEGORY', 'SRC_CATEGORY']
        preds.append({'column': tuple(cols), 'operator': 'category', 'value': rule['category']})
    if rule.get('protocol'):
        preds.append({'column': 'PROTOCOL', 'operator': 'eq', 'value': PROTO[rule['protocol']]})
    return preds


def rule_mask(df, rule):
    preds = rule_predicates(rule)
    plain = [p for p in preds if p['operator'] != 'category']
    m = mask(df, plain)
    for p in preds:
        if p['operator'] == 'category':
            hit = np.zeros(len(df), bool)
            for c in p['column']:
                hit |= (df[c] == p['value']).to_numpy()
            m &= hit
    return m


def describe_rule(rule):
    parts = []
    if rule.get('ports'):
        names = ', '.join(f"{p} ({P.service_of(p)})" for p in rule['ports'])
        parts.append(f"port {names}")
    if rule.get('category'):
        parts.append(f"category '{rule['category']}'")
    if rule.get('protocol'):
        parts.append(rule['protocol'])
    side = {'any': 'either direction', 'dst': 'destination side', 'src': 'source side'}[rule.get('side', 'any')]
    return 'Block ' + ' + '.join(parts or ['everything']) + f' ({side})'


def simulate(studio, rules, seeds=(101, 102, 103), rows=4000):
    per = []
    for s in seeds:
        df = studio.batch(s, rows)
        any_hit = np.zeros(len(df), bool)
        per_rule = []
        for r in rules:
            m = rule_mask(df, r)
            any_hit |= m
            per_rule.append(int(m.sum()))
        per.append({'seed': s, 'rows': len(df), 'hit': int(any_hit.sum()),
                    'flow_share': any_hit.mean(), 'bytes': float(df.loc[any_hit, 'TOTAL_BYTES'].sum()),
                    'byte_share': float(df.loc[any_hit, 'TOTAL_BYTES'].sum() / df['TOTAL_BYTES'].sum()),
                    'per_rule': per_rule})
    scale = studio.archive_rows / rows
    flows = [b['hit'] * scale for b in per]
    mean = statistics.fmean(flows)
    std = statistics.stdev(flows) if len(flows) > 1 else None
    # reuse the trust badge on the equivalent COUNT question
    trust = assess({'query': {'aggregate': {'function': 'count', 'column': None},
                              'predicates': [{'column': 'ANY_PORT', 'operator': 'in', 'value': []}]},
                    'estimate': mean, 'std': std,
                    'per_batch': [{'estimate': f, 'matching_rows': b['hit']} for f, b in zip(flows, per)]})
    return {
        'rules': [describe_rule(r) for r in rules],
        'blocked_flows': mean, 'blocked_flows_range': (min(flows), max(flows)),
        'flow_share': statistics.fmean(b['flow_share'] for b in per),
        'byte_share': statistics.fmean(b['byte_share'] for b in per),
        'blocked_bytes': statistics.fmean(b['bytes'] for b in per) * scale,
        'per_rule_flows': [statistics.fmean(b['per_rule'][i] for b in per) * scale for i in range(len(rules))],
        'archive_rows': studio.archive_rows, 'per_batch': per, 'trust': trust,
    }
