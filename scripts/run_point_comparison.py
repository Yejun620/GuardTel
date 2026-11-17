"""Freeze and execute a fresh invented comparison; no real-data argument."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import point_comparison as m
from guardtel.query_spec import canonical


def load(path):
    s=importlib.util.spec_from_file_location('fixed_support',path);v=importlib.util.module_from_spec(s);s.loader.exec_module(v);return v


support=load(ROOT/'scripts/run_sum_mean_prototype.py')
CONFIG=ROOT/'configs/evaluation/point_comparison_v1'
OUT=ROOT/'runs/point_comparison_v1'
ATTEMPT=ROOT/'runs/point_comparison_v1.attempt.json'
SOURCES=tuple(dict.fromkeys((*support.SOURCES,'src/guardtel/point_selection.py','src/guardtel/point_comparison.py',
    'src/guardtel/point_comparison_worker.py','scripts/run_point_comparison.py','tests/test_point_comparison.py')))
digest=support.digest
write=support.write


def prepare():
    if CONFIG.exists():raise FileExistsError('Preserve prepared definitions')
    cases=m.catalogue();queries=[q for c in cases for q in m.queries(c)]
    old=ROOT/'configs/evaluation/sum_mean_prototype_v1/catalogue.json';previous=json.loads(old.read_text())
    if {canonical(q['query']) for q in queries}&{canonical(q['query']) for q in previous['queries']}:raise ValueError('Old definitions repeated')
    if set(m.SEEDS)&set(m.fixed.SEEDS):raise ValueError('Old simulation seed repeated')
    CONFIG.mkdir(parents=True)
    write(CONFIG/'catalogue.json',dict(cases=cases,queries=queries))
    write(CONFIG/'study.json',dict(scope='fresh_invented_point_comparison_v1',real_records_allowed=False,
        private_sampler_allowed=False,case_count=92,core_cases=84,simulation_seeds=list(m.SEEDS),policies=list(m.POLICIES),
        old_definition_catalogue=str(old.relative_to(ROOT)),old_definition_sha256=digest(old),
        axes={k:list(v) for k,v in m.fixed.AXES.items()},runtime=support.runtime(),
        caps=dict(retained_bytes=2097152,known_staged_disk_bytes=314572800,worker_peak_rss_bytes=268435456),
        criteria=dict(primary_axis='full',minimum_matched_mae_reduction='1/5',minimum_additional_cases=1,
            additional_subset_mae_must_not_increase=True,serious_must_not_increase=True,serious_rate_ceiling='1/20',
            required_passing_replicates=4,total_replicates=5,targets=list(m.fixed.TARGETS),
            invariants=['same adaptive/projected acceptance','all certified midpoints preserved','zero bounded-event false certificates or interval misses'],
            split_axis='diagnostic only; cannot change the completed split-SUM result',
            practical_value='all full-axis criteria for both targets in at least four of five replicates, with invariants and caps passed'),
        limits=['New structured invented archives and seeded float noise, not real accuracy or secure DP',
                'Paired shapes share exact state/noise; no iid or generalization inference',
                'Coverage and midpoint preservation are algebraic invariants, not empirical novelty',
                'No generator, learned gate or real execution is authorized']))
    print('Prepared new definitions/criteria without simulation.')


def freeze():
    names=[str(CONFIG.relative_to(ROOT)/p) for p in ('catalogue.json','study.json')]
    names+=['docs/studies/23_point_comparison/PROTOCOL.md','configs/evaluation/sum_mean_prototype_v1/catalogue.json']
    write(CONFIG/'freeze.json',dict(stage='before_fresh_simulation',files={p:digest(ROOT/p) for p in names},sources={p:digest(ROOT/p) for p in SOURCES}))


def verify(commit):
    if len(commit)!=40 or subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()!=commit:raise ValueError('Exact freeze commit required')
    name=str((CONFIG/'freeze.json').relative_to(ROOT))
    if (CONFIG/'freeze.json').read_bytes()!=subprocess.check_output(['git','show',commit+':'+name],cwd=ROOT):raise ValueError('Freeze-map drift')
    f=json.loads((CONFIG/'freeze.json').read_text())
    if f['stage']!='before_fresh_simulation':raise ValueError('Wrong freeze')
    for p,h in {**f['files'],**f['sources']}.items():
        if digest(ROOT/p)!=h or (ROOT/p).read_bytes()!=subprocess.check_output(['git','show',commit+':'+p],cwd=ROOT):raise ValueError('Frozen drift: '+p)
    study=json.loads((CONFIG/'study.json').read_text());cat=json.loads((CONFIG/'catalogue.json').read_text())
    if study['scope']!='fresh_invented_point_comparison_v1' or study['real_records_allowed'] is not False or study['private_sampler_allowed'] is not False:raise ValueError('Invented-only scope')
    if study['runtime']!=support.runtime() or study['simulation_seeds']!=list(m.SEEDS):raise ValueError('Runtime/seed drift')
    if cat!=dict(cases=m.catalogue(),queries=[q for c in m.catalogue() for q in m.queries(c)]):raise ValueError('Definition drift')
    return f,study,cat


def bundles(frozen,study):
    grouped={}
    for c in m.catalogue():
        exact=m.fixed.exact_vectors(m.records(c));key=support.digest_bytes(exact)
        e=grouped.setdefault(key,dict(exact=exact,queries=[]));e['queries'].extend(m.queries(c))
        if exact[0][132*17+m.fixed.PORTS.index(22)]<1:raise ValueError('New archive lost its distinct background')
    paths=[];tags={};events={};retained=0;source_bytes=sum((ROOT/p).stat().st_size for p in SOURCES)
    for axis in m.fixed.AXES:
        for seed in m.SEEDS:
            tag=axis+'_'+str(seed);path=OUT/f'batch_{len(paths):02}';path.mkdir();states=[];tags[path.name]=tag
            for i,(key,e) in enumerate(grouped.items()):
                noisy,inside=m.simulate(e['exact'],axis,seed,key);state=dict(id=f'state_{i:03}',vectors=noisy,queries=e['queries']);states.append(state);events[(tag,state['id'])]=inside
            write(path/'input.json',dict(axis=axis,states=states))
            write(path/'manifest.json',dict(scope=study['scope'],input_sha256=digest(path/'input.json'),sources=frozen['sources']))
            retained=max(retained,*(len(json.dumps(s,indent=2).encode())+source_bytes+(path/'manifest.json').stat().st_size+(CONFIG/'study.json').stat().st_size for s in states));paths.append(path)
    return paths,tags,events,dict(max_per_archive_retained_input_and_source_bytes=retained,source_bytes=source_bytes,
        batch_input_disk_bytes=sum((p/'input.json').stat().st_size for p in paths),scope='per-archive components; entire multi-archive batch storage reported separately')


def collect(path):
    print('Collecting fresh point-rule predictions: '+path.name,flush=True)
    with (path/'worker.log').open('x') as log:
        p=subprocess.run([sys.executable,'-B','-S',str(ROOT/'src/guardtel/point_comparison_worker.py'),'--bundle',str(path)],cwd=OUT,stdout=log,stderr=subprocess.STDOUT,timeout=300)
    if p.returncode:raise RuntimeError('Worker failed; preserve single attempt: '+path.name)
    return path.name,json.loads((path/'predictions.json').read_text())


def validate_and_seal(paths,tags,payloads,frozen,cat,study):
    ids=sorted(q['id'] for q in cat['queries'])
    for path in paths:
        p=payloads[tags[path.name]];data=json.loads((path/'input.json').read_text())
        if p['sources']!=frozen['sources'] or p['input_sha256']!=digest(path/'input.json') or p['reference_labels_read'] is not False or p['case_parameters_read'] is not False:raise ValueError('Provenance/boundary failed')
        if p['peak_rss_bytes']>study['caps']['worker_peak_rss_bytes']:raise ValueError('Worker RSS cap')
        if sorted(d['id'] for d in p['decisions'])!=ids:raise ValueError('Incomplete decision batch')
        entries={d['id']:d for d in p['decisions']}
        for s in data['states']:
            prepared=m.fixed.region(s['vectors'],m.fixed.N,m.fixed.CAPS,m.fixed.AXES[data['axis']])
            for q in s['queries']:
                expected=m.decisions(prepared,q['query'],q['target']);actual=entries[q['id']]
                if actual!=dict(id=q['id'],state_id=s['id'],policies=expected):raise ValueError('Rule replay mismatch')
                if expected['adaptive']['accepted']!=expected['projected']['accepted']:raise ValueError('Adaptive coverage mismatch')
                if expected['midpoint']['accepted'] and (not expected['projected']['accepted'] or expected['midpoint']['answer']!=expected['projected']['answer']):raise ValueError('Midpoint changed')
        for a,b in zip(cat['cases'][:84:2],cat['cases'][1:84:2]):
            for t in m.fixed.TARGETS:
                if entries[a['id']+'_'+t]['policies']!=entries[b['id']+'_'+t]['policies']:raise ValueError('Paired shapes differ')
    for p,h in frozen['sources'].items():
        if digest(ROOT/p)!=h:raise ValueError('Source drift during inference')
    names=[str(p.relative_to(OUT)) for d in paths for p in d.iterdir() if p.suffix=='.json']
    write(OUT/'decision_seal.json',dict(stage='ten_fresh_batches_sealed_before_labels',sources=frozen['sources'],files={p:digest(OUT/p) for p in names}))


def labels_once(cat):
    seal=json.loads((OUT/'decision_seal.json').read_text())
    if seal['stage']!='ten_fresh_batches_sealed_before_labels':raise ValueError('Wrong decision stage')
    for p,h in seal['files'].items():
        if digest(OUT/p)!=h:raise ValueError('Prediction/input tamper')
    for p,h in seal['sources'].items():
        if digest(ROOT/p)!=h:raise ValueError('Source tamper')
    write(OUT/'labels_started.json',dict(stage='invented_reference_attempt_spent_before_query_truths'))
    labels={}
    for c in cat['cases']:
        rows=m.records(c)
        for q in m.queries(c):labels[q['id']]=m.fixed.invented_truth(rows,q['query'],q['target'])
    write(OUT/'invented_labels.json',{q:m.fixed.rational(t) for q,t in labels.items()});return labels


def metrics(samples):
    result=support.score(samples);errors=[abs(m.fixed.fraction(d['answer'])-t) for d,t,_ in samples if d['accepted'] and t is not None]
    result['answered_median_abs_error']=float(statistics.median(errors)) if errors else None
    return result


def summarize(payloads,labels,cat,events,costs,study,commit):
    meta={q['id']:(c,q) for c in cat['cases'] for q in m.queries(c)};core={};strata={};checks={};paired={};false_cert=misses=0
    for tag,payload in payloads.items():
        entries={d['id']:d for d in payload['decisions']}
        for target in m.fixed.TARGETS:
            core_ids=[q for q,(c,item) in meta.items() if c['variant']=='aligned' and not item['public_empty'] and item['target']==target]
            checks[tag+'_'+target]=m.practical_check(entries,labels,core_ids)
            for policy in m.POLICIES:
                selected=[];groups={}
                for qid,(c,q) in meta.items():
                    if q['target']!=target:continue
                    d=entries[qid]['policies'][policy];truth=labels[qid];bounded=events[(tag,entries[qid]['state_id'])];row=(d,truth,bounded)
                    if d['interval'] is not None and (truth is None or not m.fixed.fraction(d['interval'][0])<=truth<=m.fixed.fraction(d['interval'][1])):misses+=bounded
                    if d['accepted'] and (truth is None or abs(m.fixed.fraction(d['answer'])-truth)>Fraction(1,2)*max(truth,1)):false_cert+=bounded
                    names=['public_domain_empty'] if q['public_empty'] else [c['variant'],'support_'+str(c['support']),'theta_'+c['theta'],'shape_'+c['shape'],'truth_undefined' if truth is None else 'truth_zero' if truth==0 else 'truth_nonzero']
                    if qid in core_ids:selected.append(row)
                    for group in names:groups.setdefault(group,[]).append(row)
                key=tag+'_'+policy+'_'+target;core[key]=metrics(selected);strata[key]={g:metrics(v) for g,v in groups.items()}
            adaptive={q for q in core_ids if entries[q]['policies']['adaptive']['accepted']};extra={q for q in adaptive if not entries[q]['policies']['midpoint']['accepted']}
            paired[tag+'_'+target]={}
            for group,ids in [('all_adaptive_answers',adaptive),('additional_to_midpoint',extra)]:
                wins=ties=losses=0
                for q in ids:
                    if labels[q] is None:continue
                    a=abs(m.fixed.fraction(entries[q]['policies']['adaptive']['answer'])-labels[q]);b=abs(m.fixed.fraction(entries[q]['policies']['projected']['answer'])-labels[q]);wins+=b<a;ties+=b==a;losses+=b>a
                paired[tag+'_'+target][group]=dict(projected_wins=wins,ties=ties,projected_losses=losses)
    pass_counts={axis:{t:sum(checks[f'{axis}_{s}_{t}']['practical_criterion_passed'] for s in m.SEEDS) for t in m.fixed.TARGETS} for axis in m.fixed.AXES}
    staged=costs['max_per_archive_retained_input_and_source_bytes']+study['runtime']['executable_bytes']+study['runtime']['stdlib_disk_bytes'];rss=max(p['peak_rss_bytes'] for p in payloads.values());cap=study['caps']
    caps_ok=costs['max_per_archive_retained_input_and_source_bytes']<=cap['retained_bytes'] and staged<=cap['known_staged_disk_bytes'] and rss<=cap['worker_peak_rss_bytes']
    criteria=dict(invariants_passed=True,bounded_event_false_certificates=false_cert,bounded_event_interval_misses=misses,
        cost_caps_passed=caps_ok,passing_replicates=pass_counts,primary_full_practical_value_passed=bool(not false_cert and not misses and caps_ok and all(n>=4 for n in pass_counts['full'].values())),
        split_diagnostic_only=True,prior_split_failure_unchanged=True,real_execution_authorized=False)
    return dict(scope='fresh_invented_point_rule_comparison_not_real_accuracy_or_DP_certification',frozen_git_commit=commit,
        criteria=criteria,core_metrics=core,strata=strata,matched_exact_checks=checks,paired_error_counts=paired,
        simulated_states=len(events),outside_envelope_states=sum(not v for v in events.values()),
        resources={**costs,'known_per_archive_staged_disk_bytes':staged,'peak_worker_rss_bytes':rss,'runtime':study['runtime'],
            'workers':{k:{x:p[x] for x in ('elapsed_seconds','peak_rss_bytes')} for k,p in payloads.items()}},
        real_records_parsed=0,private_mechanisms_invoked=0,models_fitted=0,invented_label_batches=1,
        all_predictions_sealed_before_labels=True,limits=study['limits'])


def execute(commit):
    if OUT.exists() or ATTEMPT.exists():raise FileExistsError('Attempt already spent; no rerun')
    frozen,study,cat=verify(commit);write(ATTEMPT,dict(stage='spent_before_fresh_simulation',frozen_git_commit=commit));OUT.mkdir();started=time.perf_counter()
    try:
        paths,tags,events,costs=bundles(frozen,study);costs['construction_seconds']=time.perf_counter()-started
        worker_started=time.perf_counter()
        with ThreadPoolExecutor(max_workers=2) as pool:collected=dict(pool.map(collect,paths))
        payloads={tags[p.name]:collected[p.name] for p in paths};costs['worker_collection_wall_seconds']=time.perf_counter()-worker_started
        validate_and_seal(paths,tags,payloads,frozen,cat,study)
        print('All ten fresh batches sealed; opening invented query labels once.',flush=True)
        labels=labels_once(cat);result=summarize(payloads,labels,cat,events,costs,study,commit);result['elapsed_seconds']=time.perf_counter()-started
        write(OUT/'completion.json',result);write(OUT/'completion_seal.json',dict(files={p:digest(OUT/p) for p in ('completion.json','decision_seal.json','labels_started.json','invented_labels.json')}))
        print(json.dumps(result['criteria'],indent=2));return result
    except Exception as error:
        write(OUT/'failure.json',dict(status='closed_failed_attempt_preserve_outputs',error_type=type(error).__name__));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--phase',choices=('prepare','freeze','run'),required=True);parser.add_argument('--frozen-commit');args=parser.parse_args()
    if args.phase=='prepare':prepare()
    elif args.phase=='freeze':freeze()
    elif not args.frozen_commit:parser.error('run requires --frozen-commit')
    else:execute(args.frozen_commit)
