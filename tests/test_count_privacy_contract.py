"""Public record encoding and exact COUNT contract; no real records or RNG."""
import copy
from fractions import Fraction
import importlib.util
import itertools
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import count_privacy_contract as contract


class EncodingContract(unittest.TestCase):
    def test_fixed_total_mapping_of_missing_invalid_and_nonfinite_values(self):
        invalid=(None,True,False,[],{},float('nan'),float('inf'),1.5,'NaN','Infinity','-Inf','1_000','１２','0x20','x',' '*129)
        for value in invalid:
            self.assertEqual(contract.encode_value(value,65535),0)
        for value,expected in (('12.99',12),('1e3',1000),('  +2.0 ',2),('-5',0),('1e100',65535),(100000,65535)):
            self.assertEqual(contract.encode_value(value,65535),expected)
        self.assertEqual(contract.encode_record(None),(0,)*8)
        self.assertEqual(contract.encode_record({'not_selected':'private'}),(0,)*8)

    def test_caps_order_and_recordwise_mapping_never_remove_positions(self):
        large={name:'1e100' for name in contract.FIELDS}
        self.assertEqual(contract.encode_record(large),contract.CAPS)
        records=[None,{},dict(PROTOCOL='6',L4_DST_PORT='80'),dict(PROTOCOL='bad',L4_DST_PORT='-1')]
        histogram=contract.encoded_histogram(records)
        self.assertEqual(len(histogram),4352);self.assertEqual(sum(histogram),len(records))
        self.assertEqual(histogram[0],3)

    def test_mapping_and_full_histogram_preserve_replace_one_sensitivity(self):
        universe=[None,{},dict(PROTOCOL='6',L4_DST_PORT='80'),dict(PROTOCOL='17',L4_DST_PORT='8081'),
                  dict(PROTOCOL='999999',L4_DST_PORT='999999')]
        maximum=0
        for a,b in itertools.product(universe,repeat=2):
            x=contract.encoded_histogram([{},a]);y=contract.encoded_histogram([{},b])
            maximum=max(maximum,sum(abs(u-v) for u,v in zip(x,y)))
        self.assertEqual(maximum,2)


class IntegerConfidence(unittest.TestCase):
    def test_discrete_radius_uses_exact_dyadic_union_bound(self):
        for epsilon,radius in (('1',38),('1/2',76)):
            result=contract.geometric_radius(epsilon)
            self.assertEqual(result['radius'],radius)
            self.assertLessEqual(result['failure_bound'],Fraction(1,60))
            self.assertGreater(2*result['failure_bound'],Fraction(1,60))
        with self.assertRaises(ValueError):contract.geometric_radius('2')
        with self.assertRaises(ValueError):contract.geometric_radius('1',beta=.05)

    def test_integer_bounds_cover_true_count_with_extremal_coordinate_noise(self):
        h=contract.encoded_histogram([dict(PROTOCOL='6',L4_DST_PORT='80')]*100+[None]*10)
        cell=6*17+contract.PORTS.index(80)
        for sign in (-1,0,1):
            y=[v+sign*38*(1 if i%2 else -1) for i,v in enumerate(h)]
            region=contract.integer_region(y,110,38)
            self.assertTrue(region['consistent'])
            interval=contract.interval_for_public_cells(region,{cell},{cell})
            self.assertLessEqual(interval[0],100);self.assertGreaterEqual(interval[1],100)
            self.assertTrue(all(type(v) is int for v in interval))
            partial=contract.interval_for_public_cells(region,set(),{cell})
            self.assertLessEqual(partial[0],0);self.assertGreaterEqual(partial[1],100)

    def test_inconsistent_region_abstains_but_public_domain_answers_survive(self):
        region=contract.integer_region([-10000]*4352,20000,38)
        self.assertFalse(region['consistent'])
        self.assertIsNone(contract.interval_for_public_cells(region,{0},{0}))
        self.assertEqual(contract.interval_for_public_cells(region,set(),set()),(0,0))
        self.assertEqual(contract.interval_for_public_cells(region,set(range(4352)),set(range(4352))),(20000,20000))
        with self.assertRaises(ValueError):contract.interval_for_public_cells(region,{1},{0})

    def test_rational_acceptance_covers_every_integer_truth_without_float_rounding(self):
        for low,high in ((0,0),(0,1),(1,3),(100,300),(100,301)):
            for estimate in (0,Fraction(1,2),1,2,50,100,150,200):
                accepted=contract.certifies_rational_count(estimate,(low,high))
                expected=all(abs(estimate-truth)<=Fraction(max(truth,1),2) for truth in range(low,high+1))
                self.assertEqual(accepted,expected)
        with self.assertRaises(ValueError):contract.certifies_rational_count(1.0,(0,1))
        self.assertFalse(contract.certifies_rational_count(1,None))


class RetainedState(unittest.TestCase):
    def test_candidate_manifest_has_full_i64_support_and_never_claims_approval(self):
        manifest=contract.candidate_manifest([0]*4352,'1')
        self.assertEqual(manifest['status'],'review_candidate_not_release_approved')
        self.assertEqual(manifest['radius'],38)
        self.assertEqual(contract.validate_candidate_manifest(manifest),manifest)
        # Shape/metadata validation cannot distinguish exact counts from noise.
        self.assertNotIn('privacy_guarantee_claimed',manifest)

    def test_raw_metadata_old_models_seeds_and_unknown_fields_are_rejected(self):
        manifest=contract.candidate_manifest([0]*4352,'1')
        for key in ('seed','raw_source_sha256','selected_ids','calibration_labels','checkpoint','exact_zero_mask','observed_max'):
            bad=copy.deepcopy(manifest);bad[key]='forbidden'
            with self.assertRaises(ValueError):contract.validate_candidate_manifest(bad)
        for key,value in (('status','private_approved'),('sampler','numpy_laplace'),('radius',25),('public_rows',True),('noisy_counts',[0]*4351)):
            bad=copy.deepcopy(manifest);bad[key]=value
            with self.assertRaises(ValueError):contract.validate_candidate_manifest(bad)
        bad=copy.deepcopy(manifest);bad['noisy_counts'][0]=2**63
        with self.assertRaises(ValueError):contract.validate_candidate_manifest(bad)

    def test_review_smoke_rejects_wrong_library_before_sampling(self):
        spec=importlib.util.spec_from_file_location('count_review',ROOT/'scripts/review_count_mechanism.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with patch.object(module.importlib.metadata,'version',return_value='0.15.0'):
            with self.assertRaises(ValueError):module.review()


if __name__=='__main__':unittest.main()
