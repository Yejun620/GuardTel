"""Seal development rankings in a process that cannot open truth or raw records."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))


def guard(event, args):
    if event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0])).resolve()
        if (path.name.endswith('_truth.json') or path.name in
                {'pilot_selected.csv', 'pilot_raw.csv', 'training.parquet', 'reference_input.csv',
                 'comparison.json', 'validation_report.json', 'fitted.json'}
                or path.is_relative_to(ROOT/'data') or path.is_relative_to(ROOT/'research')
                or path.is_relative_to(ROOT/'runs/guardtel_final')
                or path.is_relative_to(ROOT/'configs/evaluation/query_split_v1')
                or path.is_relative_to(ROOT/'docs/results')):
            raise PermissionError('Offline/final data forbidden in reliability scoring: '+str(path))


def collect(out):
    sys.addaudithook(guard)
    from guardtel.calibration_workload import load, write_new
    from guardtel.reliability_experiment import freeze_role, thresholds_from_calibration

    def read(path):
        return json.loads(Path(path).read_text())

    plan = read(out/'plan.json')
    for name, expected in plan['source_hashes'].items():
        # Only source identities, never private truth/metric content.
        from guardtel.calibration_workload import digest
        if digest(ROOT/name) != expected:
            raise ValueError('Scoring source drift: '+name)
    for name, expected in plan['synthetic_input_hashes'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Synthetic input drift: '+name)
    config = read(ROOT/'configs/evaluation/reliability_score_v1.json')
    models = read(out/'parameters.json')
    queries = load(enforce_reserved=False)  # Hash-checked development catalogues only.
    inputs = {}
    for role in ('calibration', 'validation'):
        primary = read(ROOT/f'runs/guardtel_calibration/fresh_v1/{role}_features.json')
        folder = 'saved_zero_consensus_v1' if role == 'calibration' else 'saved_consensus_validation_v1'
        auxiliary = read(ROOT/f'runs/guardtel_calibration/{folder}/auxiliary_features.json')
        if primary['role'] != role or auxiliary['role'] != role:
            raise ValueError('Wrong development feature role')
        inputs[role] = (primary['features'], auxiliary['features'])
    thresholds = thresholds_from_calibration(queries['calibration'], *inputs['calibration'], models,
                                              config['calibration_threshold_target'])
    result = {role: freeze_role(queries[role], *inputs[role], models, thresholds,
                                config['secondary_quota_targets']) for role in ('calibration', 'validation')}
    write_new(out/'frozen_decisions.json', dict(roles=result, thresholds=thresholds,
              truth_reads_blocked=True, validation_labels_parsed=False, final_queries_evaluated=False))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    collect(p.parse_args().out.resolve())
