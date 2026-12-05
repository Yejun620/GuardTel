"""Conditional marginal histograms with conservative subset-quantile bounds."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import numpy as np
from app.submission_stats import ConditionalSynopsis,validate
from app.conditional_stats import weighted_rank,real_certificate


class HistogramSynopsis(ConditionalSynopsis):
    def __init__(self,directory):
        directory=Path(directory);super().__init__(directory,clip_ranges=True)
        self.hist={}
        if not (directory/'histogram_metadata.json').exists():return
        meta=json.loads((directory/'histogram_metadata.json').read_text())
        path=directory/'histograms.npz'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Conditional histogram changed')
        if meta['archive_sha256']!=self.grid.meta['archive_sha256']:raise ValueError('Conditional histogram archive mismatch')
        with np.load(path,allow_pickle=False) as arrays:
            for field,prefix in meta['fields'].items():
                cells=arrays[prefix+'_cells'].astype('int64');values=arrays[prefix+'_values'].astype('int64');counts=arrays[prefix+'_counts'].astype('int64')
                if not (len(cells)==len(values)==len(counts)) or np.any(counts<=0) or np.any(cells<0) or np.any(cells>=len(self.grid.counts)):
                    raise ValueError('Invalid histogram inventory')
                if np.any(values<self.grid.lower[field][cells]) or np.any(values>self.grid.upper[field][cells]):raise ValueError('Histogram value outside retained cell')
                mass=np.bincount(cells,weights=counts,minlength=len(self.grid.counts)).astype('int64');present=mass>0
                if np.any(mass[present]!=self.grid.counts[present]):raise ValueError('Incomplete histogram mass')
                self.hist[field]=(cells,values,counts,present)

    def distribution(self,field,mask,upper=False):
        cells,values,counts,present=self.hist[field]
        selected=mask[cells];fallback=mask&~present
        bounds=self.grid.upper[field] if upper else self.grid.lower[field]
        return np.concatenate([values[selected],bounds[fallback]]),np.concatenate([counts[selected],self.grid.counts[fallback]])

    def evaluate(self,query):
        validate(query)
        if query['family']!='quantile' or query['fields'][0] not in self.hist:return super().evaluate(query)
        certain,possible=self.membership(query);nl,nu=self.count_bounds(query)
        if nu==0:return dict(point=None,interval=None,midpoint=None,certified=False,empty_certified=True,
                             nonempty_certified=False,count_interval=[0,0],reason='EMPTY_CERTIFIED')
        field=query['fields'][0];q=Fraction(str(query['q']))
        lower_values,lower_counts=self.distribution(field,possible,upper=False)
        upper_values,upper_counts=self.distribution(field,possible,upper=True)
        if nl:
            position=(nl-1)*q;rank=position.numerator//position.denominator
            lower=weighted_rank(lower_values,lower_counts,rank)
            position=(nu-1)*q;rank=-(-position.numerator//position.denominator)
            if rank<nl:
                values,counts=self.distribution(field,certain,upper=True);upper=weighted_rank(values,counts,rank)
            else:upper=int(upper_values.max())
        else:lower=int(lower_values.min());upper=int(upper_values.max())
        if lower>upper:raise ValueError('Histogram quantile interval inverted')
        point=real_certificate(query,Fraction(lower),Fraction(upper)) if nl else None
        return dict(point=point,interval=[float(lower),float(upper)],midpoint=(lower+upper)/2,certified=point is not None,
                    empty_certified=False,nonempty_certified=nl>0,count_interval=[nl,nu],
                    reason='CERTIFIED' if point is not None else 'INTERVAL_TOO_WIDE' if nl else 'NONEMPTY_UNPROVEN')
