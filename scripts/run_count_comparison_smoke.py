"""Build four-arm COUNT infrastructure on invented rows only; no real-data option."""
import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import sysconfig
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import count_comparison as comparison

PLAN=ROOT/'configs/evaluation/count_comparison_v1/plan.json'
SOURCES=('scripts/run_count_comparison_smoke.py',)+tuple('src/guardtel/'+name+'.py' for name in ('__init__','count_comparison','count_comparison_worker',
    'count_privacy_contract','query_spec','retained_evidence','gate_features','reliability_score',
    'saved_zero_consensus','calibration_workload','gating','zero_support_gate','gate_policy'))


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    with Path(path).open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')


class OpenDPBackend:
    def __init__(self):
        if importlib.metadata.version('opendp')!='0.16.0':raise ValueError('Pinned OpenDP required')
        import opendp.prelude as dp
        import opendp._lib as lib
        reviewed=json.loads((ROOT/'docs/studies/15_count_mechanism_review/results/opendp_public_smoke.json').read_text())
        if digest(lib.lib._name)!=reviewed['binary_sha256']:raise ValueError('Reviewed binary identity differs')
        dp.enable_features('contrib');self.dp=dp
        self.binary_sha256=digest(lib.lib._name)
        distributions=importlib.metadata.distributions()
        self.installed_dependency_bytes={d.metadata['Name']:sum(d.locate_file(f).stat().st_size for f in (d.files or ())
            if d.locate_file(f).is_file()) for d in distributions if d.metadata['Name'].lower() in ('opendp','deprecated','wrapt')}

    def __call__(self,values,spec):
        dp=self.dp
        measurement=dp.m.make_geometric(dp.vector_domain(dp.atom_domain(T='i64'),size=len(values)),
            dp.l1_distance(T='i64'),scale=float(spec['scale']),bounds=None)
        if measurement.map(spec['sensitivity'])>spec['epsilon'] or not measurement.check(spec['sensitivity'],spec['epsilon']):
            raise ValueError('Library map exceeds allocation')
        return tuple(measurement(list(values)))


def invented_rows():
    def r(protocol,src,dst):return dict(zip(comparison.FIELDS,(src,dst,protocol,100,50,1,1,1000)))
    return [r(6,50000,80)]*10000+[r(17,40000,53)]*5000+[r(6,12345,8081)]*5000


def software_queries():
    def q(name,*p):return dict(id='infra_'+name,aggregate=dict(function='count',column=None),
        predicates=[dict(column=c,operator=o,value=v) for c,o,v in p])
    return [q('all'),q('tcp80',('PROTOCOL','eq',6),('L4_DST_PORT','eq',80)),
        q('udp53',('PROTOCOL','eq',17),('L4_DST_PORT','eq',53)),q('tcp443',('PROTOCOL','eq',6),('L4_DST_PORT','eq',443)),
        q('partial8081',('PROTOCOL','eq',6),('L4_DST_PORT','eq',8081)),
        q('partial9999',('PROTOCOL','eq',6),('L4_DST_PORT','eq',9999)),
        q('tcp_low',('PROTOCOL','eq',6),('L4_DST_PORT','lt',1024)),
        q('src',('PROTOCOL','eq',6),('L4_SRC_PORT','eq',12345))]


def verify_seal(out):
    out=Path(out);seal=json.loads((out/'decision_seal.json').read_text())
    for name,expected in seal['files'].items():
        if digest(out/name)!=expected:raise ValueError('Decision/artifact seal mismatch')
    for name,expected in seal['source_hashes'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Source changed after decisions')
    return seal


def score_invented_once(out,loader):
    """Lifecycle test helper only; the CLI never calls an oracle or this helper."""
    out=Path(out)
    plan=json.loads((out/'plan.json').read_text());comparison.validate_plan(plan)
    if (out/'invented_score_started.json').exists():raise FileExistsError('Invented score attempt already spent')
    verify_seal(out)
    write(out/'invented_score_started.json',dict(scope='invented_only',attempt_spent=True))
    labels=loader()
    ids={q['id'] for q in software_queries()}
    if not isinstance(labels,dict) or set(labels)!=ids or any(type(v) is not int or not 0<=v<=plan['public_rows'] for v in labels.values()):
        raise ValueError('Complete invented COUNT truth batch required; attempt stays spent')
    write(out/'invented_score_complete.json',dict(scope='invented_only',labels=labels))
    return labels


def runtime_disk_inventory():
    stdlib=Path(sysconfig.get_path('stdlib'));total=0;files=0
    for parent,folders,names in os.walk(stdlib):
        folders[:]=[name for name in folders if name not in ('site-packages','__pycache__')]
        for name in names:
            path=Path(parent)/name
            if path.is_file():total+=path.stat().st_size;files+=1
    return dict(executable_bytes=Path(sys.executable).resolve().stat().st_size,
        stdlib_disk_bytes=total,stdlib_files=files,scope='Whole local stdlib except site-packages/bytecode; system dynamic libraries and deploy-image closure not attested')


def build(out,plan,backend):
    comparison.validate_plan(plan)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    write(out/'plan.json',plan)
    sources={name:digest(ROOT/name) for name in SOURCES}
    source_bytes=sum((ROOT/name).stat().st_size for name in SOURCES)
    write(out/'source_binding.json',sources)
    prior=plan['public_prior']
    for item in (prior['rule'],*prior['auxiliary'].values()):
        if digest(ROOT/item['path'])!=item['sha256']:raise ValueError('Historical public prior changed')
    # Known public-development rule must match the old COUNT control exactly.
    rule=json.loads((ROOT/prior['rule']['path']).read_text())
    if rule['fitting_performed'] or rule['threshold_refitting']:raise ValueError('Frozen prior only')
    # Public-size preflight happens before any measurement invocation. Actual
    # file accounting is enforced again after serialization, without refunds.
    prior_bytes=sum((ROOT/item['path']).stat().st_size for item in (prior['rule'],*prior['auxiliary'].values()))
    conservative_max=(source_bytes+prior_bytes+8*(comparison.STAR_CELLS+comparison.CELLS)+16384
                      +2*len(json.dumps(plan).encode())+2*len(json.dumps(software_queries()).encode()))
    if conservative_max>plan['retained_cap_bytes']:raise ValueError('Retained-file budget fails preflight before measurements')
    environment=runtime_disk_inventory()
    environment['constructor_dependency_bytes']=sum(getattr(backend,'installed_dependency_bytes',{}).values())
    fixed_disk=environment['executable_bytes']+environment['stdlib_disk_bytes']+environment['constructor_dependency_bytes']
    if fixed_disk+conservative_max>plan['known_staged_disk_cap_bytes']:
        raise ValueError('Known staged disk budget fails before measurements')
    aggregation_started=time.perf_counter()
    rows=invented_rows();star,summary=comparison.full_histograms(rows)
    aggregation_seconds=time.perf_counter()-aggregation_started
    ledger=comparison.MeasurementLedger(plan['measurements'],plan['release_composition_epsilon'])
    artifact_root=out/'measurements';artifact_root.mkdir();construction=[]
    for identifier in plan['measurements']:
        spec=ledger.charge(identifier)
        # Charge durably BEFORE invocation, never refund a failed measurement.
        write(artifact_root/('spent_'+identifier+'.json'),dict(epsilon=spec['epsilon'],cumulative=sum(ledger.spent.values())))
        started=time.perf_counter();values=backend(star if spec['kind']=='star' else summary,spec)
        release=comparison.Release(spec['kind'],spec['epsilon'],plan['public_rows'],tuple(values))
        comparison.save_release(artifact_root/(identifier+'.bin'),release)
        construction.append(dict(identifier=identifier,epsilon=spec['epsilon'],sensitivity=spec['sensitivity'],
            scale=spec['scale'],coordinates=len(values),seconds=time.perf_counter()-started,
            release_bytes=(artifact_root/(identifier+'.bin')).stat().st_size))
    costs={};workers=[]
    queries=software_queries()
    for role in comparison.ARMS:
        bundle=out/role;bundle.mkdir()
        write(bundle/'plan.json',plan);write(bundle/'queries.json',queries)
        ids=plan['arms'].get(role,plan['diagnostic'].get(role))
        for identifier in ids:
            dest='generator.bin' if plan['measurements'][identifier]['kind']=='star' else 'summary.bin'
            shutil.copyfile(artifact_root/(identifier+'.bin'),bundle/dest)
        if role=='learned_summary':
            shutil.copyfile(ROOT/prior['rule']['path'],bundle/'public_rule.json')
            for seed,item in prior['auxiliary'].items():shutil.copyfile(ROOT/item['path'],bundle/('public_aux_'+seed+'.csv'))
        artifacts={p.name:digest(p) for p in bundle.iterdir() if p.is_file()}
        manifest=dict(scope='invented_COUNT_infrastructure_only',role=role,artifacts=artifacts,source_hashes=sources)
        write(bundle/'manifest.json',manifest)
        files_bytes=sum(p.stat().st_size for p in bundle.iterdir() if p.is_file())
        retained=files_bytes+source_bytes
        if retained>plan['retained_cap_bytes']:raise ValueError('Common retained-file cap exceeded')
        costs[role]=dict(retained_file_bytes=retained,bundle_bytes=files_bytes,conservative_source_bytes=source_bytes,
            public_prior_bytes=sum((bundle/name).stat().st_size for name in artifacts if name.startswith('public_')),
            common_cap_bytes=plan['retained_cap_bytes'],cap_passed=True,
            known_staged_disk_bytes=retained+fixed_disk,known_staged_disk_cap_bytes=plan['known_staged_disk_cap_bytes'],
            measurement_epsilon=sum(ids.values()),historical_public_prior_training_compute='unknown' if role=='learned_summary' else 'not_required')
        workers.append((role,bundle))
    return sources,construction,costs,workers,environment,aggregation_seconds


def run(out,plan,backend):
    started=time.perf_counter();out=Path(out)
    sources,construction,costs,workers,environment,aggregation_seconds=build(out,plan,backend)
    constructor_peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    for role,bundle in workers:
        log=out/(role+'_worker.log')
        with log.open('x') as stream:
            result=subprocess.run([sys.executable,'-B','-S',str(ROOT/'src/guardtel/count_comparison_worker.py'),
                '--bundle',str(bundle.resolve())],stdout=stream,stderr=subprocess.STDOUT,cwd=out,timeout=300)
        if result.returncode:raise RuntimeError('Retained-only worker failed: '+role+'; preserve log')
    payloads={role:json.loads((bundle/'decisions.json').read_text()) for role,bundle in workers}
    if payloads['simple_summary']['batch_sha256']!=payloads['learned_summary']['batch_sha256']:
        raise ValueError('Simple/learned hybrid generator samples differ')
    if len({payloads[role]['artifact_hashes']['summary.bin'] for role in
            ('simple_summary','learned_summary','summary_hybrid_adaptive')})!=1:
        raise ValueError('Hybrid and adaptive diagnostic summary states differ')
    adaptive={d['query_id']:d['accepted'] for d in payloads['summary_hybrid_adaptive']['decisions']}
    for role in ('simple_summary','learned_summary'):
        if any(d['accepted'] and not adaptive[d['query_id']] for d in payloads[role]['decisions']):
            raise ValueError('All-truth certificate/adaptive diagnostic invariant failed')
    # Bind all decision inputs and payloads before any invented score loader.
    names=['plan.json','source_binding.json']
    for _,bundle in workers:names.extend(str(p.relative_to(out)) for p in bundle.iterdir() if p.is_file())
    names.extend(str(p.relative_to(out)) for p in (out/'measurements').iterdir() if p.is_file())
    write(out/'decision_seal.json',dict(files={name:digest(out/name) for name in sorted(names)},
        source_hashes=sources,stage='all_decisions_before_labels',oracle_opened=False))
    verify_seal(out)
    report=dict(scope='invented_COUNT_comparison_infrastructure_not_accuracy_result',
        real_cohort_accessed=False,real_oracle_batches=0,real_models_constructed=False,
        scientific_query_catalogue_reserved=False,scientific_freeze=False,dp_implementation_certified=False,
        roles=list(comparison.ARMS),software_queries=len(software_queries()),
        generator_cells=comparison.STAR_CELLS,summary_cells=comparison.CELLS,
        construction=construction,costs=costs,nominal_composed_epsilon=6,
        summary_integer_radii={'epsilon_2':comparison.summary_radius(2),'epsilon_1':comparison.summary_radius(1)},
        worker_resources={role:{k:p[k] for k in ('worker_seconds','peak_rss_bytes')} for role,p in payloads.items()},
        identical_hybrid_samples=True,adaptive_diagnostic_contains_hybrid_answers=True,
        decisions_sealed_before_labels=True,source_hashes=sources,
        total_seconds=time.perf_counter()-started,runtime_disk=environment,
        aggregation_seconds=aggregation_seconds,constructor_peak_rss_bytes=constructor_peak,
        backend=dict(version='opendp-0.16.0',binary_sha256=getattr(backend,'binary_sha256','invented_test_backend'),
                     dependency_install_bytes=getattr(backend,'installed_dependency_bytes',{}),feature_opt_in='contrib'),
        limits=['All real source/measurement/scoring integration remains unavailable in this CLI',
            'Common retained cap is not equal bytes or an attested whole deployment image',
            'Historical learned-prior training compute is unknown, not zero',
            'Python file audit is not an OS security sandbox',
            'No target calibration, parameter tuning or score-based seed selection performed',
            'Adaptive interval diagnostic can dominate certificate coverage on identical summary state'])
    write(out/'completion.json',report)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():raise FileExistsError('Preserve existing infrastructure run')
    report=run(args.out,json.loads(PLAN.read_text()),OpenDPBackend())
    print(json.dumps({k:report[k] for k in ('scope','real_cohort_accessed','software_queries','decisions_sealed_before_labels')},indent=2))
