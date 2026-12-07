from datetime import datetime
import unittest
from scripts.submission_gpu_queue import jobs,before_deadline,DEADLINE


class SubmissionGpuTests(unittest.TestCase):
    def test_resource_and_registered_scientific_controls(self):
        remote=jobs('remote');local=jobs('local')
        self.assertEqual(len(remote),18);self.assertEqual(len(local),18)
        self.assertTrue(all(j['expected_gpu_mib']==1024 for j in remote))
        for seed in (48,49):
            self.assertEqual({j.get('continuous') for j in remote if j['seed']==seed},{0,10})
        self.assertEqual(sum(j['family']=='ctgan' and not j['profile'] for j in local),3)
        self.assertTrue(all(j['snapshots']==[50,100,200,400] for j in local if j.get('variant')=='trajectory'))

    def test_deadline_keeps_cpu_verification_buffer(self):
        p=dict(deadline=DEADLINE,cpu_verification_reserve_seconds=7200)
        deadline=datetime.fromisoformat(DEADLINE).timestamp();job=dict(epochs=200)
        self.assertFalse(before_deadline(job,p,current=deadline-3600))
        self.assertTrue(before_deadline(job,p,current=deadline-86400))


if __name__=='__main__':unittest.main()
