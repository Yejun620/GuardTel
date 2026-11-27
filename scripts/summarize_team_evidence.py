#!/usr/bin/env python3
"""Reconcile published team evidence without pooling incompatible workloads."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]


def source(relative):
    p = ROOT/relative
    return dict(path=relative, sha256=hashlib.sha256(p.read_bytes()).hexdigest())


def main():
    out = ROOT/'runs/team_research_2026-11-26'
    entries = []
    ours_path = 'runs/team_final_2026-11-22/report.json'
    ours = json.loads((ROOT/ours_path).read_text())
    for policy in ('answer_all', 'g2', 'summary_only', 'hybrid'):
        metrics = ours['mean_per_seed'][policy]
        entries.append(dict(group='team_final144', owner='Jungu/Yejun/Sunghyun integration', method=policy,
            dataset='NF-UNSW-NB15-v2 retained training archive', rows=100000, questions=144,
            aggregates=['COUNT', 'SUM(IN_BYTES)'], evaluation='closed_final', seed_aggregation='mean of42/43/44 rates',
            coverage=metrics['coverage']['mean'], risk=metrics['serious_rate_among_answers']['mean'],
            error_definition='abs(error)>max(0.5*abs(truth), count10 or sum49368.737)', source=source(ours_path), **dict(privacy_guarantee_claimed=False)))
    prefix = 'team_workspaces/bilol-calibration/'
    p = prefix+'docs/results/guardtel_final_v1/summary.json'
    doc = json.loads((ROOT/p).read_text())
    for policy in ('v1', 'candidate'):
        m = doc[policy]
        entries.append(dict(group='bilol_final96', owner='Bilol', method=policy, rows=20000, questions=96,
            dataset='NF-UNSW-NB15-v2 retained training archive', evaluation='closed_final',
            aggregates=['COUNT', 'SUM', 'MEAN'], seed_aggregation='single primary42; auxiliaries43/44 are not repeated primary trials',
            coverage=m['coverage'], risk=m['serious_error_rate'],
            error_definition='Source stabilized relative error threshold0.5, denominator floor1; not the team absolute floors',
            source=source(p), privacy_guarantee_claimed=False))
    p = prefix+'docs/results/simple_evidence_v1/summary.json'
    doc = json.loads((ROOT/p).read_text())
    for policy in ('summary_only', 'simple_variance', 'simple_summary_fallback', 'learned_summary_fallback'):
        m, c = doc['metrics'][policy], doc['storage'][policy]
        entries.append(dict(group='bilol_simple360', owner='Bilol', method=policy,
            dataset='NF-UNSW-NB15-v2 retained training archive', rows=20000, questions=360,
            aggregates=['COUNT', 'SUM', 'MEAN'], evaluation='fresh_development',
            coverage=m['coverage'], risk=m['serious_error_rate'], answered=m['answered'], serious_errors=m['serious_answered'],
            retained_component_bytes=c['retained_bytes'], storage_scope='Logical components plus source inventory; shared runtime excluded; not installed service bytes',
            error_definition='Source stabilized relative-error rule; retain source undefined-MEAN handling',
            seed_aggregation='tree model with five4096-row generated batches; no three-primary-seed mean',
            source=source(p), privacy_guarantee_claimed=False))
    p = 'sunghyun_lab/guard3/RESULTS.md'
    for method, coverage, risk in [('spread_only', .776, .276), ('v2_R1', .781, .268)]:
        entries.append(dict(group='sunghyun_v2_196', owner='Sunghyun', method=method,
            dataset='NF-UNSW-NB15-v2 retained training archive', rows=20000, questions=196,
            aggregates=['COUNT', 'SUM(IN_BYTES)', 'MEAN(IN_BYTES)'], evaluation='branch_test_once',
            coverage=coverage, risk=risk, reported_precision='Rounded percentages from committed report',
            error_definition='Source GuardTel-3 grading; aggregate mix and summary support differ from final144',
            seed_aggregation='single primary42', source=source(p), privacy_guarantee_claimed=False))
    diag = json.loads((ROOT/'runs/team_cpu_diagnostics_2026-11-21/offline_truth_query_breakdown.json').read_text())['results']['100k']
    combined = {}
    for seed, report in diag.items():
        for key, item in report['breakdown'].items():
            if key.startswith('development/'):
                row = combined.setdefault(key, dict(queries=0, answered=0, serious=0))
                for field in row: row[field] += item[field]
    result = dict(entries=entries, cross_group_ranking_valid=False,
        conclusions=['Compare methods within the same group. Different query mixes, error floors and seed aggregation prevent a global ranking.',
                     'Bilol already shows a strong simple+summary comparison; reusing that lesson motivates the new matched CPU controls.',
                     'Sunghyun identifies limited summary coverage and stable shared bias, matching the current general-query diagnosis.'],
        old_development_diagnosis=combined,
        diagnosis_source=source('runs/team_cpu_diagnostics_2026-11-21/offline_truth_query_breakdown.json'),
        historical_report_missing=['runs/p2/signal_study.json', 'runs/v3/negative_controls.json',
                                   'runs/v3/independent_check_calibration.json', 'runs/v3/serving_independence.json'],
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
    (out/'team_evidence.json').write_text(json.dumps(result, indent=2)+'\n')
    print('Reconciled',len(entries),'methods in four explicitly separate evidence groups.')


if __name__ == '__main__':
    main()
