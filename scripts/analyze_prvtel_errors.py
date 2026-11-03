"""Development-only error attribution; never reads the frozen final query suite."""
import argparse
import copy
import json
import math
import os
import pickle
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
sys.path[:0] = [str(ROOT/'external/PrvTel'),str(ROOT/'external/PrvTel/scripts/port2vec')]
import dask
import numpy as np
import pandas as pd
from gensim.models import KeyedVectors
import torch
from threadpoolctl import threadpool_limits
import port2vec
from prvtel.ml.inference import invert_transforms
from prvtel.ml.training import init_model
from run_prvtel_pilot import query_diagnostics

BASE = ROOT/'runs/nf_unsw_nb15_v2'
DEV = ['tcp','udp','udp_destination_53','udp_in_bytes_under_1024','sum_in_bytes']
NUMERIC = ['IN_BYTES','OUT_BYTES','IN_PKTS','OUT_PKTS','FLOW_DURATION_MILLISECONDS']

def clean(value):
    if isinstance(value,dict): return {str(k):clean(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [clean(v) for v in value]
    if isinstance(value,(np.integer,)): return int(value)
    if isinstance(value,(float,np.floating)): return float(value) if math.isfinite(value) else None
    return value

def score(rows):
    lookup = {q['query']:q for q in rows}
    return statistics.mean(lookup[q]['relative_error'] for q in DEV)

def describe(frame):
    result = {'rows':len(frame),'numeric':{},'protocol_proportions':{str(k):float(v) for k,v in frame.PROTOCOL.value_counts(normalize=True).items()}}
    for col in NUMERIC:
        x = frame[col].to_numpy(dtype=float)
        cutoff = float(np.quantile(x,.99))
        result['numeric'][col] = {'sum':float(x.sum()),'mean':float(x.mean()),'median':float(np.median(x)),
            'p90':float(np.quantile(x,.9)),'p99':cutoff,'max':float(x.max()),
            'zero_fraction':float((x==0).mean()),'share_sum_in_largest_1pct_rows':float(np.sort(x)[-max(1,math.ceil(.01*len(x))):].sum()/x.sum()) if x.sum() else None}
    udp = frame.PROTOCOL.eq(17)
    result['udp_dst53'] = {'udp_fraction':float(udp.mean()),'dst53_given_udp':float(frame.loc[udp,'L4_DST_PORT'].eq(53).mean()) if udp.any() else None,
                            'joint_fraction':float((udp & frame.L4_DST_PORT.eq(53)).mean())}
    result['destination_port_counts'] = {str(k):int(v) for k,v in frame.L4_DST_PORT.value_counts().head(12).items()}
    return result

def decoder(frame, real, cfg, maps):
    result = frame[[c for c in real.columns if c not in cfg['embedding_columns']]].copy()
    distances = {}
    for col in cfg['embedding_columns']:
        names = [f'{col}_{i}' for i in range(cfg['embedding_size'])]
        ann,vocab = maps['PROTOCOL' if col=='PROTOCOL' else 'PORT']
        vectors = frame[names].to_numpy()
        result[col] = port2vec.invert_embeddings(ann,vectors,vocab)
        angular = [ann.get_nns_by_vector(v,1,include_distances=True)[1][0] for v in vectors]
        distances[col] = {'angular_distance_median':float(np.median(angular)),
                          'angular_distance_p95':float(np.quantile(angular,.95)),
                          'unique_decoded_tokens':int(result[col].nunique()),'unique_reference_tokens':int(real[col].nunique())}
    pre_round = result[NUMERIC].to_numpy(dtype=float)
    rates = {col:float((result[col]<0).mean()) for col in NUMERIC}
    if not np.isfinite(pre_round).all(): raise RuntimeError('Nonfinite diagnostic inverse output')
    for col in result:
        rounded = np.rint(result[col]).clip(lower=0)
        if (rounded >= np.iinfo(np.int64).max).any(): raise RuntimeError('Diagnostic inverse exceeds int64')
        result[col] = rounded.astype('int64')
    return result[list(real.columns)],distances,rates

def load_artifacts(directory):
    real = pd.read_csv(directory/'reference_input.csv')
    values = pd.read_parquet(directory/'training.parquet').astype('float32')
    cfg = json.loads((directory/'resolved_config.json').read_text())
    with (directory/'preprocessors.pkl').open('rb') as stream: meta = pickle.load(stream)
    maps = {kind:port2vec.load_ann_index(kind,embedding_size=cfg['embedding_size'],output_dir=str(directory)) for kind in ('PORT','PROTOCOL')}
    return real,values,cfg,meta,maps

def stages(directory):
    real,values,cfg,meta,maps = load_artifacts(directory)
    inverse = invert_transforms(values.copy(),meta['transforms'])
    if hasattr(inverse,'compute'): inverse = inverse.compute()
    restored,distances,rates = decoder(inverse,real,cfg,maps)
    numeric = {}
    for col in NUMERIC:
        x = real[col].to_numpy(dtype=float);y = inverse[col].to_numpy(dtype=float)
        delta = np.abs(x-y)
        normalized = col+'.normalized'
        numeric[col] = {'fraction_outside_1unit_plus_0p1pct_tolerance':float((delta>1+1e-3*np.abs(x)).mean()),
                        'max_absolute_inverse_error':float(delta.max()),
                        'saved_gmm_normalized_at_clip_boundary_fraction':float((np.abs(values[normalized])>=.98999).mean()) if normalized in values else None,
                        'sum_reference':float(x.sum()),'sum_roundtrip':float(restored[col].sum())}
    synth = pd.read_csv(directory/'synthetic.csv')
    diagnostics = query_diagnostics(real,synth)
    return {'run':directory.name,'seed':cfg['seed'],'transforms':cfg['transforms'],
            'reference':describe(real),'synthetic':describe(synth),'numeric_roundtrip':numeric,
            'roundtrip_embedding_distances':distances,'roundtrip_negative_clip_fraction':rates,
            'roundtrip_queries':query_diagnostics(real,restored),'synthetic_queries':diagnostics,
            'development_score':score(diagnostics)}

def cpu_model_diagnostics(directory):
    real,values,cfg,meta,maps = load_artifacts(directory)
    with (directory/'model_init_params.pkl').open('rb') as stream: params = pickle.load(stream)
    model = init_model(**copy.deepcopy(params),device='cpu')
    model.load_state_dict(torch.load(directory/'model.pth',map_location='cpu',weights_only=True));model.eval()
    sample = np.random.default_rng(20261028).choice(len(values),min(4096,len(values)),replace=False)
    tensor = torch.from_numpy(values.iloc[sample].to_numpy(dtype='float32'))
    with torch.inference_mode():
        mu,logsigma = model.encoder(tensor)
        variances = torch.exp(2*logsigma)
        latent = {'mean_absolute_posterior_mean':float(mu.abs().mean()),
                  'mean_posterior_variance':float(variances.mean()),
                  'mean_aggregated_second_moment':float((variances+mu.square()).mean()),
                  'mean_kl_per_latent_dimension':float(.5*(mu.square()+variances-1-2*logsigma).mean())}
    def decode_values(v):
        frame = pd.DataFrame(v,columns=values.columns)
        inverse = invert_transforms(frame.copy(),meta['transforms'])
        return decoder(inverse,real,cfg,maps)
    repetitions = []
    first_distances = None
    for seed in (20261028,20261029,20261030):
        torch.manual_seed(seed)
        with torch.inference_mode():
            chunks = [model.generate(512).cpu().numpy() for _ in range(8)]
        decoded,distances,negative = decode_values(np.concatenate(chunks))
        first_distances = first_distances or distances
        repetitions.append({'generation_seed':seed,'rows':len(decoded),'queries':query_diagnostics(real,decoded),
                            'negative_clip_fraction':negative})
    # Reconstruct posterior means diagnostically; categorical argmax differs from native stochastic generation.
    with torch.inference_mode():
        output = model.decoder(mu)
        components = [];offset = 0
        for size in model.num_categories:
            components.append(torch.nn.functional.one_hot(output[0][:,offset:offset+size].argmax(1),size).float())
            offset += size
        components.append(output[-2])
        reconstruction = torch.cat(components,dim=1).cpu().numpy()
    reconstructed,_,_ = decode_values(reconstruction)
    ref_subset = real.iloc[sample].reset_index(drop=True)
    return {'run':directory.name,'diagnostic_scope':'CPU regeneration of existing weights at 4096 rows, not exact replay of saved generation RNG; no training or final queries.',
            'latent':latent,'prior_generated_embedding_distances':first_distances,'generation_repetitions':repetitions,
            'posterior_mean_reconstruction_queries':query_diagnostics(ref_subset,reconstructed),
            'posterior_mean_note':'Uses categorical argmax and posterior mean, so differs from the native stochastic generation path.'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    started = time.monotonic();torch.set_num_threads(1)
    names = ['pilot_nonprivate_seed42','pilot_nonprivate_seed42_e50','pilot_nonprivate_seed42_e100',
             'overnight_lr100_seed42','overnight_scale100k_seed42','overnight_repeat43_seed43','overnight_repeat44_seed44',
             'gmm100_seed43','gmm100_seed44']
    reports = []
    with dask.config.set(scheduler='synchronous'),threadpool_limits(limits=1):
        for name in names:
            p = BASE/name
            if not (p/'summary.json').exists(): continue
            progress = json.loads((p/'progress.json').read_text())
            if progress['state']!='completed':continue
            print('Analyze stages:',name,flush=True)
            reports.append(stages(p))
        models = []
        for name in ['pilot_nonprivate_seed42_e100','overnight_lr100_seed42','gmm100_seed43','gmm100_seed44']:
            if any(r['run']==name for r in reports):
                print('CPU diagnostic inference:',name,flush=True)
                models.append(cpu_model_diagnostics(BASE/name))
    result = clean({'scope':'Development-only diagnostics. No reads/evaluation of frozen final queries.',
                    'runs':reports,'cpu_model_diagnostics':models,'elapsed_seconds':time.monotonic()-started})
    (args.out/'diagnostics.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    lines = ['# Development query and transform diagnostics','',result['scope'],'',
             '| Run | Mean development error | Roundtrip IN_BYTES sum error | UDP fraction real → synthetic | P(dst53 given UDP) real → synthetic |',
             '|---|---:|---:|---|---|']
    for r in reports:
        q = {v['query']:v for v in r['roundtrip_queries']}
        a=r['reference']['udp_dst53'];b=r['synthetic']['udp_dst53']
        conditional = 'n/a' if a['dst53_given_udp'] is None or b['dst53_given_udp'] is None else f"{a['dst53_given_udp']:.1%} → {b['dst53_given_udp']:.1%}"
        lines.append(f"| {r['run']} | {r['development_score']:.2%} | {q['sum_in_bytes']['relative_error']:.2%} | {a['udp_fraction']:.1%} → {b['udp_fraction']:.1%} | {conditional} |")
    lines += ['', '## Numeric roundtrip, original 100-epoch run','']
    original = next(r for r in reports if r['run']=='pilot_nonprivate_seed42_e100')
    for col,v in original['numeric_roundtrip'].items():
        lines.append(f"- {col}: {v['fraction_outside_1unit_plus_0p1pct_tolerance']:.2%} of rows exceed inverse tolerance; GMM boundary fraction {v['saved_gmm_normalized_at_clip_boundary_fraction']:.2%}.")
    lines += ['', '## Tail concentration','']
    for r in reports:
        a=r['reference']['numeric']['IN_BYTES'];b=r['synthetic']['numeric']['IN_BYTES']
        lines.append(f"- {r['run']}: IN_BYTES p99 {a['p99']:g} → {b['p99']:g}; max {a['max']:g} → {b['max']:g}; largest 1% rows share {a['share_sum_in_largest_1pct_rows']:.1%} → {b['share_sum_in_largest_1pct_rows']:.1%}.")
    lines += ['', '## Independent CPU generation repetitions','']
    for m in models:
        parts=[]
        for query in DEV:
            errors=[next(q['relative_error'] for q in run['queries'] if q['query']==query) for run in m['generation_repetitions']]
            parts.append(f"{query}: {min(errors):.1%}–{max(errors):.1%}")
        lines.append('- '+m['run']+': '+'; '.join(parts))
        lines.append('  Latent diagnostic: '+json.dumps(clean(m['latent'])))
        lines.append('  Nearest-token angular distance: '+json.dumps(clean(m['prior_generated_embedding_distances'])))
    rows=len(pd.read_csv(BASE/'pilot_nonprivate_seed42_e100/reference_input.csv'))
    p_zero=(1-1/rows)**20000
    lines += ['', '## Interpretation limits','',
              f'A predicate with one reference match in {rows:,} rows has approximately {p_zero:.1%} probability of zero matches in an ideal IID 20k synthetic sample. A 100% relative error on that single rare query does not alone prove model failure.',
              'Stage errors are diagnostic comparisons, not an additive causal decomposition: nonlinear transforms can cancel or amplify model bias.',
              'Numeric clipping is an upstream GMM design choice. The log_minmax variant removes measured roundtrip loss but did not universally improve generated query fidelity.',
              'Native VAE_corr.generate samples latent z and categorical components, but continuous outputs use decoder means; predicted covariance noise is not added. This is a source-confirmed limitation, not a measured proof of the sole cause.',
              'Nearest-token distances measure off-vocabulary embeddings, not classification accuracy. CPU 4096-row repetitions separate some generation randomness from retraining variability but use different sampling size/RNG than stored outputs.',
              'Final-query answers were not computed. No final model or gate threshold should be selected on those queries.']
    (args.out/'report.md').write_text('\n'.join(lines)+'\n')
    print('Saved',args.out/'report.md',flush=True)

if __name__=='__main__':
    main()
