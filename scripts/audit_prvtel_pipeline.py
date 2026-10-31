"""CPU audit of saved preprocessing and decoding artifacts; no retraining."""
import argparse
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'external/PrvTel'), str(ROOT / 'external/PrvTel/scripts/port2vec')]
import numpy as np
import pandas as pd
from gensim.models import KeyedVectors
import port2vec
from prvtel.ml.inference import invert_transforms


def audit(directory):
    real = pd.read_csv(directory / 'reference_input.csv')
    encoded = pd.read_parquet(directory / 'training.parquet').astype('float32')
    with (directory / 'preprocessors.pkl').open('rb') as stream:
        meta = pickle.load(stream)
    cfg = json.loads((directory / 'resolved_config.json').read_text())
    restored = invert_transforms(encoded.copy(), meta['transforms'])
    if hasattr(restored, 'compute'):
        restored = restored.compute()
    checks = {'finite_encoded': bool(np.isfinite(encoded.to_numpy()).all()),
              'finite_inverse': bool(np.isfinite(restored.to_numpy()).all())}
    details = {}
    for column in real.columns.difference(meta['embedding_columns']):
        expected = real[column].to_numpy(dtype=float)
        actual = restored[column].to_numpy(dtype=float)
        delta = np.abs(expected - actual)
        # Floating point inversion tolerates one original unit plus 0.1% magnitude.
        ok = bool((delta <= 1.0 + 1e-3 * np.abs(expected)).all())
        checks[f'inverse_{column}'] = ok
        details[column] = {'max_absolute_error': float(delta.max()),
                           'max_error_over_one_plus_value': float((delta/(1+np.abs(expected))).max())}
    wv = KeyedVectors.load(str(directory / 'word2vec.wv'))
    for column in meta['embedding_columns']:
        kind = 'PROTOCOL' if column == 'PROTOCOL' else 'PORT'
        ann, vocab = port2vec.load_ann_index(kind, embedding_size=cfg['embedding_size'], output_dir=str(directory))
        names = [f'{column}_{i}' for i in range(cfg['embedding_size'])]
        decoded = np.asarray(port2vec.invert_embeddings(ann, restored[names].to_numpy(), vocab))
        checks[f'roundtrip_{column}'] = bool((decoded == real[column].to_numpy()).all())
        # Every vocabulary token, including infrequent ports, must invert exactly.
        tokens = np.unique(real[column].to_numpy())
        vectors = np.stack([wv.get_vector(str(v)) for v in tokens])
        direct = np.asarray(port2vec.invert_embeddings(ann, vectors, vocab))
        checks[f'vocabulary_{column}'] = bool((direct == tokens).all())
        details[column] = {'roundtrip_match_fraction': float((decoded == real[column].to_numpy()).mean()),
                           'vocabulary_match_fraction': float((direct == tokens).mean())}
    synthetic = pd.read_csv(directory / 'synthetic.csv')
    checks['synthetic_schema'] = list(synthetic.columns) == list(real.columns)
    checks['synthetic_finite_nonnegative'] = bool(np.isfinite(synthetic.to_numpy()).all() and (synthetic >= 0).all().all())
    for column, maximum in [('L4_SRC_PORT', 65535), ('L4_DST_PORT', 65535), ('PROTOCOL', 255)]:
        checks[f'domain_{column}'] = bool(synthetic[column].between(0, maximum).all())
    summary = json.loads((directory / 'summary.json').read_text())
    checks['completed_run_checks'] = all(summary['checks'].values())
    return {'run': directory.name, 'passed': all(checks.values()), 'checks': checks, 'details': details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, action='append', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    reports = [audit(p) for p in args.run]
    result = {'passed': all(r['passed'] for r in reports), 'runs': reports,
              'scope': 'Artifact roundtrip/domain audit, not proof of statistical fidelity.',
              'upstream_generation_note': 'VAE_corr.generate uses decoder means for continuous fields; extra correlated noise is commented out upstream. Kept unchanged for reproduction; may limit distribution fidelity.'}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)
    if not result['passed']:
        raise SystemExit('Pipeline audit failed; downstream training must not start.')


if __name__ == '__main__':
    main()
