"""Offline builders: public-grid synopsis, pinned CountSketch, and SDV copula."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import random
import resource
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
import numpy as np
import pandas as pd
from app.paper_stats import COLUMNS, BIN_STARTS
from scripts.paper_common import OUT, DEFS, FLAGS, SEEDS, read, write, sha
from scripts.paper_upstream import count_sketch,positional_count_sketch


def source(protocol):
    p=ROOT/protocol['archive']['path']
    if sha(p)!=protocol['archive']['sha256']: raise ValueError('Raw archive changed')
    frame=pd.read_csv(p)[list(COLUMNS)].astype('int64')
    if len(frame)!=protocol['archive']['rows'] or (frame<0).any().any(): raise ValueError('Archive schema changed')
    return frame


def sketches(frame, directory):
    directory=Path(directory)
    CS=positional_count_sketch(); Original=count_sketch(); data={}; spec={}
    codes=np.column_stack([np.searchsorted(BIN_STARTS[c],frame[c],side='right')-1 for c in COLUMNS])
    def add(name, values):
        sketch=CS(2000,7,rho=None); sketch.batch_update(pd.Series(values))
        vocab=np.unique(values)
        data[name+'_matrix']=sketch.C
        upstream=Original(2000,7,rho=None);upstream.batch_update(pd.Series(values))
        data[name+'_upstream_matrix']=upstream.C
        data[name+'_vocab']=vocab
        spec[name]=dict(width=2000,depth=7,candidates=len(vocab))
    for i,c in enumerate(COLUMNS): add('column_'+str(i), frame[c].to_numpy())
    import itertools
    for i,j in itertools.combinations(range(8),2): add(f'pair_{i}_{j}',codes[:,i]*9+codes[:,j])
    directory.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(directory/'sketches.npz',**data)
    write(directory/'metadata.json',dict(spec=spec,rows=len(frame),npz_sha256=sha(directory/'sketches.npz'),
        matrix_bytes_per_variant=sum(v.nbytes for k,v in data.items() if k.endswith('_matrix'))//2,
        vocabulary_bytes=sum(v.nbytes for k,v in data.items() if k.endswith('_vocab')),
        serialized_bytes=(directory/'sketches.npz').stat().st_size,
        primary_variant='positional-update fix, explicitly labeled',
        upstream_variant='Original unchanged; pandas label alignment defect preserved',**FLAGS))
    return read(directory/'metadata.json')


def copula(protocol, quick=False):
    from sdv.metadata import SingleTableMetadata
    from sdv.single_table import GaussianCopulaSynthesizer
    started=time.monotonic(); frame=source(protocol)
    if quick: frame=frame.head(2000)
    destination=OUT/('copula_probe' if quick else 'copula')
    if destination.exists(): raise FileExistsError(str(destination))
    destination.mkdir(parents=True)
    metadata=SingleTableMetadata()
    metadata.detect_from_dataframe(frame)
    for col in COLUMNS:
        metadata.update_column(column_name=col,sdtype='categorical' if col in COLUMNS[:3] else 'numerical')
    metadata.validate(); metadata.validate_data(frame)
    np.random.seed(202612025); random.seed(202612025)
    synth=GaussianCopulaSynthesizer(metadata,default_distribution='beta',
                                   enforce_min_max_values=True,enforce_rounding=True)
    synth.fit(frame)
    synth.save(filepath=str(destination/'model.pkl'))
    metadata.save_to_json(filepath=str(destination/'sdv_metadata.json'))
    fit_seconds=time.monotonic()-started
    banks=[]
    for seed in (SEEDS[:1] if quick else SEEDS):
        # SDV sets sampling randomness through this method in the pinned version.
        synth._set_random_state(seed+202612020)
        rows=200 if quick else 100000
        began=time.monotonic(); sampled=synth.sample(num_rows=rows,batch_size=20000)
        values=sampled[list(COLUMNS)].to_numpy(dtype=float)
        if not np.isfinite(values).all() or np.any(values<0) or np.any(values>=2**63):
            raise ValueError('Copula produced invalid values; not silently clipped')
        values=np.rint(values).astype('int64')
        path=destination/f'seed{seed}.npz'
        np.savez_compressed(path,values=values)
        banks.append(dict(seed=seed,path=str(path.relative_to(ROOT)),sha256=sha(path),
                          rows=rows,sampling_seconds=time.monotonic()-began))
    versions={p:importlib.metadata.version(p) for p in ('sdv','copulas','rdt','numpy','pandas','scipy','torch')}
    result=dict(status='completed',fit_rows=len(frame),fit_seconds=fit_seconds,total_seconds=time.monotonic()-started,
        peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        versions=versions,model_sha256=sha(destination/'model.pkl'),
        model_bytes=(destination/'model.pkl').stat().st_size,banks=banks,
        note='Deterministic parameter fit; seeded generation replicates, not independent training seeds.',**FLAGS)
    write(destination/'completed.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--copula',action='store_true');p.add_argument('--probe',action='store_true')
    args=p.parse_args();print(json.dumps(copula(read(DEFS/'protocol.json'),args.probe)))
