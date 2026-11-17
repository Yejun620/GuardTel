"""Integer contribution accounting for an invented-input API review only."""
from fractions import Fraction
from .count_privacy_contract import encode_record
from .retained_evidence import PORTS, CELLS

CAPS=(1048575,16777215)


def native_vectors(compressed, n):
    if type(n) is not int or not 0<=n<=20000:raise ValueError('Public review N in 0..20000')
    vectors=[[0]*CELLS for _ in range(3)];total=0
    for record,multiplicity in compressed:
        if type(multiplicity) is not int or multiplicity<0:raise ValueError('Integer invented multiplicity')
        row=encode_record(record);cell=row[2]*17+(PORTS.index(row[1]) if row[1] in PORTS else 16);total+=multiplicity
        for vector,value in zip(vectors,(1,row[3],row[7])):vector[cell]+=multiplicity*value
    if total!=n:raise ValueError('Exactly public N positions required')
    if any(not 0<=x<=n*cap<2**63 for vector,cap in zip(vectors,(1,*CAPS)) for x in vector):raise ValueError('Native aggregate outside i64 public bounds')
    return vectors


def specifications(plan):
    if plan['scope']!='weighted_integer_API_review_invented_input_only' or plan['real_records_allowed'] is not False or plan['utility_scoring_allowed'] is not False or plan['private_release_approved'] is not False:raise ValueError('Invented API review only')
    if (plan['public_rows'],plan['cells'],plan['byte_cap'],plan['duration_cap'])!=(20000,4352,*CAPS):raise ValueError('Inherited public bounds required')
    expected={'full':{'counts':'1','byte_sums':'1/2','duration_sums':'1/2'},'split':{'counts':'1/2','byte_sums':'1/4','duration_sums':'1/4'}}
    if plan['allocations']!=expected or plan['noise_seed_option'] is not False or plan['idealized_numerics_enabled'] is not False:raise ValueError('Fixed reviewed path required')
    specs=[]
    for axis,allocations in expected.items():
        for component,cap in zip(('counts','byte_sums','duration_sums'),(1,*CAPS)):
            epsilon=Fraction(allocations[component]);sensitivity=2*cap;scale=Fraction(sensitivity,epsilon)
            if scale.denominator!=1 or Fraction(float(scale))!=scale:raise ValueError('Scale not exact in f64')
            specs.append(dict(id=axis+'_'+component,component=component,epsilon=str(epsilon),sensitivity=sensitivity,scale=int(scale),radius=19*int(scale)))
    return specs


def invented_input():
    return native_vectors([(dict(PROTOCOL=6,L4_DST_PORT=80,IN_BYTES=CAPS[0],FLOW_DURATION_MILLISECONDS=CAPS[1]),10000),
        (dict(PROTOCOL=17,L4_DST_PORT=53,IN_BYTES=0,FLOW_DURATION_MILLISECONDS=1),10000)],20000)
