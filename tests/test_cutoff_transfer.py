"""Separate cutoff calibration/test isolation using invented records and scores."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
import test_value_reliability as fixtures
from guardtel import cutoff_workload as workload,cutoff_policy as policy
from guardtel.mean_policy import risk
from guardtel.mean_calibration import cutoff_from_defined
from guardtel.calibration_workload import digest,write_new
from guardtel.query_spec import canonical
import run_cutoff_transfer as runner
import collect_cutoff_features as collector


def rule():
    model=fixtures.score_model('combined');model['models']['mean']['weights'][2]=2
    cutoff=cutoff_from_defined([i/30 for i in range(30)]);cutoff['value']=.53
    return dict(basis='combined',model=model,cutoff=cutoff)


def payload(qs,role,study,old_rule,sha):
    primary=[];aux=[];values=[]
    for j,q in enumerate(qs):
        primary.append(dict(query_id=q['id'],estimate=20,defined=True,support_min=4,support_total=20,
                            relative_se=.01+.35*j/max(len(qs)-1,1),replicates=5,sample_rows=20480))
        aux.append(dict(query_id=q['id'],support_by_training_seed={'43':20,'44':20}))
        values.append(dict(query_id=q['id'],auxiliary_estimates_by_training_seed={'43':20,'44':20},
                           primary_concentration=dict(applicable=True,positive_total=True,effective_contributors=20,maximum_share=.05)))
    scores={q['id']:risk(q,p,a,v,old_rule) for q,p,a,v in zip(qs,primary,aux,values)}
    return dict(role=role,reference_rows=20000,rows_per_seed=4096,inference_seeds=study['inference_seeds'][role],
                workload_sha256=sha,raw_truth_reads_denied=True,features=primary,auxiliary=aux,value_features=values,scores=scores)


class CutoffTransferTests(unittest.TestCase):
    def test_common_mix_partition_is_balanced_unique_and_excludes_prior_ids(self):
        result=workload.build([]);again=workload.build([]);self.assertEqual(result,again)
        all_q=[q for qs in result.values() for q in qs]
        self.assertEqual(len({canonical(q) for q in all_q}),540)
        next_result=workload.build([dict(q,id='renamed_'+q['id']) for q in all_q])
        self.assertFalse({canonical(q) for q in all_q}&{canonical(q) for qs in next_result.values() for q in qs})
        for role,qs in result.items():
            for arity in (1,2,3):
                for regime in ('equality','complement'):
                    self.assertEqual(sum(len(q['predicates'])==arity and f'_{regime}_' in q['id'] for q in qs),len(qs)//6)

    def test_reserved_rule_and_role_hashes_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);origin=root/'docs/results/mean_design_v1/summary.json';origin.parent.mkdir(parents=True)
            write_new(origin,dict(parameters=dict(candidate=rule())))
            directory=root/'public_study'
            with patch.object(workload,'exclusions',return_value=([],{})):workload.prepare(directory,root)
            self.assertEqual(len(workload.load(directory)[2]['cutoff_calibration']),360)
            with self.assertRaises(FileExistsError):workload.prepare(directory,root)
            (directory/'cutoff_test.json').write_text('{}')
            with self.assertRaises(ValueError):workload.load(directory)

    def test_new_cutoff_does_not_mutate_model_and_preserves_all_scores(self):
        qs=workload.build([])['cutoff_test'];old=rule();before=copy.deepcopy(old)
        p=payload(qs,'cutoff_test',workload.STUDY,old,'a'*64)
        new=policy.new_rule_from_scores(old,p['scores'])
        self.assertEqual(old,before);self.assertEqual(old['model'],new['model'])
        self.assertEqual(runner.model_sha(old),runner.model_sha(new))
        frozen=policy.freeze(qs,p['features'],p['auxiliary'],p['value_features'],old,new)
        self.assertEqual(frozen['scores'],p['scores'])
        self.assertEqual(frozen['identical_ranking_control']['old_score_top_ids'],frozen['identical_ranking_control']['new_score_top_ids'])
        self.assertEqual(len(frozen['fixed_sets']['new_cutoff']),90)
        changed=copy.deepcopy(new);changed['model']['models']['mean']['weights'][0]=9
        with self.assertRaises(ValueError):policy.freeze(qs,p['features'],p['auxiliary'],p['value_features'],old,changed)

    def test_cutoff_selection_ignores_test_score_distribution(self):
        old=rule();cal_scores={'cal1':.1,'cal2':.2,'cal3':.3,'cal4':.4}
        new=policy.new_rule_from_scores(old,cal_scores)
        self.assertEqual(new['cutoff']['value'],.3)
        # A different test distribution cannot enter this calibration-only function.
        self.assertEqual(new,policy.new_rule_from_scores(old,dict(reversed(list(cal_scores.items())))))
        with self.assertRaises(ValueError):policy.new_rule_from_scores(old,{'one':.1})
        tied=policy.new_rule_from_scores(old,{str(i):.5 for i in range(60)})
        self.assertEqual(tied['cutoff']['calibration_accepted'],0)

    def test_features_reject_role_seed_label_and_score_drift(self):
        qs=workload.build([])['cutoff_calibration'];old=rule()
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp);write_new(directory/'cutoff_calibration.json',dict(queries=qs))
            p=payload(qs,'cutoff_calibration',workload.STUDY,old,digest(directory/'cutoff_calibration.json'))
            with patch.object(runner,'DIRECTORY',directory):
                runner.validate_features(p,qs,workload.STUDY,'cutoff_calibration',old)
                for kind in ('role','seed','label','score'):
                    changed=copy.deepcopy(p)
                    if kind=='role':changed['role']='cutoff_test'
                    if kind=='seed':changed['inference_seeds'][0]=42
                    if kind=='label':changed['features'][0]['truth_support']=9
                    if kind=='score':changed['scores'][qs[0]['id']]=.99
                    with self.assertRaises(ValueError):runner.validate_features(changed,qs,workload.STUDY,'cutoff_calibration',old)

    def test_existing_attempt_and_unknown_role_refuse_before_inference(self):
        with patch.object(Path,'exists',return_value=True),patch.object(runner.subprocess,'check_output') as git:
            with self.assertRaises(FileExistsError):runner.run()
            with self.assertRaises(FileExistsError):collector.collect(ROOT/'runs/invented','cutoff_calibration')
            with self.assertRaises(ValueError):collector.collect(ROOT/'runs/invented','final')
            git.assert_not_called()

    def test_seal_missing_fields_or_changed_parameters_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp);write_new(out/'parameters.json',{'fixed':True})
            write_new(out/'seal.json',dict(test_features_collected=False,sha256={'parameters.json':digest(out/'parameters.json')}))
            runner.verify_seal(out,'seal.json',('parameters.json',),'test_features_collected')
            with self.assertRaises(ValueError):runner.verify_seal(out,'seal.json',('parameters.json','plan.json'),'test_features_collected')
            (out/'parameters.json').write_text('{}')
            with self.assertRaises(ValueError):runner.verify_seal(out,'seal.json',('parameters.json',),'test_features_collected')

    def test_full_lifecycle_cutoff_before_test_and_both_labels_after_test_seal(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);directory=root/'configs/evaluation/mean_cutoff_v1';directory.mkdir(parents=True)
            study=copy.deepcopy(workload.STUDY);study['reference_sha256']='b'*64
            old=rule();queries=workload.build([])
            for role,qs in queries.items():write_new(directory/(role+'.json'),dict(role=role,queries=qs))
            write_new(directory/'study.json',study);write_new(directory/'fixed_rule.json',old);write_new(directory/'manifest.json',{})
            for name in runner.SOURCES:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
                if not p.exists():p.write_text('invented source')
            (root/'docs/datasets/nf_unsw_nb15_v2_profile.json').write_text(json.dumps(dict(selected_sha256='b'*64,sample_rows=20000)))
            origin=root/'docs/results/mean_design_v1/summary.json';origin.parent.mkdir(parents=True)
            write_new(origin,dict(parameters=dict(candidate=old)))
            manifest=dict(source_candidate_summary_sha256=digest(origin))
            bundle=root/'runs/serving/consensus_v1';bundle.mkdir(parents=True);write_new(bundle/'manifest.json',{})
            out=root/'runs/guardtel_calibration/mean_cutoff_v1';out.parent.mkdir(parents=True)
            public=root/'docs/results/mean_cutoff_v1';observed=[]
            def fake_git(args,**kwargs):
                return b'' if args[1]=='status' else ('a'*40 if args[1]=='rev-parse' else runner.UPSTREAM_COMMIT)+'\n'
            def fake_worker(role):
                self.assertTrue((out/'model_seal.json').exists());self.assertNotIn('raw',observed)
                p=payload(queries[role],role,study,old,digest(directory/(role+'.json')))
                if role=='cutoff_test':
                    runner.verify_seal(out,'cutoff_seal.json',runner.CUTOFF_FILES,'test_features_collected')
                    observed.append('test_after_cutoff')
                    params=json.loads((out/'parameters.json').read_text())
                    p['frozen']=policy.freeze(queries[role],p['features'],p['auxiliary'],p['value_features'],old,params['new_rule'])
                else:observed.append('calibration')
                write_new(out/(role+'_synthetic.json'),p);(out/(role+'_worker.log')).write_text('invented worker')
            def fake_reference(*args):
                runner.read_sealed(out,queries,study,old);observed.append('raw')
                return [fixtures.row()]*20000,'b'*64
            def fake_labels(rows,qs):
                observed.append('labels_'+str(len(qs)))
                return [dict(query_id=q['id'],truth=20,truth_defined=True,truth_support=100) for q in qs]
            with (patch.multiple(runner,ROOT=root,DIRECTORY=directory,OUT=out,ATTEMPT=out.with_suffix('.attempt.json'),PUBLIC=public,REPORT=root/'docs/report.md'),
                  patch.object(runner,'load',return_value=(study,old,queries,manifest)),patch.object(runner,'verify_bundle'),
                  patch.object(runner.subprocess,'check_output',side_effect=fake_git),patch.object(runner,'worker',side_effect=fake_worker),
                  patch.object(runner.platform,'platform',return_value='invented'),patch.object(runner.metadata,'version',return_value='invented'),
                  patch('guardtel.offline_oracle.read_reference',side_effect=fake_reference),patch('guardtel.offline_oracle.labels',side_effect=fake_labels),
                  contextlib.redirect_stdout(io.StringIO())):
                runner.run()
                with self.assertRaises(FileExistsError):runner.run()
            self.assertEqual(observed,['calibration','test_after_cutoff','raw','labels_360','labels_180'])
            s=json.loads((public/'summary.json').read_text())
            self.assertTrue(s['model_unchanged']);self.assertFalse(s['cutoff_uses_labels']);self.assertFalse(s['final_queries_evaluated'])
            self.assertEqual(s['new_rule']['cutoff']['defined_estimates'],360)


if __name__=='__main__':unittest.main()
