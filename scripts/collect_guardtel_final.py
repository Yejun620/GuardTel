"""Final synthetic features/answer sets only; raw and truth reads are forbidden."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def protect_final_features(root):
    root = Path(root).resolve()
    denied = [root / 'data', root / 'research/runs']
    names = {'development_truth.json', 'calibration_truth.json', 'validation_truth.json', 'final_truth.json',
             'pilot_selected.csv', 'pilot_raw.csv', 'reference_input.csv', 'training.parquet'}
    def guard(event, args):
        if event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.name in names or any(path.is_relative_to(p) for p in denied):
                raise PermissionError('Raw/offline final truths are forbidden in feature collection')
    sys.addaudithook(guard)


def collect(plan_path, out):
    plan_path = Path(plan_path).resolve(); out = Path(out).resolve()
    if out.parent != plan_path.parent or out.exists(): raise ValueError('Use the absent frozen output path')
    protect_final_features(ROOT)
    plan = json.loads(plan_path.read_text()); config = plan['choices']
    bundle = (ROOT / plan['bundle']).resolve()
    sys.dont_write_bytecode = True; sys.path.insert(0, str(bundle / 'src'))
    from guardtel.serving_artifacts import verify_bundle
    from guardtel.gate_features import features_from_batches
    from guardtel.generator import PrvTelGenerator
    from guardtel.saved_zero_consensus import collect_saved_support
    verified = verify_bundle(bundle)
    if verified['manifest']['artifact_version'] != config['bundle_artifact_version']:
        raise ValueError('Wrong frozen model/gate bundle')
    helper = ROOT / 'src/guardtel/final_protocol.py'
    if hashlib.sha256(helper.read_bytes()).hexdigest() != plan['source_hashes'][str(helper.relative_to(ROOT))]:
        raise ValueError('Final rule-construction helper changed')
    spec = importlib.util.spec_from_file_location('frozen_final_protocol', helper)
    protocol = importlib.util.module_from_spec(spec); spec.loader.exec_module(protocol)
    protocol.validate_choices(config)
    queries = protocol.load_final_queries(ROOT / plan['queries'])
    generator = PrvTelGenerator(bundle / 'artifacts/model', device='cpu')
    batches = [generator.sample(seed, config['rows_per_seed']) for seed in config['inference_seeds']]
    if any(len(batch) != config['rows_per_seed'] for batch in batches):
        raise ValueError('Wrong final primary sample budget')
    features = features_from_batches(batches, queries, config['reference_rows'])
    allowlist = json.loads((bundle / 'configs/evaluation/saved_zero_consensus_v1.json').read_text())
    auxiliary = collect_saved_support(bundle / 'artifacts/auxiliary', queries, allowlist)
    sets = protocol.answer_sets(queries, features, auxiliary, plan['saved_policies'])
    payload = dict(role='final', fresh_primary_inference=True, auxiliary_backend='saved_synthetic_outputs',
                   bundle_artifact_version=verified['manifest']['artifact_version'],
                   inference_seeds=config['inference_seeds'], rows_per_seed=config['rows_per_seed'],
                   reference_rows=config['reference_rows'], feature_read_guard=True,
                   workload_sha256=config['suite_sha256'], features=features, auxiliary=auxiliary, answer_sets=sets)
    with out.open('x') as stream: json.dump(payload, stream, indent=2, allow_nan=False); stream.write('\n')
    out.chmod(0o600)
    print('Final synthetic features and all answer sets collected without oracle access.', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(); collect(a.plan, a.out)
