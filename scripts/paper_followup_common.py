"""Frozen follow-up design: A(new archive + seed extension), then B(encoding + scale)."""
from pathlib import Path
from scripts.paper_common import ROOT,FLAGS,CPU_ENV,PYTHON,BASELINE_PYTHON,read,write,sha,now
OUT=ROOT/'runs/paper_followup_2026-12-03'
DEFS=ROOT/'configs/paper_followup_2026-12-03'
DATA=ROOT/'data/processed/nf_unsw_nb15_v2/followup_disjoint_2026-12-03'
BASE=ROOT/'runs/paper_benchmark_2026-12-02'
BASE_DEFS=ROOT/'configs/paper_benchmark_2026-12-02'
TVAE=ROOT/'runs/paper_tvae_2026-12-03'
EXTRA=ROOT/'runs/paper_extra_2026-12-03'
SEEDS=[42,43,44]


def planned_jobs():
    jobs=[]
    def add(id,phase,family,cohort,seed,rows,epochs,**more):
        jobs.append(dict(id=id,phase=phase,family=family,cohort=cohort,seed=seed,rows=rows,
                         epochs=epochs,expected_gpu_mib=1024,process_limit_mib=1024,**more))
    add('corr_off_48','A','corr_off','correlation_extension',48,100000,200)
    add('fresh_native_42','A','native','disjoint100k',42,100000,200)
    add('corr_off_49','A','corr_off','correlation_extension',49,100000,200)
    add('fresh_tvae_42','A','tvae','disjoint100k',42,100000,300,encoding='uniform')
    for seed in (43,44):
        add(f'fresh_native_{seed}','A','native','disjoint100k',seed,100000,200)
        add(f'fresh_tvae_{seed}','A','tvae','disjoint100k',seed,100000,300,encoding='uniform')
    add('profile_scale200k','B','tvae','disjoint200k',20261203,200000,2,encoding='uniform',profile=True)
    # Round robin across the two requested studies, not all encoding jobs first.
    for seed in SEEDS:
        add(f'label_tvae_{seed}','B','tvae','label100k',seed,100000,300,encoding='label')
        for rows,cohort in ((50000,'disjoint50k'),(200000,'disjoint200k')):
            add(f'scale_native_{rows}_{seed}','B','native',cohort,seed,rows,200)
            add(f'scale_tvae_{rows}_{seed}','B','tvae',cohort,seed,rows,300,encoding='uniform',
                resource_dependency='profile_scale200k' if rows==200000 else None)
    return jobs


def prerequisites(job,complete,data_ready):
    if job['family']=='corr_off':return True
    if not data_ready:return False
    dep=job.get('resource_dependency')
    return not dep or dep in complete


def freeze():
    path=DEFS/'protocol.json'
    if path.exists():return read(path)
    from scripts.paper_common import protected_snapshot
    protected,missing=protected_snapshot()
    code=[ROOT/'scripts'/n for n in ('paper_followup_common.py','paper_followup_prepare.py',
              'paper_followup_job.py','paper_followup_queue.py')]
    code += [ROOT/'tests/test_app_paper_followup.py']
    old=[ROOT/'scripts'/n for n in ('paper_corr_ablation.py','paper_tvae_train.py','paper_serving_worker.py',
            'paper_evaluate.py','paper_upstream.py','paper_baselines.py','run_prvtel_pilot.py')]
    old += [ROOT/'app/paper_stats.py',BASE_DEFS/'protocol.json',EXTRA/'correlation/results.json']
    protocol=dict(version='followup-four-studies-v1',registered_utc=now(),**FLAGS,
        jobs=planned_jobs(),seeds=SEEDS,
        phase_A=['New source-row-disjoint100k: PrvTel + TVAE, three training seeds each',
                 'Correlation-penalty-off seeds48/49 on original encoded inputs, completing five matched seeds'],
        phase_B=['TVAE LabelEncoder(add_noise=True) vs existing UniformEncoder, three paired seeds',
                 'Nested source-row-disjoint50k/100k/200k scale comparison, PrvTel + TVAE, three seeds each'],
        barrier='All A training, scoring and verification must complete before B GPU jobs start',
        archive=dict(raw_path='data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.csv',
            raw_sha256='05019e3ac8d55b3f074f9f042623bbbb1af2527b8b78558c69353ccb2ccefa3f',
            exclude_source_rows='data/processed/nf_unsw_nb15_v2/overnight_100k/source_rows.npy',
            sampling_seed=2026120301,parent_rows=200000,nested_sizes=[50000,100000,200000],
            interpretation='Disjoint from current paper100k source rows, same trace; not a second dataset or independent network.'),
        generation=dict(draws=5,rows='Match source archive size within each cohort',latent_seed_base=202612020),
        scoring=dict(query_seed=2026120302,split='Group-disjoint calibration/development/evaluation',
            gate_rule='Same G2-shaped rule, per-family calibration-score75th percentile, no labels',
            gate_peers='Two other seeds in every new/reference three-seed cohort; do not compare directly to the old five-seed gate as a data-only effect',
            serious_error=read(BASE_DEFS/'protocol.json')['serious_error'],
            old_archive_reference='Previously explored original archive, supplemental fixed new workload; no claim of a new blind test',
            serving_boundary='Seal native/Copula/sketch/summary and TVAE predictions before constructing cohort labels'),
        secondary_cpu=['GaussianCopula + summary + repaired/upstream sketch for each new archive',
            'Paired-seed uncertainty, error-threshold sensitivity and zero/nonzero/family breakdown',
            'COUNT/SUM retained-row budgets10/20/50/100%; no gate re-fitting',
            'Storage, serving time and memory; independent SQLite/stdlib answer checks',
            'Deterministic same-seed generation sanity check on a representative native/TVAE model'],
        manuscript='Save new results separately; preserve the shared paper/Draft1 for team edits',
        execution_code_sha256={str(p.relative_to(ROOT)):sha(p) for p in code+old},
        protected_files=protected,previously_missing_files=missing)
    write(path,protocol,exclusive=True)
    return protocol


def verify(protocol):
    from scripts.paper_common import verify as check
    check(protocol['execution_code_sha256']);check(protocol['protected_files'])


def dataset_for(cohort):
    if cohort in ('label100k','reference100k'):
        p=read(BASE_DEFS/'protocol.json')['archive'];return dict(p)
    sizes=dict(disjoint50k=50000,disjoint100k=100000,disjoint200k=200000)
    manifest=read(OUT/'data_ready.json')
    return manifest['archives'][str(sizes[cohort])]
