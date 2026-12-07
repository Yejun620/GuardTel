"""Scale-generic COUNT/SUM serving. Reads retained evidence only, never truths."""
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.estimate import pooled_estimate, reference_estimates
from guardtel.executor import ColumnarTable
from guardtel.features import disagreement
from guardtel.pools import PoolSet
from guardtel.query import COLUMNS, validate
from app.summary_tail import TailSummary
from app.team_hybrid_v2 import route
from studio.guard3 import Summary, fits


class ScaleService:
    def __init__(self, runtime):
        self.root = Path(runtime)
        self.index = json.loads((self.root/'serving_index.json').read_text())
        def verified(item):
            path = Path(item['path'])
            if not path.is_absolute():
                path = ROOT / path
            if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
                raise ValueError('Retained evidence changed: ' + str(path))
            return path
        arrays_path = verified(self.index['pools'])
        with np.load(arrays_path) as archive:
            arrays = {column: archive[column].astype(np.int64) for column in COLUMNS}
        self.contract = self.index['contract']
        seeds = self.contract['pool_seeds']
        n = self.contract['per_pool_rows']
        if any(len(a) != len(seeds)*n for a in arrays.values()):
            raise ValueError('Pool rows do not match the scale contract')
        self.pools = PoolSet(arrays, np.repeat(np.arange(len(seeds)),n),len(seeds))
        self.refs = {name: ColumnarTable.from_csv(verified(item)) for name,item in self.index['references'].items()}
        if any(table.rows != n for table in self.refs.values()):
            raise ValueError('Reference sample size mismatch')
        self.summary = TailSummary(verified(self.index['summary']))
        if (self.summary.meta['archive_rows'] != self.contract['archive_rows'] or
            self.summary.meta['archive_sha256'] != self.contract['archive_sha256']):
            raise ValueError('Summary provenance differs from model archive')
        self.threshold = self.index.get('threshold')

    def describe(self, query):
        validate(query)
        if query['aggregate'] not in ({'function':'count','column':None},{'function':'sum','column':'IN_BYTES'}):
            raise ValueError('COUNT(*) and SUM(IN_BYTES) only')
        rows = self.contract['archive_rows']
        est = pooled_estimate(query,self.pools,rows)
        refs = reference_estimates(query,self.refs,rows)
        d = disagreement(est,refs,list(refs),query,self.contract)
        score = -math.log10(1+est['support']) + self.contract['g2_lambda']*math.log1p(min(d,self.contract['disagreement_cap']))
        supported = fits(query)
        answer,sd = self.summary.answer(query,True) if supported else (None,None)
        clipped = Summary.answer(self.summary,query) if supported else None
        return dict(query=query,model_estimate=est['estimate'],summary_estimate=answer,summary_sd=sd,
            clipped_summary_estimate=clipped,summary_supported=supported,g2_score=score,
            signals=dict(support=est['support'],seed_disagreement=d),elapsed_ms=0,
            privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)

    def ask(self, query):
        if self.threshold is None:
            raise ValueError('Calibrate and freeze the scale cutoff before serving')
        started=time.perf_counter()
        base=self.describe(query)
        base.update(g2_decision='ANSWER' if base['g2_score']<=self.threshold else 'ABSTAIN',g2_threshold=self.threshold)
        routed=route(base,base['summary_estimate'],base['summary_sd'],base['summary_supported'],True)
        return {**base,**routed,'policy_version':'team-scale-tail-precision-v2',
            'elapsed_ms':1000*(time.perf_counter()-started)}
