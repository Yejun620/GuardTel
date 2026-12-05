"""Retained-only conditional evidence extraction and sealed answer selection."""
import argparse
from pathlib import Path
import math
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_conditional_common import *


def boundary():
    from scripts.paper_serving_worker import boundary as install
    denied=install()
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,Path)):
            import os
            path=Path(os.fsdecode(args[0])).resolve()
            for directory in (OUT/'verification',OUT/'offline_labels',OUT/'evaluation'):
                if path==directory or directory in path.parents:
                    denied.append(str(path));raise PermissionError('Conditional labels/verification denied')
    sys.addaudithook(audit);return denied


def extract():
    denied=boundary()
    import numpy as np
    from app.conditional_stats import ConditionalTable,ConditionalSynopsis
    from app.paper_stats import tolerance
    p=read(DEFS/'protocol.json');verify(p['files']);verify(read(OUT/'summary_manifest.json')['files'])
    queries=read(DEFS/'queries.json');outputs={}
    for label,spec in p['sources'].items():
        synopsis=ConditionalSynopsis(OUT/'summaries'/spec['schema_source'])
        grid=[synopsis.evaluate(q) for q in queries];native={};auxiliary={};started=time.monotonic()
        for seed in spec['seeds']:
            if seed is None:continue
            bank=spec['banks'][str(seed)];values=np.load(ROOT/bank['native'],allow_pickle=False)['values']
            table=ConditionalTable(values,spec['archive']['rows']);batches=[ConditionalTable(v,spec['archive']['rows']) for v in np.array_split(values,5)]
            primary=[table.evaluate(q) for q in queries];draws=[[b.evaluate(q) for b in batches] for q in queries]
            native[str(seed)]=dict(primary=primary,batches=draws)
            other={}
            for kind in ('tvae','copula'):
                table=ConditionalTable(np.load(ROOT/bank[kind],allow_pickle=False)['values'],spec['archive']['rows'])
                other[kind]=[table.evaluate(q) for q in queries]
            auxiliary[str(seed)]=other
            write(OUT/'feature_progress.json',dict(cohort=label,seed=seed,seconds=time.monotonic()-started,utc=now()))
        rows={}
        for seed in spec['seeds']:
            if seed is None:continue
            rows[str(seed)]=[]
            for i,q in enumerate(queries):
                a=native[str(seed)]['primary'][i];point=a['point'];draws=native[str(seed)]['batches'][i]
                support=float(np.mean([v['support'] for v in draws]));valid=[v['point'] for v in draws if v['point'] is not None]
                peers=[native[str(s)]['primary'][i]['point'] for s in spec['seeds'] if s!=seed and native[str(s)]['primary'][i]['point'] is not None]
                tv=auxiliary[str(seed)]['tvae'][i];gc=auxiliary[str(seed)]['copula'][i]
                scale=tolerance(q,point) if point is not None else 1.
                variation=float(np.std(valid,ddof=1))/scale if len(valid)>=2 else 1e6
                disagreement=max((abs(x-point)/scale for x in peers),default=1e6) if point is not None else 1e6
                distances={k:abs(v['point']-point)/scale if point is not None and v['point'] is not None else None for k,v in [('tvae',tv),('copula',gc)]}
                scores=dict(simple=-math.log10(1+support)+math.log1p(min(variation,1e6)),
                    g2=-math.log10(1+support)+4*math.log1p(min(disagreement,1e6)),
                    veto=max(distances.values()) if all(v is not None for v in distances.values()) else None)
                rows[str(seed)].append(dict(id=q['id'],native=a,tvae=tv,copula=gc,support=support,
                    valid_batches=len(valid),valid_peers=len(peers),scores=scores,distances=distances))
        cuts={}
        for seed,items in rows.items():
            cuts[seed]={}
            for family in sorted({q['family'] for q in queries}):
                cuts[seed][family]={}
                for key in ('simple','g2'):
                    vals=[r['scores'][key] for q,r in zip(queries,items) if q['split']=='calibration' and q['family']==family and r['native']['point'] is not None]
                    cuts[seed][family][key]=float(np.quantile(vals,p['gates']['score_quantile'],method='higher')) if vals else None
        outputs[label]=dict(grid=grid,seeds=rows,cutoffs=cuts)
    if denied:raise PermissionError(str(denied))
    write(OUT/'serving/features.json',dict(cohorts=outputs,boundary=dict(raw_reads=0,label_reads=0),**FLAGS),exclusive=True)
    write(OUT/'serving/features_seal.json',dict(sha256=sha(OUT/'serving/features.json'),protocol_sha256=sha(DEFS/'protocol.json'),**FLAGS),exclusive=True)


def model_eligibility(q,row,p):
    present=row['native']['point'] is not None and row['support']>0
    simple=present and row['valid_batches']>=p['gates']['min_defined_batches']
    g2=present and row['valid_peers']>=p['gates']['min_defined_native_peers']
    veto=present and row['scores']['veto'] is not None and row['scores']['veto']<=p['gates']['veto_tolerance']
    tv=row['tvae']['point'];native=row['native']['point'];gc=row['copula']['point']
    if tv is None or native is None or gc is None or row['tvae']['support']==0:tv_veto=False
    else:
        from app.paper_stats import tolerance
        tv_veto=max(abs(tv-native),abs(tv-gc))/tolerance(q,tv)<=p['gates']['veto_tolerance']
    return simple,g2,veto,tv_veto


def answer(method,q,row,grid,cuts,calibrated,p,synopsis):
    def numeric(value,source):return dict(point=value,status='ANSWER' if value is not None else 'ABSTAIN',source=source,certified=False)
    if method=='grid_midpoint':
        if grid['empty_certified']:return dict(point=None,status='EMPTY_CERTIFIED',source='SYNOPSIS',certified=True)
        return numeric(grid['midpoint'],'SYNOPSIS_MIDPOINT')
    if method=='grid_certified' or method.startswith('grid_'):
        if grid['empty_certified']:return dict(point=None,status='EMPTY_CERTIFIED',source='SYNOPSIS',certified=True)
        if method!='grid_model_certificate' and grid['certified']:
            return dict(point=grid['point'],status='ANSWER',source='SYNOPSIS',certified=True)
        if method=='grid_certified':return numeric(None,'SYNOPSIS')
    if row is None:return numeric(None,'UNAVAILABLE_MODEL')
    primary=row['native']['point'];simple,g2,veto,tv_veto=model_eligibility(q,row,p)
    allow_simple=simple and cuts[q['family']]['simple'] is not None and row['scores']['simple']<=cuts[q['family']]['simple']
    allow_g2=g2 and cuts[q['family']]['g2'] is not None and row['scores']['g2']<=cuts[q['family']]['g2']
    if method=='native_off':return numeric(primary,'PRVTEL')
    if method=='tvae_off':return numeric(row['tvae']['point'],'TVAE')
    if method=='copula_off':return numeric(row['copula']['point'],'COPULA')
    if method=='native_simple':return numeric(primary if allow_simple else None,'PRVTEL')
    if method=='native_g2':return numeric(primary if allow_g2 else None,'PRVTEL')
    if method in ('native_veto','grid_then_native_veto'):return numeric(primary if veto else None,'PRVTEL')
    if method in ('tvae_veto','grid_then_tvae_veto'):return numeric(row['tvae']['point'] if tv_veto else None,'TVAE')
    if method=='grid_then_calibrated':
        rule=calibrated[q['family']];cut=rule['cutoff']
        eligible=primary is not None and row['support']>0 and row['scores']['veto'] is not None
        return numeric(primary if eligible and cut is not None and row['scores']['veto']<=cut else None,'PRVTEL_CALIBRATED')
    if method=='grid_model_certificate':
        if synopsis.certify_model(q,grid,primary):return dict(point=primary,status='ANSWER',source='PRVTEL_CERTIFIED',certified=True)
        if grid['certified']:return dict(point=grid['point'],status='ANSWER',source='SYNOPSIS',certified=True)
        return numeric(None,'CERTIFICATE_UNAVAILABLE')
    raise ValueError('Unknown method '+method)


def decide():
    denied=boundary()
    from app.conditional_stats import ConditionalSynopsis
    p=read(DEFS/'protocol.json');verify(p['files']);verify(read(OUT/'summary_manifest.json')['files'])
    queries=read(DEFS/'queries.json');path=OUT/'serving/features.json'
    if sha(path)!=read(OUT/'serving/features_seal.json')['sha256']:raise ValueError('Feature seal differs')
    evidence=read(path)['cohorts'];rules=read(OUT/'calibration/rules.json')
    if rules['features_sha256']!=sha(path):raise ValueError('Calibration provenance differs')
    outputs={};matched={}
    for label,spec in p['sources'].items():
        synopsis=ConditionalSynopsis(OUT/'summaries'/spec['schema_source']);features=evidence[label];rows=[]
        methods=SUMMARY_METHODS if not spec['banks'] else METHODS
        for seed in spec['seeds']:
            for i,q in enumerate(queries):
                row=features['seeds'][str(seed)][i] if seed is not None else None
                for method in methods:
                    result=answer(method,q,row,features['grid'][i],features['cutoffs'].get(str(seed),{}),
                        rules['cohorts'].get(label,{}).get(str(seed),{}),p,synopsis)
                    rows.append(dict(method=method,seed=seed,id=q['id'],family=q['family'],group=q['block'],predicate_group=q['group'],
                        split=q['split'],template=q['template'],**result))
            if seed is not None:
                base={};candidates={}
                for i,q in enumerate(queries):
                    if q['split']!='evaluation':continue
                    item=features['seeds'][str(seed)][i];grid=features['grid'][i]
                    cert=answer('grid_certified',q,item,grid,{}, {},p,synopsis)
                    if cert['status']!='ABSTAIN':base[q['id']]=cert;continue
                    if item['native']['point'] is None or item['support']<=0:continue
                    _,_,veto,_=model_eligibility(q,item,p)
                    candidates.setdefault(q['family'],[]).append(dict(id=q['id'],item=item,target=veto))
                for score in ('g2','simple','veto','tvae'):
                    selected=dict(base)
                    for family,eligible in candidates.items():
                        k=sum(e['target'] for e in eligible)
                        def key(e):
                            value=e['item']['distances']['tvae'] if score=='tvae' else e['item']['scores'][score]
                            return (value if value is not None else 1e12,e['id'])
                        for e in sorted(eligible,key=key)[:k]:
                            selected[e['id']]=dict(point=e['item']['native']['point'],status='ANSWER',source='PRVTEL',certified=False)
                    for q in queries:
                        if q['split']!='evaluation':continue
                        result=selected.get(q['id'],dict(point=None,status='ABSTAIN',source='NONE',certified=False))
                        matched.setdefault(label,[]).append(dict(method='matched_'+score,seed=seed,id=q['id'],family=q['family'],
                            group=q['block'],predicate_group=q['group'],split=q['split'],template=q['template'],**result))
        outputs[label]=rows
    if denied:raise PermissionError(str(denied))
    write(OUT/'serving/decisions.json',dict(cohorts=outputs,matched=matched,boundary=dict(raw_reads=0,label_reads=0),**FLAGS),exclusive=True)
    write(OUT/'serving/decisions_seal.json',dict(sha256=sha(OUT/'serving/decisions.json'),
        rules_sha256=sha(OUT/'calibration/rules.json'),features_sha256=sha(path),protocol_sha256=sha(DEFS/'protocol.json'),utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['features','decisions']);args=parser.parse_args()
    {'features':extract,'decisions':decide}[args.stage]()
