"""Exploratory archive diagnostics; CPU only, no training or final-query scoring."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import pickle
import sys
import time
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'

COHORTS=[
 ('all',[]),
 ('tcp',[('PROTOCOL','eq',6)]),
 ('udp',[('PROTOCOL','eq',17)]),
 ('udp_destination_53',[('PROTOCOL','eq',17),('L4_DST_PORT','eq',53)]),
 ('udp_in_bytes_under_1024',[('PROTOCOL','eq',17),('IN_BYTES','lt',1024)]),
 ('destination_port_80',[('L4_DST_PORT','eq',80)]),
 ('destination_port_443',[('L4_DST_PORT','eq',443)]),
 ('tcp_destination_443',[('PROTOCOL','eq',6),('L4_DST_PORT','eq',443)]),
]

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args();root=a.project_root.resolve()
    a.out.mkdir(parents=True,exist_ok=False)
    sys.path[:0]=[str(root/'scripts'),str(root/'external/PrvTel')]
    import dask
    import numpy as np
    import pandas as pd
    import torch
    from threadpoolctl import threadpool_limits
    from analyze_prvtel_errors import load_artifacts,decoder
    from prvtel.ml.inference import invert_transforms
    from prvtel.ml.training import init_model
    from freeze_query_split_v1 import canonical
    torch.set_num_threads(1)
    started=time.monotonic()
    # Protected suite is used ONLY to exclude exact identities. No oracle query is
    # evaluated until this filter has run, and protected definitions are not exported.
    protected_path=root/'configs/evaluation/query_split_v1/final_queries.json'
    protected=json.loads(protected_path.read_text())
    protected_queries=protected['queries'] if isinstance(protected,dict) else protected
    protected_ids={canonical(q) for q in protected_queries}
    allowed=[];excluded=[]
    for label,pred in COHORTS:
        for agg in ('count','sum'):
            q={'aggregate':{'function':agg,'column':None if agg=='count' else 'IN_BYTES'},
               'predicates':[{'column':c,'operator':op,'value':v} for c,op,v in pred]}
            if canonical(q) in protected_ids:
                excluded.append(label+':'+agg)
            else:
                allowed.append((label,agg,pred,q))
    spec={'date':'2026-11-12','scope':'Exploratory extensions of already inspected development predicates; not held-out evidence.',
          'queries':[{'id':label+':'+agg,**q} for label,agg,pred,q in allowed],
          'excluded_protected_identities':len(excluded),'final_suite_sha256':sha(protected_path),
          'note':'Protected suite loaded only for identity exclusion, never oracle scoring. No unseen-query performance claim.'}
    (a.out/'diagnostic_workload.json').write_text(json.dumps(spec,indent=2)+'\n')

    def describe(frame):
        vals=frame.IN_BYTES.to_numpy(dtype=np.float64)
        total=float(vals.sum())
        return {'rows':len(frame),'in_bytes_sum':total,'in_bytes_max':float(vals.max()),
                'in_bytes_p99':float(np.quantile(vals,.99)),
                'top_1pct_byte_share':float(np.sort(vals)[-max(1,int(np.ceil(len(vals)*.01))):].sum()/total) if total else None,
                'unique_tokens':{c:int(frame[c].nunique()) for c in ('L4_SRC_PORT','L4_DST_PORT','PROTOCOL')}}

    def evaluate(frame,reference_rows):
        answers={};mask_cache={}
        for label,agg,pred,q in allowed:
            if label not in mask_cache:
                mask=np.ones(len(frame),dtype=bool)
                for col,op,val in pred:
                    arr=frame[col].to_numpy()
                    mask &= (arr==val) if op=='eq' else (arr<val)
                mask_cache[label]=mask
            mask=mask_cache[label]
            value=float(mask.sum()) if agg=='count' else float(frame.loc[mask,'IN_BYTES'].sum())
            answers[label+':'+agg]=value*reference_rows/len(frame)
        return answers

    base=root/'runs/nf_unsw_nb15_v2'
    native=base/'native_reference_queue_2026-10-31'
    configs=[('native_nonprivate',native/f'native_nonprivate_seed{s}') for s in (42,43,44)]
    plan=base/'privacy_v2_plan_2026-10-31'
    configs += [('internal_noise_v2',plan/'gpu'/name) for name in
                ('stage5_main_seed42_e100','stage6_repeat43_seed43_e100','stage6_repeat44_seed44_e100')]
    raw_path=native/'native_nonprivate_seed42/reference_input.csv'
    raw=pd.read_csv(raw_path)
    raw_truth=evaluate(raw,len(raw));global_total=float(raw.IN_BYTES.sum())
    runs=[]
    with dask.config.set(scheduler='synchronous'),threadpool_limits(limits=1):
        for group,directory in configs:
            print('Analyzing',directory.name,flush=True)
            real,values,cfg,meta,maps=load_artifacts(directory)
            assert len(real)==len(raw)==len(values)==20000
            inv=invert_transforms(values.copy(),meta['transforms'])
            if hasattr(inv,'compute'):inv=inv.compute()
            roundtrip,distances,negative=decoder(inv,real,cfg,maps)
            saved=pd.read_csv(directory/'synthetic.csv')
            stages={'input':real,'codec_roundtrip':roundtrip,'saved_generation':saved}
            extra={}
            if group=='native_nonprivate':
                with (directory/'model_init_params.pkl').open('rb') as f:params=pickle.load(f)
                model=init_model(**copy.deepcopy(params),device='cpu')
                model.load_state_dict(torch.load(directory/'model.pth',map_location='cpu',weights_only=True),strict=True)
                model.eval();chunks=[];latent_moments=[]
                for i in range(0,len(values),512):
                    t=torch.from_numpy(values.iloc[i:i+512].to_numpy(dtype='float32'))
                    with torch.inference_mode():
                        mu,log_sigma=model.encoder(t)
                        latent_moments.append((torch.exp(2*log_sigma)+mu.square()).cpu().numpy())
                        out=model.decoder(mu);pieces=[];offset=0
                        for size in model.num_categories:
                            pieces.append(torch.nn.functional.one_hot(out[0][:,offset:offset+size].argmax(1),size).float())
                            offset+=size
                        pieces.append(out[-2]);chunks.append(torch.cat(pieces,dim=1).cpu().numpy())
                reconstructed=pd.DataFrame(np.concatenate(chunks),columns=values.columns)
                inv2=invert_transforms(reconstructed.copy(),meta['transforms'])
                if hasattr(inv2,'compute'):inv2=inv2.compute()
                decoded,dist2,neg2=decoder(inv2,real,cfg,maps)
                stages['posterior_mean_reconstruction']=decoded
                extra={'aggregated_posterior_second_moment':float(np.concatenate(latent_moments).mean()),
                       'posterior_reconstruction_embedding_distances':dist2,
                       'warning':'Diagnostic conditioned on training records, posterior mean and categorical argmax. Not a serving method or a matched prior-sampling intervention.'}
            answers={key:evaluate(frame,len(raw)) for key,frame in stages.items()}
            comparisons={}
            for stage,result in answers.items():
                comparisons[stage]={}
                for key,value in result.items():
                    truth=raw_truth[key]
                    comparisons[stage][key]={'reference':truth,'estimate':value,'signed_difference':value-truth,
                                              'relative_error':abs(value-truth)/abs(truth) if truth!=0 else None,
                                              'ratio':value/truth if truth!=0 else None,
                                              'normalized_absolute_error':abs(value-truth)/(len(raw) if key.endswith(':count') else global_total)}
            runs.append({'id':directory.name,'group':group,'seed':cfg['seed'],
                         'input_sha256':sha(directory/'reference_input.csv'),
                         'files_sha256':{f:sha(directory/f) for f in ('model.pth','model_init_params.pkl','preprocessors.pkl','training.parquet','synthetic.csv')},
                         'stage_profiles':{k:describe(v) for k,v in stages.items()},
                         'stage_answers':answers,'comparisons_to_raw':comparisons,
                         'roundtrip_embedding_distances':distances,'additional_diagnostics':extra})
    result={'scope':spec['scope'],'uses_gpu':False,'new_training':False,'final_queries_scored':False,
            'privacy_guarantee_claimed':False,'raw_reference_sha256':sha(raw_path),
            'allowed_query_count':len(allowed),'excluded_final_identity_count':len(excluded),
            'workload_sha256':sha(a.out/'diagnostic_workload.json'),'runs':runs,
            'elapsed_seconds':time.monotonic()-started,
            'caveats':['Only already inspected development cohorts; no independent generalization evidence.',
                       'Native200 and internal noise100 are different profiles; not a controlled DP-effect comparison.',
                       'Roundtrip errors and generation errors are not additive absolute causal contributions.',
                       'Count/SUM mismatch does not prove an optimization tradeoff; intervention and baselines required.',
                       'Same 20k archive used for training and reference is appropriate for archive retention diagnostics.']}
    (a.out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    lines=['# Current-model statistics audit — 2026-11-12','',result['scope'],'',
           'CPU only; no new training. Protected final suite used solely to exclude query identities. No final truth computed.','',
           '| Run | Cohort | Raw count | Generated count | Raw IN_BYTES | Generated IN_BYTES | Count error | SUM error |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for run in runs:
        for label,_ in COHORTS:
            c=run['comparisons_to_raw']['saved_generation'].get(label+':count')
            s=run['comparisons_to_raw']['saved_generation'].get(label+':sum')
            if c is None or s is None:continue
            fmt=lambda x:'undefined' if x is None else f'{x:.2%}'
            lines.append(f"| {run['id']} | {label} | {c['reference']:.0f} | {c['estimate']:.0f} | {s['reference']:.0f} | {s['estimate']:.0f} | {fmt(c['relative_error'])} | {fmt(s['relative_error'])} |")
    lines += ['','## Codec and support','',
              '| Run | Input total bytes | Roundtrip total bytes | Input source/destination/protocol unique | Roundtrip unique | Generated unique |',
              '|---|---:|---:|---|---|---|']
    for run in runs:
        p=run['stage_profiles']; token=lambda s:'/'.join(map(str,p[s]['unique_tokens'].values()))
        lines.append(f"| {run['id']} | {p['input']['in_bytes_sum']:.0f} | {p['codec_roundtrip']['in_bytes_sum']:.0f} | {token('input')} | {token('codec_roundtrip')} | {token('saved_generation')} |")
    lines += ['','## Interpretation limits','']+['- '+s for s in result['caveats']]
    (a.out/'report.md').write_text('\n'.join(lines)+'\n')
    print('Saved',a.out/'results.json','elapsed',result['elapsed_seconds'],flush=True)
if __name__=='__main__':main()
