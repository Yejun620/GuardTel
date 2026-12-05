"""Admission and real SDV preprocessing regressions for the TVAE supplement."""
import os
from pathlib import Path
import subprocess
import unittest

ROOT=Path(__file__).resolve().parents[1]


class TVAETests(unittest.TestCase):
    def test_admission_exclusive_two_additional_small_jobs(self):
        from scripts.paper_tvae_queue import admission
        config=dict(own_exclusive_job_cap=4,shared_gpu_own_job_cap=2,minimum_free_mib=3072)
        s=dict(own_gpu_processes={1:4000,2:5000},all_gpu_memory={1:4000,2:5000},free_mib=14000)
        self.assertTrue(admission(s,0,2,config))
        self.assertFalse(admission(s,2,2,config))
        s['all_gpu_memory'][3]=1000
        self.assertFalse(admission(s,0,2,config))
        s=dict(own_gpu_processes={},all_gpu_memory={},free_mib=2000)
        self.assertFalse(admission(s,0,2,config))

    def test_ports_are_categorical_but_not_one_hot(self):
        from scripts.paper_common import BASELINE_PYTHON,CPU_ENV
        code='''
import numpy as np,pandas as pd
from scripts.paper_tvae_train import make_synth
from app.paper_stats import COLUMNS
frame=pd.DataFrame(np.arange(800).reshape(100,8),columns=COLUMNS)
s,m=make_synth(frame,1,gpu=False)
data=s.preprocess(frame)
discrete=s._fit.__globals__['detect_discrete_columns'](s.metadata,data,s._data_processor._hyper_transformer.field_transformers)
assert 'L4_SRC_PORT' not in discrete and 'L4_DST_PORT' not in discrete
assert 'PROTOCOL' in discrete
assert m.columns['L4_DST_PORT']['sdtype']=='categorical'
assert s.get_transformers()['L4_DST_PORT'].__class__.__name__=='UniformEncoder'
'''
        subprocess.run([BASELINE_PYTHON,'-B','-c',code],cwd=ROOT,env=CPU_ENV,
                       check=True,capture_output=True,text=True,timeout=120)


if __name__=='__main__':unittest.main()
