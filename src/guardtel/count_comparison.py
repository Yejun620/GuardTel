"""COUNT-only fixed-star/noisy-summary infrastructure; no fitting from labels.

Constructors accept already-sanitized vectors. No sampler, file reader, oracle
or target-cohort integration lives here. This is not a privacy certification.
"""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import json
import math
from pathlib import Path
import random
import struct

from .count_privacy_contract import CAPS, certifies_rational_count, integer_region, interval_for_public_cells
from .query_spec import FIELDS, OPS, canonical, validate_query, validate_rows
from .retained_evidence import CELLS, PORTS

CHILDREN=tuple(i for i in range(8) if i!=2)
STATES={i:17 if i<2 else CAPS[i].bit_length()+1 for i in CHILDREN}
STAR_CELLS=sum(256*STATES[i] for i in CHILDREN)
OFFSETS={i:sum(256*STATES[j] for j in CHILDREN if j<i) for i in CHILDREN}
MAGIC=b'GTCMP001'
ARMS=('generator_only','summary_only','simple_summary','learned_summary','summary_hybrid_adaptive')


def validate_count_query(query):
    validate_query(query)
    if query['aggregate']!=dict(function='count',column=None) or any(
        p['column'] not in FIELDS[:3] or type(p['value']) is not int for p in query['predicates']):
        raise ValueError('COUNT with integer protocol/port predicates only')


def full_histograms(rows):
    """Trusted-ingest primitive, not a raw-derived retained model."""
    validate_rows(rows)
    star=[0]*STAR_CELLS;summary=[0]*CELLS
    for row in rows:
        if any(row[name]>cap for name,cap in zip(FIELDS,CAPS)):
            raise ValueError('Rows must already use the declared fixed encoding')
        protocol=row['PROTOCOL']
        for i in CHILDREN:
            value=row[FIELDS[i]]
            state=PORTS.index(value) if i<2 and value in PORTS else 16 if i<2 else value.bit_length()
            star[OFFSETS[i]+protocol*STATES[i]+state]+=1
        port=row['L4_DST_PORT'];state=PORTS.index(port) if port in PORTS else 16
        summary[protocol*17+state]+=1
    return tuple(star),tuple(summary)


@dataclass(frozen=True)
class Release:
    kind:str
    epsilon:int
    rows:int
    values:tuple

    def __post_init__(self):
        length=STAR_CELLS if self.kind=='star' else CELLS if self.kind=='summary' else 0
        if (not length or type(self.epsilon) is not int or self.epsilon not in (1,2)
                or type(self.rows) is not int or self.rows<=0 or type(self.values) is not tuple
                or len(self.values)!=length or any(type(v) is not int or not -(2**63)<=v<2**63 for v in self.values)):
            raise ValueError('Full signed-i64 vector and fixed public release contract required')


def save_release(path,release):
    header=json.dumps(dict(kind=release.kind,epsilon=release.epsilon,rows=release.rows,
        status='research_candidate_not_release_approved'),sort_keys=True,separators=(',',':')).encode()
    with Path(path).open('xb') as stream:
        stream.write(MAGIC+struct.pack('<I',len(header))+header)
        stream.write(struct.pack('<'+str(len(release.values))+'q',*release.values))
    Path(path).chmod(0o600)


def load_release(path):
    raw=Path(path).read_bytes()
    if len(raw)<12 or raw[:8]!=MAGIC:raise ValueError('Wrong release format')
    size=struct.unpack('<I',raw[8:12])[0]
    if not 0<size<=1024 or len(raw)<12+size:raise ValueError('Wrong release header size')
    header=json.loads(raw[12:12+size])
    if set(header)!={'kind','epsilon','rows','status'} or header['status']!='research_candidate_not_release_approved':
        raise ValueError('Unexpected retained metadata')
    payload=raw[12+size:]
    if len(payload)%8:raise ValueError('Truncated release')
    return Release(header['kind'],header['epsilon'],header['rows'],tuple(v[0] for v in struct.iter_unpack('<q',payload)))


def _draw(weights,rng):
    total=sum(weights)
    if not total:return rng.randrange(len(weights))
    target=rng.randrange(total)
    for i,weight in enumerate(weights):
        target-=weight
        if target<0:return i
    raise AssertionError('Categorical integer draw failed')


def _decode(i,state,rng):
    if i<2:
        if state<len(PORTS):return PORTS[state]
        value=rng.randrange(65536)
        while value in PORTS:value=rng.randrange(65536)
        return value
    if not state:return 0
    return ((1<<(state-1))+min(CAPS[i],(1<<state)-1))//2


def sample_star(release,seed,count):
    if release.kind!='star' or type(seed) is not int or type(count) is not int or count<0:
        raise ValueError('Star release and post-sanitization sampling arguments required')
    rng=random.Random(seed)
    conditional={i:[tuple(max(0,v) for v in release.values[OFFSETS[i]+p*STATES[i]:OFFSETS[i]+(p+1)*STATES[i]])
                    for p in range(256)] for i in CHILDREN}
    # Public designated PROTOCOL/destination-port table supplies root weights.
    root=tuple(sum(values) for values in conditional[1])
    result=[]
    for _ in range(count):
        protocol=_draw(root,rng);row={'PROTOCOL':protocol}
        for i in CHILDREN:row[FIELDS[i]]=_decode(i,_draw(conditional[i][protocol],rng),rng)
        result.append(row)
    return result


def _matching(predicate,low,high):
    op,value=predicate['operator'],predicate['value'];size=high-low+1
    if op=='eq':return int(low<=value<=high)
    if op=='ne':return size-int(low<=value<=high)
    if op in ('lt','le'):return max(0,min(high,value-(op=='lt'))-low+1)
    return max(0,high-max(low,value+(op=='gt'))+1)


@lru_cache(maxsize=256)
def _membership(key):
    query=json.loads(key);states=[];weights=[]
    for i in range(CELLS):
        protocol,port=divmod(i,17);weight=Fraction(1)
        for p in query['predicates']:
            column=p['column']
            if column=='PROTOCOL':fraction=Fraction(int(OPS[p['operator']](protocol,p['value'])))
            elif column=='L4_DST_PORT' and port<16:fraction=Fraction(int(OPS[p['operator']](PORTS[port],p['value'])))
            else:
                matched=_matching(p,0,65535);size=65536
                if column=='L4_DST_PORT':
                    matched-=sum(OPS[p['operator']](v,p['value']) for v in PORTS);size-=len(PORTS)
                fraction=Fraction(matched,size)
            weight*=fraction
        states.append(2 if weight==1 else 0 if weight==0 else 1);weights.append(weight)
    return tuple(states),tuple(weights)


def membership(query):
    validate_count_query(query)
    return _membership(canonical(query))


def exact_projection(values,total):
    """Standard simplex point projection, with exact rational threshold."""
    cumulative=0;threshold=None
    for j,value in enumerate(sorted(values,reverse=True),1):
        cumulative+=value;candidate=Fraction(cumulative-total,j)
        if value>candidate:threshold=candidate
    if threshold is None:raise ValueError('No simplex projection threshold')
    result=tuple(max(Fraction(0),v-threshold) for v in values)
    if sum(result)!=total:raise ValueError('Rational projection total mismatch')
    return result


def summary_radius(epsilon):
    if type(epsilon) is not int or epsilon not in (1,2):raise ValueError('Reviewed count-only allocation required')
    exponent=0
    while Fraction(2*CELLS,2**exponent)>Fraction(1,20):exponent+=1
    return (2//epsilon)*exponent


def prepare_summary(release):
    if release.kind!='summary':raise ValueError('Summary release required')
    return dict(region=integer_region(release.values,release.rows,summary_radius(release.epsilon)),
                projected=exact_projection(release.values,release.rows))


def summary_proposal(prepared,query):
    states,weights=membership(query)
    interval=interval_for_public_cells(prepared['region'],[i for i,s in enumerate(states) if s==2],
                                      [i for i,s in enumerate(states) if s])
    point=sum((mass*weight for mass,weight in zip(prepared['projected'],weights)),Fraction(0))
    return point,interval


def adaptive_interval_point(interval):
    """A model-free diagnostic: pick any point in the all-truth acceptance set."""
    if interval is None:return None
    lower,upper=interval
    if lower==upper:return Fraction(lower)
    left=Fraction(2*upper-max(upper,1),2);right=Fraction(2*lower+max(lower,1),2)
    left=max(Fraction(0),left)
    return (left+right)/2 if left<=right else None


def rational(value):
    value=Fraction(value)
    return dict(numerator=value.numerator,denominator=value.denominator)


def decision(query,point,accepted,reason,interval=None,**extra):
    return dict(query_id=query['id'],accepted=bool(accepted),proposal=rational(point) if point is not None else None,
        answer=rational(point) if accepted else None,reason=reason,interval=list(interval) if interval is not None else None,**extra)


def generator_decision(query,feature,rows):
    point=Fraction(rows*feature['support_total'],feature['sample_rows'])
    return decision(query,point,True,'generator_always_answer_COUNT')


def summary_decision(query,prepared,*,adaptive=False):
    point,interval=summary_proposal(prepared,query)
    if adaptive:
        point=adaptive_interval_point(interval)
        return decision(query,point,point is not None,'interval_adaptive_diagnostic',interval)
    accepted=certifies_rational_count(point,interval)
    return decision(query,point,accepted,'summary_point_certified' if accepted else 'summary_uncertain',interval)


def hybrid_decision(query,feature,prepared,rows,*,learned_rule=None,auxiliary=None):
    fallback=summary_decision(query,prepared)
    if fallback['accepted']:return dict(fallback,reason='summary_fallback')
    interval=fallback['interval'];point=Fraction(rows*feature['support_total'],feature['sample_rows'])
    if learned_rule is None:
        gate=feature['relative_se'] is not None and feature['relative_se']<=.02
        risk=None
    else:
        from .reliability_score import decide_score
        verdict=decide_score(query,feature,auxiliary,learned_rule['model'],learned_rule['thresholds'])
        gate=verdict['answer'];risk=verdict['score']
    accepted=gate and certifies_rational_count(point,interval)
    return decision(query,point,accepted,'generator_certified' if accepted else 'gate_or_interval_abstention',interval,risk=risk)


class MeasurementLedger:
    """One charge per sanitized vector; aliases postprocess the same identifier."""
    def __init__(self,measurements,ceiling):
        self.measurements=measurements;self.ceiling=ceiling;self.spent={}

    def charge(self,identifier):
        if identifier not in self.measurements or identifier in self.spent:
            raise ValueError('Unknown or repeated measurement identifier')
        epsilon=self.measurements[identifier]['epsilon']
        if type(epsilon) is not int or epsilon<=0 or sum(self.spent.values())+epsilon>self.ceiling:
            raise ValueError('Privacy allocation exceeds the composed release ceiling')
        # Must happen before invocation; failures are not refunded/retried.
        self.spent[identifier]=epsilon
        return dict(self.measurements[identifier])


def validate_plan(plan):
    if (plan['status']!='infrastructure_only_not_scientific_freeze' or plan['real_cohort_access_allowed'] is not False
            or plan['real_scoring_allowed'] is not False or plan['public_rows']!=20000
            or plan['summary_confidence_beta']!='1/20' or plan['simple_threshold']!=.02):
        raise ValueError('Unfrozen infrastructure plan must refuse real execution')
    expected={'generator_full':('star',2,14,7),'summary_full':('summary',2,2,1),
              'generator_hybrid':('star',1,14,14),'summary_hybrid':('summary',1,2,2)}
    if set(plan['measurements'])!=set(expected):raise ValueError('Wrong measurement set')
    for name,(kind,epsilon,sensitivity,scale) in expected.items():
        if plan['measurements'][name]!=dict(kind=kind,epsilon=epsilon,sensitivity=sensitivity,scale=scale):
            raise ValueError('Wrong full-vector sensitivity or COUNT-only allocation')
    arms={'generator_only':{'generator_full':2},'summary_only':{'summary_full':2},
          'simple_summary':{'generator_hybrid':1,'summary_hybrid':1},
          'learned_summary':{'generator_hybrid':1,'summary_hybrid':1}}
    if (plan['arms']!=arms or plan['release_composition_epsilon']!=6
            or plan['diagnostic']!={'summary_hybrid_adaptive':{'summary_hybrid':1}}):
        raise ValueError('Four matched candidate budgets and composed releases required')
    prior=plan['public_prior']
    if (prior['rule']['path']!='configs/evaluation/reliability_unseen_v1/operating_rule.json'
            or set(prior['auxiliary'])!={'43','44'} or any(
                prior['auxiliary'][s]['path']!='examples/development_evaluation/native_nonprivate_seed'+s+'.csv'
                for s in ('43','44'))):
        raise ValueError('Only the declared historical public prior paths are admitted')
