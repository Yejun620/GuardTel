"""Serving-safe learned byte replacement for retained generated rows only."""
import json
from pathlib import Path
import pickle
import sys

import numpy as np
import pandas as pd
import torch

ROOT=Path(__file__).resolve().parents[1]
from app.context_byte_head import ContextByteHead


def sha(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ContextByteCorrection:
    def __init__(self,head_dir,base_bundle,arm='context'):
        if arm not in ('context','unconditional'):raise ValueError('Unknown arm')
        self.root=Path(head_dir);base=Path(base_bundle)
        manifest=json.loads((self.root/'manifest.json').read_text())
        for name,info in manifest['files'].items():
            path=self.root/name
            if path.is_symlink() or path.resolve().parent!=self.root.resolve() or sha(path)!=info['sha256']:
                raise ValueError('Head artifact changed')
        self.config=json.loads((self.root/'head_config.json').read_text())
        if sha(base/'model.pth')!=self.config['source_model_sha256'] or sha(base/'preprocessors.pkl')!=self.config['source_preprocessors_sha256']:
            raise ValueError('Head and native backbone/codec differ')
        self.dst=np.array(self.config['destination_vocab']);self.proto=np.array(self.config['protocol_vocab'])
        self.component_values=np.array(self.config['component_values'])
        self.head=ContextByteHead(len(self.dst),len(self.proto),len(self.component_values),arm=='context',self.config['hidden'])
        states=torch.load(self.root/'head_weights.pt',map_location='cpu',weights_only=True)
        self.head.load_state_dict(states[arm]);self.head.eval()
        sys.path.insert(0,str(ROOT/'external/PrvTel'))
        with (base/'preprocessors.pkl').open('rb') as stream:pre=pickle.load(stream)
        self.gmm=next(t for t in pre['transforms'] if type(t).__name__=='DaskGMM').gmm_transforms['IN_BYTES']

    def apply(self,arrays,seed,batch_size=4096):
        destinations=np.asarray(arrays['L4_DST_PORT']);protocols=np.asarray(arrays['PROTOCOL'])
        d=np.searchsorted(self.dst,destinations);p=np.searchsorted(self.proto,protocols)
        valid=(d<len(self.dst))&(p<len(self.proto))
        valid&=(self.dst[np.minimum(d,len(self.dst)-1)]==destinations)&(self.proto[np.minimum(p,len(self.proto)-1)]==protocols)
        result=np.asarray(arrays['IN_BYTES'],dtype=np.int64).copy();positions=np.flatnonzero(valid)
        rng=np.random.default_rng(seed+1000000)
        with torch.inference_mode():
            for start in range(0,len(positions),batch_size):
                ids=positions[start:start+batch_size]
                logits,loc,logs=self.head(torch.from_numpy(d[ids]),torch.from_numpy(p[ids]))
                probability=logits.softmax(-1).numpy();uniform=rng.random(len(ids))
                selected=(uniform[:,None]>probability.cumsum(axis=1)).sum(axis=1).clip(max=len(self.component_values)-1)
                row=np.arange(len(ids));normal=(loc.numpy()[row,selected]+np.exp(logs.numpy()[row,selected])*rng.standard_normal(len(ids))).clip(-.99,.99)
                coordinates=pd.DataFrame({'IN_BYTES.normalized':normal,'IN_BYTES.component':self.component_values[selected]})
                log_value=self.gmm.reverse_transform(coordinates)['IN_BYTES'].to_numpy()
                byte=np.rint(np.exp(log_value)-1e-6).clip(0)
                if not np.isfinite(byte).all() or byte.max(initial=0)>np.iinfo(np.int64).max:raise ValueError('Invalid corrected byte output')
                result[ids]=byte.astype('int64')
        return result,dict(rows=len(result),corrected_rows=len(positions),unknown_context_rows=len(result)-len(positions))
