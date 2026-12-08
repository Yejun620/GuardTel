import unittest
from scripts.paper_cic5_common import jobs
from scripts.paper_cic5_worker import training_adapter


class CicFiveSeedTests(unittest.TestCase):
    def test_exactly_four_new_jobs_and_unchanged_epoch_budget(self):
        plan=jobs();self.assertEqual(len(plan),4)
        self.assertEqual({(j['family'],j['seed']) for j in plan},{('native',48),('native',49),('tvae',48),('tvae',49)})
        for j in plan:
            self.assertEqual(j['epochs'],200 if j['family']=='native' else 300)
            self.assertEqual(j['expected_gpu_mib'],1024)

    def test_training_path_override_does_not_mutate_previous_module(self):
        from scripts.paper_cic5_common import OUT,DEFS
        import scripts.paper_cic_gpu_worker as previous
        w=training_adapter();self.assertEqual(w.OUT,OUT);self.assertEqual(w.DEFS,DEFS)
        self.assertNotEqual(previous.OUT,OUT)
        self.assertEqual(w.native.__code__.co_code,previous.native.__code__.co_code)
        self.assertEqual(w.tvae.__code__.co_code,previous.tvae.__code__.co_code)


if __name__=='__main__':unittest.main()
