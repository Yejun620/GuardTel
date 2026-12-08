"""Path-only adapters for strong-synopsis comparison and five-seed CIC scoring."""
import copy
import hashlib
from pathlib import Path
import shutil
import sys
import types

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cic5_common import *

OLD=ROOT/'runs/paper_cpu_extension_2026-12-06_v1'
OLD_DEFS=ROOT/'configs/paper_cpu_extension_2026-12-06_v1'
BASES=('grid','histogram','large_histogram')
VARIANTS=('primary_off','histogram_summary','large_histogram_summary','large_histogram_both','large_histogram_calibrated')


def phase_dir(phase):
    if phase not in ('previous3seed','final5seed'):raise ValueError(phase)
    return OUT/'cpu'/phase


def feature_path(phase,bank,batches):
    key=hashlib.sha256((str(bank)+':'+str(batches)).encode()).hexdigest()
    return phase_dir(phase)/'features'/(key+'.npz')


def reference_source(dataset,calibration_only):
    directory=CIC if dataset=='cic100k' else OLD
    workload='transfer' if dataset=='cic100k' else 'fresh'
    return directory/f'offline_labels/{workload}/{dataset}_{"calibration" if calibration_only else "all"}.json'


def adapter(phase):
    source=ROOT/'scripts/paper_cpu_extension_worker.py';w=types.ModuleType('scripts._cic5_evaluation');w.__file__=str(source)
    exec(compile(source.read_text(),str(source),'exec'),w.__dict__)
    w.OUT=phase_dir(phase);w.DEFS=w.OUT/'config'
    w.queries=lambda _:read(DEFS/'queries.json')
    w.feature_path=lambda bank,workload,batches=True:feature_path(phase,bank,batches)
    w.truth_for=lambda dataset,workload,calibration_only=False:read(reference_source(dataset,calibration_only))['rows']
    from scripts.paper_cic5_evaluate import boundary
    w.install_boundary=lambda:boundary(phase)
    return w


def register(phase):
    target=phase_dir(phase)/'config/protocol.json'
    if target.exists():
        p=read(target);verify(p['code_files']);verify(p['inputs']);return p
    old=read(OLD_DEFS/'protocol.json');previous=read(CIC/'evaluation_config/protocol.json')
    train=read(DEFS/'protocol.json');verify(train['files']);verify(train['protected_files'])
    questions=read(CIC_DEFS/'queries.json');queryfile=DEFS/'queries.json'
    if not queryfile.exists():write(queryfile,questions,exclusive=True)
    elif read(queryfile)!=questions:raise ValueError('Registered query changed')
    cohorts={k:copy.deepcopy(old['cohorts'][k]) for k in ('cpu_new100k','cpu_ton100k')}
    cohorts['cpu_cic100k']=copy.deepcopy(previous['cohorts']['cpu_cic100k'])
    if phase=='final5seed':
        extra=read(OUT/'copula/completed.json')
        for seed in (48,49):
            bank={}
            for family in ('native','tvae'):
                record=read(OUT/'jobs'/f'cic_{family}_{seed}'/'completed.json')['result']
                if record['archive']['sha256']!=train['archive']['sha256'] or record['generated_rows']!=100000:
                    raise ValueError('Mismatched new bank')
                bank[family]=record['bank']
            bank['copula']=next(x['path'] for x in extra['banks'] if x['seed']==seed)
            cohorts['cpu_cic100k']['banks'][str(seed)]=bank
    retained={};summaries={};inputs=[OLD_DEFS/'protocol.json',CIC/'evaluation_config/protocol.json',DEFS/'protocol.json',queryfile]
    for name,spec in cohorts.items():
        dataset=spec['dataset'];parent=previous if dataset=='cic100k' else old
        spec['seeds']=sorted(map(int,spec['banks']))
        if dataset=='cic100k':
            rich=read(ROOT/'runs/paper_cpu_closeout_2026-12-08_v1/rich_synopses/selection.json')['selected']['1048576']['histogram']['path']
        else:
            rich=read(OLD/f'richer_synopses/{dataset}/selection.json')['selected']['1048576']['histogram']['path']
        summaries[dataset]=dict(parent['summaries'][dataset],large_histogram=rich)
        for folder in summaries[dataset].values():
            for f in (ROOT/folder).rglob('*'):
                if f.is_file():retained[str(f.relative_to(ROOT))]=sha(f)
        for seed,bank in spec['banks'].items():
            for kind,name in bank.items():
                retained[name]=sha(ROOT/name)
                source=None
                if dataset=='cic100k':
                    from scripts.paper_cic_gpu_common import feature_path as old_feature
                    candidate=old_feature(name,'transfer',kind=='native')
                else:
                    from scripts.paper_cpu_extension_common import feature_path as old_feature
                    candidate=old_feature(name,'fresh',kind=='native')
                if candidate.with_suffix('.json').exists():source=candidate
                dest=feature_path(phase,name,kind=='native')
                if source and not dest.exists():
                    seal=read(source.with_suffix('.json'))
                    if seal['bank_sha256']!=retained[name] or seal['questions_sha256']!=sha(queryfile):raise ValueError('Cached feature input mismatch')
                    if sha(source)!=seal['sha256']:raise ValueError('Cached feature changed')
                    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest);shutil.copyfile(source.with_suffix('.json'),dest.with_suffix('.json'))
        calibration=reference_source(dataset,True);inputs.append(calibration)
        dest=phase_dir(phase)/f'offline_labels/fresh/{dataset}_calibration.json';dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(calibration,dest)
    files=read(OUT/'cpu_ready.json')['files']
    p=dict(version='strong-synopsis-and-five-seed-v1',phase=phase,registered_utc=now(),cohorts=cohorts,
        summaries=summaries,retained_files=retained,gates=train['gates'],serious_error=train['serious_error'],
        query_files=dict(fresh=str(queryfile.relative_to(ROOT))),bases=BASES,code_files=files,
        inputs={str(f.relative_to(ROOT)):sha(f) for f in inputs},protected_files=train['protected_files'],
        resource=dict(variants=VARIANTS,seed=42,repeats=3,queries=864,os_cache_flushed=False),
        scope=train['scope']+' Strong-synopsis residual rules recalibrated only on their own calibration subset; all registered methods/seeds reported.',**FLAGS)
    verify(retained);write(target,p,exclusive=True);return p
