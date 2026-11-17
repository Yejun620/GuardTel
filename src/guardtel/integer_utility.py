"""Public recipes/schedule for a prospective unseeded integer-noise experiment.

No sampling occurs here. Existing point rules and native accumulation remain
unchanged; this module never opens prior run inputs, predictions or labels.
"""
import hashlib
import json
from . import point_comparison as controls
from . import weighted_sum_review as native

REPLICATES=(1,2,3,4,5)
SUPPORTS=(0,3,40,400,4000,14000,19998)
MEANS=('0','1/4000','3/100','1/2','9/10','1')
COMPONENTS=('counts','byte_sums','duration_sums')
AXES=('full','split')
POLICIES=controls.POLICIES


def digest_value(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def catalogue():
    cases=[]
    for n in SUPPORTS:
        for theta in MEANS:
            for shape in ('constant','spikes'):
                cases.append(dict(id=f'igu_{len(cases):03}',support=n,theta=theta,shape=shape,variant='aligned',port=3389))
    for variant,port in (('partial_OTHER',9443),('unretained_source_port',3389)):
        for n in (3,400,14000,19998):
            cases.append(dict(id=f'igu_{len(cases):03}',support=n,theta='1/2',shape='constant',variant=variant,port=port))
    return cases


def records(case):
    result=[]
    for original,count in controls.records(case):
        row=dict(original)
        if row['PROTOCOL']==47:
            row.update(PROTOCOL=6,L4_SRC_PORT=45678)
        else:
            row.update(PROTOCOL=17,L4_DST_PORT=123,L4_SRC_PORT=22222,
                       IN_BYTES=native.CAPS[0]//9,FLOW_DURATION_MILLISECONDS=native.CAPS[1]//20)
        result.append((row,count))
    return result


def queries(case):
    result=[]
    predicates=[dict(column='PROTOCOL',operator='eq',value=6),
        dict(column='L4_SRC_PORT' if case['variant']=='unretained_source_port' else 'L4_DST_PORT',operator='eq',value=45678 if case['variant']=='unretained_source_port' else case['port'])]
    for target in controls.fixed.TARGETS:
        q=dict(id=case['id']+'_'+target,aggregate=dict(function='sum' if target=='sum_bytes' else 'mean',column='IN_BYTES' if target=='sum_bytes' else 'FLOW_DURATION_MILLISECONDS'),predicates=predicates)
        result.append(dict(id=q['id'],target=target,query=q,public_empty=False))
    if case['id']=='igu_000':
        for item in result[:2]:
            q={**item['query'],'id':'igu_public_empty_'+item['target'],'predicates':[dict(column='PROTOCOL',operator='eq',value=258)]}
            result.append(dict(id=q['id'],target=item['target'],query=q,public_empty=True))
    return result


def groups(cases):
    groups_by_hash={}
    for c in cases:
        exact=native.native_vectors(records(c),20000);key=digest_value(exact)
        if key not in groups_by_hash:
            groups_by_hash[key]=dict(id=f'state_{len(groups_by_hash):03}',input_sha256=key,exact=exact,queries=[],case_ids=[])
        entry=groups_by_hash[key]
        if entry['exact']!=exact:raise ValueError('State identity collision')
        entry['case_ids'].append(c['id']);entry['queries'].extend(queries(c))
    return list(groups_by_hash.values())


def schedule(states,specs):
    by_id={s['id']:s for s in specs};result=[]
    for replicate in REPLICATES:
        for axis in AXES:
            for state in states:
                for component in COMPONENTS:
                    spec=by_id[axis+'_'+component]
                    result.append(dict(ordinal=len(result)+1,replicate=replicate,axis=axis,state_id=state['id'],
                        component=component,sensitivity=spec['sensitivity'],epsilon=spec['epsilon'],scale=spec['scale'],
                        input_state_sha256=state['input_sha256'],coordinates=4352))
    return result


def validate_plan(plan):
    if plan['scope']!='invented_integer_noise_utility_v1' or plan['status']!='prepared_for_one_run_not_executed':raise ValueError('Wrong prospective stage')
    for flag in ('real_records_allowed','private_release_approved','noise_seed_allowed','fallback_float_sampler_allowed'):
        if plan[flag] is not False:raise ValueError('Invented unseeded integer mechanism only')
    if plan['replicate_ids']!=list(REPLICATES) or plan['policies']!=list(POLICIES):raise ValueError('Fixed replicate/control design')
    if plan['core_case_count']!=84 or plan['case_count']!=92 or plan['query_count_per_batch']!=186 or plan['unique_states']!=41:
        raise ValueError('Complete public design required')
    if plan['planned_vector_invocations']!=1230 or plan['planned_constructor_count']!=6:raise ValueError('Fixed invocation budget')
    if plan['per_archive_replication_collection_epsilon']!='15':raise ValueError('Replication composition must be explicit')
    if plan['criteria']!=dict(primary_axis='full',minimum_matched_mae_reduction='1/5',minimum_additional_defined_cases=1,
        minimum_defined_coverage='1/5',minimum_sum_answers=17,minimum_mean_answers=15,
        additional_subset_must_not_worsen=True,serious_must_not_increase=True,serious_rate_ceiling='1/20',
        required_passing_replicates=4,total_replicates=5,split_axis_diagnostic_only=True):raise ValueError('Frozen nonvacuous criteria required')
    if plan['caps']!=dict(retained_bytes=2097152,known_staged_disk_bytes=314572800,worker_peak_rss_bytes=268435456):raise ValueError('Common cost caps required')
    return plan
