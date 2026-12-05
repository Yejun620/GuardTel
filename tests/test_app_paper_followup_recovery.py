import unittest
from scripts.paper_followup_resume_worker import install


class RecoveryTests(unittest.TestCase):
    def test_native_helper_available_in_frozen_worker(self):
        original=install();cfg=original.native_config(42,200)
        self.assertEqual(cfg['seed'],42);self.assertEqual(cfg['training']['epochs'],200)
        self.assertEqual(cfg['privacy'],'none')
        self.assertIs(original.native.__globals__['native_config'],original.native_config)


if __name__=='__main__':unittest.main()
