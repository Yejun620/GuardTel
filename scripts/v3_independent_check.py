"""V3-4 / V5: independent recomputation of the evaluator's point estimates.

Standard library only; imports NOTHING from guardtel. Reads the evaluator's
per_query.json and report.json, the contract JSON and gate_v1.json, then recomputes
labels, SR@coverage (tie-fractional), AURC, AUROC (O(n^2) pair counting), false
reassurance, deployment-faithful coverage/risk, H2 delta and relative reduction.
Bootstrap CIs are not recomputed (they depend on numpy's RNG stream).
Usage: python3 scripts/v3_independent_check.py --suite calibration|final
"""
import argparse
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TOL = 1e-12


def floor_for(aggregate, contract):
    taus = contract['serious_error']['tau_abs']
    return taus['count'] if aggregate == 'count' else taus['sum:IN_BYTES'] if aggregate == 'sum' else taus['mean:FLOW_DURATION_MILLISECONDS']


def label(row, contract):
    est, truth = row['estimate'], row['truth']
    if est is None:
        return None
    if truth is None:
        return True
    return abs(est - truth) > max(contract['serious_error']['tau_rel'] * abs(truth), floor_for(row['aggregate'], contract))


def answered_set_risk(items, k):
    """items: list of (score, serious) for answerable queries. Expected serious among the k lowest,
    ties broken uniformly at random (computed exactly by fractional inclusion)."""
    if k == 0:
        return None
    items = sorted(items, key=lambda t: t[0])
    total, taken, i = 0.0, 0, 0
    while taken < k:
        j = i
        while j < len(items) and items[j][0] == items[i][0]:
            j += 1
        group = items[i:j]
        need = min(len(group), k - taken)
        total += sum(1 for _, y in group if y) * need / len(group)
        taken += need
        i = j
    return total / k


def sr_at(rows, policy, coverage):
    n = len(rows)
    items = [(r['scores'][policy], r['_serious']) for r in rows if r['estimate'] is not None]
    k = min(int(math.floor(coverage * n + 0.5)), len(items))
    return answered_set_risk(items, k), k


def aurc(rows, policy):
    items = [(r['scores'][policy], r['_serious']) for r in rows if r['estimate'] is not None]
    return sum(answered_set_risk(items, k) for k in range(1, len(items) + 1)) / len(items)


def auroc(rows, policy):
    pos = [r['scores'][policy] for r in rows if r['estimate'] is not None and r['_serious']]
    neg = [r['scores'][policy] for r in rows if r['estimate'] is not None and not r['_serious']]
    wins = sum(1.0 if p > q else 0.5 if p == q else 0.0 for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def close(a, b):
    if a is None or b is None:
        return a is b
    return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--suite', choices=('calibration', 'final'), required=True)
    ap.add_argument('--dir', help='evaluator output directory (default runs/p5/<suite>)')
    args = ap.parse_args()
    out = Path(args.dir or ROOT / 'runs/p5' / args.suite)
    contract = json.loads((ROOT / 'configs/evaluation/contract_v1.json').read_text())
    gate = json.loads((ROOT / 'configs/release/gate_v1.json').read_text())
    rows = json.loads((out / 'per_query.json').read_text())
    report = json.loads((out / 'report.json').read_text())
    coverage = contract['metrics']['coverage']
    mismatches = []

    for r in rows:
        r['_serious'] = label(r, contract)
        if r['_serious'] != r['serious']:
            mismatches.append(('label', r['id'], r['_serious'], r['serious']))

    # Gate and baseline scores re-derived from the raw signals (G2 only; G1 needs the feature vector).
    params, cap = gate['params'], contract['gate']['infinite_cap']
    for r in rows:
        if r['estimate'] is None:
            continue
        s = r['scores']
        checks = [('variance_only', s['variance_only'], r['s_var']), ('disagreement_seed', s['disagreement_seed'], r['d_seed']),
                  ('disagreement_all', s['disagreement_all'], r['d_all'])]
        if params['family'] == 'G2':
            d = r[params['disagreement']]
            g2 = s['support_only'] + params['lambda'] * math.log1p(min(d, cap))
            checks.append(('guardtel_from_signals', s['guardtel'], g2))
        for name, theirs, mine in checks:
            finite_mine = 1e300 if mine == math.inf else mine
            if not close(theirs, finite_mine):
                mismatches.append(('score', r['id'], name, mine, theirs))

    serious_total = sum(1 for r in rows if r['_serious'])
    computed = {}
    for policy in ('guardtel', 'support_only', 'variance_only', 'disagreement_seed', 'disagreement_all'):
        risk, k = sr_at(rows, policy, coverage)
        items = [(r['scores'][policy], r['_serious']) for r in rows if r['estimate'] is not None]
        fr = (answered_set_risk(items, k) * k / serious_total) if serious_total else None
        t = gate['threshold'] if policy == 'guardtel' else gate['baseline_thresholds'][policy]
        chosen = [r for r in rows if r['estimate'] is not None and r['scores'][policy] <= t]
        dep_cov = len(chosen) / len(rows)
        dep_risk = sum(1 for r in chosen if r['_serious']) / len(chosen) if chosen else None
        computed[policy] = {'sr_at_coverage': risk, 'answered': k, 'false_reassurance': fr,
                            'aurc': aurc(rows, policy), 'auroc': auroc(rows, policy),
                            'deployment_coverage': dep_cov, 'deployment_risk': dep_risk}
        rep = report['policies'][policy]
        pairs = [('sr_at_coverage', rep['sr_at_coverage']), ('answered', rep['answered']),
                 ('false_reassurance', rep['false_reassurance']), ('aurc', rep['aurc']), ('auroc', rep['auroc']),
                 ('deployment_coverage', rep['deployment']['coverage']), ('deployment_risk', rep['deployment']['risk'])]
        for name, value in pairs:
            if not close(computed[policy][name], value):
                mismatches.append((policy, name, computed[policy][name], value))

    comp = gate['primary_comparator']
    delta = computed['guardtel']['sr_at_coverage'] - computed[comp]['sr_at_coverage']
    rel = 1 - computed['guardtel']['sr_at_coverage'] / computed[comp]['sr_at_coverage']
    for name, mine, theirs in [('H2.delta', delta, report['H2']['delta']),
                               ('H2.relative_reduction', rel, report['H2']['relative_reduction']),
                               ('serious_total', serious_total, report['serious_total']),
                               ('forced_abstentions', sum(r['estimate'] is None for r in rows), report['forced_abstentions'])]:
        if not close(mine, theirs):
            mismatches.append((name, mine, theirs))

    result = {'suite': args.suite, 'queries': len(rows), 'guardtel_imported': 'guardtel' in sys.modules,
              'recomputed': computed, 'h2_delta': delta, 'h2_relative_reduction': rel,
              'mismatches': mismatches, 'passed': not mismatches}
    (ROOT / 'runs/v3').mkdir(parents=True, exist_ok=True)
    (ROOT / f'runs/v3/independent_check_{args.suite}.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'suite': args.suite, 'queries': len(rows), 'mismatches': len(mismatches),
                      'guardtel_sr': computed['guardtel']['sr_at_coverage'], 'comparator_sr': computed[comp]['sr_at_coverage'],
                      'h2_delta': delta, 'passed': not mismatches}, indent=1))
    sys.exit(0 if not mismatches else 1)


if __name__ == '__main__':
    main()
