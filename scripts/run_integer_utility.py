"""Prepare/freeze one future integer-mechanism utility trial on invented rows.

Preparation does not import OpenDP or invoke a mechanism. The run phase requires
its exact committed freeze; it has no dataset, seed, sampler or output override.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import integer_utility as m
from guardtel.query_spec import canonical


def load(path):
    s=importlib.util.spec_from_file_location('integer_fixed_support',path);v=importlib.util.module_from_spec(s);s.loader.exec_module(v);return v


support=load(ROOT/'scripts/run_point_comparison.py')
CONFIG=ROOT/'configs/evaluation/integer_utility_v1'
OUT=ROOT/'runs/integer_utility_v1'
ATTEMPT=ROOT/'runs/integer_utility_v1.attempt.json'
SOURCES=tuple(dict.fromkeys((*support.SOURCES,'src/guardtel/weighted_sum_review.py','src/guardtel/integer_utility.py',
    'src/guardtel/integer_utility_worker.py','scripts/run_integer_utility.py','tests/test_integer_utility.py')))
digest=support.digest
write=support.write


def environment(plan):
    """Read distribution metadata and binary bytes, without importing OpenDP."""
    if any(p=='opendp' or p.startswith('opendp.') for p in sys.modules):raise ValueError('Environment check precedes sampler import')
    expected={'opendp':'0.16.0','Deprecated':'3.0.1','wrapt':'2.5.2'}
    versions={p:importlib.metadata.version(p) for p in expected}
    if versions!=expected:raise ValueError('Pinned dependencies required')
    distribution=importlib.metadata.distribution('opendp')
    binaries=[distribution.locate_file(p) for p in distribution.files if p.name=='opendp.abi3.so']
    if len(binaries)!=1:raise ValueError('Pinned macOS arm64 binary required')
    receipt=json.loads((ROOT/plan['review_receipt']).read_text());fingerprint=digest(binaries[0])
    if fingerprint!=receipt['binary_sha256']:raise ValueError('Reviewed binary differs')
    sizes={p:sum(importlib.metadata.distribution(p).locate_file(f).stat().st_size for f in importlib.metadata.distribution(p).files if importlib.metadata.distribution(p).locate_file(f).is_file()) for p in expected}
    return dict(runtime=support.support.runtime(),dependency_versions=versions,constructor_dependency_bytes=sizes,
                binary_sha256=fingerprint,sampler_imported=False,measurement_invocations=0)


def definitions(plan):
    cases=m.catalogue();states=m.groups(cases)
    specs=m.native.specifications(json.loads((ROOT/plan['review_parameter_plan']).read_text()))
    schedule=m.schedule(states,specs)
    return dict(cases=cases,queries=[q for c in cases for q in m.queries(c)]),states,specs,schedule


def prepare():
    if any((CONFIG/p).exists() for p in ('catalogue.json','schedule.json','environment.json','preparation.json')):raise FileExistsError('Preserve prepared files')
    plan=m.validate_plan(json.loads((CONFIG/'plan.json').read_text()));cat,states,specs,schedule=definitions(plan)
    if len(states)!=41 or len(schedule)!=1230:raise ValueError('Invocation design mismatch')
    keys={canonical(q['query']) for q in cat['queries']}
    for name in plan['previous_definition_catalogues']:
        old=json.loads((ROOT/name).read_text())['queries']
        if keys&{canonical(q['query']) for q in old}:raise ValueError('Old query definitions repeated')
    env=environment(plan)
    write(CONFIG/'catalogue.json',cat)
    write(CONFIG/'state_manifest.json',dict(states=[{k:s[k] for k in ('id','input_sha256','case_ids')} for s in states]))
    write(CONFIG/'schedule.json',dict(invocations=schedule))
    write(CONFIG/'environment.json',env)
    write(CONFIG/'preparation.json',dict(scope=plan['scope'],status='prepared_unexecuted',case_count=len(cat['cases']),
        queries=len(cat['queries']),states=len(states),planned_vector_invocations=len(schedule),sampler_imported=False,
        actual_vector_invocations=0,query_scores_computed=0,real_records_parsed=0))
    print('Prepared 92 invented cases, 41 states and 1230 future invocations. No sampler imported or invoked.')


def freeze():
    plan=m.validate_plan(json.loads((CONFIG/'plan.json').read_text()))
    names=[str(CONFIG.relative_to(ROOT)/p) for p in ('plan.json','catalogue.json','state_manifest.json','schedule.json','environment.json','preparation.json')]
    names+=['docs/studies/25_integer_noise_utility/PROTOCOL.md',plan['review_parameter_plan'],plan['review_receipt'],plan['source_binding'],*plan['previous_definition_catalogues']]
    write(CONFIG/'freeze.json',dict(stage='before_integer_utility_measurements',actual_vector_invocations=0,query_scores_computed=0,
        files={p:digest(ROOT/p) for p in names},sources={p:digest(ROOT/p) for p in SOURCES}))
    print('Protocol, invocation schedule, environment and code frozen; commit before the separate run phase.')


def verify(commit):
    if len(commit)!=40 or subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()!=commit:raise ValueError('Exact committed freeze at HEAD required')
    name=str((CONFIG/'freeze.json').relative_to(ROOT))
    if (CONFIG/'freeze.json').read_bytes()!=subprocess.check_output(['git','show',commit+':'+name],cwd=ROOT):raise ValueError('Freeze-map drift')
    f=json.loads((CONFIG/'freeze.json').read_text())
    if f['stage']!='before_integer_utility_measurements' or f['actual_vector_invocations']!=0 or f['query_scores_computed']!=0:raise ValueError('Wrong freeze boundary')
    for p,h in {**f['files'],**f['sources']}.items():
        if digest(ROOT/p)!=h or (ROOT/p).read_bytes()!=subprocess.check_output(['git','show',commit+':'+p],cwd=ROOT):raise ValueError('Frozen drift: '+p)
    plan=m.validate_plan(json.loads((CONFIG/'plan.json').read_text()));cat,states,specs,schedule=definitions(plan)
    if cat!=json.loads((CONFIG/'catalogue.json').read_text()) or schedule!=json.loads((CONFIG/'schedule.json').read_text())['invocations']:raise ValueError('Definition/schedule drift')
    env=environment(plan)
    if env!=json.loads((CONFIG/'environment.json').read_text()):raise ValueError('Frozen environment differs')
    return f,plan,cat,states,specs,schedule,env


class IntegerBackend:
    """Only the run phase constructs this backend; never a float fallback."""
    def __init__(self,specs,env):
        import opendp.prelude as dp
        import opendp._lib as lib
        if digest(Path(lib.lib._name))!=env['binary_sha256']:raise ValueError('Loaded binary differs')
        dp.enable_features('contrib');self.measurements={}
        for spec in specs:
            mechanism=dp.m.make_geometric(dp.vector_domain(dp.atom_domain(T='i64'),size=4352),dp.l1_distance(T='i64'),scale=float(spec['scale']),bounds=None)
            epsilon=float(Fraction(spec['epsilon']))
            if mechanism.map(spec['sensitivity'])>epsilon or not mechanism.check(spec['sensitivity'],epsilon):raise ValueError('Library map exceeds allocation')
            self.measurements[spec['id']]=mechanism

    def draw(self,values,entry):
        return list(self.measurements[entry['axis']+'_'+entry['component']](list(values)))


def invoke_once(out,entry,values,backend):
    """Persist a pre-call record; failures cannot silently replace a draw."""
    out=Path(out);name=f"draw_{entry['ordinal']:04}.json";spent=out/'spent'/name;destination=out/'draws'/name
    if spent.exists() or destination.exists():raise FileExistsError('Invocation already spent')
    write(spent,dict(status='spent_before_mechanism_invocation',invocation=entry,input_vector_sha256=m.digest_value(values)))
    noisy=backend.draw(values,entry)
    if len(noisy)!=4352 or any(type(v) is not int or not -2**63<=v<2**63 for v in noisy):raise ValueError('Full native signed-i64 output required')
    write(destination,dict(invocation=entry,values=noisy));return noisy,str(destination.relative_to(out))


def construct(out,states,schedule,backend,frozen,env):
    out=Path(out);(out/'draws').mkdir();(out/'spent').mkdir();by_id={s['id']:s for s in states};events={};paths=[];tags={};ledger=[];index=0;retained=0
    source_bytes=sum((ROOT/p).stat().st_size for p in SOURCES)
    conservative=2*3*4352*40+source_bytes+100000
    fixed_disk=env['runtime']['executable_bytes']+env['runtime']['stdlib_disk_bytes']+sum(env['constructor_dependency_bytes'].values())
    if conservative>2097152 or conservative+fixed_disk>314572800:raise ValueError('Conservative premeasurement cost cap exceeded')
    for replicate in m.REPLICATES:
        for axis in m.AXES:
            tag=axis+'_r'+str(replicate);path=out/f'batch_{len(paths):02}';path.mkdir();tags[path.name]=tag;batch=[]
            print(f'Constructing fresh integer releases: replicate {replicate}, {axis}',flush=True)
            for state in states:
                noisy=[];inside=True;draw_bytes=0
                for j,component in enumerate(m.COMPONENTS):
                    entry=schedule[index];index+=1
                    if (entry['ordinal'],entry['replicate'],entry['axis'],entry['state_id'],entry['component'])!=(index,replicate,axis,state['id'],component):raise ValueError('Invocation order differs')
                    values,filename=invoke_once(out,entry,by_id[state['id']]['exact'][j],backend)
                    noisy.append(values);inside &= all(abs(y-x)<=m.controls.fixed.AXES[axis][j] for x,y in zip(state['exact'][j],values))
                    ledger.append(dict(ordinal=index,path=filename,sha256=digest(out/filename)))
                    draw_bytes+=(out/filename).stat().st_size+(out/'spent'/Path(filename).name).stat().st_size
                item=dict(id=state['id'],vectors=noisy,queries=state['queries']);batch.append(item);events[(tag,state['id'])]=bool(inside)
                retained=max(retained,len(json.dumps(item,indent=2).encode())+draw_bytes+source_bytes+100000)
            write(path/'input.json',dict(axis=axis,states=batch))
            write(path/'manifest.json',dict(scope='invented_integer_noise_utility_v1',input_sha256=digest(path/'input.json'),sources=frozen['sources']))
            paths.append(path)
    if index!=1230:raise ValueError('Incomplete fixed invocation schedule')
    write(out/'draw_ledger.json',dict(vector_invocations=index,draws=ledger))
    draw_files=[*(p for p in (out/'draws').iterdir()),*(p for p in (out/'spent').iterdir()),out/'draw_ledger.json']
    write(out/'draw_seal.json',dict(files={str(p.relative_to(out)):digest(p) for p in draw_files}))
    costs=dict(max_per_candidate_retained_bytes=retained,conservative_source_bytes=source_bytes,known_per_candidate_staged_bytes=retained+fixed_disk,
        all_stored_draw_bytes=sum(p.stat().st_size for p in (out/'draws').iterdir()),all_batch_input_bytes=sum((p/'input.json').stat().st_size for p in paths),
        constructor_dependencies=env['constructor_dependency_bytes'],scope='per candidate/archive/replicate, including raw-draw and serving copies; whole experiment storage separate')
    return paths,tags,events,costs


def collect(path):
    with (path/'worker.log').open('x') as log:
        p=subprocess.run([sys.executable,'-B','-S',str(ROOT/'src/guardtel/integer_utility_worker.py'),'--bundle',str(path)],cwd=OUT,stdout=log,stderr=subprocess.STDOUT,timeout=300)
    if p.returncode:raise RuntimeError('Worker failed; preserve attempt: '+path.name)
    return path.name,json.loads((path/'predictions.json').read_text())


def seal(paths,tags,payloads,frozen,cat):
    expected=sorted(q['id'] for q in cat['queries'])
    schedule=json.loads((CONFIG/'schedule.json').read_text())['invocations']
    draw_lookup={(e['replicate'],e['axis'],e['state_id'],e['component']):e for e in schedule}
    if len(list((OUT/'draws').glob('*.json')))!=1230 or len(list((OUT/'spent').glob('*.json')))!=1230:raise ValueError('Fixed draw/charge count differs')
    for path in paths:
        payload=payloads[tags[path.name]];data=json.loads((path/'input.json').read_text())
        if payload['sources']!=frozen['sources'] or payload['input_sha256']!=digest(path/'input.json') or payload['reference_labels_read'] is not False or payload['case_parameters_read'] is not False or payload['third_party_sampler_imported'] is not False:raise ValueError('Worker provenance/boundary failed')
        if payload['peak_rss_bytes']>268435456:raise ValueError('Worker RSS cap exceeded')
        if sorted(d['id'] for d in payload['decisions'])!=expected:raise ValueError('Incomplete query payload')
        entries={d['id']:d for d in payload['decisions']}
        replicate=int(tags[path.name].split('_r')[1])
        for state in data['states']:
            for j,component in enumerate(m.COMPONENTS):
                entry=draw_lookup[(replicate,data['axis'],state['id'],component)]
                stored=json.loads((OUT/'draws'/f"draw_{entry['ordinal']:04}.json").read_text())
                if stored['invocation']!=entry or stored['values']!=state['vectors'][j]:raise ValueError('Worker state differs from its recorded draw')
            region=m.controls.fixed.region(state['vectors'],20000,m.native.CAPS,m.controls.fixed.AXES[data['axis']])
            for q in state['queries']:
                ds=m.controls.decisions(region,q['query'],q['target']);actual=entries[q['id']]
                if actual!=dict(id=q['id'],state_id=state['id'],policies=ds):raise ValueError('Decision replay mismatch')
                if ds['adaptive']['accepted']!=ds['projected']['accepted']:raise ValueError('Adaptive coverage changed')
                if ds['midpoint']['accepted'] and (not ds['projected']['accepted'] or ds['midpoint']['answer']!=ds['projected']['answer']):raise ValueError('Certified midpoint changed')
        for a,b in zip(cat['cases'][:84:2],cat['cases'][1:84:2]):
            for target in m.controls.fixed.TARGETS:
                if entries[a['id']+'_'+target]['policies']!=entries[b['id']+'_'+target]['policies']:raise ValueError('Paired shape decision mismatch')
    for p,h in frozen['sources'].items():
        if digest(ROOT/p)!=h:raise ValueError('Source drift during construction/decisions')
    files=[str(p.relative_to(OUT)) for path in paths for p in path.iterdir() if p.suffix=='.json']
    for p,h in json.loads((OUT/'draw_seal.json').read_text())['files'].items():
        if digest(OUT/p)!=h:raise ValueError('Stored draw/charge changed')
    files+=['draw_ledger.json','draw_seal.json']
    write(OUT/'decision_seal.json',dict(stage='all_integer_draws_and_ten_prediction_batches_sealed_before_labels',sources=frozen['sources'],files={p:digest(OUT/p) for p in files}))


def labels_once(cat):
    f=json.loads((OUT/'decision_seal.json').read_text())
    if f['stage']!='all_integer_draws_and_ten_prediction_batches_sealed_before_labels':raise ValueError('Wrong reference boundary')
    for p,h in f['files'].items():
        if digest(OUT/p)!=h:raise ValueError('Sealed decision/input drift')
    for p,h in f['sources'].items():
        if digest(ROOT/p)!=h:raise ValueError('Source drift before labels')
    for p,h in json.loads((OUT/'draw_seal.json').read_text())['files'].items():
        if digest(OUT/p)!=h:raise ValueError('Draw/charge drift before labels')
    write(OUT/'labels_started.json',dict(stage='invented_reference_attempt_spent_before_query_truths'))
    labels={q['id']:m.controls.fixed.invented_truth(m.records(c),q['query'],q['target']) for c in cat['cases'] for q in m.queries(c)}
    write(OUT/'invented_labels.json',{q:m.controls.fixed.rational(t) for q,t in labels.items()});return labels


def summarize(payloads,labels,cat,events,costs,commit):
    meta={q['id']:(c,q) for c in cat['cases'] for q in m.queries(c)};core={};strata={};checks={};false_cert=misses=0
    for tag,payload in payloads.items():
        entries={d['id']:d for d in payload['decisions']}
        for target in m.controls.fixed.TARGETS:
            ids=[q for q,(c,item) in meta.items() if c['variant']=='aligned' and not item['public_empty'] and item['target']==target]
            check=m.controls.practical_check(entries,labels,ids)
            projected=[entries[q]['policies']['projected'] for q in ids if labels[q] is not None]
            count=sum(d['accepted'] for d in projected);check['defined_coverage_hurdle_passed']=count>=(17 if target=='sum_bytes' else 15)
            check['integer_practical_criterion_passed']=check['practical_criterion_passed'] and check['defined_coverage_hurdle_passed'];checks[tag+'_'+target]=check
            for policy in m.POLICIES:
                selected=[];groups={}
                for qid,(case,item) in meta.items():
                    if item['target']!=target:continue
                    d=entries[qid]['policies'][policy];truth=labels[qid];bounded=events[(tag,entries[qid]['state_id'])];row=(d,truth,bounded)
                    if d['interval'] is not None and (truth is None or not m.controls.fixed.fraction(d['interval'][0])<=truth<=m.controls.fixed.fraction(d['interval'][1])):misses+=bounded
                    if d['accepted'] and (truth is None or abs(m.controls.fixed.fraction(d['answer'])-truth)>Fraction(1,2)*max(truth,1)):false_cert+=bounded
                    keys=['public_domain_empty'] if item['public_empty'] else [case['variant'],'support_'+str(case['support']),'theta_'+case['theta'],'shape_'+case['shape'],'truth_undefined' if truth is None else 'truth_zero' if truth==0 else 'truth_nonzero']
                    if qid in ids:selected.append(row)
                    for key in keys:groups.setdefault(key,[]).append(row)
                key=tag+'_'+policy+'_'+target;core[key]=support.metrics(selected);strata[key]={g:support.metrics(v) for g,v in groups.items()}
    passed={axis:{t:sum(checks[f'{axis}_r{r}_{t}']['integer_practical_criterion_passed'] for r in m.REPLICATES) for t in m.controls.fixed.TARGETS} for axis in m.AXES}
    caps=costs['max_per_candidate_retained_bytes']<=2097152 and costs['known_per_candidate_staged_bytes']<=314572800
    rss=max(p['peak_rss_bytes'] for p in payloads.values());caps &= rss<=268435456
    criteria=dict(invariants_passed=True,bounded_event_false_certificates=false_cert,bounded_event_interval_misses=misses,
        passing_replicates=passed,cost_caps_passed=caps,primary_full_criterion_passed=bool(not false_cert and not misses and caps and all(n>=4 for n in passed['full'].values())),
        split_axis_diagnostic_only=True,prior_split_failure_unchanged=True,private_release_approved=False)
    return dict(scope='invented_actual_integer_mechanism_utility_not_real_accuracy_or_private_approval',frozen_git_commit=commit,
        criteria=criteria,core_metrics=core,strata=strata,matched_exact_checks=checks,actual_vector_invocations=1230,
        states_with_noise_events=len(events),outside_envelope_states=sum(not v for v in events.values()),resources={**costs,'peak_worker_rss_bytes':rss,
            'workers':{k:{x:p[x] for x in ('elapsed_seconds','peak_rss_bytes')} for k,p in payloads.items()}},
        real_records_parsed=0,old_draws_replayed=0,noise_seed_supplied=False,invented_reference_batches=1,
        all_draws_and_predictions_sealed_before_labels=True,
        limits=['Structured invented mix, paired shapes and five unseeded draws per archive; no iid/generalization claim',
                'Different cases from float studies; no pooled cross-study error comparison',
                'OpenDP contrib/proof documentation, host/side-channel and complete accounting gates remain open',
                'Per-candidate components and all experimental draw copies are distinct accounting scopes'])


def execute(commit):
    if OUT.exists() or ATTEMPT.exists():raise FileExistsError('Integer utility attempt spent; no restart/resume')
    frozen,plan,cat,states,specs,schedule,env=verify(commit)
    ATTEMPT.parent.mkdir(parents=True,exist_ok=True);write(ATTEMPT,dict(stage='spent_before_integer_utility_invocations',source_commit=commit))
    OUT.mkdir(mode=0o700);started=time.perf_counter()
    try:
        backend=IntegerBackend(specs,env);paths,tags,events,costs=construct(OUT,states,schedule,backend,frozen,env)
        costs['construction_seconds']=time.perf_counter()-started;worker_started=time.perf_counter()
        with ThreadPoolExecutor(max_workers=2) as pool:collected=dict(pool.map(collect,paths))
        payloads={tags[p.name]:collected[p.name] for p in paths};costs['worker_collection_wall_seconds']=time.perf_counter()-worker_started
        if costs['max_per_candidate_retained_bytes']>2097152 or costs['known_per_candidate_staged_bytes']>314572800:raise ValueError('Actual retained/staged cap exceeded')
        seal(paths,tags,payloads,frozen,cat);print('All integer draws and predictions sealed; computing invented reference batch once.',flush=True)
        labels=labels_once(cat);result=summarize(payloads,labels,cat,events,costs,commit);result['elapsed_seconds']=time.perf_counter()-started
        write(OUT/'completion.json',result);write(OUT/'completion_seal.json',dict(files={p:digest(OUT/p) for p in ('completion.json','draw_seal.json','decision_seal.json','labels_started.json','invented_labels.json')}))
        print(json.dumps(result['criteria'],indent=2));return result
    except Exception as error:
        write(OUT/'failure.json',dict(status='closed_failed_attempt_preserve_draws',error_type=type(error).__name__));raise


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('prepare','freeze','run'),required=True);p.add_argument('--frozen-commit');args=p.parse_args()
    if args.phase=='prepare':prepare()
    elif args.phase=='freeze':freeze()
    elif not args.frozen_commit:p.error('run requires --frozen-commit')
    else:execute(args.frozen_commit)
