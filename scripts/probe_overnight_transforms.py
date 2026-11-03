"""Validate an explicit upstream log_minmax configuration without touching the original."""
import argparse
import copy
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'external/PrvTel')]
import dask
import dask.dataframe as dd
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from prvtel.data.preprocessing import preprocess_large_data
from prvtel.ml.inference import invert_transforms

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    cfg = json.loads((ROOT / 'configs/nf_unsw_nb15_v2/pilot_nonprivate.json').read_text())
    cfg['transforms']['custom'][0]['method'] = 'log_minmax'
    cfg['training']['epochs'] = 100
    cfg['scope'] = 'Non-private configuration variant: log_minmax replaces lossy GMM_log; upstream source/model/loss unchanged. Not an exact paper reproduction.'
    base = ROOT / 'runs/nf_unsw_nb15_v2/pilot_nonprivate_seed42'
    real = pd.read_csv(base / 'reference_input.csv')
    encoded = pd.read_parquet(base / 'training.parquet')
    # Reuse exact original embeddings after inversion; probe only transforms here.
    import pickle
    with (base / 'preprocessors.pkl').open('rb') as stream:
        meta = pickle.load(stream)
    original_inverse = invert_transforms(encoded.copy(), meta['transforms'])
    transformed = real.drop(columns=cfg['embedding_columns']).copy()
    for column in cfg['embedding_columns']:
        names = [f'{column}_{i}' for i in range(cfg['embedding_size'])]
        transformed[names] = original_inverse[names].to_numpy()
    with dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
        processed, transforms, num_conts, num_cats = preprocess_large_data(
            dd.from_pandas(transformed, npartitions=1), cont_cols=list(transformed.columns),
            cat_cols=[], pre_proc_config=copy.deepcopy(cfg['transforms']))
        values = processed.compute().astype('float32')
        recovered = invert_transforms(values.copy(), transforms)
    checks = {'finite_encoded': bool(np.isfinite(values.to_numpy()).all()),
              'finite_inverse': bool(np.isfinite(recovered.to_numpy()).all())}
    errors = {}
    for column in transformed:
        expected = transformed[column].to_numpy(dtype=float)
        actual = recovered[column].to_numpy(dtype=float)
        delta = np.abs(actual-expected)
        tolerance = (1.0 + 1e-3*np.abs(expected)) if column in real.columns else (1e-6+1e-4*np.abs(expected))
        checks[column] = bool((delta <= tolerance).all())
        errors[column] = float(delta.max())
    result = {'passed': all(checks.values()), 'checks': checks, 'max_absolute_errors': errors,
              'num_continuous': num_conts, 'num_categories': num_cats, 'config': cfg,
              'note': 'Explicit preprocessing configuration variant; does not fix the original GMM implementation or prove model fidelity.'}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2), flush=True)
    if not result['passed']:
        raise SystemExit('Alternative preprocessing audit failed')

if __name__ == '__main__':
    main()
