"""CPU generator for explicitly pinned project bundles outside the frozen release."""
import hashlib
import json
import pickle
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.generator import PrvTelGenerator


class NativeBundleGenerator(PrvTelGenerator):
    def __init__(self, artifact_dir, expected_manifest_sha256, batch_size=512):
        self.root = Path(artifact_dir).resolve()
        data = (self.root / 'manifest.json').read_bytes()
        if not expected_manifest_sha256 or hashlib.sha256(data).hexdigest() != expected_manifest_sha256:
            raise ValueError('Bundle manifest checksum mismatch')
        manifest = json.loads(data)
        for name, info in manifest['files'].items():
            path = self.root / name
            if path.is_symlink() or path.resolve().parent != self.root:
                raise ValueError('Unsafe bundle path')
            if hashlib.sha256(path.read_bytes()).hexdigest() != info['sha256']:
                raise ValueError('Bundle file changed: ' + name)
        required = {'model.pth','model_init_params.pkl','preprocessors.pkl','resolved_config.json'}
        if not required <= set(manifest['files']):
            raise ValueError('Missing pinned model files')
        sys.path.insert(0, str(ROOT / 'external/PrvTel'))
        import torch
        from annoy import AnnoyIndex
        from prvtel.ml.training import init_model
        with (self.root / 'model_init_params.pkl').open('rb') as stream:
            params = pickle.load(stream)
        with (self.root / 'preprocessors.pkl').open('rb') as stream:
            self.pre = pickle.load(stream)
        cfg = json.loads((self.root / 'resolved_config.json').read_text())
        self.dim = cfg['embedding_size']
        for kind in ('PORT','PROTOCOL'):
            for suffix in ('ann.ann','idx_map.json'):
                if f'{kind}_dim{self.dim}_trees100_{suffix}' not in manifest['files']:
                    raise ValueError('Missing pinned vocabulary/index')
        self.model = init_model(**params, device='cpu')
        self.model.load_state_dict(torch.load(self.root/'model.pth', map_location='cpu', weights_only=True),strict=True)
        self.model.eval()
        self.device, self.batch_size = 'cpu', batch_size
        self.artifact_version = manifest['artifact_version']
        self.columns = self.pre['source_columns']
        self.ann = {}
        for kind in ('PORT','PROTOCOL'):
            prefix = f'{kind}_dim{self.dim}_trees100'
            index = AnnoyIndex(self.dim, 'angular')
            index.load(str(self.root / f'{prefix}_ann.ann'))
            vocab = json.loads((self.root / f'{prefix}_idx_map.json').read_text())
            self.ann[kind] = index, vocab
