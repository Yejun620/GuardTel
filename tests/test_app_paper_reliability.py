import unittest
from app.paper_reliability import certified,decide
from scripts.paper_reliability_common import workload,METHODS
from scripts.paper_reliability_cpu import fit_rules


class ReliabilityTests(unittest.TestCase):
    def test_certificate_checks_whole_interval(self):
        q=dict(family='count')
        self.assertFalse(certified(q,10,[0,100]))
        self.assertTrue(certified(q,100,[80,120]))
        self.assertTrue(certified(q,0,[0,0]))
        self.assertFalse(certified(q,None,[0,0]))
        self.assertFalse(certified(q,1000,[80,120]))

    def test_every_certified_point_respects_tolerance(self):
        q=dict(family='count')
        for lo in range(0,40,7):
            for hi in range(lo,100,9):
                for point in range(lo,hi+1,3):
                    if certified(q,point,[lo,hi]):
                        self.assertTrue(all(abs(point-t)<=max(.5*t,10) for t in range(lo,hi+1)))

    def test_summary_overrides_plausible_but_uncertified_model(self):
        q=dict(family='count');item=dict(point=60.,base_accepted=True,evidence=dict(support=10),scores=dict(hetero_disagreement=0))
        sy=dict(point=100,interval=[80,120])
        self.assertEqual(decide('hybrid',q,item,sy,{}),(60.,'MODEL'))
        self.assertEqual(decide('summary_first',q,item,sy,{}),(100,'SUMMARY'))
        self.assertEqual(decide('interval_certificate',q,item,sy,{}),(100,'SUMMARY'))

    def test_public_workload_group_separation(self):
        q=workload();self.assertEqual(q,workload());self.assertEqual(len(q),1516)
        grouped={}
        for r in q:grouped.setdefault(r['group'],set()).add(r['split'])
        self.assertTrue(all(len(s)==1 for s in grouped.values()))
        self.assertEqual(len(METHODS),16)

    def test_calibration_rejects_evaluation_labels(self):
        q=[dict(id='x',family='count',group='a',split='evaluation')]
        with self.assertRaises(ValueError):fit_rules([],q,{'x':0},{})

    def test_no_feasible_risk_cut_abstains(self):
        q=[dict(id=str(i),family='count',group=str(i),split='calibration') for i in range(30)]
        items=[dict(id=str(i),point=100,evidence=dict(support=1),scores=dict(base=float(i),hetero=float(i))) for i in range(30)]
        p={'calibration':dict(targets=[.1],quantiles=[.5,1.],min_answers=20,min_groups=5)}
        fitted=fit_rules(items,q,{str(i):0 for i in range(30)},p)
        self.assertIsNone(fitted['base_10']['count']['cutoff'])
        fitted=fit_rules(items,q,{str(i):100 for i in range(30)},p)
        self.assertEqual(fitted['base_10']['count']['answers'],30)


if __name__=='__main__':unittest.main()
