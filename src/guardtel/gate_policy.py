"""Apply saved development policies without accepting any oracle input."""
from .gate_features import SAMPLE_ROWS,SEEDS
from .gating import decide
from . import calibration_workload as workload


def apply_saved_policy(payload,parameters,name='combined',target=.5):
    """Require the same model/backend/public N and feature budget as calibration.

    This adapter does not load labels or calibrate thresholds. Its budget is the
    existing development feature contract, not a general deployment guarantee.
    """
    if set(parameters)!={'version','model_artifact_version','backend','reference_rows','workload_manifest_sha256','policies'} or parameters['version']!=1:
        raise ValueError('Invalid saved policy schema')
    expected={'role','backend','fresh_vae_inference','model_artifact_version','inference_seeds',
              'rows_per_seed','reference_rows','features','scope','workload_sha256',
              'feature_read_guard','final_queries_evaluated'}
    if set(payload)!=expected:raise ValueError('Unexpected feature payload; raw labels are forbidden')
    if payload['role'] not in ('calibration','validation') or payload['final_queries_evaluated']:
        raise ValueError('Only development feature roles are admitted')
    if parameters['workload_manifest_sha256']!=workload.digest(workload.DIRECTORY/'manifest.json'):
        raise ValueError('Saved development workload changed')
    import json
    manifest=json.loads((workload.DIRECTORY/'manifest.json').read_text())
    if payload['workload_sha256']!=manifest['sha256'][payload['role']+'.json']:
        raise ValueError('Wrong feature query workload')
    allowed={q['id'] for q in workload.load()[payload['role']]}
    if payload['backend']!=parameters['backend'] or payload['model_artifact_version']!=parameters['model_artifact_version'] or payload['reference_rows']!=parameters['reference_rows']:
        raise ValueError('Wrong model/backend/public reference N')
    seeds=[s+(1000000 if payload['role']=='validation' else 0) for s in SEEDS]
    if payload['inference_seeds']!=seeds or payload['rows_per_seed']!=SAMPLE_ROWS:
        raise ValueError('Feature sampling budget/seed contract changed')
    if payload['fresh_vae_inference']!=(payload['backend']=='fresh') or not payload['feature_read_guard']:
        raise ValueError('Feature provenance mismatch')
    policy=parameters['policies'].get(f'{name};target={target}')
    if policy is None:raise ValueError('Requested calibration target was infeasible or unknown')
    output=[];seen=set()
    for feature in payload['features']:
        if feature['query_id'] not in allowed:raise ValueError('Unknown development query identity')
        if feature['query_id'] in seen:raise ValueError('Duplicate feature query id')
        seen.add(feature['query_id'])
        if feature['replicates']!=len(SEEDS) or feature['sample_rows']!=len(SEEDS)*SAMPLE_ROWS:
            raise ValueError('Per-query feature budget changed')
        decision=decide(feature,policy)
        output.append(dict(query_id=feature['query_id'],answer=decision['answer'],reason=decision['reason'],
                           estimate=feature['estimate'] if decision['answer'] else None))
    return output
