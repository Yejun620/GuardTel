"""Opt-in integration of pinned Bilol policies with current retained PrvTel banks.

No fitting, neural-weight edits, oracle reads or historical final queries.
Transferred thresholds are experimental and not calibrated for this archive.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
POLICIES=('legacy','fine','bilol_variance','bilol_consensus','bilol_coarse','bilol_fine')
DEFAULT_BUNDLE=ROOT/'artifacts/integration/bilol_v1'


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_sources():
    directory=ROOT/'app/bilol_vendor';manifest=json.loads((directory/'UPSTREAM.json').read_text())
    for name,spec in manifest['files'].items():
        p=directory/name
        if p.is_symlink() or not p.resolve().is_relative_to(directory.resolve()) or digest(p)!=spec['sha256']:
            raise ValueError('Pinned Bilol source changed: '+name)
    return digest(directory/'UPSTREAM.json')


def query_spec(query):
    from app.backend_api import checked_query
    checked_query(query)
    allowed={'id','aggregate','predicates','group','cluster','family','stratum','partition','calibration_eligible'}
    if set(query)-allowed:raise ValueError('Unexpected query fields; evaluation inputs are forbidden')
    q=dict(id=query.get('id','adhoc'),aggregate=dict(query['aggregate']),
           predicates=[dict(p) for p in query.get('predicates',[])])
    from app.bilol_vendor.calibration.query_spec import validate_query
    validate_query(q);return q


def primary_feature(query,pools,archive_rows):
    """Vectorized equivalent of upstream features_from_batches, same definitions."""
    from app.bilol_vendor.calibration.gate_features import validate_feature
    counts,totals=pools.per_pool(query)
    values=(counts if query['aggregate']['function']=='count' else totals)*(archive_rows/pools.pool_rows)
    point=float(values.mean())
    rse=float(np.std(values,ddof=1)/math.sqrt(len(values))/max(abs(point),1))
    return validate_feature(dict(query_id=query['id'],estimate=point,defined=True,
        support_min=int(counts.min()),support_total=int(counts.sum()),relative_se=rse,
        replicates=len(values),sample_rows=int(len(pools.table.arrays['IN_BYTES']))))


def coverage_hint(query):
    """Use the retention branch's structural checker for the coarse synopsis.

    This is a direct-lookup hint. Sound interval bounds are computed separately.
    CIDDS category values, clipped targets and historical workloads are not reused.
    """
    from app.bilol_vendor.retention.workload import coverage
    fields={'PROTOCOL':'protocol','L4_DST_PORT':'port','IN_BYTES':'bytes','IN_PKTS':'packets'}
    if any(a['column'] not in fields for a in query['predicates']):return 'unsupported_unretained_field'
    atoms=[]
    for atom in query['predicates']:
        field=fields[atom['column']];v=atom['value'];op=atom['operator']
        if field=='bytes':
            if op=='ne':return 'unsupported_byte_complement'
            ranges={'lt':(0,v),'le':(0,v+1),'gt':(v+1,2**63),'ge':(v,2**63),'eq':(v,v+1)}
            value=ranges[op]
        else:value=v
        atoms.append(dict(field=field,op=op,value=value))
    return coverage(dict(aggregate='count' if query['aggregate']['function']=='count' else 'sum_bytes',predicates=atoms),
                    dict(counts=True,sums=True))


def select(query,policy,legacy,feature,auxiliary,coarse,fine,contract):
    from app.bilol_vendor.calibration.consensus_kernel import BASE_POLICY,decide_consensus
    from app.bilol_vendor.calibration.gating import decide
    from app.bilol_vendor.calibration.retained_evidence import contradicts
    from app.refined_guard import veto
    if policy not in POLICIES:raise ValueError('Unknown Bilol integration policy')
    variance=decide(feature,BASE_POLICY);consensus=decide_consensus(feature,auxiliary)
    decision,point,source,reason='ABSTAIN',None,None,'bilol_policy_abstained';certified=False;exact=None;bounds=None
    if policy=='legacy':
        decision,point=legacy['decision'],legacy['estimate'];source=legacy.get('source');reason='legacy_policy'
    elif policy in ('fine','bilol_fine') and fine['estimate'] is not None:
        decision,point,source,reason='SUMMARY',fine['estimate'],'joint_grid_summary','summary_interval_passed'
        certified=True;exact=fine['exact'];bounds=fine['interval']
    elif policy=='bilol_coarse' and coarse['exact'] and coarse['truth_defined'] is True:
        decision,point,source,reason='SUMMARY',coarse['estimate'],'bilol_retained_evidence','bilol_exact_summary'
        certified=True;exact=True;bounds=[coarse['lower'],coarse['upper']]
    elif policy!='fine':
        chosen=consensus if policy in ('bilol_consensus','bilol_fine') else variance
        if chosen['answer']:
            value=feature['estimate']
            if policy=='bilol_coarse' and contradicts(value,coarse):reason='bilol_summary_contradiction'
            elif policy=='bilol_fine' and veto(value,fine['interval'],contract['serious_error']['tau_rel'],
                    contract['serious_error']['tau_abs']['count' if query['aggregate']['function']=='count' else 'sum:IN_BYTES']) is None:
                reason='summary_interval_veto'
            else:decision,point,source,reason='ANSWER',value,'generated_samples','bilol_'+chosen['reason']
        else:reason='bilol_'+chosen['reason']
    if policy=='fine' and point is None:reason='summary_interval_too_wide'
    if (decision=='ABSTAIN')!=(point is None):raise AssertionError('Decision/estimate mismatch')
    if point is not None and (not math.isfinite(point) or point<0):raise ValueError('Invalid answer')
    key='count' if query['aggregate']['function']=='count' else 'sum:IN_BYTES'
    return dict(schema_version='guardtel-response-v1',query=query,mode=policy,decision=decision,estimate=point,
        source=source,reason=reason,experimental=policy.startswith('bilol'),
        uncertainty=dict(interval=bounds,exact=exact,within_tolerance_for_all_interval_values=certified,
            qualification='Conditional on sound non-private synopsis bounds' if certified else None),
        tolerance=dict(relative=contract['serious_error']['tau_rel'],absolute=contract['serious_error']['tau_abs'][key]),
        evidence=dict(bilol_feature=feature,bilol_variance_decision=variance,bilol_consensus_decision=consensus,
            auxiliary=auxiliary,coarse_interval=[coarse['lower'],coarse['upper']],fine_interval=fine['interval'],
            coarse_structural_coverage=coverage_hint(query),g2_score=legacy['g2_score'],g2_threshold=legacy['g2_threshold']),
        transfer=dict(source_archive_rows=20000,current_archive_rows=contract['archive_rows'],
            source_batch_rows=4096,source_replicates=5,current_replicates=feature['replicates'],
            threshold_refitted=False,calibrated_for_current_archive=False,
            qualification='Pinned source rules on current retained banks; source accuracy and calibration do not transfer automatically'),
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)


class BilolBackend:
    def __init__(self,policy,runtime=None,bundle=DEFAULT_BUNDLE):
        if policy not in POLICIES:raise ValueError('Choose an explicit integration policy')
        self.policy=policy;self.source_hash=verify_sources();bundle=Path(bundle)
        manifest=json.loads((bundle/'manifest.json').read_text())
        if set(manifest['files'])!={'integration.json','coarse.bin'}:
            raise ValueError('Incomplete integration manifest')
        for name,value in manifest['files'].items():
            p=bundle/name
            if p.is_symlink() or not p.resolve().is_relative_to(bundle.resolve()) or digest(p)!=value['sha256']:
                raise ValueError('Integration artifact changed: '+name)
        config=json.loads((bundle/'integration.json').read_text())
        if config['upstream_manifest_sha256']!=self.source_hash:raise ValueError('Wrong imported sources')
        from app.team_scale import ScaleService
        from app.grid_synopsis import GridSynopsis
        from app.bilol_vendor.calibration.retained_evidence import load
        self.model=ScaleService(runtime or ROOT/'artifacts/serving/final_demo_v1');self.contract=self.model.contract
        self.coarse=load(bundle/'coarse.bin');self.fine=GridSynopsis(ROOT/config['fine_synopsis'])
        if digest(ROOT/config['fine_synopsis']/'metadata.json')!=config['fine_metadata_sha256']:
            raise ValueError('Fine synopsis provenance changed')
        if (self.coarse['rows']!=self.contract['archive_rows'] or
                self.fine.meta['archive_rows']!=self.contract['archive_rows'] or
                self.fine.meta['archive_sha256']!=self.contract['archive_sha256']):
            raise ValueError('Synopsis/model archive mismatch')
        if config['archive_sha256']!=self.contract['archive_sha256']:raise ValueError('Coarse provenance mismatch')
        self.peer_names=sorted(self.model.refs)
        if len(self.peer_names)!=2 or any(self.model.refs[name].rows>20000 for name in self.peer_names):
            raise ValueError('The source consensus kernel requires two peers with at most20000 retained rows each')
        self.versions=dict(method='bilol-integration-v1',upstream_manifest_sha256=self.source_hash,
            archive_sha256=self.contract['archive_sha256'],integration_manifest_sha256=digest(bundle/'manifest.json'),
            runtime_index_sha256=digest(self.model.root/'serving_index.json'),
            actual_peer_roles=dict(zip(('43','44'),self.peer_names)),model_weights_modified=False)

    def describe(self,query):
        from app.bilol_vendor.calibration.retained_evidence import bounds
        q=query_spec(query);legacy=self.model.ask(q);feature=primary_feature(q,self.model.pools,self.contract['archive_rows'])
        auxiliary=dict(query_id=q['id'],support_by_training_seed={slot:self.model.refs[name].raw(q)[0]
            for slot,name in zip(('43','44'),self.peer_names)})
        return dict(query=q,legacy=legacy,feature=feature,auxiliary=auxiliary,
                    coarse=bounds(self.coarse,q),fine=self.fine.ask(q,self.contract))

    def compare(self,query):
        inputs=self.describe(query)
        result={name:select(policy=name,contract=self.contract,**inputs) for name in POLICIES}
        for value in result.values():value['versions']=self.versions
        return result

    def ask(self,query):
        return self.compare(query)[self.policy]
