#!/usr/bin/env python3
"""Independent, stdlib-only audit of published Git blobs; never runs an evaluator.

Checks integrity, aggregate arithmetic, query split definitions, and published
cross-file consistency. Raw rows, per-query labels, inference and training are
outside this script's scope. Existing scored evaluations remain closed.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import subprocess

ROOT=Path(__file__).resolve().parents[1]
TARGET='34e1f7eed5288f85a579a7f32fcf623724812696'
CIC='docs/results/paper_cic_gpu_2026-12-07_v2'
CLOSE='docs/results/paper_cpu_closeout_2026-12-08_v1'
CIC_PROTOCOL='configs/paper_cic_gpu_2026-12-07_v2/protocol.json'
CLOSE_PROTOCOL='configs/paper_cpu_closeout_2026-12-08_v1/protocol.json'
QUERY_FILE='configs/paper_cic_gpu_2026-12-07_v2/queries.json'


def ratio(n,d):
    return n/d if d else None


def same(a,b):
    if a is None or b is None:
        return a is b
    return (isinstance(a,(int,float)) and not isinstance(a,bool) and
            isinstance(b,(int,float)) and not isinstance(b,bool) and
            math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12))


def metric_expectations(row):
    """Re-derive ratios from exposed counts, without importing the team's code."""
    n=row['query_seed_pairs'];a=row['numeric_answers'];invalid=row['invalid_numeric_on_undefined']
    result=dict(numeric_coverage=ratio(a,n),numeric_risk=ratio(row['serious_errors'],a-invalid),
        service_coverage=ratio(row['service_answers'],n),service_risk=ratio(row['unsafe_answers'],row['service_answers']))
    if 'model_added_answers' in row:
        result['model_added_risk']=ratio(row['model_added_unsafe'],row['model_added_answers'])
    return result


def split_checks(queries):
    ids=[q['id'] for q in queries]
    cal=[q for q in queries if q['split']=='calibration']
    ev=[q for q in queries if q['split']=='evaluation']
    def signatures(rows):
        return {json.dumps(sorted(q['predicates'],key=lambda p:(p['column'],p['operator'],p['value'])),sort_keys=True) for q in rows}
    return dict(unique_query_ids=len(ids)==len(set(ids)),
        declared_splits_only=len(cal)+len(ev)==len(queries),
        calibration_evaluation_blocks_disjoint=not ({q['block'] for q in cal}&{q['block'] for q in ev}),
        calibration_evaluation_groups_disjoint=not ({q['group'] for q in cal}&{q['group'] for q in ev}),
        exact_predicate_signatures_disjoint=not (signatures(cal)&signatures(ev)))


class Audit:
    def __init__(self,ref):
        self.ref=subprocess.check_output(['git','rev-parse','--verify',ref+'^{commit}'],cwd=ROOT,text=True).strip()
        self.paths=set(subprocess.check_output(['git','ls-tree','-r','--name-only',self.ref],cwd=ROOT,text=True).splitlines())
        self.inputs={};self.cache={};self.checks=[];self.unavailable=[]

    def blob(self,path):
        p=PurePosixPath(path)
        if p.is_absolute() or '..' in p.parts:
            raise ValueError('Unsafe repository path')
        if path not in self.cache:
            data=subprocess.check_output(['git','show',self.ref+':'+path],cwd=ROOT,stderr=subprocess.DEVNULL)
            self.cache[path]=data;self.inputs[path]=hashlib.sha256(data).hexdigest()
        return self.cache[path]

    def read(self,path):
        return json.loads(self.blob(path))

    def check(self,name,passed,detail=None):
        self.checks.append(dict(name=name,status='pass' if passed else 'fail',detail=detail))

    def hash_inventory(self,inventory,prefix='',label='hash'):
        for name,expected in inventory.items():
            path=str(PurePosixPath(prefix)/name) if prefix else name
            if path not in self.paths:
                self.unavailable.append(dict(check=label,path=path,reason='not published in pinned Git tree'))
                continue
            self.blob(path)
            self.check(label+':'+path,self.inputs[path]==expected,dict(expected=expected,observed=self.inputs[path]))

    def metrics(self,path,rows):
        for i,row in enumerate(rows):
            tag=f'{path}:row{i}'
            n=row['query_seed_pairs'];a=row['numeric_answers'];invalid=row['invalid_numeric_on_undefined']
            self.check(tag+':count_bounds',0<=invalid<=a<=n and 0<=row['serious_errors']<=a-invalid and
                0<=row['unsafe_answers']<=row['service_answers']<=n)
            self.check(tag+':service_components',row['service_answers']==a+row['certified_empty_answers'])
            for key,expected in metric_expectations(row).items():
                self.check(tag+':'+key,same(row[key],expected),dict(reported=row[key],recomputed=expected))
            # The publication lacks the raw denominator of this metric. For a
            # fully nonempty stratum it must equal overall numeric coverage.
            if row.get('stratum','nonempty').startswith('nonempty'):
                self.check(tag+':defined_numeric_coverage',same(row['defined_numeric_coverage'],ratio(a,n)))

    def run(self):
        manifests=[]
        for folder,protocol_path in ((CIC,CIC_PROTOCOL),(CLOSE,CLOSE_PROTOCOL)):
            manifest=self.read(folder+'/manifest.json');protocol=self.read(protocol_path)
            self.hash_inventory(manifest['files'],folder,'published_file_hash')
            self.check(folder+':protocol_sha256',manifest['protocol_sha256']==self.inputs[protocol_path])
            for field in ('files','code_files','protected_files'):
                if field in protocol:
                    self.hash_inventory(protocol[field],label=field+'_registration_hash')
            manifests.append(dict(path=folder+'/manifest.json',registered_at=protocol['registered_utc'],
                                  scope=manifest['scope']))
        protocol=self.read(CIC_PROTOCOL);queries=self.read(QUERY_FILE)
        self.check('query_count',len(queries)==2754,dict(observed=len(queries)))
        splits=Counter(q['split'] for q in queries)
        self.check('query_split_counts',dict(splits)==dict(calibration=1890,evaluation=864),dict(splits))
        for name,passed in split_checks(queries).items():self.check(name,passed)
        seeds=protocol['seeds']
        summary=self.read(CIC+'/evaluation_summary.json')
        self.check('summary_protocol_hash',summary['protocol_sha256']==self.inputs[CIC_PROTOCOL])
        self.check('summary_seeds_match_registration',summary['seeds']==seeds)
        self.metrics(CIC+'/evaluation_summary.json',summary['rows'])
        indexed={(r['method'],r['stratum']):r for r in summary['rows']}
        self.check('unique_method_strata',len(indexed)==len(summary['rows']))
        for r in summary['rows']:
            self.check(f"{r['method']}:{r['stratum']}:seed_denominator",r['query_seed_pairs']==r['unique_questions']*len(seeds))
            if r['stratum']=='all':self.check(r['method']+':all_requests_match_workload',r['unique_questions']==splits['evaluation'])
        csv_path=CLOSE+'/cic_method_summary.csv'
        csv_rows=list(csv.DictReader(io.StringIO(self.blob(csv_path).decode())))
        self.check('csv_method_count',len(csv_rows)==17)
        for row in csv_rows:
            reference=indexed[(row['method'],'nonempty')]
            for key,value in row.items():
                if key=='method':continue
                value=None if value=='' else float(value)
                self.check('csv_matches_summary:'+row['method']+':'+key,same(value,reference[key]))
        richer=self.read(CLOSE+'/04_cic_richer_synopses.json')
        self.metrics(CLOSE+'/04_cic_richer_synopses.json',richer['rows'])
        sensitivity=self.read(CLOSE+'/07_error_sensitivity.json')
        for field in ('frozen_answers','recertified_synopses'):
            self.metrics(CLOSE+'/07_error_sensitivity.json:'+field,sensitivity[field])
        failures=[c for c in self.checks if c['status']=='fail']
        return dict(audit_type='independent published-artifact and aggregate audit',
            status='passed_scoped_checks' if not failures else 'discrepancies_found',
            target_commit=self.ref,created_at=datetime.now(timezone.utc).isoformat(),
            checks=len(self.checks),passed=len(self.checks)-len(failures),failed=len(failures),
            input_files=len(self.inputs),manifest_summaries=manifests,
            verification_limits=['No per-query predictions/labels independently rescored.',
                'No raw archive, model bank, inference, training or final evaluator opened or executed.',
                'Hash consistency does not prove historical freeze timing or absence of leakage.',
                'Declared nonempty/residual membership cannot be independently derived from aggregate files.',
                'Published source reports of serving isolation are not a new runtime isolation test.'],
            unavailable_hash_inputs=self.unavailable,inputs=self.inputs,check_details=self.checks,
            headline_rows=[indexed[(method,'nonempty')] for method in ('primary_off','grid_both','histogram_summary','histogram_both')],
            richer_synopsis_rows=richer['rows'],registration_seeds=seeds,
            cross_seed_gate=dict(required_other_peers=protocol['gates']['min_defined_native_peers'],
                maximum_other_peers=len(seeds)-1,structurally_eligible=len(seeds)-1>=protocol['gates']['min_defined_native_peers'],
                observed_numeric_answers=indexed[('cross_seed_gate','nonempty')]['numeric_answers']),
            no_new_scoring=True,no_training=True,no_model_promotion=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref',default=TARGET)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():raise FileExistsError('Choose a new output file; preserve earlier audit results')
    result=Audit(args.ref).run()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k in
        ('status','target_commit','checks','passed','failed','input_files','cross_seed_gate')},indent=2))
    if result['failed']:raise SystemExit(1)


if __name__=='__main__':main()
