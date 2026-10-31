"""Contracts for native-core reference jobs, separate from the v1/v2 variants."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MECHANISM='native_prvtel_privbayes_reviewed_v1'
REQUIRED_CHECKS=('budget_composition','fresh_mechanism_rng','domains_accounted',
 'metadata_accounted','binning_accounted','original_schema_preserved',
 'no_unaccounted_raw_state','no_raw_oracle_release_selection')


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def native_input(gate_path,job,root=ROOT):
    """Return (CSV, manifest) only for a prepared, integrity-checked native input.

    These are engineering prerequisites, not independent mathematical DP
    certification. A variant manifest cannot be substituted for a native one.
    """
    gate=Path(gate_path).resolve()
    if not gate.is_file():raise ValueError('native preprocessing manifest is not prepared')
    d=json.loads(gate.read_text())
    if d.get('state')!='completed' or d.get('mechanism')!=MECHANISM:
        raise ValueError('reviewed native PrivBayes input required; v1/v2 are not eligible')
    if d.get('rows')!=job['rows'] or d.get('epsilon_total')!=job['epsilon']:
        raise ValueError('native input rows/epsilon mismatch')
    if d.get('columns')!=job['columns'] or d.get('reference_sha256')!=job['reference_sha256']:
        raise ValueError('native input reference schema/hash mismatch')
    if any(d.get('checks',{}).get(k) is not True for k in REQUIRED_CHECKS):
        raise ValueError('native preprocessing review checks are incomplete')
    allocation=d.get('epsilon_allocations',{})
    if not allocation or any(type(v) not in (int,float) or v<0 for v in allocation.values()):
        raise ValueError('explicit native privacy allocations required')
    import math
    if not all(math.isfinite(v) for v in allocation.values()) or not math.isclose(sum(allocation.values()),job['epsilon']):
        raise ValueError('native privacy allocations do not match total epsilon')
    reviewed=d.get('reviewed_source_files',{})
    if not reviewed:raise ValueError('native preprocessing source hashes are required')
    for relative,sha in reviewed.items():
        source=(root/relative).resolve()
        if not source.is_relative_to(root.resolve()) or not source.is_file() or digest(source)!=sha:
            raise ValueError('reviewed native preprocessing source changed')
    csv=(gate.parent/d.get('synthetic_file','synthetic.csv')).resolve()
    if not csv.is_relative_to(gate.parent) or not csv.is_file() or digest(csv)!=d.get('synthetic_sha256'):
        raise ValueError('native sanitized CSV missing or changed')
    import csv as csv_module
    with csv.open(newline='') as stream:
        reader=csv_module.reader(stream)
        if next(reader,None)!=job['columns']:raise ValueError('native sanitized CSV header mismatch')
        count=0
        for row in reader:
            if len(row)!=len(job['columns']) or not all(math.isfinite(float(v)) for v in row):
                raise ValueError('native sanitized CSV has invalid rows')
            count+=1
        if count!=job['rows']:raise ValueError('native sanitized CSV row count mismatch')
    return csv,d
