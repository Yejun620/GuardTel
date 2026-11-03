"""Download the official NF-UNSW-NB15-v2 release and prepare a uniform pilot sample."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request
from urllib.parse import urlsplit, urlunsplit
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
UUID = '8c6e2a00-ef9c-11ed-827d-e762de186848'
PAGE = f'https://rdm.uq.edu.au/files/{UUID}'
API = f'https://api.rdm.uq.edu.au/datasets/{UUID}'
SELECTED = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES',
            'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']

def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            sha.update(block)
    return sha.hexdigest()

def get_json(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'GuardTel academic dataset pilot'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample-rows', type=int, default=20000)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    assert args.sample_rows > 0
    raw = ROOT / 'data/raw/nf_unsw_nb15_v2'
    processed = ROOT / 'data/processed/nf_unsw_nb15_v2'
    raw.mkdir(parents=True, exist_ok=True)
    processed.mkdir(parents=True, exist_ok=True)
    archive = raw / 'NF-UNSW-NB15-v2.zip'
    csv_path = raw / 'NF-UNSW-NB15-v2.csv'
    manifest_path = raw / 'manifest.json'
    if not archive.exists():
        metadata, download = get_json(API + '/file-details'), get_json(API + '/download')
        if metadata.get('accessType') != 'OPEN' or download.get('accessType') != 'OPEN':
            raise RuntimeError('Dataset is not openly accessible; no restricted download will be attempted.')
        if download.get('packagingStatus') != 0:
            raise RuntimeError('Official archive is not ready.')
        parts = urlsplit(download['url'])
        if parts.scheme != 'https' or not parts.hostname.endswith('.amazonaws.com'):
            raise RuntimeError('Unexpected official download origin.')
        partial = archive.with_suffix('.zip.part')
        sha = hashlib.sha256()
        size = 0
        with urllib.request.urlopen(download['url'], timeout=90) as response, partial.open('wb') as out:
            expected = int(response.headers.get('Content-Length', '0'))
            if expected > 2 * 2**30:
                raise RuntimeError('Archive exceeds the pilot download limit of 2 GiB.')
            for block in iter(lambda: response.read(2**20), b''):
                size += len(block)
                if size > 2 * 2**30:
                    raise RuntimeError('Archive exceeds the pilot download limit.')
                sha.update(block)
                out.write(block)
            if expected and size != expected:
                raise RuntimeError(f'Incomplete archive: {size} of {expected} bytes.')
        partial.replace(archive)
        # Retain only data provenance; do not retain unrelated people/access-log metadata or signed URL tokens.
        manifest = {
            'dataset': metadata['name'], 'source_page': PAGE, 'source_uuid': UUID,
            'source_doi': '10.48610/ffbb0c1',
            'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
            'access_type': metadata['accessType'],
            'license': metadata.get('datasetLicense', {}).get('title'),
            'use_conditions': 'Academic research use with citation; commercial use requires author agreement.',
            'citation': 'Sarhan, Layeghy and Portmann (2022), Towards a Standard Feature Set for Network Intrusion Detection System Datasets, doi:10.1007/s11036-021-01843-0',
            'archive_origin': urlunsplit((parts.scheme, parts.netloc, parts.path, '', '')),
            'archive_bytes': size, 'archive_sha256': sha.hexdigest(),
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
        print(f'Downloaded official archive: {size:,} bytes', flush=True)
    else:
        manifest = json.loads(manifest_path.read_text())
        if digest(archive) != manifest['archive_sha256']:
            raise RuntimeError('Existing archive checksum mismatch.')

    if not csv_path.exists():
        with zipfile.ZipFile(archive) as zipped:
            candidates = [item for item in zipped.infolist()
                          if Path(item.filename).name.lower() == 'nf-unsw-nb15-v2.csv']
            if len(candidates) != 1:
                raise RuntimeError(f'Expected one named CSV, found {len(candidates)}; inspect the archive.')
            info = candidates[0]
            if info.file_size > 4 * 2**30:
                raise RuntimeError('CSV exceeds the pilot extraction limit.')
            partial = csv_path.with_suffix('.csv.part')
            with zipped.open(info) as source, partial.open('wb') as target:
                shutil.copyfileobj(source, target, length=2**20)
            partial.replace(csv_path)
            manifest['archive_csv_member'] = info.filename
    manifest.update(csv_bytes=csv_path.stat().st_size, csv_sha256=digest(csv_path))

    rng = np.random.default_rng(args.seed)
    pool, priorities = None, np.empty(0)
    row_count = 0
    missing, nonfinite, protocols, labels, attacks = Counter(), Counter(), Counter(), Counter(), Counter()
    uniques = {name: set() for name in SELECTED[:3]}
    ranges = {}
    columns, dtypes = None, None
    for chunk in pd.read_csv(csv_path, chunksize=100000):
        if columns is None:
            columns = list(chunk.columns)
            absent = set(SELECTED) - set(columns)
            if absent:
                raise RuntimeError(f'Required query fields missing: {sorted(absent)}')
            dtypes = {key: str(value) for key, value in chunk.dtypes.items()}
        missing.update({key: int(value) for key, value in chunk.isna().sum().items()})
        for name in SELECTED:
            values = pd.to_numeric(chunk[name], errors='coerce').to_numpy()
            nonfinite[name] += int((~np.isfinite(values)).sum())
            finite = values[np.isfinite(values)]
            if len(finite):
                previous = ranges.get(name, [float('inf'), -float('inf')])
                ranges[name] = [min(previous[0], float(finite.min())), max(previous[1], float(finite.max()))]
        for name in uniques:
            uniques[name].update(chunk[name].dropna().unique().tolist())
        protocols.update({str(k): int(v) for k, v in chunk['PROTOCOL'].value_counts().items()})
        for name, counter in (('Label', labels), ('Attack', attacks)):
            if name in chunk:
                counter.update({str(k): int(v) for k, v in chunk[name].value_counts().items()})
        keys = rng.random(len(chunk))
        count = min(args.sample_rows, len(chunk))
        chosen = np.argpartition(keys, count - 1)[:count]
        candidate = chunk.iloc[chosen].copy()
        candidate['_source_row'] = chosen + row_count
        pool = candidate if pool is None else pd.concat([pool, candidate], ignore_index=True)
        priorities = np.concatenate([priorities, keys[chosen]])
        keep = min(args.sample_rows, len(pool))
        selected = np.argpartition(priorities, keep - 1)[:keep]
        pool, priorities = pool.iloc[selected].reset_index(drop=True), priorities[selected]
        row_count += len(chunk)
    pool = pool.sort_values('_source_row').reset_index(drop=True)
    np.save(processed / 'pilot_source_rows.npy', pool.pop('_source_row').to_numpy())
    sample = processed / 'pilot_raw.csv'
    pool.to_csv(sample, index=False)
    pilot = processed / 'pilot_selected.csv'
    selected_frame = pool[SELECTED].copy()
    if selected_frame.isna().any().any() or not np.isfinite(selected_frame.to_numpy(dtype=float)).all():
        raise RuntimeError('Selected pilot fields contain missing/non-finite data; explicit cleaning is required.')
    for name in SELECTED:
        values = selected_frame[name].to_numpy(dtype=float)
        if (values < 0).any() or not (values == np.floor(values)).all():
            raise RuntimeError(f'Unexpected negative or fractional values in integer field {name}.')
        selected_frame[name] = selected_frame[name].astype('int64')
    selected_frame.to_csv(pilot, index=False)
    profile = {
        'dataset': manifest['dataset'], 'source_page': PAGE, 'rows': row_count,
        'column_count': len(columns), 'columns': columns, 'first_chunk_dtypes': dtypes,
        'missing_counts': dict(missing), 'selected_nonfinite_counts': dict(nonfinite),
        'selected_ranges': ranges, 'selected_unique_counts': {k: len(v) for k, v in uniques.items()},
        'protocol_counts': dict(protocols), 'label_counts': dict(labels), 'attack_counts': dict(attacks),
        'sample_rows': len(pool), 'sample_seed': args.seed,
        'sampling': 'Uniform bottom-k random priorities over all source rows; original row order restored.',
        'sample_sha256': digest(sample), 'selected_sha256': digest(pilot),
        'selected_columns': SELECTED, 'sample_duplicate_rows': int(pool.duplicated().sum()),
        'absolute_time_available': False,
        'time_note': 'V2 has flow durations, not a validated absolute event timestamp; no historical time-window claim.',
        'scope': 'Pilot dataset selection; not the full PrvTel paper dataset/scale reproduction.',
    }
    manifest['csv_rows'] = row_count
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    (processed / 'profile.json').write_text(json.dumps(profile, indent=2) + '\n')
    print(json.dumps({k: profile[k] for k in ('rows', 'column_count', 'sample_rows', 'selected_columns',
                                              'selected_unique_counts', 'selected_nonfinite_counts')}, indent=2))
    print('Training candidate:', pilot, flush=True)

if __name__ == '__main__':
    main()
