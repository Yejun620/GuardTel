"""Public arithmetic and invented-record checks; no DP release or dataset reads."""
import copy
from fractions import Fraction
import importlib.util
import io
import itertools
import json
import math
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import privacy_feasibility as privacy


def source_module():
    spec=importlib.util.spec_from_file_location('bounded_source',ROOT/'scripts/audit_ton_v2_source.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


class PrivacyPlanning(unittest.TestCase):
    def test_ledger_rejects_negative_missing_and_overspent_budget(self):
        for total,parts in ((2,{}),(2,dict(gen=2,summary=1)),(2,dict(gen=-1,summary=3)),(0,dict(gen=1))):
            with self.assertRaises(ValueError):privacy.validate_ledger(total,parts)
        self.assertFalse(privacy.validate_ledger(2,dict(gen=1,summary=1))['implementation_certified'])

    def test_replace_one_vector_bounds_are_tight_on_fabricated_records(self):
        universe=[dict(cell=c,bytes=b,duration=d) for c,b,d in itertools.product(range(2),(0,4),(0,8))]
        maxima=[Fraction(0)]*3;combined=Fraction(0)
        for first,second,replacement in itertools.product(universe,repeat=3):
            a=privacy.invented_vectors([first,second],2,4,8)
            b=privacy.invented_vectors([replacement,second],2,4,8)
            differences=[sum(abs(x-y) for x,y in zip(p,q)) for p,q in zip(a,b)]
            maxima=[max(x,y) for x,y in zip(maxima,differences)];combined=max(combined,sum(differences))
        self.assertEqual(maxima,[2,2,2]);self.assertEqual(combined,6)

    def test_recordwise_clipping_preserves_count_and_never_drops_rows(self):
        vectors=privacy.invented_vectors([dict(cell=0,bytes=-1,duration=100)],2,4,8)
        self.assertEqual(sum(vectors[0]),1);self.assertEqual(sum(vectors[1]),0);self.assertEqual(sum(vectors[2]),1)
        with self.assertRaises(ValueError):privacy.invented_vectors([dict(cell=3,bytes=1,duration=2)],2,4,8)

    def test_union_bound_is_simultaneous_not_a_per_cell_or_dp_delta_claim(self):
        e=privacy.evidence_envelopes(4352,dict(counts=.5,normalized_byte_sums=.25,normalized_duration_sums=.25),.05)
        self.assertAlmostEqual(e['counts']['simultaneous_radius'],4*math.log(3*4352/.05))
        self.assertAlmostEqual(e['normalized_duration_sums']['simultaneous_radius'],2*e['counts']['simultaneous_radius'])
        self.assertAlmostEqual(sum(x['confidence_failure_probability'] for x in e.values()),.05)

    def test_mean_denominator_and_support_requirements(self):
        self.assertIsNone(privacy.mean_ratio_bound(10,.01,20,40)['relative_bound'])
        need=privacy.support_requirement(.1,20,40)
        self.assertLessEqual(privacy.mean_ratio_bound(need,.1,20,40)['relative_bound'],.5)
        self.assertGreater(privacy.mean_ratio_bound(need-1,.1,20,40)['relative_bound'],.5)
        self.assertIsNone(privacy.mean_ratio_bound(100,0,20,40)['relative_bound'])

    def test_veto_pass_is_not_a_certificate_for_all_feasible_truths(self):
        from guardtel.retained_evidence import contradicts
        interval=dict(lower=0,upper=100,truth_defined=None)
        self.assertFalse(contradicts(50,interval))
        self.assertFalse(privacy.interval_certifies(50,0,100,truth_defined_guaranteed=True))
        self.assertFalse(privacy.interval_certifies(100,100,101,truth_defined_guaranteed=False))
        self.assertTrue(privacy.interval_certifies(100,100,101,truth_defined_guaranteed=True))

    def test_certificate_covers_endpoints_and_interior_with_stabilized_floor(self):
        for low,high in ((0,.4),(.1,.9),(0,10),(1,3),(100,300),(100,301)):
            for estimate in (0,.2,.5,1,2,50,100,150,200):
                if privacy.interval_certifies(estimate,low,high,truth_defined_guaranteed=True):
                    for i in range(101):
                        truth=low+(high-low)*i/100
                        self.assertLessEqual(abs(estimate-truth)/max(truth,1),.5+1e-12)

    def test_plan_is_analytic_only_and_charges_shared_counts_once(self):
        plan=json.loads((ROOT/'configs/evaluation/private_transfer_feasibility_v1/plan.json').read_text())
        before=copy.deepcopy(plan);result=privacy.analyze(plan)
        self.assertEqual(plan,before);self.assertFalse(result['actual_record_values_read'])
        self.assertEqual(result['axes']['generator_only_full_budget']['fixed_public_star_joint_count_laplace_scale'],7)
        self.assertEqual(result['axes']['hybrid_separate_measurements']['fixed_public_star_joint_count_laplace_scale'],14)
        self.assertEqual(result['axes']['shared_release_postprocessing_diagnostic']['other_six_joint_count_laplace_scale'],24)
        scenario=next(x for x in result['axes']['hybrid_separate_measurements']['single_cell_mean_scenarios'] if x['normalized_mean']==.01)
        self.assertFalse(scenario['fits_public_N'])
        bad=copy.deepcopy(plan);bad['real_data_access_allowed']=True
        with self.assertRaises(ValueError):privacy.analyze(bad)
        bad=copy.deepcopy(plan);bad['axes']['evidence_only_full_budget']['evidence_allocations']['counts']=2
        with self.assertRaises(ValueError):privacy.analyze(bad)


class ArchiveHeaderPlanning(unittest.TestCase):
    def test_bounded_zip_directory_header_and_feature_metadata(self):
        m=source_module();buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('data/NF-ToN-IoT-v2.csv',','.join(m.FIELDS)+'\n'+','.join(['1']*len(m.FIELDS))+'\n')
            archive.writestr('data/NetFlow_v2_Features.csv','Field,Description\nFLOW_DURATION_MILLISECONDS,Flow duration in milliseconds\n')
        raw=buffer.getvalue()
        class FakeArchive:
            total=len(raw);bytes_read=0
            def fetch(self,start,end):
                self.bytes_read+=end-start+1
                return raw[start:end+1]
        fake=FakeArchive();entries=m.directory(fake)
        self.assertEqual(len(entries),2)
        data=next(x for x in entries if x['name'].endswith('NF-ToN-IoT-v2.csv'))
        prefix,complete=m.member_prefix(fake,data,16384,8192)
        self.assertEqual(prefix.splitlines()[0].decode(),','.join(m.FIELDS))
        self.assertTrue(complete);self.assertLess(fake.bytes_read,m.MAX_RANGE_BYTES)
        fake.unsigned_origin='https://bucket.amazonaws.com/archive.zip';fake.etag='opaque-not-sha256'
        with patch.object(m,'RemoteArchive',return_value=fake),patch.object(m,'public_json',side_effect=[
                dict(name='NF-ToN-IoT-v2',accessType='OPEN',datasetLicense=dict(title='invented')),
                dict(url='https://bucket.amazonaws.com/archive.zip?temporary=secret',accessType='OPEN',packagingStatus=0)]):
            result=m.audit()
        self.assertEqual(result['missing_selected_fields'],[])
        self.assertIn('milliseconds',result['duration_description_excerpt'])
        self.assertFalse(result['actual_record_values_parsed'])
        self.assertNotIn('temporary=secret',json.dumps(result))

    def test_zip64_sizes_and_unsafe_or_truncated_names(self):
        m=source_module();name=b'data.csv'
        extra=struct.pack('<HH3Q',1,24,2**32+7,123,456)
        record=struct.pack('<4s6H3I5H2I',b'PK\x01\x02',45,45,0,8,0,0,0,0xffffffff,0xffffffff,len(name),len(extra),0,0,0,0,0xffffffff)+name+extra
        item=m.central_entries(record)[0]
        self.assertEqual(item['uncompressed_bytes'],2**32+7);self.assertEqual(item['local_offset'],456)
        with self.assertRaises(ValueError):m.central_entries(record[:-1])
        unsafe=b'../a.csv'
        record=struct.pack('<4s6H3I5H2I',b'PK\x01\x02',20,20,0,0,0,0,0,1,1,len(unsafe),0,0,0,0,0,0)+unsafe
        with self.assertRaises(ValueError):m.central_entries(record)

    def test_server_ignoring_ranges_is_rejected_before_body_read(self):
        m=source_module()
        class Response:
            status=200;headers={}
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):raise AssertionError('Must not download full response')
        with patch.object(m,'request',return_value=Response()):
            with self.assertRaises(ValueError):m.RemoteArchive('https://bucket.amazonaws.com/object.zip?temporary=not-retained')

    def test_nonofficial_delivery_and_range_budget_are_rejected(self):
        m=source_module()
        with self.assertRaises(ValueError):m.RemoteArchive('http://example.com/data.zip')
        remote=m.RemoteArchive.__new__(m.RemoteArchive);remote.bytes_read=m.MAX_RANGE_BYTES
        with self.assertRaises(ValueError):remote.fetch(0,0)


if __name__=='__main__':unittest.main()
