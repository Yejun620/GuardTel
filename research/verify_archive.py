"""Reload generator from retained artifacts alone, without original data."""
import json, sys
from pathlib import Path
import numpy as np
import torch
from research.upstream import activate_upstream
activate_upstream()
from prvtel.models.VAE import VAE
p=Path(sys.argv[1]); meta=json.loads((p/'metadata.json').read_text())
if meta.get('model_class') == 'prvtel.models.VAE_corr.VAE':
    from prvtel.models.VAE_corr import VAE
model=VAE(**meta['model'])
model.load_state_dict(torch.load(p/'model.pt',map_location='cpu',weights_only=True))
model.eval()
with torch.no_grad(): y=model.generate(100).numpy()
assert y.shape==(100,meta['model']['input_dim']) and np.isfinite(y).all()
assert np.all(y[:,:4].sum(1)==1) and np.all(y[:,4:10].sum(1)==1)
print('Retained-only reload and 100-record generation passed')
