"""Resource statistics and development-only query selection; no scoring/oracle code."""
import math
import os
from pathlib import Path
import statistics


def latency_summary(values):
    if not values or any(type(v) not in (int,float) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError('Nonempty finite nonnegative timings required')
    ordered=sorted(values)
    return dict(n=len(values),minimum_seconds=ordered[0],median_seconds=statistics.median(ordered),
                p95_seconds=ordered[math.ceil(.95*len(ordered))-1],maximum_seconds=ordered[-1])


def select_probes(catalogue):
    if catalogue['role']!='calibration' or len(catalogue['queries'])!=180:
        raise ValueError('Use only the complete approved calibration catalogue')
    chosen=[]
    for arity in (1,2,3):
        for aggregate in ('count','sum','mean'):
            chosen.append(next(q for q in catalogue['queries'] if
                               q['aggregate']['function']==aggregate and len(q['predicates'])==arity))
    return chosen


def directory_footprint(root):
    """Count regular paths and unique inodes without following symlinks."""
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError('Use a real directory prefix')
    logical=unique=allocated=files=links=0;seen=set();allocation_available=True
    for folder,dirs,names in os.walk(root,followlinks=False):
        for name in list(dirs):
            if (Path(folder)/name).is_symlink():dirs.remove(name);links+=1
        for name in names:
            path=Path(folder)/name
            if path.is_symlink():links+=1;continue
            if not path.is_file():continue
            stat=path.stat();files+=1;logical+=stat.st_size
            key=(stat.st_dev,stat.st_ino)
            if key in seen:continue
            seen.add(key);unique+=stat.st_size
            if hasattr(stat,'st_blocks'):allocated+=stat.st_blocks*512
            else:allocation_available=False
    return dict(regular_file_paths=files,logical_regular_path_bytes=logical,unique_regular_inodes=len(seen),
                unique_inode_content_bytes=unique,unique_inode_allocated_bytes=allocated if allocation_available else None,
                symlinks_not_followed=links)


def summarize_runs(runs):
    if len(runs)!=3:raise ValueError('Exactly three prespecified process repetitions required')
    warm=[r for run in runs for r in run['warm_requests']]
    if any(len(run['warm_requests'])!=45 for run in runs):raise ValueError('Incomplete warm request schedule')
    by_query={}
    for arity in (1,2,3):
        for function in ('count','sum','mean'):
            values=[r['seconds'] for r in warm if r['arity']==arity and r['aggregate']==function]
            if len(values)!=15:raise ValueError('Unbalanced fixed query schedule')
            by_query[f'{function};arity={arity}']=latency_summary(values)
    return dict(startup_to_health=latency_summary([r['startup_seconds'] for r in runs]),
                first_calibration_request=latency_summary([r['first_calibration_seconds'] for r in runs]),
                first_validation_role_request=latency_summary([r['first_validation_seconds'] for r in runs]),
                warm_all=latency_summary([r['seconds'] for r in warm]),warm_by_aggregate_arity=by_query,
                process_peak_rss_bytes=[r['peak_main_rss_bytes'] for r in runs],
                process_tree_peak_summed_rss_bytes=[r['peak_tree_rss_bytes'] for r in runs])
