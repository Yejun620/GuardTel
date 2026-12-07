"""Freeze a new eight-field benchmark before labels or candidate evaluation."""
import hashlib
import itertools
import json
import sys
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
from app.paper_stats import COLUMNS, BIN_STARTS
from scripts.paper_common import OUT, DEFS, SEEDS, FLAGS, read, write, sha, now, protected_snapshot
from scripts.paper_upstream import EVALUATOR, SKETCH


def queries():
    result = []
    def add(family, group, **spec):
        item = dict(family=family, group=group, **spec)
        item['id'] = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()[:20]
        result.append(item)
    for c in COLUMNS:
        for q in (0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99):
            add('quantile', 'quantile:'+c, fields=[c], q=q)
        add('entropy', 'entropy:'+c, fields=[c])
    for a, b in itertools.combinations(COLUMNS, 2):
        add('cardinality', 'cardinality:'+a+':'+b, fields=[a, b])
        for x, y in ((0,0),(0,1),(1,1),(2,3),(3,2),(4,4),(5,6),(8,8)):
            add('frequency', 'frequency:'+a+':'+b, fields=[a,b], bins=[x,y])
    # Fresh conditional workload, not the consumed 144/576/96 suites. Literal
    # generation is public and independent of the archive and all query answers.
    import random
    rng = random.Random(2026120201)
    ports = [0,21,22,25,53,67,80,110,123,143,161,389,443,445,465,587,993,995,1433,3306,3389,5060,8080,8443]
    for i in range(240):
        port = ports[i % len(ports)] if i<168 else rng.randrange(1024,65536)
        proto = [6,17,1,58][rng.randrange(4)]
        predicates = [dict(column='L4_DST_PORT', operator='eq', value=port),
                      dict(column='PROTOCOL', operator='eq', value=proto),
                      dict(column='FLOW_DURATION_MILLISECONDS', operator='ge', value=rng.randrange(2,997))]
        if i%3 == 0:
            predicates.append(dict(column='IN_PKTS', operator='lt', value=rng.choice([3,7,31,127,511,1001])))
        group = 'operational:'+hashlib.sha256(json.dumps(predicates,sort_keys=True).encode()).hexdigest()[:20]
        for family in ('count','sum'): add(family, group, predicates=predicates)
    if len({q['id'] for q in result}) != len(result): raise ValueError('Duplicate query')
    # Keep closely related queries together, and guarantee each family has
    # calibration/development/evaluation groups. COUNT/SUM share a group.
    family_groups = {}
    for q in result:
        f = 'operational' if q['family'] in ('count','sum') else q['family']
        family_groups.setdefault(f,set()).add(q['group'])
    splits = {}
    for family, groups in family_groups.items():
        groups = sorted(groups,key=lambda g:hashlib.sha256(('paper-20261202:'+g).encode()).digest())
        k = max(1,len(groups)//5)
        for i,g in enumerate(groups): splits[g] = 'calibration' if i<k else 'development' if i<2*k else 'evaluation'
    return [dict(q, split=splits[q['group']]) for q in result]


def freeze():
    target = DEFS/'protocol.json'
    if target.exists():
        p=read(target)
        for name, expected in p['pinned_inputs'].items():
            if sha(ROOT/name)!=expected: raise ValueError('Pinned input changed: '+name)
        if sha(DEFS/'queries.json')!=p['queries_sha256']: raise ValueError('Workload changed')
        return p
    pins, missing = protected_snapshot()
    commit=subprocess.check_output(['git','-C',str(ROOT/'external/PrvTel'),'rev-parse','HEAD'],text=True).strip()
    if commit!='87750339670b63a9568036fdc607df623b47bf71':raise ValueError('Upstream commit changed')
    archive = ROOT/'data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv'
    expected = '106f854f9a3630b311f8151322ce20c0a12b9da4665e38d4567c5ac0c7e6611d'
    if sha(archive)!=expected: raise ValueError('Archive changed')
    workload = queries()
    if (DEFS/'queries.json').exists():
        if read(DEFS/'queries.json')!=workload:raise ValueError('Existing workload differs')
    else:write(DEFS/'queries.json',workload,exclusive=True)
    files = [EVALUATOR, SKETCH, ROOT/'scripts/run_prvtel_pilot.py',
             ROOT/'scripts/paper_protocol.py',ROOT/'app/paper_stats.py',ROOT/'scripts/paper_upstream.py']
    for seed in (42,43,44):
        bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
        manifest=read(bundle/'manifest.json')
        if manifest['archive_sha256']!=expected:raise ValueError('Checkpoint archive mismatch')
        files += [bundle/'manifest.json']+[bundle/name for name in manifest['files']]
    protocol = dict(version='paper-eight-field-adaptation-v2',created_utc=now(),**FLAGS,
        revision_reason='Toy preflight found upstream CountSketch label-alignment defect before any real query labels; preserve original and separately evaluate explicit positional-update repair',
        archive=dict(path=str(archive.relative_to(ROOT)),sha256=expected,rows=100000,columns=list(COLUMNS)),
        upstream=dict(repository='https://github.com/Froot-NetSys/PrvTel',
                      commit='87750339670b63a9568036fdc607df623b47bf71',
                      evaluator=str(EVALUATOR.relative_to(ROOT)),sketch=str(SKETCH.relative_to(ROOT))),
        seeds=SEEDS, fresh_training_seeds=[48,49],epochs=200,
        retained=dict(batches=5,rows_per_batch=20000,total_rows=100000,latent_seed_base=202612020),
        queries_sha256=sha(DEFS/'queries.json'),query_count=len(workload),public_bins=BIN_STARTS,
        scope='Non-private NF-UNSW eight-field subset; one archive; training-seed variability only.',
        adaptation=dict(official_fidelity=['KS/CDF quantile distances','auto-bin entropy','2D cardinality','upstream flattened frequency'],
            selective=['native-unit quantiles','public-bin entropy','2D cardinality','public-bin joint probabilities','conditional COUNT/SUM'],
            excluded='IP/label-dependent tasks and original DP claims; not full paper numerical reproduction',
            entropy_guard='If upstream auto histogram would exceed 1,000,000 bins, explicitly report unavailable; never substitute bins',
            frequency_note='Upstream frequency code flattens pairs; separately named joint-frequency extension uses actual public-bin pairs',
            cardinality_note='Point uses all 100k generated rows, with no unsupported population extrapolation'),
        protection=dict(rule='G2-shaped support + cross-model disagreement; extension, not frozen release',
            weight=4,cap=1000000,calibration='Per-family score quantile, calibration features only; no labels',
            coverage_grid=[0.25,0.5,0.75,0.9,1.0],primary_coverage=0.75,
            simple_gate='Support + within-model batch variability; no peer models or labels',
            zero_support='Abstain, including at coverage=1; OFF still produces estimates',
            peers='All four other training checkpoints, fixed before scoring; no best-seed selection'),
        methods=['PrvTel OFF','PrvTel + simple Gate','PrvTel + GuardTel gate only',
                 'PrvTel + GuardTel + summary','summary only','CountSketch positional-update adapter',
                 'CountSketch unchanged upstream adapter','SDV GaussianCopula'],
        summary=dict(kind='public joint grid, medium, count and IN_BYTES totals',
                     supported=['conditional COUNT','conditional SUM(IN_BYTES)'],
                     additional_information=True,privacy_guarantee_claimed=False),
        sketch=dict(width=2000,depth=7,rho=None,upstream_source_unchanged=True,
            variants=['unchanged upstream','explicit positional-update override; same hashes/query'],
            defect='Upstream pd.Series(values,index=buckets) aligns by labels instead of position; toy expected [3,2,1], upstream [0,0,0]',
            adapter='Retain candidate vocabularies; clip negative frequency estimates and normalize for entropy/quantiles',
            supported=['quantile','entropy','frequency'],unsupported=['cardinality','count','sum'],
            storage='All sketch matrices AND retained vocabularies included; no raw-row reads'),
        copula=dict(library='SDV',version='1.22.1',class_name='GaussianCopulaSynthesizer',
            fields_categorical=['L4_SRC_PORT','L4_DST_PORT','PROTOCOL'],
            numeric_distribution='beta',enforce_min_max_values=True,enforce_rounding=True,
            repeats='One deterministic fit; five independently seeded sample banks, not five model-training replicates'),
        serious_error=dict(tau_rel=0.5,floors=dict(count=10,sum=49368.737,quantile=1,entropy=0.05,cardinality=10,frequency=0.001),
            rule='abs(estimate-truth)>max(tau_rel*abs(truth),family_floor); equality is not serious',
            sensitivity_tau_rel=[0.1,0.25,0.5,1.0],risk_denominator='shown answers only; undefined if none',
            family_aggregation='Report every family and unweighted family macro; pooled also labeled workload-dependent'),
        statistics=dict(bootstrap_replicates=2000,bootstrap_seed=202612029,
                        cluster='predicate/field-pair groups, paired across methods; seeds are not independent datasets',
                        matched_coverage='Diagnostic ranking of sealed, unlabeled evaluation features; no threshold tuning on evaluation labels'),
        pinned_inputs={str(p.relative_to(ROOT)):sha(p) for p in files},
        protected_files=pins,previously_missing_files=missing)
    write(target,protocol,exclusive=True)
    write(OUT/'stage1/completed.json',dict(status='completed',protocol_sha256=sha(target),
          queries=len(workload),splits={s:sum(q['split']==s for q in workload) for s in ('calibration','development','evaluation')},**FLAGS))
    return protocol


if __name__=='__main__': print(json.dumps(freeze()['query_count']))
