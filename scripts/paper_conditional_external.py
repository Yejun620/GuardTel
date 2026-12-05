"""Acquire official public ToN-IoT-v2 and uniformly select an eight-field archive."""
import hashlib
import io
from pathlib import Path
import sys
import time
import urllib.request
from urllib.parse import urlsplit,urlunsplit
import zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_common import FLAGS,read,write,sha,now
OUT=ROOT/'runs/paper_conditional_2026-12-04'
DATA=ROOT/'data/raw/nf_ton_iot_v2'
SELECTED=ROOT/'data/processed/nf_ton_iot_v2/paper_100k_2026-12-04'
UUID='a4ad7080-ef9c-11ed-a964-b70596e96ad5'
API='https://api.rdm.uq.edu.au/datasets/'+UUID


def get(url):
    with urllib.request.urlopen(url,timeout=90) as response:
        import json
        return json.load(response)


class DigestReader(io.RawIOBase):
    def __init__(self,stream):self.stream=stream;self.digest=hashlib.sha256()
    def readable(self):return True
    def readinto(self,b):
        value=self.stream.read(len(b));self.digest.update(value);b[:len(value)]=value;return len(value)


def run():
    import numpy as np
    import pandas as pd
    from app.paper_stats import COLUMNS
    OUT.mkdir(parents=True,exist_ok=True);DATA.mkdir(parents=True,exist_ok=True)
    target=OUT/'external_ready.json'
    if target.exists():
        p=read(target)
        if sha(ROOT/p['archive']['path'])!=p['archive']['sha256']:raise ValueError('Prepared archive changed')
        return
    registration=OUT/'external_registration.json'
    if not registration.exists():write(registration,dict(dataset='NF-ToN-IoT-v2',source_uuid=UUID,
        source_page='https://rdm.uq.edu.au/files/'+UUID,expected_rows=16940496,selected_rows=100000,
        selection_seed=2026120402,columns=list(COLUMNS),script_sha256=sha(Path(__file__)),utc=now(),**FLAGS),exclusive=True)
    p=read(registration)
    if p['script_sha256']!=sha(Path(__file__)):raise ValueError('Acquisition script changed')
    metadata=get(API+'/file-details');download=get(API+'/download')
    if metadata.get('accessType')!='OPEN' or download.get('accessType')!='OPEN' or not download.get('canDownload'):
        raise PermissionError('Only the official publicly accessible dataset is allowed')
    if download.get('packagingStatus')!=0:raise RuntimeError('Official package not ready')
    address=urlsplit(download['url'])
    if address.scheme!='https' or address.hostname!='uq-rdm-datasets.s3.ap-southeast-2.amazonaws.com':
        raise ValueError('Unexpected official download origin')
    archive=DATA/'NF-ToN-IoT-v2.zip';began=time.monotonic()
    if not archive.exists():
        partial=archive.with_suffix('.zip.part')
        if partial.exists():raise FileExistsError('Partial download preserved; inspect before retry')
        with urllib.request.urlopen(download['url'],timeout=120) as response,partial.open('xb') as stream:
            total=int(response.headers.get('Content-Length','0'));count=0;last=0
            if total>2*2**30:raise ValueError('Unexpected archive size >2GiB')
            while True:
                block=response.read(2**20)
                if not block:break
                stream.write(block);count+=len(block)
                if count>2*2**30:raise ValueError('Unexpected archive size')
                if time.monotonic()-last>5:
                    write(OUT/'external_state.json',dict(status='downloading',bytes=count,total_bytes=total,utc=now()));last=time.monotonic()
        if total and count!=total:raise IOError('Truncated official archive')
        partial.replace(archive)
    source_rows=np.sort(np.random.default_rng(p['selection_seed']).choice(p['expected_rows'],p['selected_rows'],replace=False))
    selected=[];offset=0
    with zipfile.ZipFile(archive) as zipped:
        members=[n for n in zipped.namelist() if Path(n).name=='NF-ToN-IoT-v2.csv']
        if len(members)!=1:raise ValueError('Expected exactly one official CSV')
        member=members[0]
        if zipped.getinfo(member).file_size>20*2**30:raise ValueError('Unexpected expanded CSV size')
        with zipped.open(member) as raw:
            digest_reader=DigestReader(raw);buffer=io.BufferedReader(digest_reader)
            for chunk in pd.read_csv(buffer,usecols=list(COLUMNS),chunksize=150000):
                left=np.searchsorted(source_rows,offset);right=np.searchsorted(source_rows,offset+len(chunk))
                indices=source_rows[left:right]-offset
                if len(indices):selected.append(chunk.iloc[indices][list(COLUMNS)])
                offset+=len(chunk)
                write(OUT/'external_state.json',dict(status='selecting_uniform_rows',scanned_rows=offset,
                    expected_rows=p['expected_rows'],selected_rows=sum(len(x) for x in selected),utc=now()))
            raw_sha=digest_reader.digest.hexdigest()
    if offset!=p['expected_rows']:raise ValueError('Official row count differs from registered count')
    frame=pd.concat(selected,ignore_index=True);values=frame.to_numpy(dtype=float)
    if len(frame)!=p['selected_rows'] or not np.isfinite(values).all() or np.any(values<0) or np.any(values>=2**63) or np.any(values!=np.rint(values)):
        raise ValueError('Invalid eight-field archive; no silent clipping or coercion')
    SELECTED.mkdir(parents=True,exist_ok=True);path=SELECTED/'selected.csv'
    frame.astype('int64').to_csv(path,index=False);np.save(SELECTED/'source_rows.npy',source_rows)
    result=dict(status='completed',dataset='NF-ToN-IoT-v2',raw_rows=offset,raw_csv_sha256=raw_sha,
        raw_archive_sha256=sha(archive),raw_archive_bytes=archive.stat().st_size,csv_member=member,
        official_source='https://rdm.uq.edu.au/files/'+UUID,source_doi='10.48610/38a2d07',
        archive_origin=urlunsplit((address.scheme,address.netloc,address.path,'','')),
        license=metadata.get('datasetLicense',{}).get('title'),citation='Sarhan, Layeghy and Portmann (2022), Towards a Standard Feature Set for Network Intrusion Detection System Datasets, doi:10.1007/s11036-021-01843-0',
        archive=dict(path=str(path.relative_to(ROOT)),sha256=sha(path),rows=len(frame),columns=list(COLUMNS)),
        selection_seed=p['selection_seed'],source_rows_sha256=sha(SELECTED/'source_rows.npy'),
        external_generator_models_trained=False,seconds=time.monotonic()-began,utc=now(),**FLAGS)
    write(target,result,exclusive=True);write(OUT/'external_state.json',dict(status='completed',utc=now(),**FLAGS))


if __name__=='__main__':run()
