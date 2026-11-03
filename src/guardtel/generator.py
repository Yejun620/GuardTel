"""Fresh PrvTel generation from a verified, non-private retained artifact bundle."""
import hashlib
import json
import pickle
import random
import sys
import threading
from pathlib import Path

_LOCK = threading.RLock()  # serialize RNG use across adapter instances

class PrvTelGenerator:
    def __init__(self, artifact_dir, device='cpu', batch_size=512):
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError('batch_size must be a positive integer')
        self.root = Path(artifact_dir).resolve()
        repo = Path(__file__).resolve().parents[2]
        release = json.loads((repo/'configs/inference/team_model.json').read_text())
        manifest_bytes = (self.root/'manifest.json').read_bytes()
        if hashlib.sha256(manifest_bytes).hexdigest() != release['manifest_sha256']:
            raise ValueError('Unrecognized artifact manifest')
        manifest = json.loads(manifest_bytes)
        for name, info in manifest['files'].items():
            p = self.root/name
            if p.is_symlink() or p.resolve().parent != self.root:
                raise ValueError('Unsafe artifact path')
            if hashlib.sha256(p.read_bytes()).hexdigest() != info['sha256']:
                raise ValueError(f'Artifact checksum mismatch: {name}')
        # These pickles are trusted project artifacts, verified before deserialization.
        sys.path.insert(0, str(repo/'external/PrvTel'))
        import torch
        from prvtel.ml.training import init_model
        from annoy import AnnoyIndex
        if device not in ('cpu', 'cuda'):
            raise ValueError('device must be cpu or cuda')
        if device == 'cuda' and not torch.cuda.is_available():
            raise RuntimeError('CUDA unavailable; use device="cpu"')
        with (self.root/'model_init_params.pkl').open('rb') as f:
            params = pickle.load(f)
        with (self.root/'preprocessors.pkl').open('rb') as f:
            self.pre = pickle.load(f)
        cfg = json.loads((self.root/'resolved_config.json').read_text())
        self.dim = cfg['embedding_size']
        self.model = init_model(**params, device=device)
        self.model.load_state_dict(torch.load(self.root/'model.pth', map_location=device, weights_only=True), strict=True)
        self.model.eval()
        self.device, self.batch_size = device, batch_size
        self.artifact_version = manifest['artifact_version']
        self.columns = self.pre['source_columns']
        self.ann = {}
        for kind in ('PORT', 'PROTOCOL'):
            prefix = f'{kind}_dim{self.dim}_trees100'
            index = AnnoyIndex(self.dim, 'angular')
            index.load(str(self.root/f'{prefix}_ann.ann'))
            vocab = json.loads((self.root/f'{prefix}_idx_map.json').read_text())
            self.ann[kind] = index, vocab

    def sample(self, seed, n_rows):
        if type(n_rows) is not int or n_rows < 0:
            raise ValueError('n_rows must be a nonnegative integer')
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('seed must be an integer in [0, 2**32)')
        if n_rows == 0:
            return []
        import torch
        import numpy as np
        import dask
        from threadpoolctl import threadpool_limits
        from prvtel.ml.inference import _generate_chunk
        embeddings = self.pre['embedding_columns']
        names = {col: [f'{col}_{i}' for i in range(self.dim)] for col in embeddings}
        output_cols = [c for c in self.columns if c not in embeddings]
        output_cols += [n for col in embeddings for n in names[col]]
        records = []
        with _LOCK:
            np_state, py_state = np.random.get_state(), random.getstate()
            devices = [torch.cuda.current_device()] if self.device == 'cuda' else []
            try:
                with torch.random.fork_rng(devices=devices), dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
                    torch.random.default_generator.manual_seed(seed)
                    if self.device == 'cuda':
                        torch.cuda.manual_seed(seed)
                    np.random.seed(seed)
                    random.seed(seed)
                    for start in range(0, n_rows, self.batch_size):
                        size = min(self.batch_size, n_rows-start)
                        frame = _generate_chunk(self.model, self.pre['transforms'], size, self.batch_size,
                                                self.pre['encoded_columns'], output_cols)
                        for col in embeddings:
                            index, vocab = self.ann['PROTOCOL' if col == 'PROTOCOL' else 'PORT']
                            frame[col] = [int(vocab[str(index.get_nns_by_vector(v, 1)[0])])
                                          for v in frame[names[col]].to_numpy()]
                        frame = frame[self.columns]
                        if not np.isfinite(frame.to_numpy(dtype=float)).all():
                            raise RuntimeError('Nonfinite generated output')
                        for col in self.columns:
                            frame[col] = np.rint(frame[col]).clip(lower=0).astype('int64')
                        records.extend(frame.to_dict(orient='records'))
            finally:
                np.random.set_state(np_state)
                random.setstate(py_state)
        return records
