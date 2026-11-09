"""Guarded support collection on validation definitions only; no truth inputs."""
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
    path = workload.DIRECTORY / 'validation.json'
    manifest = json.loads((workload.DIRECTORY / 'manifest.json').read_text())
    if workload.digest(path) != manifest['sha256']['validation.json']:
        raise ValueError('Validation catalogue drift')
    queries = json.loads(path.read_text())
    if queries['role'] != 'validation' or len(queries['queries']) != 180:
        raise ValueError('Only the complete validation catalogue is admitted')
    directory = ROOT / 'examples/development_evaluation'
    start = time.perf_counter()
    # Preserve the old allowlist's historical role tag. Query-role authorization
    # comes from the new validation protocol and the explicit catalogue above.
    features = collect_saved_support(directory, queries['queries'], config)
    payload = dict(role='validation', backend='saved_synthetic_outputs', fresh_vae_inference=False,
                   feature_read_guard=True, final_queries_evaluated=False,
                   source_config_sha256=workload.digest(CONFIG), workload_sha256=workload.digest(path),
                   auxiliary_outputs=config['outputs'], features=features,
                   extra_synthetic_records=sum(o['rows'] for o in config['outputs']),
                   extra_csv_bytes=sum((directory / o['file']).stat().st_size for o in config['outputs']),
                   extraction_seconds=time.perf_counter() - start)
    workload.write_new(out, payload); out.chmod(0o600)
    print('Validation support from two fixed saved synthetic outputs; no truth or fresh inference.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--out', type=Path, required=True)
    collect(p.parse_args().out)
