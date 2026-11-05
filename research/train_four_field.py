"""Frozen development-only four-field encoding experiment."""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from research.upstream import activate_upstream
activate_upstream()
from prvtel.models.VAE_corr import VAE
from research.four_field import FIELDS,edges_for,build_release,sample_release,answer_cells,answer_rows


def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='research/four_field_config.json');p.add_argument('--out',required=True);a=p.parse_args()
    config_blob=Path(a.config).read_bytes();cfg=json.loads(config_blob)
    if cfg['split']!='development':raise ValueError('This runner permits development scoring only')
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False);(out/'config.json').write_bytes(config_blob)
    wd=Path(cfg['workload']);blob=(wd/'queries.json').read_bytes();manifest=json.loads((wd/'manifest.json').read_text())
    assert hashlib.sha256(blob).hexdigest()==manifest['queries_sha256']
    queries=[q for q in json.loads(blob) if q['split']=='development']
    raw=pd.read_csv(cfg['source'])[FIELDS].to_numpy(float);n=len(raw)
    truth=[answer_rows(raw,q,n) for q in queries];all_results=[];torch.set_num_threads(4)
    for layout in cfg['layouts']:
        edges=edges_for(layout,cfg,queries)
        for seed in cfg['seeds']:
            start=time.perf_counter();folder=out/f'{layout}-{seed}';folder.mkdir()
            release=build_release(raw,edges,np.random.default_rng(seed),cfg)
            np.savez_compressed(folder/'release.npz',**release)
            training=sample_release(release,cfg['training_rows'],np.random.default_rng(seed+100))
            np.savez_compressed(folder/'private_table.npz',table=training)
            torch.manual_seed(seed)
            mc=dict(input_dim=12,num_conts=2,num_cats_per_col=[4,6],hidden_dim=cfg['hidden_dim'],latent_dim=cfg['latent_dim'],device='cpu')
            model=VAE(**mc);caps=np.array([cfg['byte_cap'],cfg['packet_cap']])
            x=torch.tensor(np.column_stack([np.eye(4)[training[:,0].astype(int)],np.eye(6)[training[:,1].astype(int)],np.log1p(training[:,2:])/np.log1p(caps)]),dtype=torch.float32)
            losses=[]
            for epoch in range(cfg['epochs']):
                total=0
                for batch in x[torch.randperm(len(x))].split(cfg['batch_size']):
                    model.optimizer.zero_grad();pred,mu,logsd=model(batch)
                    loss=model.loss(batch,pred,mu,logsd,.01)[0]
                    if not torch.isfinite(loss):raise ValueError('Nonfinite training')
                    loss.backward();model.optimizer.step();total+=loss.item()*len(batch)
                losses.append(total/len(x))
            torch.save(model.state_dict(),folder/'model.pt')
            meta=dict(model=mc,model_class='prvtel.models.VAE_corr.VAE',continuous_caps=caps.tolist(),
                fields=FIELDS,protocol_labels=['TCP','UDP','ICMP','OTHER'],port_labels=[0,22,53,80,443,'OTHER'],
                archive_rows_public=n,transform='one-hot categories; log1p(value)/log1p(cap); inverse clipped and rounded',
                epsilon_count=cfg['epsilon_count'],epsilon_sum=cfg['epsilon_sum'],sensitivity_count=2,sensitivity_sum=2*cfg['byte_cap'],
                privacy=cfg['privacy'],summary='four-dimensional full-cell counts and bounded sums; partial-cell predicates unsupported')
            (folder/'metadata.json').write_text(json.dumps(meta,indent=2))
            # Verify the stored model by constructing a new instance; no input records used in serving.
            loaded=VAE(**mc);loaded.load_state_dict(torch.load(folder/'model.pt',weights_only=True,map_location='cpu'));loaded.eval()
            with torch.no_grad():y=torch.cat([loaded.generate(min(4096,cfg['serving_rows']-i)) for i in range(0,cfg['serving_rows'],4096)]).numpy()
            generated=np.column_stack([y[:,:4].argmax(1),y[:,4:10].argmax(1),np.rint(np.expm1(np.clip(y[:,10:],0,1)*np.log1p(caps)))])
            assert np.isfinite(generated).all()
            with np.load(folder/'release.npz') as z:saved={k:z[k] for k in z.files}
            predictions={'cell_sums':[answer_cells(saved,q) for q in queries],
                'cell_reconstructed':[answer_cells(saved,q,True) for q in queries],
                'private_table':[answer_rows(training,q,n) for q in queries],
                'vae':[answer_rows(generated,q,n) for q in queries]}
            sizes={f.name:f.stat().st_size for f in folder.iterdir()}
            metrics={}
            for method,values in predictions.items():
                if any(v is None for v in values):raise ValueError('Development query unexpectedly unsupported')
                metrics[method]={}
                for agg in ('count','sum_bytes'):
                    ix=[i for i,q in enumerate(queries) if q['aggregate']==agg]
                    error=abs(np.array(values)[ix]-np.array(truth)[ix])
                    metrics[method][agg]=dict(mae=float(error.mean()),median=float(np.median(error)),p95=float(np.quantile(error,.95)))
            rr=dict(layout=layout,seed=seed,shape=list(saved['counts'].shape),noisy_total=float(saved['counts'].sum()),
                seconds=time.perf_counter()-start,losses=losses,sizes=sizes,
                retained_bytes={'summary':sizes['release.npz']+sizes['metadata.json'],'vae':sizes['model.pt']+sizes['metadata.json'],'private_table':sizes['private_table.npz']+sizes['metadata.json']},
                predictions=predictions,metrics=metrics)
            all_results.append(rr)
            print(layout,seed,rr['retained_bytes'],metrics,flush=True)
    (out/'results.json').write_text(json.dumps(dict(config_hash=hashlib.sha256(config_blob).hexdigest(),workload_hash=manifest['queries_sha256'],source_hash=hashlib.sha256(Path(cfg['source']).read_bytes()).hexdigest(),query_ids=[q['id'] for q in queries],oracle=truth,runs=all_results),indent=2))

if __name__=='__main__':main()
