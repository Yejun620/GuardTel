import subprocess
import unittest
from scripts.paper_common import ROOT,PYTHON,CPU_ENV
from scripts.paper_ton_resume import partition_inputs


class TonRecoveryTests(unittest.TestCase):
    def test_only_original_rows_are_offline_and_never_dropped(self):
        files={'data/example.csv':'raw','app/conditional_stats.py':'code',
               'runs/research/bank.npz':'retained',str(ROOT/'data/another.csv'):'raw2'}
        serving,offline=partition_inputs(files)
        self.assertEqual(set(offline),{'data/example.csv',str(ROOT/'data/another.csv')})
        self.assertEqual(dict(serving,**offline),files)
        self.assertEqual(serving['runs/research/bank.npz'],'retained')

    def test_recovered_worker_still_denies_raw_and_labels(self):
        script='''
from scripts.paper_ton_resume import bind,RECOVERY_OUT
runner,server=bind()
denied=server.boundary()
for path in [server.ROOT/'data/example.csv',RECOVERY_OUT/'offline_labels/probe.json',RECOVERY_OUT/'evaluation/probe.json']:
    try:open(path)
    except PermissionError:pass
    else:raise AssertionError('Protected read allowed')
assert len(denied)==3
assert runner.OUT==server.OUT==RECOVERY_OUT
'''
        result=subprocess.run([PYTHON,'-B','-c',script],cwd=ROOT,env=CPU_ENV,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
