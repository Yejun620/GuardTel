"""Group resource accounting on invented process measurements."""
import unittest
try:
    from scripts.run_team_parallel_gpu import allocation_mib,parse_usage
    HAVE=True
except ImportError:
    HAVE=False


@unittest.skipUnless(HAVE,'numerical runtime unavailable')
class ParallelBudgetTests(unittest.TestCase):
    def test_default_caps_and_context_reserve_fit_group_budget(self):
        cap=allocation_mib()
        self.assertEqual(cap,1280)
        self.assertLessEqual(1024+2*cap+3*512,5120)

    def test_insufficient_budget_is_rejected(self):
        with self.assertRaises(ValueError):allocation_mib(total_mib=2048)

    def test_unrelated_gpu_processes_are_excluded(self):
        self.assertEqual(parse_usage('100, 322\n200, 7000\n300, 350\n',{100,300}),{100:322,300:350})

    def test_unallocated_worker_has_zero_device_usage(self):
        self.assertEqual(parse_usage('100, 322\n',{100,101}),{100:322,101:0})


if __name__=='__main__':unittest.main()
