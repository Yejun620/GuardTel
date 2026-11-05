"""Load a hybrid using only its serving bundle and caller-provided queries."""
import json
from pathlib import Path
import numpy as np
import torch
from research.upstream import activate_upstream
activate_upstream()
from prvtel.models.VAE_corr import VAE
from research.four_field import answer_rows
from research.hybrid import predict_hybrid
from research.marginals import answer_marginals


def serve(bundle,queries,seed,n_rows=100000):
    root=Path(bundle);meta=json.loads((root/'metadata.json').read_text())
    edges={'bytes':np.array(meta['byte_edges']),'packets':np.array(meta['packet_edges'])}
    candidates={}
    for k,d in meta['summaries'].items():
        with np.load(root/d['file']) as z:candidates[k]=dict(fields=d['fields'],counts=z['counts'],sums=z['sums'])
    if meta.get('serving_mode')=='summary_only':
        results=[answer_marginals(candidates,edges,q) for q in queries]
        return [r['value'] for r in results],[r['summary'] or 'unsupported' for r in results]
    torch.set_num_threads(4);model=VAE(**meta['model']);model.load_state_dict(torch.load(root/'model.pt',map_location='cpu',weights_only=True));model.eval()
    torch.manual_seed(seed);caps=np.array(meta['continuous_caps'])
    with torch.no_grad():y=torch.cat([model.generate(min(4096,n_rows-i)) for i in range(0,n_rows,4096)]).numpy()
    rows=np.column_stack([y[:,:4].argmax(1),y[:,4:10].argmax(1),np.rint(np.expm1(np.clip(y[:,10:],0,1)*np.log1p(caps)))])
    ga=[answer_rows(rows,q,meta['archive_rows_public']) for q in queries]
    return predict_hybrid(list(candidates),candidates,edges,queries,ga)
