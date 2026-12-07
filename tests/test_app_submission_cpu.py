import copy
from pathlib import Path
import tempfile
import unittest
import numpy as np
from scripts.submission_cpu_study import workload,verify_bank,select
from scripts.paper_common import ROOT,read,sha


class SubmissionCpuTests(unittest.TestCase):
    def test_new_workload_preserves_parent_separation(self):
        queries=workload();groups={}
        for q in queries:groups.setdefault(q['block'],set()).add(q['split'])
        self.assertEqual(len(queries),7776);self.assertEqual(len(groups),52)
        self.assertTrue(all(len(v)==1 for v in groups.values()))
        old=read(ROOT/'configs/paper_calibration_expand_2026-12-05/queries.json')
        self.assertFalse({q['id'] for q in queries}&{q['id'] for q in old})

    def test_wrong_archive_is_rejected_before_reading_bank(self):
        with self.assertRaises(ValueError):verify_bank('/nonexistent',dict(archive_sha256='a',archive_rows=100),dict(sha256='b',rows=100))

    def test_single_auxiliary_comparisons_keep_same_primary_point(self):
        q=dict(family='count');row=dict(native=dict(point=17.),support=5,distances=dict(tvae=.5,copula=2.))
        evidence=dict(point=None,empty_certified=False,certified=False,nonempty_certified=True)
        tv=select('guard_tvae_only',q,row,evidence,{}, {},{}, {},None)
        gc=select('guard_copula_only',q,row,evidence,{}, {},{}, {},None)
        both=select('guard_both',q,row,evidence,{}, {},{}, {},None)
        self.assertEqual(tv['point'],17.)
        self.assertEqual(gc['status'],'ABSTAIN');self.assertEqual(both['status'],'ABSTAIN')


if __name__=='__main__':unittest.main()
