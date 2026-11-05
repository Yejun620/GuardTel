import hashlib,json,unittest
from pathlib import Path
import numpy as np
from research.workload import build_workload,coverage,answer_synopsis


def query(agg='count',predicates=()):
    return dict(aggregate=agg,predicates=[dict(field=f,op=op,value=v) for f,op,v in predicates])


class WorkloadTests(unittest.TestCase):
    def test_frozen_hash_and_disjoint_families(self):
        d=Path('research/workloads/v1');blob=(d/'queries.json').read_bytes()
        self.assertEqual(hashlib.sha256(blob).hexdigest(),json.loads((d/'manifest.json').read_text())['queries_sha256'])
        qs=json.loads(blob)
        self.assertEqual(qs,json.loads(json.dumps(build_workload())))
        self.assertEqual(len({q['id'] for q in qs}),len(qs))
        sets=[{q['family'] for q in qs if q['split']==s} for s in ('development','validation','final_test')]
        for i in range(3):
            for j in range(i):self.assertFalse(sets[i]&sets[j])
        old=[q for q in qs if q['family']=='protocol+port']
        self.assertTrue(all(q['split']=='development' for q in old))

    def test_aligned_count_half_open_and_aggregation(self):
        arrays={'edges':np.array([0,10,20]),'counts':np.arange(48)}
        q=query(predicates=[('protocol','eq',0),('port','eq',2),('bytes','range',[10,20])])
        self.assertEqual(answer_synopsis(q,arrays)['value'],5)
        self.assertEqual(answer_synopsis(query(),arrays)['value'],sum(range(48)))

    def test_no_partial_bins_or_missing_fields(self):
        arrays={'edges':np.array([0,10,20]),'counts':np.ones(48),'sums':np.ones(24)}
        partial=query(predicates=[('bytes','range',[1,10])])
        self.assertEqual(answer_synopsis(partial,arrays),{'status':'unsupported_partial_bin','value':None})
        q=query('sum_bytes',[('bytes','range',[0,10])])
        self.assertEqual(coverage(q,arrays),'unsupported_group_sum_not_conditionable')
        self.assertEqual(coverage(query(predicates=[('packets','range',[0,2])]),arrays),'unsupported_missing_packets')

    def test_reconstructed_sum_labeled_and_disjoint_cells(self):
        arrays={'edges':np.array([0,10,20]),'counts':np.ones(48)}
        q=query('sum_bytes',[('protocol','eq',0),('port','eq',0)])
        self.assertEqual(answer_synopsis(q,arrays),{'status':'covered_reconstructed_sum','value':19.0})
        arrays['sums']=np.arange(24)
        self.assertEqual(answer_synopsis(query('sum_bytes'),arrays)['value'],sum(range(24)))

if __name__=='__main__':unittest.main()
