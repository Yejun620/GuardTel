import os
import unittest
from scripts.paper_conditional_resume import install
from scripts.paper_conditional_common import workload


class PipelineTests(unittest.TestCase):
    def test_status_writer_has_real_process_module(self):
        runner=install()
        self.assertIs(runner.run.__globals__['os'],os)
        self.assertEqual(runner.os.getpid(),os.getpid())

    def test_context_variants_do_not_cross_splits(self):
        queries=workload();blocks={}
        for q in queries:blocks.setdefault(q['block'],set()).add(q['split'])
        self.assertTrue(all(len(splits)==1 for splits in blocks.values()))
        self.assertEqual(len(blocks),96);self.assertEqual(len(queries),1728)
        self.assertEqual({q['family'] for q in queries},{'count','sum','quantile','frequency'})


if __name__=='__main__':unittest.main()
