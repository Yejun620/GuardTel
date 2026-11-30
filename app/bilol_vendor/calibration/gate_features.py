"""Serving-side features from synthetic samples only; no oracle imports or inputs."""
import math
import statistics

from .query_spec import answer, validate_rows

SEEDS=(104729,130363,155921,181081,206369)
SAMPLE_ROWS=4096
FEATURE_KEYS={'query_id','estimate','defined','support_min','support_total','relative_se','replicates','sample_rows'}


def validate_feature(feature):
    if set(feature)!=FEATURE_KEYS:raise ValueError('Unexpected feature fields; raw labels/support are forbidden')
    if not isinstance(feature['query_id'],str) or not feature['query_id']:raise ValueError('Missing query id')
    if type(feature['defined']) is not bool or feature['defined']!=(feature['estimate'] is not None):raise ValueError('Defined flag mismatch')
    for key in ('support_min','support_total','sample_rows','replicates'):
        if type(feature[key]) is not int or feature[key]<0:raise ValueError('Invalid feature count')
    if feature['replicates']<2 or feature['sample_rows']<feature['replicates']:raise ValueError('Insufficient replicates')
    if feature['support_min']*feature['replicates']>feature['support_total'] or feature['support_total']>feature['sample_rows']:raise ValueError('Inconsistent synthetic support')
    for key in ('estimate','relative_se'):
        if feature[key] is not None and (type(feature[key]) not in (int,float) or not math.isfinite(feature[key]) or feature[key]<0):raise ValueError('Nonfinite/negative serving feature')
    return feature


def features_from_batches(batches,queries,reference_rows):
    if len(batches)<2 or len({len(b) for b in batches})!=1:raise ValueError('Equal-size independent batches required')
    for batch in batches:validate_rows(batch)
    pooled=[row for batch in batches for row in batch];result=[]
    for query in queries:
        point=answer(pooled,query,reference_rows)
        replicates=[answer(batch,query,reference_rows) for batch in batches]
        values=[r['estimate'] for r in replicates]
        se=(statistics.stdev(values)/math.sqrt(len(values))/max(abs(point['estimate']),1)
            if point['defined'] and all(v is not None for v in values) else None)
        feature=dict(query_id=query['id'],estimate=point['estimate'],defined=point['defined'],
                     support_min=min(r['synthetic_support'] for r in replicates),support_total=point['synthetic_support'],
                     relative_se=se,replicates=len(batches),sample_rows=len(pooled))
        result.append(validate_feature(feature))
    return result


def collect(generator,queries,reference_rows,*,role,mode):
    if role not in ('calibration','validation') or mode not in ('fresh','replay'):raise ValueError('Development roles/backends only')
    seeds=[s+(1000000 if role=='validation' else 0) for s in SEEDS]
    batches=[generator.sample(seed,SAMPLE_ROWS) for seed in seeds]
    if any(len(batch)!=SAMPLE_ROWS for batch in batches):raise ValueError('Generator returned wrong row count')
    return dict(role=role,backend=mode,fresh_vae_inference=mode=='fresh',model_artifact_version=generator.artifact_version,
                inference_seeds=seeds,rows_per_seed=SAMPLE_ROWS,reference_rows=reference_rows,
                features=features_from_batches(batches,queries,reference_rows),
                scope='Synthetic support and sampling dispersion; no raw truth, no bound on model bias')
