"""Official NF-ToN-IoT-v2 acquisition/validation only, without model/query jobs."""
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path
import platform
import random
import secrets
import urllib.parse
import urllib.request
import zipfile
import zlib

from .count_privacy_contract import CAPS, ENCODING, INTEGER_TEXT, encode_record
from .query_spec import FIELDS

ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = ROOT/'configs/evaluation/ton_v2_ingest_v1/source_contract.json'
API = 'https://api.rdm.uq.edu.au/datasets/a4ad7080-ef9c-11ed-a964-b70596e96ad5'


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576),b''):
            h.update(block)
    return h.hexdigest()


def save_new(path, value):
    with Path(path).open('x') as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')
    Path(path).chmod(0o600)


def source_contract():
    contract = json.loads(CONTRACT_PATH.read_text())
    prior = ROOT/contract['prior_audit_path']
    if (sha256(prior) != contract['prior_audit_sha256'] or contract['encoding'] != ENCODING
            or contract['selected_fields'] != list(FIELDS)
            or contract['real_model_training_allowed'] is not False
            or contract['query_scoring_allowed'] is not False):
        raise ValueError('Source/encoding boundary differs from the public contract')
    return contract


def official_json(endpoint):
    with urllib.request.urlopen(urllib.request.Request(API+endpoint,
            headers={'User-Agent':'GuardTel academic source validation'}),timeout=60) as response:
        raw = response.read(1048577)
    if len(raw)>1048576:
        raise ValueError('Official metadata response exceeds limit')
    return json.loads(raw)


def unsigned_origin(url):
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme,parts.netloc,parts.path,'',''))


def download(run, contract, progress=print):
    """One exclusive full GET; failures preserve partial bytes, never reroll data."""
    run = Path(run)
    archive, receipt = run/'source.zip', run/'download.json'
    if archive.exists():
        saved = json.loads(receipt.read_text())
        if sha256(archive) != saved['archive_sha256']:
            raise ValueError('Preserved archive hash mismatch')
        return saved
    if run.exists():
        raise FileExistsError('Preserve prior/partial ingest directory; inspect before resuming')
    run.mkdir(parents=True)
    run.chmod(0o700)
    # Fixed before any source-record access. Selection seed is not a noise seed.
    save_new(run/'private_plan.json',dict(status='source_validation_not_scientific_execution',
        contract_sha256=sha256(CONTRACT_PATH),encoder_sha256=sha256(ROOT/'src/guardtel/count_privacy_contract.py'),
        selection_seed=secrets.randbits(256),selection_rows=contract['selected_rows'],
        python_version=platform.python_version(),created_at_utc=datetime.now(timezone.utc).isoformat()))
    try:
        metadata, delivery = official_json('/file-details'), official_json('/download')
        if (metadata.get('name') != contract['dataset'] or metadata.get('accessType') != 'OPEN'
                or delivery.get('accessType') != 'OPEN' or delivery.get('packagingStatus') != 0):
            raise ValueError('Official individual public V2 source not ready')
        url = delivery['url']
        prior = json.loads((ROOT/contract['prior_audit_path']).read_text())
        origin = prior['unsigned_archive_origin']
        if unsigned_origin(url) != origin or urllib.parse.urlsplit(url).scheme != 'https':
            raise ValueError('Official delivery origin changed')
        request = urllib.request.Request(url,headers={'User-Agent':'GuardTel academic source validation'})
        with urllib.request.urlopen(request,timeout=90) as response:
            if (response.status != 200 or unsigned_origin(response.geturl()) != origin
                    or int(response.headers.get('Content-Length','0')) != contract['expected_archive_bytes']
                    or response.headers.get('ETag') != contract['expected_etag']):
                raise ValueError('Full download identity differs from the header audit')
            size=0;digest=hashlib.sha256();threshold=32*1048576
            with (run/'source.zip.part').open('xb') as target:
                (run/'source.zip.part').chmod(0o600)
                for block in iter(lambda:response.read(1048576),b''):
                    size+=len(block)
                    if size>contract['expected_archive_bytes']:
                        raise ValueError('Archive exceeds pinned source size')
                    digest.update(block);target.write(block)
                    if size>=threshold:
                        progress(f'Downloaded {size:,} / {contract["expected_archive_bytes"]:,} bytes')
                        threshold+=32*1048576
            if size != contract['expected_archive_bytes']:
                raise ValueError('Incomplete official archive')
        result=dict(dataset=contract['dataset'],source_uuid=contract['source_uuid'],
            access_type='OPEN',license=metadata.get('datasetLicense',{}).get('title'),
            unsigned_archive_origin=origin,archive_bytes=size,archive_sha256=digest.hexdigest(),
            opaque_etag=contract['expected_etag'],signed_url_retained=False,
            acquired_at_utc=datetime.now(timezone.utc).isoformat(),
            downloader_sha256=sha256(Path(__file__)),publisher_full_sha256_provided=False)
        (run/'source.zip.part').rename(archive)
        save_new(receipt,result)
        return result
    except Exception as error:
        # Never print a signed URL or raw traffic through an HTTP traceback.
        raise RuntimeError('Acquisition failed; preserve local partial state ('+type(error).__name__+')') from None


class HashingReader(io.RawIOBase):
    """Hash exact uncompressed bytes below UTF-8/newline/CSV decoding."""
    def __init__(self,source):
        super().__init__()
        self.source=source;self.sha=hashlib.sha256();self.md5=hashlib.md5(usedforsecurity=False)
        self.sha1=hashlib.sha1(usedforsecurity=False)
        self.crc=0;self.bytes=0

    def readable(self):
        return True

    def readinto(self,buffer):
        data=self.source.read(len(buffer))
        self.sha.update(data);self.md5.update(data);self.sha1.update(data)
        self.crc=zlib.crc32(data,self.crc);self.bytes+=len(data)
        buffer[:len(data)]=data
        return len(data)

    def identity(self):
        return dict(bytes=self.bytes,sha256=self.sha.hexdigest(),md5=self.md5.hexdigest(),
                    sha1=self.sha1.hexdigest(),crc32=self.crc&0xffffffff)


class NumericProfile:
    """Exact selected-field diagnostics for ignored researcher-private output."""
    def __init__(self,cap):
        self.cap=cap
        self.counts=dict(missing=0,malformed=0,nonfinite=0,negative=0,fractional=0,
                         above_public_cap=0,above_raw_i64=0)
        self.minimum=None;self.maximum=None

    def observe(self,text):
        value=text.strip()
        if not value:
            self.counts['missing']+=1;return True
        if len(text)>128 or not text.isascii():
            self.counts['malformed']+=1;return True
        if value.lower() in ('nan','+nan','-nan','inf','+inf','-inf','infinity','+infinity','-infinity'):
            self.counts['nonfinite']+=1;return True
        if value.isdecimal():
            number=int(value)
        else:
            if not INTEGER_TEXT.fullmatch(value):
                self.counts['malformed']+=1;return True
            try:
                number=Decimal(value)
                if not number.is_finite():
                    self.counts['nonfinite']+=1;return True
            except InvalidOperation:
                self.counts['malformed']+=1;return True
        if self.minimum is None or number<self.minimum:self.minimum=number
        if self.maximum is None or number>self.maximum:self.maximum=number
        changed=False
        if number<0:self.counts['negative']+=1;changed=True
        if type(number) is not int and number!=number.to_integral_value():
            self.counts['fractional']+=1;changed=True
        if number>self.cap:self.counts['above_public_cap']+=1;changed=True
        if number>2**63-1:self.counts['above_raw_i64']+=1
        return changed

    def result(self):
        return dict(self.counts,minimum=str(self.minimum) if self.minimum is not None else None,
                    maximum=str(self.maximum) if self.maximum is not None else None)


def stream_csv(zipped,info,contract,*,profiles=None,targets=None,raw_writer=None,encoded_writer=None,progress=lambda _:None):
    indices=[contract['expected_header'].index(name) for name in FIELDS]
    selected=0;target_iter=iter(targets or ());target=next(target_iter,None)
    changed_rows=0;rows=0
    with zipped.open(info) as source:
        hashed=HashingReader(source)
        with io.TextIOWrapper(io.BufferedReader(hashed,buffer_size=1048576),encoding='utf-8-sig',newline='') as text:
            reader=csv.reader(text,strict=True)
            header=next(reader,None)
            if header!=contract['expected_header']:
                raise ValueError('CSV header differs from the bound V2 schema')
            for position,values in enumerate(reader):
                if len(values)!=len(header):
                    raise ValueError('CSV width mismatch; do not silently drop or shift records')
                if profiles is not None:
                    changed=False
                    for name,index in zip(FIELDS,indices):
                        changed=profiles[name].observe(values[index]) or changed
                    changed_rows+=changed
                if position==target:
                    raw={name:values[index] for name,index in zip(FIELDS,indices)}
                    raw_writer.writerow([raw[name] for name in FIELDS])
                    encoded_writer.writerow(encode_record(raw))
                    selected+=1;target=next(target_iter,None)
                rows+=1
                if rows%2000000==0:progress(f'Streamed {rows:,} source rows')
        identity=hashed.identity()
    if target is not None:
        raise ValueError('Declared selection position absent from source')
    if identity['bytes']!=info.file_size or identity['crc32']!=info.CRC:
        raise ValueError('Uncompressed member size or CRC mismatch')
    if rows!=contract['expected_source_rows']:
        raise ValueError('Source row count differs from the declared publisher count')
    return dict(rows=rows,selected_rows=selected,rows_changed_by_encoding=changed_rows,**identity)


def source_members(zipped,contract):
    entries=zipped.infolist()
    names=[i.filename for i in entries]
    if len(names)!=len(set(names)) or len(entries)>100:
        raise ValueError('Duplicate or oversized archive directory')
    other_size=0;data=None
    for info in entries:
        if info.flag_bits&1 or info.filename.startswith('/') or '..' in Path(info.filename).parts:
            raise ValueError('Unsafe or encrypted source member')
        if info.filename==contract['expected_member']:
            data=info
            if info.file_size!=contract['expected_member_bytes'] or info.CRC!=contract['expected_member_crc32']:
                raise ValueError('V2 data member differs from the earlier audit')
        else:
            other_size+=info.file_size
            if info.file_size>4*1048576 or other_size>16*1048576:
                raise ValueError('Unexpected large secondary source member')
    if data is None:raise ValueError('Bound individual V2 CSV member missing')
    return data,entries


def verify_sidecars(zipped,entries,data_identity):
    identities={};checksum_files={}
    for info in entries:
        if info.is_dir():continue
        if info.filename==data_identity['name']:
            identities[info.filename]=data_identity;continue
        with zipped.open(info) as source:
            hashed=HashingReader(source)
            while hashed.read(1048576):pass
            identity=hashed.identity()
        if identity['bytes']!=info.file_size or identity['crc32']!=info.CRC:
            raise ValueError('Secondary source member size/CRC mismatch')
        identities[info.filename]=dict(name=info.filename,**identity)
        name=Path(info.filename).name.lower()
        if name.endswith(('.md5','.sha1','.sha256')) or 'checksum' in name or name.startswith(('manifest-','tagmanifest-')):
            checksum_files[info.filename]=zipped.read(info).decode('utf-8-sig')
    verified=[]
    for name,text in checksum_files.items():
        for line in text.splitlines():
            if not line.strip():continue
            parts=line.split(maxsplit=1)
            if len(parts)!=2 or len(parts[0]) not in (32,40,64):
                raise ValueError('Unrecognized publisher checksum sidecar; manual review required')
            expected,filename=parts[0].lower(),parts[1].lstrip('*')
            matches=[key for key in identities if key==filename or key.endswith('/'+filename)]
            if len(matches)!=1:raise ValueError('Ambiguous publisher checksum target')
            kind={32:'md5',40:'sha1',64:'sha256'}[len(expected)]
            if identities[matches[0]][kind]!=expected:raise ValueError('Publisher checksum mismatch')
            verified.append(dict(sidecar=name,member=matches[0],algorithm=kind))
    return list(identities.values()),verified


def selection_positions(source_rows,selected_rows,seed):
    if not (type(source_rows) is int and type(selected_rows) is int and type(seed) is int
            and 0<selected_rows<=source_rows):
        raise ValueError('Fixed positive sample size and declared integer seed required')
    return sorted(random.Random(seed).sample(range(source_rows),selected_rows))


def validate(run,contract,progress=print):
    run=Path(run);out=run/'validation'
    if out.exists():raise FileExistsError('Preserve the previous validation attempt')
    plan=json.loads((run/'private_plan.json').read_text())
    receipt=json.loads((run/'download.json').read_text())
    archive=run/'source.zip'
    if (plan['contract_sha256']!=sha256(CONTRACT_PATH)
            or plan['encoder_sha256']!=sha256(ROOT/'src/guardtel/count_privacy_contract.py')
            or sha256(archive)!=receipt['archive_sha256']):
        raise ValueError('Input or fixed encoding identity changed before validation')
    out.mkdir();out.chmod(0o700)
    save_new(out/'started.json',dict(validator_sha256=sha256(Path(__file__)),
        source_contract_sha256=sha256(CONTRACT_PATH),status='source_validation_only',
        started_at_utc=datetime.now(timezone.utc).isoformat()))
    try:
        profiles={name:NumericProfile(cap) for name,cap in zip(FIELDS,CAPS)}
        with zipfile.ZipFile(archive) as zipped:
            data,entries=source_members(zipped,contract)
            progress('Pass 1: full member integrity, CSV schema and selected numeric fields')
            scanned=stream_csv(zipped,data,contract,profiles=profiles,progress=progress)
            members,publisher_checksums=verify_sidecars(zipped,entries,dict(name=data.filename,**scanned))
            positions=selection_positions(scanned['rows'],contract['selected_rows'],plan['selection_seed'])
            save_new(out/'selected_source_positions.json',dict(indexing='zero_based_data_records_excluding_header',positions=positions))
            progress('Pass 2: fixed positions only; write raw eight fields and public encoded cohort')
            raw_path,encoded_path=out/'selected_raw.csv.part',out/'selected_encoded.csv.part'
            with raw_path.open('x',newline='') as raw,encoded_path.open('x',newline='') as encoded:
                raw_path.chmod(0o600);encoded_path.chmod(0o600)
                rw,ew=csv.writer(raw,lineterminator='\n'),csv.writer(encoded,lineterminator='\n')
                rw.writerow(FIELDS);ew.writerow(FIELDS)
                selected=stream_csv(zipped,data,contract,targets=positions,raw_writer=rw,encoded_writer=ew,progress=progress)
            if selected['sha256']!=scanned['sha256'] or selected['selected_rows']!=contract['selected_rows']:
                raise ValueError('Cohort selection or repeated member identity mismatch')
        if sha256(archive)!=receipt['archive_sha256']:
            raise ValueError('Archive changed during validation')
        raw_path.rename(out/'selected_raw.csv');encoded_path.rename(out/'selected_encoded.csv')
        profile=dict(rows=scanned['rows'],rows_changed_by_fixed_encoding=scanned['rows_changed_by_encoding'],
            fields={name:p.result() for name,p in profiles.items()},scope='nonprivate_researcher_diagnostics_not_serving_state')
        save_new(out/'numeric_profile.json',profile)
        result=dict(status='source_validated_cohort_prepared_no_training_or_scoring',dataset=contract['dataset'],
            source_uuid=contract['source_uuid'],source_rows=scanned['rows'],selected_rows=selected['selected_rows'],
            archive_sha256=receipt['archive_sha256'],archive_bytes=receipt['archive_bytes'],
            data_member=data.filename,data_sha256=scanned['sha256'],data_bytes=scanned['bytes'],data_crc32=scanned['crc32'],
            all_member_crc_verified=True,members=members,publisher_checksum_verifications=publisher_checksums,
            full_header_verified=True,selected_numeric_fields_checked=list(FIELDS),
            selected_numeric_nonnegative_integer_schema=all(not sum(p.counts[k] for k in ('missing','malformed','nonfinite','negative','fractional','above_raw_i64')) for p in profiles.values()),
            protocol_port_domains_valid=all(profiles[name].counts['above_public_cap']==0 for name in FIELDS[:3]),
            nonselected_fields_value_validation=False,encoding=ENCODING,encoding_caps=list(CAPS),
            selected_raw_sha256=sha256(out/'selected_raw.csv'),selected_encoded_sha256=sha256(out/'selected_encoded.csv'),
            selected_positions_sha256=sha256(out/'selected_source_positions.json'),
            model_training=False,query_scoring=False,dp_release_constructed=False,prior_evaluations_reopened=False,
            source_contract_sha256=sha256(CONTRACT_PATH),validator_sha256=sha256(Path(__file__)),
            encoder_sha256=plan['encoder_sha256'],completed_at_utc=datetime.now(timezone.utc).isoformat())
        save_new(out/'completion.json',result)
        return result
    except Exception as error:
        save_new(out/'failure.json',dict(status='source_validation_failed_outputs_preserved',error_type=type(error).__name__))
        raise RuntimeError('Validation failed; preserve ignored attempt ('+type(error).__name__+')') from None


def public_completion(result):
    """Research provenance only, not a manifest for a private serving release."""
    keys=('status','dataset','source_uuid','source_rows','selected_rows','archive_sha256','archive_bytes',
          'data_member','data_sha256','data_bytes','data_crc32','all_member_crc_verified',
          'publisher_checksum_verifications','full_header_verified','selected_numeric_fields_checked',
          'selected_numeric_nonnegative_integer_schema','protocol_port_domains_valid','nonselected_fields_value_validation','encoding','encoding_caps',
          'model_training','query_scoring','dp_release_constructed','prior_evaluations_reopened',
          'source_contract_sha256','validator_sha256','encoder_sha256')
    return dict({k:result[k] for k in keys},
        public_source_identity_only=True,selected_ids_seed_hashes_and_numeric_diagnostics_exported=False,
        publisher_full_sha256_attestation=False,serving_release_manifest=False)
