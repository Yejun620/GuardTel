import unittest
from scripts.paper_five_seed_queue import jobs,predecessor_ready


class FiveSeedQueueTests(unittest.TestCase):
    def test_both_generators_and_both_seeds(self):
        planned=jobs()
        self.assertEqual(len(planned),4)
        self.assertEqual({(j['family'],j['seed']) for j in planned},{('native',48),('native',49),('tvae',48),('tvae',49)})
        self.assertEqual(len({j['id'] for j in planned}),4)
        self.assertTrue(all(j['rows']==100000 for j in planned))

    def test_wait_for_training_and_verified_cpu_barrier(self):
        self.assertFalse(predecessor_ready({'status':'running','phase':'B'},True))
        self.assertFalse(predecessor_ready({'status':'completed'},False))
        self.assertFalse(predecessor_ready({'status':'failed'},True))
        self.assertTrue(predecessor_ready({'status':'completed'},True))


if __name__=='__main__':unittest.main()
