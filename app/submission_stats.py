"""Versioned strict conditional operators and retained-evidence improvements."""
from fractions import Fraction
import math
import numpy as np
from app.conditional_stats import ConditionalTable as OriginalTable,ConditionalSynopsis as OriginalSynopsis
from app.conditional_stats import validate as original_validate
from app.paper_stats import COLUMNS


def validate(query):
    if not isinstance(query,dict):raise ValueError('A query object is required')
    original_validate(query)
    fields=query.get('fields',[])
    if not isinstance(fields,list):raise ValueError('Fields must be a list')
    if query['family']=='sum' and fields not in ([],['IN_BYTES']):raise ValueError('Only SUM(IN_BYTES) is supported')
    if query['family']=='count' and fields:raise ValueError('COUNT is a row count without a field')
    if query['family']=='quantile':
        q=query['q']
        if isinstance(q,bool) or not isinstance(q,(int,float)) or not math.isfinite(q):raise ValueError('Finite numeric quantile required')


class ConditionalTable(OriginalTable):
    def __init__(self,values,archive_rows):
        values=np.asarray(values)
        if values.ndim!=2 or values.shape[1]!=8 or not len(values) or values.dtype.kind not in 'iu':
            raise ValueError('A nonempty eight-column integer table is required')
        if int(values.min())<0 or int(values.max())>=2**63:raise ValueError('Values must fit nonnegative int64 before casting')
        if isinstance(archive_rows,bool) or not isinstance(archive_rows,(int,np.integer)) or archive_rows<=0:
            raise ValueError('Positive integer archive size required')
        super().__init__(values,int(archive_rows))

    def evaluate(self,query):
        validate(query)
        return super().evaluate(query)


class ConditionalSynopsis(OriginalSynopsis):
    def __init__(self,directory,clip_ranges=True):
        super().__init__(directory)
        if clip_ranges:
            for field in COLUMNS:
                lo,hi=self.ranges[field]
                self.grid.lower[field]=np.maximum(self.grid.lower[field],lo)
                self.grid.upper[field]=np.minimum(self.grid.upper[field],hi)
                if np.any(self.grid.lower[field]>self.grid.upper[field]):raise ValueError('Occupied grid cell contradicts retained extrema')

    def evaluate(self,query):
        validate(query)
        return super().evaluate(query)


def apply_nonempty_guard(query,answer,evidence):
    if (query['family'] in ('quantile','frequency') and answer['point'] is not None
            and not evidence['nonempty_certified']):
        return dict(point=None,status='ABSTAIN',source='NONEMPTY_UNPROVEN',certified=False)
    return answer


def certified_point(lower,upper,relative,absolute):
    lower,upper=Fraction(lower),Fraction(upper)
    rho,floor=Fraction(str(relative)),Fraction(str(absolute))
    if not 0<=rho<1 or floor<0 or lower<0 or upper<lower:raise ValueError('Invalid tolerance or interval')
    left=max(Fraction(0),upper-max(rho*upper,floor));right=lower+max(rho*lower,floor)
    if left>right:return None
    point=float((max(left,lower)+min(right,upper))/2)
    return point if left<=Fraction(str(point))<=right else None
