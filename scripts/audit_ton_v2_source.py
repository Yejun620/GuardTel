"""Bounded official metadata/ZIP-header audit; no data-record parsing or scoring."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import urllib.parse
import urllib.request
import zlib

UUID='a4ad7080-ef9c-11ed-a964-b70596e96ad5'
API='https://api.rdm.uq.edu.au/datasets/'+UUID
FIELDS=('L4_SRC_PORT','L4_DST_PORT','PROTOCOL','IN_BYTES','OUT_BYTES','IN_PKTS','OUT_PKTS','FLOW_DURATION_MILLISECONDS')
MAX_RANGE_BYTES=1024*1024


def request(url,headers=None):
    return urllib.request.urlopen(urllib.request.Request(url,headers={
        'User-Agent':'GuardTel bounded academic metadata audit',**(headers or {})}),timeout=45)


def public_json(url):
    with request(url) as response:
        raw=response.read(1024*1024+1)
    if len(raw)>1024*1024:raise ValueError('Oversized metadata response')
    return json.loads(raw)


class RemoteArchive:
    def __init__(self,url):
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme!='https' or not parsed.hostname or not parsed.hostname.endswith('.amazonaws.com'):
            raise ValueError('Official HTTPS archive delivery required')
        self.url=url  # Temporary signature stays in process memory only.
        self.unsigned_origin=urllib.parse.urlunsplit((parsed.scheme,parsed.netloc,parsed.path,'',''))
        self.bytes_read=0;self.total=None;self.etag=None
        self.fetch(0,0)

    def fetch(self,start,end):
        if start<0 or end<start or self.bytes_read+end-start+1>MAX_RANGE_BYTES:
            raise ValueError('Metadata range budget exceeded')
        with request(self.url,{'Range':f'bytes={start}-{end}'}) as response:
            match=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',response.headers.get('Content-Range',''))
            if response.status!=206 or not match or tuple(map(int,match.groups()[:2]))!=(start,end):
                raise ValueError('Server must honor exact ranges; refusing full archive response')
            total=int(match.group(3));etag=response.headers.get('ETag')
            if self.total is not None and (total!=self.total or etag!=self.etag):
                raise ValueError('Archive identity changed during metadata audit')
            self.total,self.etag=total,etag
            data=response.read(end-start+2)
        if len(data)!=end-start+1:raise ValueError('Unexpected ranged response length')
        self.bytes_read+=len(data)
        return data


def central_entries(raw):
    result=[];offset=0
    while offset<len(raw):
        if offset+46>len(raw):raise ValueError('Truncated central directory')
        values=struct.unpack_from('<4s6H3I5H2I',raw,offset)
        if values[0]!=b'PK\x01\x02':raise ValueError('Unexpected central-directory record')
        n,e,c=values[10:13]
        end=offset+46+n+e+c
        if end>len(raw):raise ValueError('Truncated central-directory fields')
        name=raw[offset+46:offset+46+n].decode('utf8' if values[3]&0x800 else 'cp437')
        if '..' in Path(name).parts or name.startswith('/') or values[13]!=0:
            raise ValueError('Unsafe/multidisk archive member')
        compressed,uncompressed,local=values[8],values[9],values[16]
        extra=raw[offset+46+n:offset+46+n+e];position=0;zip64=None
        while position+4<=len(extra):
            tag,size=struct.unpack_from('<HH',extra,position);position+=4
            if position+size>len(extra):raise ValueError('Truncated ZIP extra')
            if tag==1:zip64=extra[position:position+size]
            position+=size
        index=0
        expanded=[]
        for value in (uncompressed,compressed,local):
            if value==0xffffffff:
                if zip64 is None or index+8>len(zip64):raise ValueError('Missing ZIP64 size')
                value=struct.unpack_from('<Q',zip64,index)[0];index+=8
            expanded.append(value)
        uncompressed,compressed,local=expanded
        result.append(dict(name=name,flags=values[3],method=values[4],crc32=values[7],
            compressed_bytes=compressed,uncompressed_bytes=uncompressed,local_offset=local))
        offset=end
    return result


def directory(archive):
    start=max(0,archive.total-65557)
    tail=archive.fetch(start,archive.total-1);position=tail.rfind(b'PK\x05\x06')
    if position<0 or position+22>len(tail):raise ValueError('ZIP end record unavailable')
    end=struct.unpack_from('<4s4H2IH',tail,position)
    if end[1] or end[2] or end[3]!=end[4] or position+22+end[7]!=len(tail):
        raise ValueError('Unsupported ZIP end record')
    count,size,offset=end[4],end[5],end[6]
    if count==0xffff or size==0xffffffff or offset==0xffffffff:
        if position<20:raise ValueError('Missing ZIP64 locator')
        locator=struct.unpack_from('<4sIQI',tail,position-20)
        if locator[0]!=b'PK\x06\x07' or locator[1]!=0 or locator[3]!=1:raise ValueError('Unsupported ZIP64 locator')
        record=archive.fetch(locator[2],locator[2]+55)
        big=struct.unpack('<4sQ2H2I4Q',record)
        if big[0]!=b'PK\x06\x06' or big[4] or big[5] or big[6]!=big[7]:raise ValueError('Unsupported ZIP64 end record')
        count,size,offset=big[7],big[8],big[9]
    if not 0<count<=1000 or not 0<size<=512*1024 or offset+size>archive.total:
        raise ValueError('Central directory outside metadata limits')
    raw=tail[offset-start:offset-start+size] if offset>=start and offset+size<=archive.total else archive.fetch(offset,offset+size-1)
    entries=central_entries(raw)
    if len(entries)!=count:raise ValueError('Central directory entry count mismatch')
    return entries


def member_prefix(archive,entry,compressed_limit,output_limit):
    offset=entry['local_offset'];header=archive.fetch(offset,offset+29)
    local=struct.unpack('<4s5H3I2H',header)
    if local[0]!=b'PK\x03\x04' or entry['flags']&1 or local[3]!=entry['method']:
        raise ValueError('Invalid/encrypted member')
    n,e=local[9],local[10]
    if n+e>8192:raise ValueError('Oversized local member metadata')
    named=archive.fetch(offset+30,offset+30+n+e-1)
    name=named[:n].decode('utf8' if entry['flags']&0x800 else 'cp437')
    if name!=entry['name']:raise ValueError('Central/local member identity mismatch')
    begin=offset+30+n+e;size=min(entry['compressed_bytes'],compressed_limit)
    if size<=0:raise ValueError('Empty requested member')
    raw=archive.fetch(begin,begin+size-1)
    if entry['method']==8:decoded=zlib.decompressobj(-15).decompress(raw,output_limit)
    elif entry['method']==0:decoded=raw[:output_limit]
    else:raise ValueError('Unsupported ZIP compression for header audit')
    return decoded,size==entry['compressed_bytes'] and len(decoded)==entry['uncompressed_bytes']


def audit():
    metadata=public_json(API+'/file-details');download=public_json(API+'/download')
    if metadata.get('accessType')!='OPEN' or download.get('accessType')!='OPEN' or download.get('packagingStatus')!=0:
        raise ValueError('Official public source is not ready')
    archive=RemoteArchive(download['url']);entries=directory(archive)
    data=[e for e in entries if Path(e['name']).name.lower()=='nf-ton-iot-v2.csv']
    if len(data)!=1:raise ValueError('Unique expected V2 data member required')
    prefix,_=member_prefix(archive,data[0],16384,8192)
    if b'\n' not in prefix:raise ValueError('CSV header not complete within bounded prefix')
    header_bytes=prefix.split(b'\n',1)[0].rstrip(b'\r')
    columns=next(csv.reader([header_bytes.decode('utf-8-sig')]))
    if len(set(columns))!=len(columns):raise ValueError('Duplicate source columns')
    features=[e for e in entries if 'feature' in Path(e['name']).name.lower() and e['name'].lower().endswith('.csv')]
    feature_metadata=[];duration_description=None
    for feature in features:
        if feature['uncompressed_bytes']>65536 or feature['compressed_bytes']>65536:continue
        raw,complete=member_prefix(archive,feature,65536,65537)
        if not complete or zlib.crc32(raw)&0xffffffff!=feature['crc32']:raise ValueError('Feature metadata size/CRC mismatch')
        rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
        for row in rows:
            if any(value.strip()=='FLOW_DURATION_MILLISECONDS' for value in row):
                text=' '.join(value.strip() for value in row if value.strip()!='FLOW_DURATION_MILLISECONDS')
                duration_description=' '.join(text.split()[:16])
        feature_metadata.append(dict(name=feature['name'],sha256=hashlib.sha256(raw).hexdigest(),crc32_verified=True,rows_including_header=len(rows)))
    return dict(dataset=metadata.get('name'),source_uuid=UUID,source_page='https://rdm.uq.edu.au/files/'+UUID,
        api_endpoint=API,access_type='OPEN',license=metadata.get('datasetLicense',{}).get('title'),
        unsigned_archive_origin=archive.unsigned_origin,archive_bytes=archive.total,opaque_etag=archive.etag,
        archive_etag_is_sha256=False,full_archive_sha256=None,data_member=data[0],columns=columns,
        selected_fields=list(FIELDS),missing_selected_fields=sorted(set(FIELDS)-set(columns)),
        csv_header_sha256=hashlib.sha256(header_bytes).hexdigest(),feature_metadata=feature_metadata,
        duration_description_excerpt=duration_description,archive_range_bytes_read=archive.bytes_read,
        archive_range_budget_bytes=MAX_RANGE_BYTES,full_dataset_downloaded=False,actual_record_values_parsed=False,
        record_count_verified=False,model_fitting_or_query_scoring=False,signed_url_retained=False,
        status='official_header_verified_full_content_unacquired')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    if args.out.exists():raise FileExistsError('Preserve prior source audit')
    result=audit();args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({k:result[k] for k in ('dataset','archive_bytes','missing_selected_fields','archive_range_bytes_read','status','actual_record_values_parsed')},indent=2))
