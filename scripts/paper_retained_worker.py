"""Generate new fixed samples from pinned native bundles, on CPU only."""
import argparse
import shutil
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
import numpy as np
from scripts.paper_common import OUT, DEFS, FLAGS, read, write, sha
from app.paper_stats import COLUMNS


def package(seed):
    if seed in (42,43,44):
        path=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
        return path,sha(path/'manifest.json')
    source=OUT/f'gpu/seed{seed}'
    p=read(DEFS/'protocol.json'); summary=read(source/'summary.json')
    if summary['source_sha256']!=p['archive']['sha256'] or summary['seed']!=seed or summary['epochs']!=200:
        raise ValueError('Fresh checkpoint recipe mismatch')
    target=OUT/f'models/seed{seed}'
    names=['model.pth','model_init_params.pkl','preprocessors.pkl','resolved_config.json']
    names += [f'{kind}_dim10_trees100_{suffix}' for kind in ('PORT','PROTOCOL') for suffix in ('ann.ann','idx_map.json')]
    if target.exists():
        manifest=read(target/'manifest.json')
        for name in names:
            if sha(target/name)!=sha(source/name) or sha(target/name)!=manifest['files'][name]['sha256']:
                raise ValueError('Partial or changed packaged checkpoint')
        return target,sha(target/'manifest.json')
    target.mkdir(parents=True)
    for name in names: shutil.copyfile(source/name,target/name)
    write(target/'manifest.json',dict(artifact_version=f'paper_native_seed{seed}',
          archive_sha256=p['archive']['sha256'],**FLAGS,
          files={n:dict(sha256=sha(target/n),bytes=(target/n).stat().st_size) for n in names}),exclusive=True)
    return target,sha(target/'manifest.json')


def generate(seed):
    from app.native_bundle import NativeBundleGenerator
    p=read(DEFS/'protocol.json');root=OUT/f'retained/seed{seed}'
    complete=root/'completed.json'
    if complete.exists():
        result=read(complete)
        if sha(root/'bank.npz')!=result['bank_sha256']: raise ValueError('Retained bank changed')
        return result
    root.mkdir(parents=True,exist_ok=True)
    if (root/'bank.npz').exists(): raise FileExistsError('Partial bank preserved')
    bundle,manifest_sha=package(seed); started=time.monotonic()
    model=NativeBundleGenerator(bundle,manifest_sha,batch_size=512)
    arrays=[]; seeds=[]
    for batch in range(p['retained']['batches']):
        latent=p['retained']['latent_seed_base']+seed*10+batch
        seeds.append(latent)
        records=model.sample(latent,p['retained']['rows_per_batch'])
        array=np.asarray([[r[c] for c in COLUMNS] for r in records],np.int64)
        if np.any(array<0): raise ValueError('Native generation overflow/negative value')
        arrays.append(array)
        write(root/'progress.json',dict(batch=batch+1,total=p['retained']['batches'],seed=seed))
    values=np.concatenate(arrays)
    np.savez_compressed(root/'bank.npz',values=values)
    result=dict(status='completed',seed=seed,rows=len(values),latent_seeds=seeds,
                bundle=str(bundle.relative_to(ROOT)),manifest_sha256=manifest_sha,
                bank_sha256=sha(root/'bank.npz'),elapsed_seconds=time.monotonic()-started,**FLAGS)
    write(complete,result);return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int,required=True)
    print(generate(p.parse_args().seed))
