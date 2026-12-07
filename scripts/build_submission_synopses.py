"""Query-independent synopsis candidates and exact retained-byte budgets."""
import io
from pathlib import Path
import shutil
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import read,write,sha,FLAGS


def total_bytes(directory):return sum(f.stat().st_size for f in Path(directory).rglob('*') if f.is_file())


def build_candidates(archive,destination,budgets=(65536,131072,262144,1048576)):
    import numpy as np
    from scripts.paper_baselines import source
    from scripts.build_grid_synopsis import build,public_cuts
    from app.grid_synopsis import GridSynopsis
    from app.paper_stats import COLUMNS
    frame=source({'archive':archive});values=frame[list(COLUMNS)].to_numpy()
    destination=Path(destination)
    if destination.exists():raise FileExistsError('Prior synopsis candidates preserved')
    destination.mkdir(parents=True);candidates=[]
    for level,priority in [('coarse',0),('medium',1),('fine',2)]:
        base=destination/level/'grid';build(frame,public_cuts(level),base/'fine_grid',archive['sha256'])
        file=base/'fine_grid/cells.npz'
        with np.load(file,allow_pickle=False) as a:data={name:a[name].copy() for name in a.files}
        np.savez_compressed(file,**data)
        metadata=read(base/'fine_grid/metadata.json');metadata['cells_sha256']=sha(file);write(base/'fine_grid/metadata.json',metadata)
        ranges={c:[int(frame[c].min()),int(frame[c].max())] for c in COLUMNS}
        write(base/'bounds.json',dict(rows=len(frame),ranges=ranges,archive_sha256=archive['sha256'],privacy_guarantee_claimed=False))
        grid=GridSynopsis(base/'fine_grid')
        codes=np.column_stack([np.searchsorted(metadata['cuts'][c],values[:,i],side='right')-1 for i,c in enumerate(COLUMNS)])
        unique,inverse=np.unique(codes,axis=0,return_inverse=True)
        if not np.array_equal(unique,grid.codes):raise ValueError('Histogram cell identity differs')
        full={}
        for field in ('IN_BYTES','FLOW_DURATION_MILLISECONDS'):
            pairs,counts=np.unique(np.column_stack([inverse,frame[field].to_numpy()]),axis=0,return_counts=True)
            full[field]=(pairs[:,0],pairs[:,1],counts)
        ordering=np.lexsort((np.arange(len(grid.counts)),-grid.counts))
        base_bytes=total_bytes(base)
        candidates.append(dict(kind='grid',level=level,priority=priority,cells=0,bytes=base_bytes,path=str(base.relative_to(ROOT))))
        prefixes=sorted(set([0,min(4,len(ordering)),min(16,len(ordering)),min(64,len(ordering)),min(256,len(ordering)),min(1024,len(ordering)),len(ordering)]))
        for n in prefixes:
            folder=destination/level/f'hist_{n}';shutil.copytree(base,folder)
            chosen=np.zeros(len(ordering),dtype=bool);chosen[ordering[:n]]=True;data={};fields={}
            for i,(field,(cells,vals,counts)) in enumerate(full.items()):
                selected=chosen[cells];prefix='h'+str(i);fields[field]=prefix
                data[prefix+'_cells']=cells[selected].astype('int32');data[prefix+'_values']=vals[selected].astype('int64');data[prefix+'_counts']=counts[selected].astype('int32')
            np.savez_compressed(folder/'histograms.npz',**data)
            write(folder/'histogram_metadata.json',dict(fields=fields,sha256=sha(folder/'histograms.npz'),archive_sha256=archive['sha256'],
                builder='Exact target-value marginal histograms in selected occupied public cells; cells selected by archive mass and public index, never queries',**FLAGS))
            candidates.append(dict(kind='histogram',level=level,priority=priority,cells=n,bytes=total_bytes(folder),path=str(folder.relative_to(ROOT))))
    selected={}
    for budget in budgets:
        selected[str(budget)]={}
        for kind in ('grid','histogram'):
            feasible=[c for c in candidates if c['kind']==kind and c['bytes']<=budget]
            selected[str(budget)][kind]=max(feasible,key=lambda c:(c['priority'],c['cells'])) if feasible else None
    result=dict(archive_sha256=archive['sha256'],candidates=candidates,selected=selected,budgets=list(budgets),
        selection_rule='Choose finest public grid that fits, then largest mass-ranked whole-cell histogram prefix that fits; no query/answer inputs',**FLAGS)
    write(destination/'selection.json',result,exclusive=True)
    return result
