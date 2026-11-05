"""Build retention hybrids without loading raw data or oracle answers."""
import argparse,hashlib,itertools,json,shutil,time
from pathlib import Path
import numpy as np
import torch
from research.upstream import activate_upstream
activate_upstream()
from prvtel.models.VAE_corr import VAE
from research.four_field import FIELDS,answer_rows
from research.marginals import build_marginals
from research.hybrid import serialize_summary,metadata_bytes,select_summaries,predict_hybrid

class NoNoise:
    def laplace(self,loc,scale,size):return np.zeros(size)


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    cb=Path('research/hybrid_config.json').read_bytes();cfg=json.loads(cb)
    if cfg['split']!='development':raise ValueError('Development only')
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False);(out/'config.json').write_bytes(cb)
    wd=Path(cfg['workload']);qb=(wd/'queries.json').read_bytes();wm=json.loads((wd/'manifest.json').read_text())
    assert hashlib.sha256(qb).hexdigest()==wm['queries_sha256']
    queries=[q for q in json.loads(qb) if q['split']=='development']
    families=[list(c) for n in cfg['candidate_dimensions'] for c in itertools.combinations(FIELDS,n)]
    torch.set_num_threads(4);runs=[];start=time.perf_counter()
    for seed in cfg['seeds']:
        source=Path(cfg['input_runs'])/f'log-{seed}'
        meta=json.loads((source/'metadata.json').read_text());caps=np.array(meta['continuous_caps']);n=meta['archive_rows_public']
        with np.load(source/'private_table.npz') as z:table=z['table']
        with np.load(source/'release.npz') as z:edges={'bytes':z['byte_edges'],'packets':z['packet_edges']}
        # NoNoise here means exact POSTPROCESSING of already-private intermediate rows.
        candidates=build_marginals(table,edges,families,NoNoise(),epsilon=2,cap=caps[0])
        for m in candidates.values():
            m['counts']*=n/len(table);m['sums']*=n/len(table)
        blobs={k:serialize_summary(v) for k,v in candidates.items()}
        for width in cfg['hidden_widths']:
            folder=out/f'seed{seed}-width{width}';folder.mkdir()
            torch.manual_seed(seed);mc=dict(meta['model'],hidden_dim=width)
            model=VAE(**mc)
            if width==meta['model']['hidden_dim']:
                model.load_state_dict(torch.load(source/'model.pt',weights_only=True,map_location='cpu'))
            else:
                x=torch.tensor(np.column_stack([np.eye(4)[table[:,0].astype(int)],np.eye(6)[table[:,1].astype(int)],np.log1p(table[:,2:])/np.log1p(caps)]),dtype=torch.float32)
                for epoch in range(cfg['epochs']):
                    for batch in x[torch.randperm(len(x))].split(512):
                        model.optimizer.zero_grad();pred,mu,logsd=model(batch);loss=model.loss(batch,pred,mu,logsd,.01)[0]
                        if not torch.isfinite(loss):raise ValueError('Nonfinite loss')
                        loss.backward();model.optimizer.step()
            torch.save(model.state_dict(),folder/'model.pt');model.eval();torch.manual_seed(seed+1000)
            with torch.no_grad(): y=torch.cat([model.generate(min(4096,cfg['sampling_rows']-i)) for i in range(0,cfg['sampling_rows'],4096)]).numpy()
            rows=np.column_stack([y[:,:4].argmax(1),y[:,4:10].argmax(1),np.rint(np.expm1(np.clip(y[:,10:],0,1)*np.log1p(caps)))])
            ga=[answer_rows(rows,q,n) for q in queries]
            base=dict(meta,model=mc,summary_source='private intermediate table; exact postprocessing',
                byte_edges=edges['bytes'].tolist(),packet_edges=edges['packets'].tolist(),routing=cfg['serving'])
            model_size=(folder/'model.pt').stat().st_size
            for cap in cfg['byte_caps']:
                for strategy in cfg['strategies']:
                    chosen,scores=select_summaries(candidates,blobs,edges,queries,ga,base,model_size,cap,strategy,seed)
                    rr=dict(seed=seed,width=width,cap=cap,strategy=strategy,feasible=chosen is not None)
                    if chosen is not None:
                        bundle=folder/f'{strategy}-{cap}';bundle.mkdir();shutil.copyfile(folder/'model.pt',bundle/'model.pt')
                        (bundle/'metadata.json').write_bytes(metadata_bytes(base,chosen,candidates))
                        for key in chosen:(bundle/(key+'.npz')).write_bytes(blobs[key])
                        size=sum(f.stat().st_size for f in bundle.iterdir());assert size<=cap
                        loaded={}
                        bm=json.loads((bundle/'metadata.json').read_text())
                        for k,desc in bm['summaries'].items():
                            with np.load(bundle/desc['file']) as z:loaded[k]=dict(fields=desc['fields'],counts=z['counts'],sums=z['sums'])
                        answers,routes=predict_hybrid(chosen,loaded,edges,queries,ga)
                        rr.update(bytes=size,selected=chosen,predictions=answers,routes=routes,bundle=str(bundle),scores=scores)
                    runs.append(rr)
            print('completed seed',seed,'width',width,'model bytes',model_size,flush=True)
    report=dict(config_hash=hashlib.sha256(cb).hexdigest(),workload_hash=wm['queries_sha256'],query_ids=[q['id'] for q in queries],seconds=time.perf_counter()-start,runs=runs)
    (out/'selection.json').write_text(json.dumps(report,indent=2))
    (out/'selection.sha256').write_text(hashlib.sha256((out/'selection.json').read_bytes()).hexdigest()+'\n')

if __name__=='__main__':main()
