"""Fabricated ZIP/CSV source checks only; no real data/network/model access."""
import copy
import csv
import hashlib
import io
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import ton_v2_ingest as ingest


def fixture(directory,*,row_count=6,bad_width=False,bad_checksum=False):
    contract=ingest.source_contract()
    contract=copy.deepcopy(contract)
    rows=[]
    for i in range(row_count):
        values=['not_selected']*len(contract['expected_header'])
        for name in ingest.FIELDS:values[contract['expected_header'].index(name)]=str(i)
        rows.append(values)
    if row_count>2:
        rows[2][contract['expected_header'].index('FLOW_DURATION_MILLISECONDS')]='1.5'
        rows[2][contract['expected_header'].index('IN_PKTS')]='NaN'
    if bad_width:rows[-1].pop()
    text=io.StringIO(newline='');writer=csv.writer(text,lineterminator='\n')
    writer.writerow(contract['expected_header']);writer.writerows(rows)
    raw=text.getvalue().encode()
    archive=directory/'source.zip'
    prefix='invented/data/';member=prefix+'NF-ToN-IoT-v2.csv'
    expected='0'*40 if bad_checksum else hashlib.sha1(raw,usedforsecurity=False).hexdigest()
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr(member,raw)
        z.writestr('invented/manifest-sha1.txt',expected+' data/NF-ToN-IoT-v2.csv\n')
    with zipfile.ZipFile(archive) as z:info=z.getinfo(member)
    contract.update(expected_member=member,expected_member_bytes=len(raw),expected_member_crc32=info.CRC,
                    expected_source_rows=row_count,selected_rows=min(3,row_count))
    ingest.save_new(directory/'private_plan.json',dict(contract_sha256=ingest.sha256(ingest.CONTRACT_PATH),
        encoder_sha256=ingest.sha256(ROOT/'src/guardtel/count_privacy_contract.py'),selection_seed=987654321))
    ingest.save_new(directory/'download.json',dict(archive_sha256=ingest.sha256(archive),archive_bytes=archive.stat().st_size))
    return contract,raw


class StreamAndProfiles(unittest.TestCase):
    def test_byte_hashes_below_csv_decoding(self):
        raw=b'\xef\xbb\xbfA,B\r\n1,2\r\n'
        reader=ingest.HashingReader(io.BytesIO(raw))
        with io.TextIOWrapper(io.BufferedReader(reader),encoding='utf-8-sig',newline='') as text:
            self.assertEqual(list(csv.reader(text)),[['A','B'],['1','2']])
        result=reader.identity()
        self.assertEqual(result['sha256'],hashlib.sha256(raw).hexdigest())
        self.assertEqual(result['bytes'],len(raw))

    def test_numeric_diagnostics_do_not_tune_mapping(self):
        p=ingest.NumericProfile(10)
        for text in ('','NaN','oops','-1','1.5','11','1e100','1e-100000','5'):
            p.observe(text)
        result=p.result()
        for name in ('missing','nonfinite','malformed','negative','fractional','above_public_cap'):
            self.assertGreater(result[name],0)
        self.assertEqual(ingest.encode_record({'IN_BYTES':'1e100'})[3],1048575)

    def test_selection_is_position_only_unique_repeatable_and_sorted(self):
        a=ingest.selection_positions(100,20,5)
        self.assertEqual(a,sorted(set(a)));self.assertEqual(len(a),20)
        self.assertEqual(a,ingest.selection_positions(100,20,5))
        self.assertTrue(all(0<=i<100 for i in a))
        with self.assertRaises(ValueError):ingest.selection_positions(10,20,5)


class IngestLifecycle(unittest.TestCase):
    def test_public_report_rechecks_cohort_binding_without_exporting_private_plan(self):
        spec=importlib.util.spec_from_file_location('ton_report',ROOT/'scripts/report_ton_v2_ingest.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp);contract,_=fixture(run)
            ingest.validate(run,contract,progress=lambda _:None)
            result=module.report(run)
            self.assertTrue(result['cohort_mapping_and_position_binding_verified'])
            self.assertNotIn('987654321',json.dumps(result))
            self.assertNotIn('selected_positions_sha256',result)
            with (run/'validation/selected_encoded.csv').open('a') as stream:stream.write('changed')
            with self.assertRaises(ValueError):module.report(run)

    def test_full_validation_checksum_fixed_selection_and_private_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp);contract,raw=fixture(run)
            result=ingest.validate(run,contract,progress=lambda _:None)
            self.assertEqual(result['source_rows'],6);self.assertEqual(result['selected_rows'],3)
            self.assertEqual(result['data_sha256'],hashlib.sha256(raw).hexdigest())
            self.assertTrue(result['all_member_crc_verified'])
            self.assertEqual(result['publisher_checksum_verifications'][0]['algorithm'],'sha1')
            self.assertFalse(result['selected_numeric_nonnegative_integer_schema'])
            with (run/'validation/selected_encoded.csv').open() as stream:
                values=list(csv.reader(stream))
            self.assertEqual(values[0],list(ingest.FIELDS));self.assertEqual(len(values),4)
            exported=ingest.public_completion(result)
            for key in ('selected_raw_sha256','selected_encoded_sha256','selected_positions_sha256','members','selection_seed'):
                self.assertNotIn(key,exported)
            self.assertFalse(exported['selected_ids_seed_hashes_and_numeric_diagnostics_exported'])
            self.assertFalse(exported['model_training']);self.assertFalse(exported['query_scoring'])
            old=(run/'validation/completion.json').read_bytes()
            with self.assertRaises(FileExistsError):ingest.validate(run,contract,progress=lambda _:None)
            self.assertEqual((run/'validation/completion.json').read_bytes(),old)

    def test_wrong_count_width_and_publisher_checksum_fail_without_cohort_admission(self):
        for mode in ('count','width','checksum'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as tmp:
                run=Path(tmp);contract,_=fixture(run,bad_width=mode=='width',bad_checksum=mode=='checksum')
                if mode=='count':contract['expected_source_rows']+=1
                with self.assertRaises(RuntimeError):ingest.validate(run,contract,progress=lambda _:None)
                self.assertTrue((run/'validation/failure.json').exists())
                self.assertFalse((run/'validation/completion.json').exists())
                self.assertFalse((run/'validation/selected_encoded.csv').exists())

    def test_input_tampering_refuses_before_new_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp);contract,_=fixture(run)
            with (run/'source.zip').open('ab') as f:f.write(b'tampered')
            with self.assertRaises(ValueError):ingest.validate(run,contract,progress=lambda _:None)
            self.assertFalse((run/'validation').exists())

    def test_duplicate_and_unsafe_member_names_are_rejected(self):
        contract=ingest.source_contract()
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:z.writestr('../escape','invented')
        with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as z:
            with self.assertRaises(ValueError):ingest.source_members(z,contract)


class DownloadBoundary(unittest.TestCase):
    def test_mocked_download_omits_signature_and_preserves_existing_identity(self):
        contract=copy.deepcopy(ingest.source_contract())
        contract['expected_archive_bytes']=7;contract['expected_etag']='invented'
        origin=json.loads((ROOT/contract['prior_audit_path']).read_text())['unsigned_archive_origin']
        class Response(io.BytesIO):
            status=200;headers={'Content-Length':'7','ETag':'invented'}
            def geturl(self):return origin+'?X-Amz-Signature=secret'
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)/'fresh'
            with patch.object(ingest,'official_json',side_effect=[dict(name=contract['dataset'],accessType='OPEN'),
                    dict(accessType='OPEN',packagingStatus=0,url=origin+'?X-Amz-Signature=secret')]), \
                    patch.object(ingest.urllib.request,'urlopen',return_value=Response(b'archive')):
                result=ingest.download(run,contract,progress=lambda _:None)
            self.assertNotIn('secret',json.dumps(result))
            self.assertEqual(ingest.download(run,contract)['archive_sha256'],result['archive_sha256'])
            with (run/'source.zip').open('ab') as f:f.write(b'changed')
            with self.assertRaises(ValueError):ingest.download(run,contract)

    def test_wrong_delivery_keeps_fixed_private_plan_and_never_follows_unknown_url(self):
        contract=ingest.source_contract()
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)/'fresh'
            with patch.object(ingest,'official_json',side_effect=[dict(name=contract['dataset'],accessType='OPEN'),
                    dict(accessType='OPEN',packagingStatus=0,url='https://example.com/?secret=hidden')]), \
                    patch.object(ingest.urllib.request,'urlopen',side_effect=AssertionError('Unknown origin opened')):
                with self.assertRaises(RuntimeError):ingest.download(run,contract)
            self.assertTrue((run/'private_plan.json').exists())
            with self.assertRaises(FileExistsError):ingest.download(run,contract)


if __name__=='__main__':unittest.main()
