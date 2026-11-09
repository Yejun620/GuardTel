"""Label-free fixed decisions for the unused-family development check."""
from .gate_features import validate_feature
from .gating import decide
from .query_spec import canonical
from .reliability_score import FUNCTIONS, decide_score
from .saved_zero_consensus import decide_consensus, index_auxiliary
from .zero_support_gate import BASE_POLICY


def freeze_decisions(queries, features, auxiliary, rule):
    f = {row['query_id']:validate_feature(row) for row in features}
    ids = {q['id'] for q in queries}
    if len(ids) != len(queries) or len(f) != len(features) or set(f) != ids:
        raise ValueError('Incomplete or duplicate new development feature identity')
    aux = index_auxiliary(auxiliary, ids)
    decisions = {key:[] for key in ('answer_all','v1','consensus','candidate')}
    for query in queries:
        i = query['id']; primary = f[i]
        choices = dict(answer_all=dict(answer=primary['defined'],reason='defined_estimate' if primary['defined'] else 'undefined_estimate'),
                       v1=decide(primary,BASE_POLICY), consensus=decide_consensus(primary,aux[i]),
                       candidate=decide_score(query,primary,aux[i],rule['model'],rule['thresholds']))
        for name, choice in choices.items():
            decisions[name].append(dict(query_id=i, answer=choice['answer'], reason=choice['reason'],
                                         estimate=primary['estimate'] if choice['answer'] else None,
                                         **({'score':choice['score']} if name=='candidate' else {})))
    answer_sets = {name:sorted(row['query_id'] for row in rows if row['answer']) for name,rows in decisions.items()}
    consensus = set(answer_sets['consensus'])
    scores = {row['query_id']:row['score'] for row in decisions['candidate']}
    quotas, matched, ties = {}, [], {}
    for fn in FUNCTIONS:
        group = [q for q in queries if q['aggregate']['function']==fn and f[q['id']]['defined']]
        count = sum(q['id'] in consensus for q in group);quotas[fn]=count
        ordered = sorted(group,key=lambda q:(scores[q['id']],canonical(q)))
        matched.extend(q['id'] for q in ordered[:count])
        tied = [q for q in group if count and scores[q['id']]==scores[ordered[count-1]['id']]]
        ties[fn] = dict(boundary_group=len(tied),boundary_selected=sum(q in ordered[:count] for q in tied))
    return dict(decisions=decisions,answer_sets=answer_sets,
                matched=dict(quotas=quotas,candidate=sorted(matched),consensus=answer_sets['consensus'],ties=ties))


def validate_payload(payload, queries, rule, study, workload_sha):
    if (set(payload) != {'role','reference_rows','inference_seeds','rows_per_seed','workload_sha256',
                        'model_artifact_version','fresh_primary_inference','auxiliary_backend',
                        'raw_truth_reads_denied','features','auxiliary','frozen'}
            or payload['role']!='unseen_development' or payload['reference_rows']!=study['reference_rows']
            or payload['inference_seeds']!=study['inference_seeds'] or payload['rows_per_seed']!=study['rows_per_seed']
            or payload['workload_sha256']!=workload_sha or payload['fresh_primary_inference'] is not True
            or payload['model_artifact_version']!='native_nonprivate_seed42_v1'
            or payload['auxiliary_backend']!='saved_synthetic_outputs'
            or payload['raw_truth_reads_denied'] is not True):
        raise ValueError('Wrong new-development feature scope or budget')
    if any(f['sample_rows']!=20480 or f['replicates']!=5 for f in payload['features']):
        raise ValueError('Wrong primary feature sampling budget')
    expected = freeze_decisions(queries,payload['features'],payload['auxiliary'],rule)
    if payload['frozen']!=expected:
        raise ValueError('Frozen new-development decisions differ from the operating rule')
    return expected
