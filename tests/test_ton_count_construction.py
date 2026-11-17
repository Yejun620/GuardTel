"""Construction-only lifecycle on invented cohorts, with no real source reads."""
import csv
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def constructor():
    spec=importlib.util.spec_from_file_location('ton_count_constructor',ROOT/'scripts/construct_ton_count_artifacts.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def fixture(root,module):
    cohort=root/'invented_cohort';cohort.mkdir()
    driver=module.driver();rows=driver.invented_rows()
    with (cohort/'selected_encoded.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=module.comparison.FIELDS,lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    driver.write(cohort/'completion.json',dict(status='source_validated_cohort_prepared_no_training_or_scoring',
        selected_rows=20000,encoding='public_eight_field_floor_clip_invalid_zero_v1',
        selected_encoded_sha256=driver.digest(cohort/'selected_encoded.csv'),
        encoder_sha256=driver.digest(ROOT/'src/guardtel/count_privacy_contract.py')))
    return cohort


class ConstructionOnly(unittest.TestCase):
    def test_permanent_real_path_guard_survives_moved_output_on_invented_fixture(self):
        module=constructor()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cohort=fixture(root,module);out=root/'fixed';attempt=root/'permanent.json'
            with patch.object(module,'COHORT',cohort),patch.object(module,'OUT',out),patch.object(module,'ATTEMPT',attempt):
                out.mkdir();out.rename(root/'preserved_previous_output')
                attempt.write_text('{}')
                with self.assertRaises(FileExistsError):module.construct(out,cohort,lambda values,spec:values)
                with self.assertRaises(ValueError):module.construct(root/'fresh',cohort,lambda values,spec:values)

    def test_freeze_precedes_measurement_and_repeat_is_refused(self):
        module=constructor()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cohort=fixture(root,module);out=root/'build'
            calls=[]
            def invented_backend(values,spec):
                self.assertTrue((out/'construction_plan.json').exists())
                self.assertEqual(len(list(out.glob('spent_*.json'))),len(calls)+1)
                calls.append(spec['epsilon']);return values
            result=module.construct(out,cohort,invented_backend,invented_test=True)
            self.assertEqual(calls,[2,2,1,1]);self.assertEqual(result['real_oracle_batches'],0)
            self.assertEqual(result['real_query_predictions'],0)
            self.assertTrue((out/'artifact_seal.json').exists())
            self.assertNotIn('selected_encoded_sha256',result)
            self.assertFalse(any('query' in p.name for p in out.glob('*')))
            with self.assertRaises(FileExistsError):module.construct(out,cohort,invented_backend,invented_test=True)

    def test_wrong_cohort_refused_and_failure_keeps_measurement_charge(self):
        module=constructor()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cohort=fixture(root,module)
            with self.assertRaises(ValueError):module.construct(root/'wrong',cohort,lambda *_:None)
            out=root/'failed'
            def failed(*_):raise RuntimeError('Invented sampler failure')
            with self.assertRaises(RuntimeError):module.construct(out,cohort,failed,invented_test=True)
            self.assertTrue((out/'spent_generator_full.json').exists())
            self.assertFalse((out/'completion.json').exists())
            with self.assertRaises(FileExistsError):module.construct(out,cohort,failed,invented_test=True)


if __name__=='__main__':unittest.main()
