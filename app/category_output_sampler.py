"""Frozen-latent categorical ablations; only retained generated/model state.

The native-matched control, field-specific cosine NN, and learned categorical
sampler all see the same prior draws. Optional byte correction is fixed earlier.
"""
import contextlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from app.native_bundle import NativeBundleGenerator
from app.category_output_head import CategoryOutputHead,sample_categories
from app.context_byte_correction import ContextByteCorrection,sha


def nearest_destination(vectors,candidates,vocabulary,batch_size=512):
    norm=candidates/np.maximum(np.linalg.norm(candidates,axis=1,keepdims=True),1e-12)
    result=[]
    for start in range(0,len(vectors),batch_size):
        q=vectors[start:start+batch_size]
        q=q/np.maximum(np.linalg.norm(q,axis=1,keepdims=True),1e-12)
        result.append(vocabulary[(q@norm.T).argmax(axis=1)])
    return np.concatenate(result)


class CategoryAblationSampler:
    def __init__(self,bundle,head_dir,byte_dir,device='cuda'):
        self.base=NativeBundleGenerator(bundle,sha(Path(bundle)/'manifest.json'))
        head_dir=Path(head_dir);manifest=json.loads((head_dir/'manifest.json').read_text())
        for name,info in manifest['files'].items():
            if sha(head_dir/name)!=info['sha256']:raise ValueError('Categorical artifact changed')
        self.config=json.loads((head_dir/'head_config.json').read_text())
        if sha(Path(bundle)/'model.pth')!=self.config['source_model_sha256']:raise ValueError('Backbone mismatch')
        self.dst=np.array(self.config['destination_vocab']);self.proto=np.array(self.config['protocol_vocab'])
        self.device=device
        self.head=CategoryOutputHead(self.config['feature_dim'],len(self.dst),len(self.proto),self.config['hidden']).to(device)
        self.head.load_state_dict(torch.load(head_dir/'head_weights.pt',map_location=device,weights_only=True));self.head.eval()
        self.byte=ContextByteCorrection(byte_dir,bundle,'context')
        index,vocab=self.base.ann['PORT'];reverse={int(v):int(i) for i,v in vocab.items()}
        self.vectors=np.array([index.get_item_vector(reverse[int(v)]) for v in self.dst],dtype='float32')

    def draw(self,seed,n_rows,native=None):
        encoded=[];features=[]
        def capture(module,args,result):features.append(result.detach().clone())
        hook=self.base.model.decoder.base_net.register_forward_hook(capture)
        try:
            with torch.random.fork_rng(devices=[]),torch.inference_mode(),threadpool_limits(limits=1):
                torch.manual_seed(seed)
                for start in range(0,n_rows,512):encoded.append(self.base.model.generate(min(512,n_rows-start)))
        finally:hook.remove()
        frame=pd.DataFrame(torch.cat(encoded).numpy(),columns=self.base.pre['encoded_columns'])
        for transform in reversed(self.base.pre['transforms']):frame=transform.inverse_transform(frame)
        if native is None:
            native={}
            for col in self.base.columns:
                if col in self.base.pre['embedding_columns']:
                    index,vocab=self.base.ann['PROTOCOL' if col=='PROTOCOL' else 'PORT']
                    values=frame[[f'{col}_{j}' for j in range(self.base.dim)]].to_numpy()
                    native[col]=np.array([int(vocab[str(index.get_nns_by_vector(v,1)[0])]) for v in values],dtype='int64')
                else:native[col]=np.rint(frame[col]).clip(0).to_numpy(dtype='int64')
        else:
            # Match the original fixed-bank latent stream before changing categories.
            for col in self.base.columns:
                if col not in self.base.pre['embedding_columns']:
                    if not np.array_equal(native[col],np.rint(frame[col]).clip(0).to_numpy(dtype='int64')):
                        raise ValueError('Native-matched latent stream changed: '+col)
        vector=frame[[f'L4_DST_PORT_{j}' for j in range(self.base.dim)]].to_numpy()
        field_dst=nearest_destination(vector,self.vectors,self.dst)
        learned_dst=[];learned_proto=[];h=torch.cat(features)
        dst_rng=torch.Generator(device=self.device).manual_seed(seed+1600000)
        proto_rng=torch.Generator(device=self.device).manual_seed(seed+1700000)
        with torch.inference_mode():
            for start in range(0,len(h),512):
                dl,pl=self.head(h[start:start+512].to(self.device))
                learned_dst.append(self.dst[sample_categories(dl,dst_rng).cpu().numpy()])
                learned_proto.append(self.proto[sample_categories(pl,proto_rng).cpu().numpy()])
        nn={**native,'L4_DST_PORT':field_dst}
        learned={**native,'L4_DST_PORT':np.concatenate(learned_dst),'PROTOCOL':np.concatenate(learned_proto)}
        nn_bytes,nn_report=self.byte.apply(nn,seed)
        learned_bytes,learned_report=self.byte.apply(learned,seed)
        if nn_report['corrected_rows']!=n_rows or learned_report['corrected_rows']!=n_rows:
            raise AssertionError('Field/category repair should cover all byte-head vocabularies')
        return dict(native_matched=native,field_nn=nn,field_nn_byte={**nn,'IN_BYTES':nn_bytes},
                    category_head=learned,category_head_byte={**learned,'IN_BYTES':learned_bytes})
