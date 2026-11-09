"""Offline labels only. Serving and feature-collection modules never import this."""
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path

from . import calibration_workload as workload
from .query_spec import FIELDS, answer, validate_rows


def read_reference(path):
    path=Path(path)
    profile=json.loads((workload.ROOT/'docs/datasets/nf_unsw_nb15_v2_profile.json').read_text())
    expected=profile['selected_sha256']
    if workload.digest(path)!=expected:raise ValueError('Reference must match the original selected pilot checksum')
    rows=[]
    with path.open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=list(FIELDS):raise ValueError('Wrong reference schema')
        for index,row in enumerate(reader):
            if index>=profile['sample_rows']:raise ValueError('Reference has too many rows')
            converted={}
            try:
                for name in FIELDS:
                    v=Decimal(row[name])
                    if not v.is_finite() or v<0 or v!=v.to_integral_value():raise ValueError('Invalid integer')
                    converted[name]=int(v)
            except (ValueError,TypeError,InvalidOperation,KeyError):
                raise ValueError('Invalid reference numeric row') from None
            rows.append(converted)
    validate_rows(rows)
    if len(rows)!=profile['sample_rows'] or workload.digest(path)!=expected:
        raise ValueError('Reference count/identity changed during reading')
    return rows,expected


def labels(rows,queries):
    validate_rows(rows)
    return [dict(query_id=q['id'],truth=(a:=answer(rows,q,len(rows)))['estimate'],
                 truth_defined=a['defined'],truth_support=a['synthetic_support']) for q in queries]


def build(reference,out,directory=workload.DIRECTORY):
    queries=workload.load(directory,enforce_reserved=True)  # before raw-data access
    out=Path(out).resolve()
    if not out.is_relative_to(workload.ROOT/'runs'):raise ValueError('Oracle output must be under ignored runs/')
    if out.exists():raise FileExistsError(out)
    rows,identity=read_reference(reference)
    out.mkdir(parents=True)
    for role,qs in queries.items():
        path=out/(role+'_truth.json')
        workload.write_new(path,dict(role=role,reference_rows=len(rows),reference_sha256=identity,
                           workload_sha256=workload.digest(Path(directory)/(role+'.json')),labels=labels(rows,qs)))
        path.chmod(0o600)
    workload.write_new(out/'manifest.json',dict(scope='Offline development labels; forbidden serving input',
        reference_rows=len(rows),reference_sha256=identity,
        workload_manifest_sha256=workload.digest(Path(directory)/'manifest.json'),
        sha256={role:workload.digest(out/(role+'_truth.json')) for role in workload.ROLES},
        final_queries_evaluated=False,privacy_guarantee_claimed=False))
    return out
