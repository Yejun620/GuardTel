"""Retained schema-wide histograms: no raw rows or per-query answer lookup."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import numpy as np
from app.paper_stats import COLUMNS,BIN_STARTS,entropy
from app.grid_synopsis import GridSynopsis


class SchemaSummary:
    def __init__(self,directory):
        directory=Path(directory);self.meta=json.loads((directory/'metadata.json').read_text())
        if self.meta['privacy_guarantee_claimed'] is not False:raise ValueError('Non-private synopsis required')
        path=directory/'arrays.npz'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=self.meta['arrays_sha256']:raise ValueError('Synopsis checksum mismatch')
        self.N=int(self.meta['rows']);self.hist=[]
        with np.load(path,allow_pickle=False) as data:
            for i in range(len(COLUMNS)):
                values=data[f'c{i}_values'];counts=data[f'c{i}_counts']
                if len(values)!=len(counts) or np.any(counts<=0) or counts.sum()!=self.N or np.any(np.diff(values)<=0):
                    raise ValueError('Invalid marginal histogram')
                self.hist.append((values,counts,np.cumsum(counts)))
            self.joint=data['joint_bins'];self.distinct=data['distinct_counts']
        self.pairs=list(itertools.combinations(range(len(COLUMNS)),2))
        if self.joint.shape!=(28,81) or len(self.distinct)!=28 or np.any(self.joint.sum(axis=1)!=self.N):
            raise ValueError('Invalid schema-wide pair summaries')
        self.grid=GridSynopsis(directory/'fine_grid')

    def evaluate(self,q):
        family=q['family']
        if family in ('count','sum'):
            query=dict(aggregate={'function':family},predicates=q['predicates'])
            if family=='sum':query['aggregate']['column']='IN_BYTES'
            result=self.grid.ask(query,{'serious_error':{'tau_rel':.5,'tau_abs':{'count':10,'sum:IN_BYTES':49368.737}}})
            return result['estimate']
        indices=[COLUMNS.index(c) for c in q['fields']]
        if family in ('quantile','entropy'):
            values,counts,cumulative=self.hist[indices[0]]
            if family=='entropy':
                bins=np.searchsorted(BIN_STARTS[q['fields'][0]],values,side='right')-1
                return entropy(np.bincount(bins,weights=counts,minlength=9))
            quantile=float(q['q'])
            if not 0<=quantile<=1:raise ValueError('Quantile out of range')
            rank=(self.N-1)*quantile;low=math.floor(rank);fraction=rank-low
            a=float(values[np.searchsorted(cumulative,low,side='right')])
            b=float(values[np.searchsorted(cumulative,min(low+1,self.N-1),side='right')])
            return a+fraction*(b-a)
        i,j=indices;pair=self.pairs.index(tuple(sorted((i,j))))
        if family=='cardinality':return float(self.distinct[pair])
        if family=='frequency':
            x,y=q['bins']
            if i>j:x,y=y,x
            return float(self.joint[pair,int(x)*9+int(y)]/self.N)
        raise ValueError('Unsupported query family')
