"""No-library checks for weighted contributions; no sampler invoked in CI."""
import copy
import importlib.util
import itertools
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import weighted_sum_review as w


class WeightedIntegers(unittest.TestCase):
    def test_six_exact_native_scales_and_grouped_sensitivities(self):
        p=json.loads((ROOT/'configs/evaluation/weighted_sum_review_v1/plan.json').read_text());s=w.specifications(p)
        self.assertEqual([x['scale'] for x in s],[2,4194300,67108860,4,8388600,134217720])
        self.assertEqual([x['sensitivity'] for x in s[:3]],[2,2097150,33554430])
        for field in ('real_records_allowed','utility_scoring_allowed','private_release_approved','noise_seed_option'):
            q=copy.deepcopy(p);q[field]=True
            with self.assertRaises(ValueError):w.specifications(q)

    def test_record_replacements_attain_all_three_native_L1_bounds(self):
        records=[dict(PROTOCOL=6,L4_DST_PORT=p,IN_BYTES=b,FLOW_DURATION_MILLISECONDS=d) for p,b,d in itertools.product((53,80),(0,w.CAPS[0]),(0,w.CAPS[1]))]
        vectors=[w.native_vectors([(r,1)],1) for r in records];maximum=[0,0,0]
        for x,y in itertools.product(vectors,repeat=2):
            for j in range(3):maximum[j]=max(maximum[j],sum(abs(a-b) for a,b in zip(x[j],y[j])))
        self.assertEqual(maximum,[2,2*w.CAPS[0],2*w.CAPS[1]])

    def test_total_encoding_native_accumulation_and_no_dropped_rows(self):
        v=w.native_vectors([(None,1),(dict(IN_BYTES='12.9',FLOW_DURATION_MILLISECONDS='1.9'),1),(dict(IN_BYTES='1e100',FLOW_DURATION_MILLISECONDS='NaN'),1)],3)
        self.assertEqual(sum(v[0]),3);self.assertEqual(sum(v[1]),w.CAPS[0]+12);self.assertEqual(sum(v[2]),1)
        v=w.invented_input();self.assertEqual(sum(v[0]),20000)
        self.assertTrue(all(type(x) is int for a in v for x in a))

    def test_wrong_count_boolean_multiplicity_and_large_N_refused(self):
        for data,n in (([(None,True)],1),([(None,2)],1),([(None,20001)],20001)):
            with self.assertRaises(ValueError):w.native_vectors(data,n)

    def test_spent_review_is_refused_without_loading_library(self):
        s=importlib.util.spec_from_file_location('weighted_review',ROOT/'scripts/review_weighted_sums.py');c=importlib.util.module_from_spec(s);s.loader.exec_module(c)
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/'attempt';a.write_text('{}')
            with patch.object(c,'ATTEMPT',a),patch.object(c,'OUT',Path(tmp)/'out'):
                with self.assertRaises(FileExistsError):c.run('0'*40)


if __name__=='__main__':unittest.main()
