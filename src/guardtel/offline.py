"""Offline evaluation helpers shared by P3 selection and the P5 evaluator. OFFLINE ONLY.

Serving signals come from ServingContext; labels come from oracle truths.
"""
import json

from . import metrics as M
from .contract import ROOT, sha256_file
from .oracle import support_bin, truths as oracle_truths
from .query import column_set, template_key


def calibration_truths(contract):
    path = ROOT / 'runs/oracle/calibration_v1_truth.json'
    if sha256_file(path) != contract['suites']['calibration']['truth_sha256']:
        raise ValueError('Calibration truth checksum mismatch.')
    return json.loads(path.read_text())['answers']


def label_records(queries, signals, truths, contract):
    records = []
    for q, s in zip(queries, signals):
        t = truths[q['id']]
        err = None if s['estimate'] is None or t['truth'] is None else abs(s['estimate'] - t['truth'])
        records.append({
            'id': q['id'], 'query': q, 'template': template_key(q), 'column_set': '+'.join(column_set(q)),
            'complexity': len(q['predicates']), 'aggregate': q['aggregate']['function'],
            'true_support': t['true_support'], 'support_bin': support_bin(t['true_support'], contract),
            'truth': t['truth'], 'estimate': s['estimate'], 'answerable': s['answerable'],
            'abs_error': err, 'rel_error': err / abs(t['truth']) if err is not None and t['truth'] else None,
            'serious': M.serious(s['estimate'], t['truth'], q, contract),
            'signal': s})
    return records


def suite_records(queries, ctx, contract, truths=None):
    signals = [ctx.describe(q) for q in queries]
    if truths is None:
        truths = oracle_truths(queries, contract)
    return label_records(queries, signals, truths, contract)


def fold_assignment(records, contract):
    """Contract §8: template-grouped folds; group order shuffled with the CV seed."""
    import numpy as np
    groups = sorted({r['template'] for r in records})
    order = np.random.default_rng(contract['gate']['cv_seed']).permutation(len(groups))
    fold_of = {groups[g]: i % contract['gate']['cv_folds'] for i, g in enumerate(order)}
    return [fold_of[r['template']] for r in records]
