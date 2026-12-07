"""Conditional queries and sound outer intervals over fixed retained evidence."""
from collections import OrderedDict
from fractions import Fraction
import json
import math
from pathlib import Path
import numpy as np
from app.paper_stats import COLUMNS,BIN_STARTS,absolute_floor
from app.paper_schema_summary import SchemaSummary


def validate(q):
    if q['family'] not in ('count','sum','quantile','frequency'):raise ValueError('Unsupported conditional operator')
    for a in q.get('predicates',[]):
        if a['column'] not in COLUMNS or a['operator'] not in ('eq','ge','lt'):raise ValueError('Invalid predicate')
        if type(a['value']) is not int or not 0<=a['value']<2**63:raise ValueError('Nonnegative int64 literal required')
    fields=q.get('fields',[])
    if any(c not in COLUMNS for c in fields):raise ValueError('Unknown field')
    if q['family']=='quantile' and (len(fields)!=1 or not 0<=q['q']<=1):raise ValueError('Invalid quantile')
    if q['family']=='frequency' and (len(fields)!=2 or len(q['bins'])!=2 or any(type(b) is not int or not 0<=b<9 for b in q['bins'])):
        raise ValueError('Invalid conditional joint frequency')


def predicate_key(q):return tuple(sorted((a['column'],a['operator'],a['value']) for a in q.get('predicates',[])))


def mask_values(values,q):
    validate(q);mask=np.ones(len(values),dtype=bool)
    for a in q.get('predicates',[]):
        x=values[:,COLUMNS.index(a['column'])];v=a['value']
        mask&={'eq':np.equal,'ge':np.greater_equal,'lt':np.less}[a['operator']](x,v)
    return mask


class ConditionalTable:
    def __init__(self,values,archive_rows):
        values=np.asarray(values)
        if values.ndim!=2 or values.shape[1]!=8 or not len(values) or values.dtype.kind not in 'iu':
            raise ValueError('Eight nonempty integer fields required')
        if np.any(values<0):raise ValueError('Negative values')
        self.values=values.astype('int64',copy=False);self.N=int(archive_rows);self.cache=OrderedDict()

    def evaluate(self,q):
        validate(q);key=predicate_key(q)
        if key not in self.cache:
            self.cache[key]=self.values[mask_values(self.values,q)]
            if len(self.cache)>32:self.cache.popitem(last=False)
        else:self.cache.move_to_end(key)
        subset=self.cache[key];support=len(subset);family=q['family']
        if family=='count':point=support*self.N/len(self.values)
        elif family=='sum':point=float(subset[:,COLUMNS.index('IN_BYTES')].sum(dtype=np.float64))*self.N/len(self.values)
        elif support==0:point=None
        elif family=='quantile':point=float(np.quantile(subset[:,COLUMNS.index(q['fields'][0])],q['q']))
        else:
            selected=np.ones(support,dtype=bool)
            for c,b in zip(q['fields'],q['bins']):
                starts=BIN_STARTS[c];x=subset[:,COLUMNS.index(c)];selected&=x>=starts[b]
                if b+1<len(starts):selected&=x<starts[b+1]
            point=float(selected.mean())
        return dict(point=point,support=support,defined=point is not None)


def real_certificate(q,lower,upper,point=None,relative=.5):
    lower=Fraction(lower);upper=Fraction(upper);r=Fraction(str(relative));floor=Fraction(str(absolute_floor(q)))
    if lower<0 or upper<lower or not 0<=r<1:raise ValueError('Invalid interval or tolerance')
    left=max(Fraction(0),upper-max(r*upper,floor));right=lower+max(r*lower,floor)
    if left>right:return None
    # Prefer a point inside the outer interval, but validate the actual float
    # against the full tolerance-feasible set (exact fractions like 1/3 need rounding).
    candidate=float((max(lower,left)+min(upper,right))/2) if point is None else float(point)
    if not math.isfinite(candidate):return None
    x=Fraction(str(candidate))
    return candidate if left<=x<=right else None


def weighted_rank(values,counts,rank):
    order=np.argsort(values,kind='stable');cumulative=np.cumsum(counts[order],dtype='int64')
    return int(values[order[np.searchsorted(cumulative,int(rank),side='right')]])


class ConditionalSynopsis:
    def __init__(self,directory):
        directory=Path(directory)
        if (directory/'bounds.json').exists():
            meta=json.loads((directory/'bounds.json').read_text())
            if meta['privacy_guarantee_claimed'] is not False:raise ValueError('Non-private extrema required')
            from app.grid_synopsis import GridSynopsis
            self.grid=GridSynopsis(directory/'fine_grid');self.ranges=meta['ranges']
            if set(self.ranges)!=set(COLUMNS) or any(not 0<=v[0]<=v[1]<2**63 for v in self.ranges.values()):
                raise ValueError('Invalid global extrema')
            if self.grid.meta['archive_sha256']!=meta['archive_sha256']:raise ValueError('Extrema/grid archive mismatch')
        else:
            schema=SchemaSummary(directory);self.grid=schema.grid
            self.ranges={c:[int(schema.hist[i][0][0]),int(schema.hist[i][0][-1])] for i,c in enumerate(COLUMNS)}
        self.cache=OrderedDict()

    def membership(self,q):
        validate(q);key=predicate_key(q)
        if key in self.cache:self.cache.move_to_end(key);return self.cache[key]
        certain=np.ones(len(self.grid.counts),dtype=bool);possible=certain.copy()
        for a in q.get('predicates',[]):
            lo=self.grid.lower[a['column']];hi=self.grid.upper[a['column']];v=a['value'];op=a['operator']
            if op=='eq':inside=(lo==v)&(hi==v);overlap=(lo<=v)&(hi>=v)
            elif op=='ge':inside=lo>=v;overlap=hi>=v
            else:inside=hi<v;overlap=lo<v
            certain&=inside;possible&=overlap
        self.cache[key]=(certain,possible)
        if len(self.cache)>64:self.cache.popitem(last=False)
        return certain,possible

    def count_bounds(self,q):
        a,b=self.membership(q)
        return int(self.grid.counts[a].sum()),int(self.grid.counts[b].sum())

    def evaluate(self,q):
        validate(q);certain,possible=self.membership(q);low_n,high_n=self.count_bounds(q);family=q['family']
        low=high=None;semantic_defined=family in ('count','sum') or low_n>0
        if family=='count':low,high=Fraction(low_n),Fraction(high_n)
        elif family=='sum':low,high=Fraction(int(self.grid.sums[certain].sum())),Fraction(int(self.grid.sums[possible].sum()))
        elif high_n==0:
            return dict(point=None,interval=None,midpoint=None,certified=False,empty_certified=True,
                nonempty_certified=False,count_interval=[0,0],reason='EMPTY_CERTIFIED')
        elif family=='frequency':
            numerator=dict(q,predicates=list(q.get('predicates',[])))
            for c,b in zip(q['fields'],q['bins']):
                starts=BIN_STARTS[c];numerator['predicates'].append(dict(column=c,operator='ge',value=starts[b]))
                if b+1<len(starts):numerator['predicates'].append(dict(column=c,operator='lt',value=starts[b+1]))
            nl,nu=self.count_bounds(numerator)
            low=Fraction(nl,high_n);high=min(Fraction(1),Fraction(nu,low_n)) if low_n else Fraction(1)
        else:
            c=q['fields'][0];vmin,vmax=self.ranges[c]
            lo_values=np.maximum(self.grid.lower[c][possible],vmin);hi_values=np.minimum(self.grid.upper[c][possible],vmax)
            quantile=Fraction(str(q['q']))
            if low_n:
                low_rank=((low_n-1)*quantile).numerator//((low_n-1)*quantile).denominator
                low=Fraction(weighted_rank(lo_values,self.grid.counts[possible],low_rank))
                upper_rank=-(-((high_n-1)*quantile).numerator//((high_n-1)*quantile).denominator)
                if upper_rank<low_n:
                    high=Fraction(weighted_rank(np.minimum(self.grid.upper[c][certain],vmax),self.grid.counts[certain],upper_rank))
                else:high=Fraction(int(hi_values.max()))
            else:low,high=Fraction(int(lo_values.min())),Fraction(int(hi_values.max()))
        if low>high:raise AssertionError('Conditional interval inverted')
        point=real_certificate(q,low,high) if semantic_defined else None
        return dict(point=point,interval=[float(low),float(high)],midpoint=float((low+high)/2),certified=point is not None,
            empty_certified=False,nonempty_certified=low_n>0,count_interval=[low_n,high_n],
            reason='CERTIFIED' if point is not None else 'NONEMPTY_UNPROVEN' if not semantic_defined else 'INTERVAL_TOO_WIDE')

    def certify_model(self,q,evidence,point):
        if evidence['interval'] is None or point is None:return False
        if q['family'] not in ('count','sum') and not evidence['nonempty_certified']:return False
        # Serialized endpoints are conservative with a one-ulp outward expansion.
        lo,hi=evidence['interval']
        lower=max(0.,float(np.nextafter(lo,-np.inf)));upper=float(np.nextafter(hi,np.inf))
        return real_certificate(q,Fraction(str(lower)),Fraction(str(upper)),point) is not None
