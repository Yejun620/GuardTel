"""Fresh-batch exclusions and preservation, using invented workloads only."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import backtest as B
spec=importlib.util.spec_from_file_location('batch_runner',ROOT/'scripts/run_backend_backtest_batch.py')
batch=importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch)


class FreshBatchTests(unittest.TestCase):
    def fixture(self,root):
        d=root/'runs/backend_backtest_200_v1'
        d.mkdir(parents=True)
        qs=B.make_queries(200,set())
        B.write_new(d/'queries.json',dict(queries=qs))
        B.write_new(d/'manifest.json',dict(query_sha256=B.sha(d/'queries.json')))
        B.write_new(d/'completed.json',dict(status='complete',files={'queries.json':B.sha(d/'queries.json')}))
        return d,qs

    def test_prior_conditions_and_complements_are_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            d,old=self.fixture(root)
            before=B.inventory(d)
            with patch.object(batch,'ROOT',root):
                blocked,inputs,protected=batch.prior_exclusions([d])
            self.assertEqual(inputs[0]['definitions'],200)
            for q in old:
                atoms=B.canonical(q['predicates'])
                self.assertIn(atoms,blocked)
                self.assertTrue(B.siblings(atoms)<=blocked)
            fresh=batch.namespace_queries(B.make_queries(500,blocked,seed=20261202),'new500')
            self.assertEqual(len(fresh),500)
            self.assertTrue(all(B.canonical(q['predicates']) not in blocked for q in fresh))
            self.assertFalse({q['id'] for q in old}&{q['id'] for q in fresh})
            self.assertEqual(B.inventory(d),before)
            self.assertIn('runs/backend_backtest_200_v1/queries.json',protected)

    def test_changed_prior_query_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();d,_=self.fixture(root)
            (d/'queries.json').write_text('{}')
            with patch.object(batch,'ROOT',root),self.assertRaisesRegex(ValueError,'workload changed'):
                batch.prior_exclusions([d])

    def test_incomplete_batch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();d,_=self.fixture(root)
            (d/'completed.json').write_text('{"status":"interrupted","files":{}}')
            with patch.object(batch,'ROOT',root),self.assertRaisesRegex(ValueError,'not complete'):
                batch.prior_exclusions([d])

    def test_existing_attempt_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();d=root/'runs/new';d.mkdir(parents=True)
            with patch.object(batch,'ROOT',root),self.assertRaises(FileExistsError):
                batch.freeze_batch(d,500,20261202,[])


if __name__=='__main__':unittest.main()
