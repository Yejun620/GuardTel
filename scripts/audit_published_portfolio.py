#!/usr/bin/env python3
"""Retrospective public-evidence audit. No model/evaluator execution or scoring."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import statistics
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_team_evaluation import Audit, TARGET, ratio, same, split_checks

MANIFESTS=('docs/results/paper_2026-12-05',
           'docs/results/paper_submission_2026-12-05',
           'docs/results/paper_cpu_extension_2026-12-06_v1')
EXT=MANIFESTS[2]
SUB=MANIFESTS[1]
EXT_PROTOCOL='configs/paper_cpu_extension_2026-12-06_v1/protocol.json'
MODERN={'query_seed_pairs','numeric_answers','invalid_numeric_on_undefined','serious_errors',
        'service_answers','unsafe_answers','numeric_coverage','numeric_risk','service_coverage','service_risk'}
LEGACY={'queries','numeric_answers','invalid_numeric_on_undefined','numeric_serious_errors','reference_defined',
        'service_answers','unsafe_answers','numeric_answer_rate','numeric_risk','defined_numeric_coverage','service_coverage','service_risk'}


def metric_ratios(row):
    """Derive schema-specific ratios; defined counts overlap empty COUNT/SUM."""
    n=row.get('query_seed_pairs',row.get('queries'))
    a=row['numeric_answers'];valid=a-row['invalid_numeric_on_undefined']
    error=row.get('serious_errors',row.get('numeric_serious_errors'))
    result={('numeric_coverage' if 'query_seed_pairs' in row else 'numeric_answer_rate'):ratio(a,n),
        'numeric_risk':ratio(error,valid),'service_coverage':ratio(row['service_answers'],n),
        'service_risk':ratio(row['unsafe_answers'],row['service_answers'])}
    if 'reference_defined' in row:result['defined_numeric_coverage']=ratio(valid,row['reference_defined'])
    if 'model_added_risk' in row:
        result['model_added_risk']=ratio(row['model_added_unsafe'],row['model_added_answers'])
    return result


def walk(value,pointer=''):
    if isinstance(value,dict):
        yield pointer,value
        for key,item in value.items():
            key=str(key).replace('~','~0').replace('/','~1')
            yield from walk(item,pointer+'/'+key)
    elif isinstance(value,list):
        for i,item in enumerate(value):yield from walk(item,pointer+'/'+str(i))


def resolve(value,pointer):
    if pointer=='':return value
    if not pointer.startswith('/'):raise ValueError('JSON pointer must start with /')
    for key in pointer[1:].split('/'):
        key=key.replace('~1','/').replace('~0','~')
        value=value[int(key)] if isinstance(value,list) else value[key]
    return value


def rendered_claim(claim):
    value=claim['value'];digits=claim['digits']
    if claim['format']=='percent':return f'{100*value:.{digits}f}'
    if claim['format']=='float':return f'{value:.{digits}f}'
    if claim['format']=='int':return str(int(value))
    raise ValueError('Unknown claim format')


def same_seed_membership(reported,registered):
    return Counter(map(int,reported))==Counter(map(int,registered)) and len(set(map(int,reported)))==len(reported)


class PortfolioAudit(Audit):
    def __init__(self,ref):
        super().__init__(ref)
        self.counts=Counter();self.failed=[];self.metric_files={};self.exports={}
        self.source_aliases=defaultdict(set);self.source_resolutions=[];self.seed_order_notes=[]

    def check(self,name,passed,detail=None):
        kind=name.split(':',1)[0];self.counts[kind]+=1
        if not passed:self.failed.append(dict(name=name,detail=detail))

    def public_json_digest_catalog(self):
        # Source aliases may be renamed public files outside the export
        # manifests. Hash the full pinned JSON tree, rather than only inputs
        # already encountered by an earlier check (which depends on order).
        for path in sorted(self.paths):
            if path.endswith('.json'):self.blob(path)
        catalog=defaultdict(list)
        for path,digest in self.inputs.items():catalog[digest].append(path)
        return catalog

    def metric_records(self,path,value):
        count=Counter()
        for pointer,row in walk(value):
            keys=set(row)
            kind='modern' if MODERN<=keys else 'legacy' if LEGACY<=keys else None
            if kind is None:
                if 'numeric_risk' in row and 'numeric_answers' in row:count['incomplete_schema_not_checked']+=1
                continue
            count[kind]+=1;label=path+pointer
            n=row.get('query_seed_pairs',row.get('queries'));a=row['numeric_answers']
            invalid=row['invalid_numeric_on_undefined'];error=row.get('serious_errors',row.get('numeric_serious_errors'))
            self.check('metric_count_bounds:'+label,0<=invalid<=a<=n and 0<=error<=a-invalid and
                error+invalid<=row['unsafe_answers']<=row['service_answers']<=n)
            if 'certified_empty_answers' in row:
                self.check('metric_service_components:'+label,row['service_answers']==a+row['certified_empty_answers'])
            for key,expected in metric_ratios(row).items():
                self.check('metric_ratio:'+label+':'+key,same(row[key],expected),dict(reported=row[key],recomputed=expected))
            # Only an explicit nonempty stratum/path fixes this denominator.
            nonempty=row.get('stratum','').startswith('nonempty') or '/nonempty' in pointer
            if kind=='modern' and nonempty:
                self.check('metric_defined_coverage:'+label,same(row['defined_numeric_coverage'],ratio(a,n)))
        self.metric_files[path]=dict(count)

    def published_files(self):
        for folder in MANIFESTS:
            manifest=self.read(folder+'/manifest.json')
            for relative,expected in manifest['files'].items():
                path=folder+'/'+relative
                if path not in self.paths:
                    self.check('published_file_exists:'+path,False);continue
                self.blob(path)
                self.check('published_hash:'+path,self.inputs[path]==expected)
                self.exports[path]=folder
                original=('runs/'+relative if folder!=EXT else 'runs/paper_cpu_extension_2026-12-06_v1/'+relative)
                self.source_aliases[original].add(path)
                source=manifest.get('sources',{}).get(relative,{})
                if isinstance(source,dict) and source.get('source'):self.source_aliases[source['source']].add(path)
                if path.endswith('.json'):self.metric_records(path,self.read(path))

    def protocol_and_cohorts(self):
        p=self.read(EXT_PROTOCOL);self.protocol=p
        self.check('registered_cohort_count',len(p['cohorts'])==18)
        self.cohort_matrix=[];self.queries={}
        for workload,query_file in p['query_files'].items():
            questions=self.read(query_file);self.queries[workload]=questions
            for name,passed in split_checks(questions).items():self.check('query_split:'+workload+':'+name,passed)
            counts=Counter(q['split'] for q in questions)
            expected=dict(calibration=6120,evaluation=1656) if workload=='aligned' else dict(calibration=1890,evaluation=864)
            self.check('query_counts:'+workload,dict(counts)==expected,dict(counts))
            for cohort,meta in p['cohorts'].items():
                for base in ('grid','histogram'):
                    path=f'{EXT}/evaluation/{workload}/{cohort}_{base}.json'
                    self.check('registered_result_present:'+path,path in self.paths)
                    if path not in self.paths:continue
                    result=self.read(path)
                    self.check('cohort_seeds:'+path,same_seed_membership(result['seeds'],meta['seeds']))
                    if list(map(int,result['seeds']))!=meta['seeds']:
                        self.seed_order_notes.append(dict(path=path,registered=meta['seeds'],reported=result['seeds'],
                            interpretation='Same unique seed membership, different order. Pooled counts do not depend on order; per-seed comparisons must join by seed label.'))
                    self.check('cohort_generator:'+path,result['primary_generator']==meta['primary_generator'])
                    for row in result['rows']:
                        self.check('seed_denominator:'+path+':'+row['method']+':'+row['stratum'],
                            row['query_seed_pairs']==row['unique_questions']*len(meta['seeds']))
                        if row['stratum']=='all':
                            self.check('all_request_denominator:'+path+':'+row['method'],row['unique_questions']==counts['evaluation'])
        for cohort,meta in p['cohorts'].items():
            self.cohort_matrix.append(dict(cohort=cohort,dataset=meta['dataset'],seeds=meta['seeds'],
                origin=meta['origin'],primary_generator=meta['primary_generator'],archive_sha256=meta['archive']['sha256'],
                cross_seed_eligible=len(meta['seeds'])-1>=p['gates']['min_defined_native_peers']))

    def gpu_registration(self):
        self.gpu=[];protocols={}
        for platform in ('local','remote'):
            path=f'configs/paper_submission_gpu_2026-12-05/{platform}/protocol.json'
            p=self.read(path);protocols[platform]=p
            record=self.read(f'{SUB}/paper_submission_gpu_2026-12-05/{platform}/gpu_finished.json')
            expected={job['id'] for job in p['jobs']}
            self.check('gpu_job_set:'+platform,set(record['done'])==expected,
                dict(missing=sorted(expected-set(record['done'])),unexpected=sorted(set(record['done'])-expected)))
            self.check('gpu_completion:'+platform,record['status']=='completed' and not record['failed'] and not record['skipped'])
            self.gpu.append(dict(platform=platform,registered_jobs=len(p['jobs']),
                profiles=sum(j['profile'] for j in p['jobs']),full_training_jobs=sum(not j['profile'] for j in p['jobs']),
                planned_full_fit_epochs=sum(j['epochs'] for j in p['jobs'] if not j['profile']),
                environment_control=p['environment_control'],archive_sha256=p['archive']['sha256']))
        for seed in ('42','43','44'):
            self.check('paired_encoded_input:'+seed,protocols['local']['sources'][seed]['tensor_sha256']==protocols['remote']['sources'][seed]['tensor_sha256'])
        self.check('gpu_full_training_count',sum(r['full_training_jobs'] for r in self.gpu)==31)
        self.check('gpu_profile_count',sum(r['profiles'] for r in self.gpu)==5)

    def paper(self):
        self.evidence=self.read('paper/results/draft5_evidence.json');e=self.evidence
        ledger=self.read('paper/results/draft5_claims.json')
        self.check('paper_evidence_hash',ledger['source_sha256']==self.inputs['paper/results/draft5_evidence.json'])
        self.check('paper_claim_count',len(ledger['claims'])==658)
        for i,claim in enumerate(ledger['claims']):
            try:actual=resolve(e,claim['pointer'])
            except (KeyError,IndexError,ValueError):
                self.check('paper_claim_pointer:'+str(i),False,claim);continue
            self.check('paper_claim_value:'+str(i),same(actual,claim['value']),claim['pointer'])
            self.check('paper_claim_render:'+str(i),rendered_claim(claim)==claim['rendered'],claim['pointer'])
        self.plot_rows=list(csv.DictReader(io.StringIO(self.blob('paper/results/draft5_plot_data.csv').decode())))
        for i,row in enumerate(self.plot_rows):
            self.check('paper_plot_value:'+str(i),same(float(row['value']),resolve(e,row['pointer'])))
        for workload in ('aligned','fresh'):
            for cohort in self.protocol['cohorts']:
                seen={}
                for base in ('grid','histogram'):
                    path=f'{EXT}/evaluation/{workload}/{cohort}_{base}.json'
                    for row in self.read(path)['rows']:
                        identity=(row['method'],row['stratum'])
                        if identity in seen:self.check('shared_control_consistency:'+path+str(identity),seen[identity]==row)
                        seen[identity]=row
                        actual=e['metrics'][workload][cohort][row['method']][row['stratum']]
                        self.check('paper_metric_source:'+path+str(identity),row==actual)
        # Hashes of publicly available sources are matched independently;
        # unmatched private/or transformed sources remain unverified.
        digest_paths=self.public_json_digest_catalog()
        for path,expected in e['sources'].items():
            if path in self.paths:
                self.blob(path);self.check('paper_direct_source_hash:'+path,self.inputs[path]==expected)
                matched=[path] if self.inputs[path]==expected else []
            else:
                matched=digest_paths.get(expected,[])
            self.source_resolutions.append(dict(source=path,sha256=expected,matched_public_files=matched,
                verified=bool(matched)))
        generation=self.read('paper/draft5_generation.json')
        for field,path in [('main_tex_sha256','paper/main.tex'),('supplement_tex_sha256','paper/supplement.tex'),
            ('authors_tex_sha256','paper/authors.tex'),('evidence_sha256','paper/results/draft5_evidence.json'),
            ('builder_sha256','scripts/paper_write_draft5.py')]:
            self.blob(path);self.check('paper_generation_hash:'+path,generation[field]==self.inputs[path])
        self.paper_tables()
        self.resource_medians()

    def paper_tables(self):
        e=self.evidence;main=self.blob('paper/main.tex').decode();supp=self.blob('paper/supplement.tex').decode()
        methods={'PrvTel only':'primary_off','TVAE only':'tvae_off','Copula only':'copula_off','Simple gate':'simple_gate',
            'Cross-seed gate':'cross_seed_gate','Grid certificate':'grid_summary','Grid + both checks':'grid_both',
            'Grid + calibrated':'grid_calibrated','Histogram certificate':'histogram_summary',
            'Histogram + both checks':'histogram_both','Histogram + calibrated':'histogram_calibrated'}
        table=main.split('\\label{tab:performance}',1)[1].split('\\bottomrule',1)[0]
        self.performance_rows=[]
        for label,method in methods.items():
            line=next(s for s in table.splitlines() if s.startswith(label+' &'))
            actual=[x.strip().removesuffix('\\\\').strip() for x in line.split('&')[1:]]
            expected=[]
            for cohort in ('cpu_new100k','cpu_ton100k'):
                row=e['metrics']['fresh'][cohort][method]['nonempty']
                expected += [f"{100*row['numeric_coverage']:.2f}",f"{100*row['numeric_risk']:.2f}"]
                self.performance_rows.append(dict(label=label,cohort=cohort,**row))
            self.check('paper_performance_table:'+label,actual==expected,dict(actual=actual,expected=expected))
        cohort_labels={'UNSW reference':'cpu_new100k','ToN reference':'cpu_ton100k','Hidden256':'local_hidden256',
            'Hidden1024':'local_hidden1024','Diagonal VAE':'local_diagonal','CTGAN+UniformPorts':'local_ctgan',
            'Local control3':'local_same_environment_control3','Remote coefficient10':'remote_reg10',
            'Remote coefficient0':'remote_reg0','Continuous term off':'remote_continuous_off',
            'Categorical term off':'remote_categorical_off','Both coefficients1':'remote_lambda1',
            'Both coefficients3':'remote_lambda3','Remote control3':'remote_same_environment_control3'}
        cohort_labels.update({f'Trajectory {epoch}':f'local_trajectory_{epoch}' for epoch in (50,100,200,400)})
        for label,cohort in cohort_labels.items():
            lines=[s for s in supp.splitlines() if s.startswith(label+' &')]
            self.check('paper_supplement_row_count:'+cohort,len(lines)==2)
            for line,workload in zip(lines,('fresh','aligned')):
                actual=[x.strip().removesuffix('\\\\').strip() for x in line.split('&')[1:]]
                metric=e['metrics'][workload][cohort]
                expected=[str(e['cohorts'][cohort]['seed_count'])]
                for method in ('primary_off','grid_both','histogram_both'):
                    r=metric[method]['nonempty'];expected.append(f"{100*r['numeric_coverage']:.2f}/{100*r['numeric_risk']:.2f}")
                expected.append(str(metric['histogram_calibrated']['nonempty']['model_added_answers']))
                self.check('paper_supplement_table:'+workload+':'+cohort,actual==expected,dict(actual=actual,expected=expected))

    def resource_medians(self):
        rows=self.read('paper/results/resource_measurement_v2_results.json')['rows']
        groups=defaultdict(list)
        for row in rows:
            if row.get('available'):groups[(row['cohort'],row['variant'])].append(row)
        for (cohort,variant),repeats in groups.items():
            target=self.evidence['resources'][cohort][variant]
            self.check('resource_repeat_count:'+cohort+':'+variant,len(repeats)==target['repeats']==3)
            self.check('resource_bytes_constant:'+cohort+':'+variant,
                len({r['retained_bytes'] for r in repeats})==1 and repeats[0]['retained_bytes']==target['retained_bytes'])
            for field,source,scale in [('load_ms','initialization_ms',1),('warm_p95_ms','warm_p95_ms',1),('peak_rss_mib','external_peak_rss_kib',1024)]:
                value=statistics.median(r[source] for r in repeats)/scale
                self.check('resource_median:'+cohort+':'+variant+':'+field,same(target[field],value),dict(reported=target[field],recomputed=value))

    def run(self):
        self.published_files();self.protocol_and_cohorts();self.gpu_registration();self.paper()
        return dict(status='passed_scoped_checks' if not self.failed else 'discrepancies_found',
            target_commit=self.ref,created_at=datetime.now(timezone.utc).isoformat(),
            checks=sum(self.counts.values()),passed=sum(self.counts.values())-len(self.failed),failed=len(self.failed),
            check_categories=dict(self.counts),failures=self.failed,published_files_verified=len(self.exports),
            input_files=len(self.inputs),input_hashes=self.inputs,aggregate_metric_files=self.metric_files,
            modern_metric_records=sum(s.get('modern',0) for s in self.metric_files.values()),
            legacy_metric_records=sum(s.get('legacy',0) for s in self.metric_files.values()),
            incomplete_metric_records_not_checked=sum(s.get('incomplete_schema_not_checked',0) for s in self.metric_files.values()),
            paper_claim_entries=658,plot_values=len(self.plot_rows),cohort_matrix=self.cohort_matrix,gpu_registration=self.gpu,
            paper_source_resolutions=self.source_resolutions,seed_order_notes=self.seed_order_notes,performance_rows=self.performance_rows,
            no_new_scoring=True,no_private_labels_read=True,no_models_executed=True,
            limitations=['Checks recompute arithmetic from published counts, not original per-query truths.',
                'Defined/nonempty/residual membership, raw data integrity and runtime isolation remain unverified.',
                'Registration/completion metadata does not independently prove historical ordering or actual training execution.',
                'Source hash matches establish available content consistency, not original private path provenance.',
                'Ratios and numerical placement checked in selected TeX tables; no new PDF render, LaTeX build or figure image audit.',
                'Unrecognized or incomplete metric schemas are not silently certified.'])


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--ref',default=TARGET)
    parser.add_argument('--out',type=Path,required=True);a=parser.parse_args()
    if a.out.exists():raise FileExistsError('Preserve earlier analyses; choose a new output filename')
    result=PortfolioAudit(a.ref).run();a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({k:result[k] for k in ('status','checks','passed','failed','published_files_verified','input_files',
        'modern_metric_records','legacy_metric_records','paper_claim_entries','plot_values')},indent=2))
    if result['failed']:raise SystemExit(1)


if __name__=='__main__':main()
