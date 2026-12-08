"""Finite CPU closeout after the completed third-source experiment."""
import copy
import hashlib
from pathlib import Path
import shutil
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts.paper_common import PYTHON, CPU_ENV, FLAGS, read, write, sha, now, verify

NAME = 'paper_cpu_closeout_2026-12-08_v1'
OUT = ROOT / 'runs' / NAME
DEFS = ROOT / 'configs' / NAME
CIC = ROOT / 'runs/paper_cic_gpu_2026-12-07_v2'
CIC_DEFS = ROOT / 'configs/paper_cic_gpu_2026-12-07_v2'
OLD = ROOT / 'runs/paper_cpu_extension_2026-12-06_v1'
OLD_DEFS = ROOT / 'configs/paper_cpu_extension_2026-12-06_v1'
ENV = dict(CPU_ENV, CUDA_VISIBLE_DEVICES='', NUMEXPR_NUM_THREADS='2', PYTHONUNBUFFERED='1')
STAGES = [('independent_audit', []), ('seed_family_failures', [1]),
    ('matched_stability', [1]), ('cic_richer_synopses', [1]),
    ('cic_official_fidelity', [1]), ('disjoint_sampling', [1]),
    ('error_sensitivity', [1, 4]), ('publish_verify', [1, 2, 3, 4, 5, 6, 7])]


def sampling_jobs():
    result = []
    for i, (cohort, seed) in enumerate((cohort, seed)
            for cohort in ('cpu_ton100k', 'local_hidden256', 'remote_reg0', 'cpu_cic100k')
            for seed in (42, 43, 44)):
        for repeat in (0, 1):
            start = 3612080000 + i * 10000 + repeat * 100
            result.append(dict(cohort=cohort, seed=seed, start=start,
                generation_seeds=[start + b for b in range(5)]))
    seeds = [s for j in result for s in j['generation_seeds']]
    if len(seeds) != len(set(seeds)) or not all(0 <= s < 2**32 for s in seeds):
        raise ValueError('Sampling RNG streams overlap or exceed uint32')
    return result


def original(cohort):
    if cohort == 'cpu_cic100k':
        from scripts.paper_cic_gpu_evaluate import adapter
        return adapter(), CIC, 'transfer'
    import scripts.paper_cpu_extension_worker as old
    return old, OLD, 'fresh'


def sampling_adapter():
    source = ROOT / 'scripts/paper_cpu_extension_worker.py'
    w = types.ModuleType('scripts._closeout_sampling'); w.__file__ = str(source)
    exec(compile(source.read_text(), str(source), 'exec'), w.__dict__)
    w.OUT = OUT; w.DEFS = DEFS
    w.queries = lambda _: read(DEFS / 'queries.json')
    w.load_features = lambda cohort, _: original(cohort)[0].load_features(cohort, original(cohort)[2])
    return w


def freeze():
    target = DEFS / 'protocol.json'
    if target.exists():
        p = read(target); verify(p['code_files']); verify(p['inputs']); verify(p['protected_files']); return p
    if read(CIC / 'completed.json')['status'] != 'completed': raise RuntimeError('CIC pipeline must finish')
    cic = read(CIC / 'evaluation_config/protocol.json'); old = read(OLD_DEFS / 'protocol.json')
    verify(cic['files']); verify(cic['protected_files']); verify(old['code_files'])
    paths = [CIC / 'completed.json', CIC / 'evaluation/summary.json', CIC / 'evaluation_config/protocol.json',
        CIC_DEFS / 'protocol.json', OLD_DEFS / 'protocol.json']
    cohorts = {}; bundles = copy.deepcopy(old['sampling_bundles'])
    selected = ['cpu_ton100k', 'local_hidden256', 'remote_reg0', 'cpu_cic100k']
    for name in selected:
        parent = cic if name == 'cpu_cic100k' else old
        cohorts[name] = copy.deepcopy(parent['cohorts'][name])
        module, directory, workload = original(name)
        dataset = cohorts[name]['dataset']
        for base in ('grid', 'histogram'):
            for sub, source_name, dest_name in [
                ('calibration', name + '_' + base, name + '_' + base),
                ('synopsis_features', dataset + '_' + base, dataset + '_' + base)]:
                src = directory / sub / workload / (source_name + '.json')
                dest = OUT / sub / 'fresh' / (dest_name + '.json')
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists(): shutil.copyfile(src, dest)
                if sha(src) != sha(dest): raise ValueError('Copied retained evidence changed')
                paths += [src, dest]
        paths += list((directory / 'features').glob('*.json'))
        if name == 'cpu_cic100k':
            bundles[name] = {}
            for seed in (42, 43, 44):
                folder = CIC / 'jobs' / f'cic_native_{seed}' / 'training'
                bundles[name][str(seed)] = dict(path=str(folder.relative_to(ROOT)), manifest_sha256=sha(folder / 'manifest.json'))
        for seed, entry in bundles[name].items():
            folder = ROOT / entry['path']; manifest = read(folder / 'manifest.json')
            paths += [folder / 'manifest.json'] + [folder / n for n in manifest['files']]
    query_source = CIC_DEFS / 'queries.json'
    if read(query_source) != read(OLD_DEFS / 'fresh_queries.json'): raise ValueError('Sampling questions differ')
    write(DEFS / 'queries.json', read(query_source), exclusive=True)
    paths += [query_source, DEFS / 'queries.json']
    for folder in ('serving/transfer', 'calibration/transfer', 'synopsis_features/transfer', 'offline_labels/transfer', 'evaluation/transfer', 'features'):
        paths += [f for f in (CIC / folder).rglob('*') if f.is_file()]
    for name, spec in cohorts.items():
        parent = cic if name == 'cpu_cic100k' else old
        for bank in spec['banks'].values(): paths += [ROOT / n for n in bank.values()]
        for family in ('grid', 'histogram'):
            folder = ROOT / parent['summaries'][spec['dataset']][family]
            paths += [f for f in folder.rglob('*') if f.is_file()]
    paths += [ROOT / cic['archive']['path']]
    source_names = ('paper_closeout_common.py', 'paper_closeout_worker.py', 'paper_closeout_queue.py',
        'paper_cpu_extension_worker.py', 'paper_cpu_extension_common.py', 'paper_cic_gpu_evaluate.py',
        'paper_cic_gpu_common.py', 'paper_followup_analysis.py', 'paper_upstream.py', 'paper_evaluate.py')
    code_paths = [ROOT / 'scripts' / n for n in source_names]
    code_paths += [ROOT / 'tests/test_app_closeout.py', ROOT / 'app/submission_stats.py',
        ROOT / 'app/conditional_histogram.py', ROOT / 'external/PrvTel/scripts/stats/evaluate.py']
    p = dict(version=NAME, registered_utc=now(), stages=[dict(number=i+1, name=n, dependencies=d) for i, (n,d) in enumerate(STAGES)],
        cohorts=cohorts, sampling_bundles=bundles, sampling_jobs=sampling_jobs(),
        archive=cic['archive'], gates=cic['gates'], serious_error=cic['serious_error'],
        bootstrap_draws=2000, bootstrap_seed=2026120803,
        refined_synopsis=dict(levels=[1, 2, 3], budgets=[65536, 131072, 262144, 1048576],
            source='Existing public-refinement recipe from December 6, transferred without changing cuts or selection.'),
        sensitivity=[dict(name='original', rho=.5, floors=cic['serious_error']['floors']),
            dict(name='relative_10pct', rho=.1, floors=cic['serious_error']['floors']),
            dict(name='strict_10pct', rho=.1, floors=dict(count=1, sum=1024, quantile=1, frequency=.0001))],
        resource_policy=dict(max_cpu_workers=2, blas_threads=2, torch_threads=1, min_available_memory_gib=12, min_free_disk_gib=10),
        scope='Post-hoc CPU diagnostics on previously scored questions and explored archives. No new holdout, changed frozen method, evaluation-based promotion, independent-network or DP claim.',
        sampling_scope='24 new banks from 12 fixed checkpoints, with 120 distinct batch RNG seeds. Fixed auxiliary banks, peers and calibrated rules. These are sampling repeats, not new training runs or independent datasets.',
        code_files={str(f.relative_to(ROOT)): sha(f) for f in code_paths},
        inputs={str(f.relative_to(ROOT)): sha(f) for f in dict.fromkeys(paths)},
        protected_files=cic['protected_files'], **FLAGS)
    write(target, p, exclusive=True); return p
