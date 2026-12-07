from fractions import Fraction
from pathlib import Path
import tempfile
import unittest
import numpy as np
from app.submission_stats import ConditionalTable,ConditionalSynopsis,apply_nonempty_guard,certified_point
from app.conditional_stats import ConditionalSynopsis as OriginalSynopsis
from tests.test_app_conditional_stats import make_summary


class SubmissionStatsTests(unittest.TestCase):
    def test_invalid_sum_and_unsigned_values_are_rejected(self):
        values=np.ones((3,8),dtype='int64');values[:,3]=10;values[:,4]=100
        table=ConditionalTable(values,3)
        self.assertEqual(table.evaluate(dict(family='sum',fields=['IN_BYTES']))['point'],30)
        with self.assertRaises(ValueError):table.evaluate(dict(family='sum',fields=['OUT_BYTES']))
        unsigned=values.astype('uint64');unsigned[0,3]=2**63
        with self.assertRaises(ValueError):ConditionalTable(unsigned,3)

    def test_nonempty_guard_preserves_count_and_certified_answers(self):
        answer=dict(point=4.,status='ANSWER',source='MODEL',certified=False)
        evidence=dict(nonempty_certified=False)
        self.assertEqual(apply_nonempty_guard(dict(family='quantile'),answer,evidence)['status'],'ABSTAIN')
        self.assertEqual(apply_nonempty_guard(dict(family='count'),answer,evidence),answer)
        self.assertEqual(apply_nonempty_guard(dict(family='frequency'),answer,dict(nonempty_certified=True)),answer)

    def test_extrema_tighten_without_excluding_original_answers(self):
        rng=np.random.default_rng(912);values=rng.integers(1,80,(103,8),dtype='int64')
        values[:,2]=rng.choice([6,17],len(values));values[:,1]=rng.choice([53,80],len(values))
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);make_summary(values,root)
            old=OriginalSynopsis(root);new=ConditionalSynopsis(root);raw=ConditionalTable(values,len(values))
            for column in ('IN_BYTES','FLOW_DURATION_MILLISECONDS','L4_DST_PORT'):
                for cutoff in (0,2,33,79,80,81,443):
                    predicates=[dict(column=column,operator='ge',value=cutoff)]
                    for family in ('count','sum','quantile'):
                        q=dict(family=family,predicates=predicates)
                        if family=='quantile':q.update(fields=['IN_BYTES'],q=.95)
                        a=old.evaluate(q);b=new.evaluate(q);truth=raw.evaluate(q)
                        self.assertGreaterEqual(b['count_interval'][0],a['count_interval'][0])
                        self.assertLessEqual(b['count_interval'][1],a['count_interval'][1])
                        if truth['point'] is not None:
                            lo,hi=b['interval'];self.assertLessEqual(lo,truth['point']+1e-8);self.assertGreaterEqual(hi,truth['point']-1e-8)

    def test_explicit_tolerance_certificate(self):
        for rho in (.05,.1,.25,.5):
            for floor in (0,1,10):
                for lower,upper in [(0,0),(0,10),(10,12),(100,150),(Fraction(1,3),Fraction(1,3))]:
                    point=certified_point(lower,upper,rho,floor)
                    if point is not None:
                        for t in np.linspace(float(lower),float(upper),101):
                            self.assertLessEqual(abs(point-t),max(rho*t,floor)+1e-12)


if __name__=='__main__':unittest.main()
