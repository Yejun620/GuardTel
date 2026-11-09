"""Guarded worker for saved synthetic support, calibration definitions only."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel import calibration_workload as workload
from guardtel.feature_boundary import protect_feature_process
from guardtel.saved_zero_consensus import collect_saved_support

CONFIG = ROOT / 'configs/evaluation/saved_zero_consensus_v1.json'


def collect(out):
    out = Path(out).resolve()
    if not out.is_relative_to(ROOT / 'runs') or not out.parent.is_dir():
        raise ValueError('Write only to an existing ignored run directory')
    if out.exists():
        raise FileExistsError(out)
    protect_feature_process(ROOT)
    config = json.loads(CONFIG.read_text())
    queries_path = workload.DIRECTORY / 'calibration.json'
    manifest = json.loads((workload.DIRECTORY / 'manifest.json').read_text())
    if workload.digest(queries_path) != manifest['sha256']['calibration.json']:
        raise ValueError('Calibration catalogue drift')
    payload = json.loads(queries_path.read_text())
    if payload['role'] != 'calibration' or len(payload['queries']) != 180:
        raise ValueError('Only the complete calibration catalogue is admitted')
    directory = ROOT / 'examples/development_evaluation'
    start = time.perf_counter()
    features = collect_saved_support(directory, payload['queries'], config)
    result = dict(role='calibration', backend='saved_synthetic_outputs',
                  fresh_vae_inference=False, feature_read_guard=True,
                  final_queries_evaluated=False, config_sha256=workload.digest(CONFIG),
                  workload_sha256=workload.digest(queries_path),
                  auxiliary_outputs=config['outputs'], features=features,
                  extra_synthetic_records=sum(o['rows'] for o in config['outputs']),
                  extra_csv_bytes=sum((directory / o['file']).stat().st_size for o in config['outputs']),
                  extraction_seconds=time.perf_counter() - start)
    workload.write_new(out, result); out.chmod(0o600)
    print('Collected calibration support from two fixed saved synthetic outputs; no fresh inference.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    collect(p.parse_args().out)
