"""Public construction and unused-family lifecycle, using invented data only."""
import contextlib
import copy
import io
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from guardtel.calibration_workload import digest,write_new
from guardtel.query_spec import FIELDS,canonical
from guardtel.reliability_score import FEATURES,VERSION,FUNCTIONS
from guardtel.unseen_workload import FAMILIES,build,load,prepare
from guardtel.unseen_protocol import freeze_decisions,validate_payload
import run_unseen_development as runner
import collect_unseen_features as collector


def used_definitions():
    """Invent one public query for every field family except the declared three."""
    return [dict(id=f'invented_prior_{index}',aggregate=dict(function='count',column=None),
                 predicates=[dict(column=c,operator='ge',value=0) for c in fields])
            for index,fields in enumerate(f for n in (1,2,3) for f in itertools.combinations(sorted(FIELDS),n) if f not in FAMILIES)]


def model():
    return dict(version=VERSION,features=list(FEATURES),mode='per_aggregate',
                models={fn:dict(center=[0.0]*len(FEATURES),scale=[1.0]*len(FEATURES),
                                weights=[0.0]*len(FEATURES),intercept=0.0) for fn in FUNCTIONS})


def rule():
    return dict(version=1,model=model(),thresholds={fn:.4 for fn in FUNCTIONS},
                source_summary_sha256='c'*64,source_revision='a'*40,fitting_performed=False,threshold_refitting=False)


def study():
    return dict(version=1,role='unseen_development',reference_rows=20000,reference_sha256='b'*64,
                rows_per_seed=4096,inference_seeds=[3104729,3130363,3155921,3181081,3206369],
                families=[list(f) for f in FAMILIES],queries_per_aggregate=60,
                final_queries_evaluated=False,privacy_guarantee_claimed=False,api_promoted=False)


def payload(queries,r):
    fs=[dict(query_id=q['id'],estimate=20,defined=True,support_min=20,support_total=100,
             relative_se=.01,replicates=5,sample_rows=20480) for q in queries]
    aux=[dict(query_id=q['id'],support_by_training_seed={'43':100,'44':100}) for q in queries]
    return dict(role='unseen_development',reference_rows=20000,inference_seeds=study()['inference_seeds'],
                rows_per_seed=4096,workload_sha256='d'*64,model_artifact_version='native_nonprivate_seed42_v1',
                fresh_primary_inference=True,auxiliary_backend='saved_synthetic_outputs',raw_truth_reads_denied=True,
                features=fs,auxiliary=aux,frozen=freeze_decisions(queries,fs,aux,r))


def package(directory):
    directory.mkdir(parents=True)
    qs=build(used_definitions());r=rule();s=study()
    for name,data in (('study.json',s),('operating_rule.json',r),('queries.json',dict(role='unseen_development',queries=qs))):
        write_new(directory/name,data)
    write_new(directory/'manifest.json',dict(version=1,scope='new_family_development_only',
              sha256={name:digest(directory/name) for name in ('study.json','operating_rule.json','queries.json')},
              exclusion_catalogues_sha256={}))
    return s,r,qs


class UnseenDevelopmentTests(unittest.TestCase):
    def test_construction_is_deterministic_balanced_and_uses_only_unseen_families(self):
        prior=used_definitions();queries=build(prior)
        self.assertEqual(queries,build(list(reversed(prior))))
        self.assertEqual(len({canonical(q) for q in queries}),180)
        self.assertFalse({canonical(q) for q in queries}&{canonical(q) for q in prior})
        for fn in FUNCTIONS:self.assertEqual(sum(q['aggregate']['function']==fn for q in queries),60)
        for fields in FAMILIES:
            group=[q for q in queries if tuple(sorted(p['column'] for p in q['predicates']))==fields]
            self.assertEqual(len(group),60)
            self.assertEqual(sum('_range_' in q['id'] for q in group),30)
        with self.assertRaises(ValueError):build(prior+[queries[0]])

    def test_package_hash_scope_threshold_and_duplicate_guards(self):
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)/'package';package(directory)
            self.assertEqual(len(load(directory)[2]),180)
            with self.assertRaises(FileExistsError):prepare(directory)
            original=(directory/'study.json').read_bytes()
            (directory/'study.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'drift'):load(directory)
            (directory/'study.json').write_bytes(original)
            for kind in ('role','threshold','duplicate'):
                changed=copy.deepcopy({p.name:json.loads(p.read_text()) for p in directory.glob('*.json')})
                if kind=='role':changed['study.json']['role']='final'
                if kind=='threshold':changed['operating_rule.json']['thresholds']['count']=2
                if kind=='duplicate':changed['queries.json']['queries'][0]=changed['queries.json']['queries'][1]
                target=Path(temp)/kind;target.mkdir()
                for name,value in changed.items():
                    if name!='manifest.json':write_new(target/name,value)
                changed['manifest.json']['sha256']={n:digest(target/n) for n in changed['manifest.json']['sha256']}
                write_new(target/'manifest.json',changed['manifest.json'])
                with self.assertRaises(ValueError):load(target)

    def test_per_query_decision_has_no_quota_or_other_query_dependence(self):
        qs=build(used_definitions());r=rule();p=payload(qs,r)
        self.assertEqual(p['frozen']['answer_sets']['candidate'],[])
        self.assertEqual(len(p['frozen']['matched']['candidate']),180)
        first=freeze_decisions(qs[:1],p['features'][:1],p['auxiliary'][:1],r)
        self.assertEqual(first['decisions']['candidate'][0],p['frozen']['decisions']['candidate'][0])
        self.assertIsNone(first['decisions']['candidate'][0]['estimate'])

    def test_payload_rejects_role_seed_raw_label_and_decision_changes(self):
        qs=build(used_definitions());r=rule();p=payload(qs,r)
        validate_payload(p,qs,r,study(),'d'*64)
        for kind in ('role','seed','truth','decision'):
            changed=copy.deepcopy(p)
            if kind=='role':changed['role']='final'
            if kind=='seed':changed['inference_seeds'][0]=42
            if kind=='truth':changed['features'][0]['truth_support']=3
            if kind=='decision':changed['frozen']['answer_sets']['candidate'].append(qs[0]['id'])
            with self.assertRaises(ValueError):validate_payload(changed,qs,r,study(),'d'*64)

    def test_undefined_estimate_always_abstains_and_matched_quotas_still_match(self):
        qs=build(used_definitions());r=rule();r['thresholds']={fn:1 for fn in FUNCTIONS};p=payload(qs,r)
        p['features'][0].update(estimate=None,defined=False)
        frozen=freeze_decisions(qs,p['features'],p['auxiliary'],r)
        for ids in frozen['answer_sets'].values():self.assertNotIn(qs[0]['id'],ids)
        self.assertEqual(len(frozen['matched']['candidate']),len(frozen['matched']['consensus']))

    def test_seal_and_completed_attempt_reject_before_reference_or_git(self):
        qs=build(used_definitions());r=rule();p=payload(qs,r)
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            for name,data in (('plan.json',{}),('synthetic.json',p)):write_new(out/name,data)
            (out/'worker.log').write_text('invented worker')
            write_new(out/'decision_seal.json',dict(raw_reference_opened=False,
                      sha256={n:digest(out/n) for n in ('plan.json','synthetic.json','worker.log')}))
            runner.read_sealed(out,qs,r,study(),'d'*64)
            (out/'synthetic.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'drift'):runner.read_sealed(out,qs,r,study(),'d'*64)
        with patch.object(Path,'exists',return_value=True),patch.object(runner.subprocess,'check_output') as git:
            with self.assertRaises(FileExistsError):runner.run()
            with self.assertRaises(FileExistsError):collector.collect(ROOT/'runs/invented')
            git.assert_not_called()

    def test_actual_child_guard_denies_truth_old_runs_and_final_catalogues(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);out=root/'runs/new';bundle=root/'runs/serving/bundle'
            code='''import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from collect_unseen_features import protect
root=Path(sys.argv[2]);protect(root,root/'runs/new',root/'runs/serving/bundle')
for name in ('a_truth.json','data/raw.csv','runs/old/features.json','runs/guardtel_final/x.json','docs/results/old/summary.json','configs/evaluation/query_split_v1/final_queries.json'):
 try:(root/name).read_text()
 except PermissionError:pass
 else:raise AssertionError(name)
assert (root/'public.json').read_text()=='public'
'''
            (root/'public.json').write_text('public')
            subprocess.run([sys.executable,'-B','-S','-c',code,str(ROOT/'scripts'),str(root)],check=True)

    def test_full_controller_lifecycle_with_invented_truth_and_stub_sampling(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);directory=root/'configs/evaluation/reliability_unseen_v1'
            s,r,qs=package(directory)
            old=root/'docs/results/reliability_score_v1/summary.json';old.parent.mkdir(parents=True)
            write_new(old,dict(models={'per_aggregate':r['model']},thresholds={'per_aggregate':r['thresholds']}))
            r['source_summary_sha256']=digest(old);(directory/'operating_rule.json').write_text(json.dumps(r))
            for name in runner.SOURCE_NAMES:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
                if not p.exists():p.write_text('invented source')
            (root/'docs/datasets/nf_unsw_nb15_v2_profile.json').write_text(json.dumps(dict(selected_sha256='b'*64)))
            bundle=root/'runs/serving/consensus_v1';bundle.mkdir(parents=True);write_new(bundle/'manifest.json',{})
            out=root/'runs/guardtel_calibration/reliability_unseen_v1';out.parent.mkdir(parents=True)
            public=root/'docs/results/reliability_unseen_v1';report=root/'docs/RELIABILITY_UNSEEN_RESULTS.md'
            fake=payload(qs,r);fake['workload_sha256']=digest(directory/'queries.json')
            called=[]
            def fake_worker(*args,**kwargs):
                self.assertFalse((out/'decision_seal.json').exists());write_new(out/'synthetic.json',fake)
            def fake_reference(*args):
                runner.read_sealed(out,qs,r,s,digest(directory/'queries.json'));called.append('raw_after_seal')
                return [{key:0 for key in FIELDS}]*20000,'b'*64
            def fake_labels(rows,queries):
                return [dict(query_id=q['id'],truth=20,truth_defined=True,truth_support=100) for q in queries]
            def fake_git(args,**kwargs):
                if args[1]=='status':return b''
                return ('a'*40 if args[1]=='rev-parse' else runner.UPSTREAM_COMMIT)+'\n'
            with (patch.multiple(runner,ROOT=root,DIRECTORY=directory,OUT=out,ATTEMPT=out.with_suffix('.attempt.json'),
                                 PUBLIC=public,REPORT=report),
                  patch.object(runner,'load',return_value=(s,r,qs,{'exclusion_catalogues_sha256':{}})),
                  patch.object(runner,'excluded_catalogues',return_value=(used_definitions(),{})),
                  patch.object(runner,'verify_bundle',return_value={'manifest':{'artifact_version':'invented'}}),
                  patch.object(runner.subprocess,'check_output',side_effect=fake_git),
                  patch.object(runner.subprocess,'run',side_effect=fake_worker),
                  patch.object(runner.importlib.metadata,'version',return_value='invented'),
                  patch.object(runner.platform,'platform',return_value='invented'),
                  patch('guardtel.offline_oracle.read_reference',side_effect=fake_reference),
                  patch('guardtel.offline_oracle.labels',side_effect=fake_labels),
                  contextlib.redirect_stdout(io.StringIO())):
                runner.run()
                with self.assertRaises(FileExistsError):runner.run()
            self.assertEqual(called,['raw_after_seal'])
            result=json.loads((public/'summary.json').read_text())
            self.assertFalse(result['final_queries_evaluated'])
            self.assertFalse(result['threshold_refitting'])
            self.assertFalse(result['observed_primary_success_criterion_met'])
            self.assertEqual(result['fixed_operating_points']['candidate']['answered'],0)
            self.assertEqual(result['fixed_operating_points']['consensus']['answered'],180)
            self.assertEqual(result['matched_coverage']['metrics']['candidate']['serious_answered'],0)


if __name__=='__main__':unittest.main()
