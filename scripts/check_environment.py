"""Check imports and a tiny upstream VAE forward pass. No training, downloads or private-data access."""
import argparse
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gpu', action='store_true', help='Require CUDA and check a tiny GPU forward pass.')
parser.add_argument('--out', type=Path, help='Write a JSON validation report.')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('MKL_NUM_THREADS', '1')
os.environ.setdefault('MPLCONFIGDIR', str(root / 'runs' / 'environment' / 'matplotlib'))
sys.path.insert(0, str(root / 'external' / 'PrvTel'))

# Check the same PrvTel fork + audited missing-lib provider used by the CPU launcher.
from prvtel_privbayes_runtime import load_runtime
_, privbayes_runtime = load_runtime(workers=1)

assert sys.version_info[:2] == (3, 12), sys.version
modules = (
    'torch', 'numpy', 'scipy', 'pandas', 'sklearn', 'dask.dataframe', 'distributed',
    'dask_ml', 'dask_pytorch_ddp', 'rdt', 'opacus', 'visdom', 'gensim', 'annoy',
    'DataSynthesizer.DataDescriber', 'DataSynthesizer.DataGenerator',
    'prvtel.data.preprocessing', 'prvtel.ml.training', 'prvtel.ml.distributed',
    'prvtel.ml.inference',
)
for name in modules:
    importlib.import_module(name)
    print('Import OK:', name, flush=True)

import torch
from prvtel.models.VAE_corr import VAE

torch.set_num_threads(1)
torch.manual_seed(0)
if args.gpu and not torch.cuda.is_available():
    raise RuntimeError('CUDA is unavailable in this execution environment.')
device = 'cuda' if args.gpu else 'cpu'
model = VAE(input_dim=8, num_conts=3, num_cats_per_col=[5], latent_dim=4,
            hidden_dim=16, device=device).eval()
with torch.no_grad():
    sample = torch.randn(4, 8, device=device)
    outputs = model(sample)
    assert len(outputs) == 3
    assert outputs[1].shape == (4, 4)
    assert all(torch.isfinite(value).all().item() for value in outputs)
    generated = model.decoder(torch.randn(4, 4, device=device))
    assert all(torch.isfinite(value).all().item() for value in generated)
    if args.gpu:
        torch.cuda.synchronize()

report = {
    'python': sys.version.split()[0], 'python_executable': sys.executable,
    'torch': torch.__version__, 'torch_cuda_runtime': torch.version.cuda,
    'cuda_available': torch.cuda.is_available(), 'checked_device': device,
    'gpu': torch.cuda.get_device_name(0) if args.gpu else None,
    'compute_capability': list(torch.cuda.get_device_capability(0)) if args.gpu else None,
    'checked_imports': list(modules), 'privbayes_runtime': privbayes_runtime,
    'upstream_vae_forward': 'passed',
    'upstream_decoder_forward': 'passed',
    'gpu_peak_allocated_mib': torch.cuda.max_memory_allocated() / 2**20 if args.gpu else None,
    'packages': {name: importlib.metadata.version(name) for name in (
        'numpy', 'scipy', 'pandas', 'scikit-learn', 'dask', 'distributed', 'dask-ml',
        'opacus', 'gensim', 'annoy', 'DataSynthesizer')},
    'scope': 'Environment/import smoke check including audited PrvTel PrivBayes dependency resolution; no dataset training, PrivBayes noise execution or DP guarantee validation.',
}
if args.out:
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
