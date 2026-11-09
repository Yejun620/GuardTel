"""Defined-denominator calibration repair on invented examples only."""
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
from guardtel import mean_calibration as calibration,mean_policy as policy,mean_workload as workload
from guardtel.calibration_workload import digest,write_new
from guardtel.value_fit import grouped_folds
from guardtel.reliability_score import decide_score as legacy_decide
import run_mean_design as runner
import collect_mean_design as collector


def data():
    qs,fs,aux,values,labels=fixtures.training_fixture()
    for q,f,v in zip(qs,fs,values):
        bad=q['id'].endswith('_1');f['relative_se']=.1
        if q['aggregate']['function']=='mean' and bad:v['auxiliary_estimates_by_training_seed']={'43':100,'44':100}
    oof=dict(fold_assignment=grouped_folds(qs),modes={})
    for mode in ('disagreement','concentration','combined'):
        oof['modes'][mode]=dict(scores={q['id']:(.9 if q['id'].endswith('_1') else .1) if mode=='disagreement'
                                    else (.1 if q['id'].endswith('_1') else .9) if mode=='concentration' else .5 for q in qs})
    return qs,fs,aux,values,labels,oof


def original_candidate():
    base=fixtures.baseline_rule();cut=calibration.cutoff_from_defined([.5]*12)
    return dict(basis='baseline',model=base['model'],cutoff=cut)


class MeanDesignTests(unittest.TestCase):
    def test_half_defined_is_fifteen_not_all_thirty(self):
        cutoff=calibration.cutoff_from_defined([i/30 for i in range(30)])
        self.assertEqual(cutoff['requested_quota'],15)
        self.assertEqual(cutoff['calibration_accepted'],15)
        self.assertEqual(cutoff['calibration_rejected'],15)
        self.assertEqual(cutoff['denominator'],'defined_estimates')

    def test_boundary_ties_never_force_full_acceptance(self):
        all_tied=calibration.cutoff_from_defined([.5]*30)
        self.assertEqual(all_tied['calibration_accepted'],0)
        self.assertEqual(all_tied['quota_shortfall_due_to_ties'],15)
        self.assertFalse(all_tied['score_ranking_informative'])
        crossed=calibration.cutoff_from_defined([.1]*10+[.5]*20)
        self.assertEqual(crossed['calibration_accepted'],10)
        self.assertEqual(crossed['calibration_rejected'],20)

    def test_no_headroom_nonfinite_or_retuned_fraction_is_rejected(self):
        for values in ([],[.2],[float('nan'),.5],[-.2,.5],[.2,2]):
            with self.assertRaises(ValueError):calibration.cutoff_from_defined(values)
        with self.assertRaises(ValueError):calibration.cutoff_from_defined([.1,.2],.75)

    def test_mean_oof_rankings_can_now_change_feature_selection(self):
        qs,fs,aux,values,labels,oof=data()
        selected,details=calibration.select(qs,fs,aux,values,labels,fixtures.CONFIG,fixtures.baseline_rule(),oof)
        self.assertEqual(selected['defined_means'],12);self.assertEqual(selected['quota'],6)
        self.assertEqual(selected['selected_basis'],'disagreement')
        self.assertEqual(selected['oof']['disagreement']['metrics']['serious_answered'],0)
        self.assertEqual(selected['oof']['concentration']['metrics']['serious_answered'],6)
        self.assertTrue(all(r['accepted_defined']==6 and r['rejected_defined']==6 for r in selected['oof'].values()))

    def test_selection_ties_prefer_baseline_and_refuse_fresh_labels(self):
        qs,fs,aux,values,labels,oof=data()
        for mode in oof['modes']:oof['modes'][mode]['scores']={q['id']:.5 for q in qs}
        selected,_=calibration.select(qs,fs,aux,values,labels,fixtures.CONFIG,fixtures.baseline_rule(),oof)
        self.assertEqual(selected['selected_basis'],'baseline')
        with self.assertRaises(ValueError):calibration.select(None,None,None,None,None,None,None,None,role='fresh')
        with self.assertRaises(ValueError):calibration.fit_selected(None,None,None,None,None,None,None,'baseline',role='fresh')

    def test_fitted_cutoff_and_unchanged_count_sum_decisions(self):
        qs,fs,aux,values,labels,_=data();baseline=fixtures.baseline_rule()
        selected,control,_=calibration.fit_selected(qs,fs,aux,values,labels,fixtures.CONFIG,baseline,'disagreement')
        self.assertLess(selected['cutoff']['calibration_accepted'],selected['cutoff']['defined_estimates'])
        for q,f,a,v in zip(qs,fs,aux,values):
            if q['aggregate']['function']=='mean':continue
            self.assertEqual(policy.decide(q,f,a,v,selected,baseline),legacy_decide(q,f,a,baseline['model'],baseline['thresholds']))

    def test_undefined_mean_always_abstains_and_bad_cutoff_is_rejected(self):
        q,p,a,v=fixtures.bundle(fixtures.query('missing','mean'),batches=[[fixtures.row()],[fixtures.row()]],
                                 auxiliary_rows={'43':[fixtures.row()],'44':[fixtures.row()]})
        p.update(estimate=None,defined=False,support_min=0,support_total=0,relative_se=None)
        v['primary_concentration'].update(positive_total=False,effective_contributors=None,maximum_share=None)
        result=policy.decide(q,p,a,v,original_candidate(),fixtures.baseline_rule())
        self.assertFalse(result['answer']);self.assertIsNone(result['estimate'])
        bad=original_candidate();bad['cutoff']['comparison']='less_or_equal'
        with self.assertRaises(ValueError):policy.decide(q,p,a,v,bad,fixtures.baseline_rule())

    def test_matched_counts_and_constant_score_limitation_are_explicit(self):
        qs,fs,aux,values,_,_=data();indexes=[j for j,q in enumerate(qs) if q['aggregate']['function']=='mean']
        args=([qs[j] for j in indexes],[fs[j] for j in indexes],[aux[j] for j in indexes],[values[j] for j in indexes])
        candidate=original_candidate();snapshot=copy.deepcopy(args)
        frozen=policy.freeze(*args,candidate,candidate,fixtures.baseline_rule())
        self.assertEqual(frozen['matched']['quota'],6)
        self.assertEqual({len(ids) for ids in frozen['matched']['answer_sets'].values()},{6})
        self.assertFalse(frozen['matched']['ranking_comparison_informative'])
        self.assertEqual(frozen['fixed_sets']['candidate'],[])
        self.assertEqual(args,snapshot)

    def test_new_public_workload_is_balanced_excludes_id_spoofing_and_refuses_drift(self):
        queries=workload.build([]);renamed=[dict(q,id='renamed_'+q['id']) for q in queries]
        next_queries=workload.build(renamed)
        from guardtel.query_spec import canonical
        self.assertFalse({canonical(q) for q in queries}&{canonical(q) for q in next_queries})
        self.assertEqual([sum(len(q['predicates'])==a for q in queries) for a in (1,2,3)],[60]*3)
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)/'study'
            with patch.object(workload,'exclusions',return_value=([],{})):workload.prepare(directory)
            workload.load(directory)
            with self.assertRaises(FileExistsError):workload.prepare(directory)
            (directory/'study.json').write_text('{}')
            with self.assertRaises(ValueError):workload.load(directory)

    def test_existing_attempt_refuses_before_fitting_sampling_or_git(self):
        with patch.object(Path,'exists',return_value=True),patch.object(runner.subprocess,'check_output') as git:
            with self.assertRaises(FileExistsError):runner.run()
            with self.assertRaises(FileExistsError):collector.collect(ROOT/'runs/invented')
            git.assert_not_called()

    def test_controller_lifecycle_seals_before_one_invented_truth_computation(self):
        qs,fs,aux,values,labels,oof=data();baseline=fixtures.baseline_rule()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);directory=root/'configs/evaluation/mean_design_v1';directory.mkdir(parents=True)
            fresh=workload.build([]);study=copy.deepcopy(workload.STUDY);study['reference_sha256']='b'*64
            for n,x in (('queries.json',dict(role=study['role'],queries=fresh)),('study.json',study),('manifest.json',{})):write_new(directory/n,x)
            for name in runner.SOURCES:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
                if not p.exists():p.write_text('invented source')
            cal_path=root/'configs/evaluation/calibration_v1/calibration.json';cal_path.write_text(json.dumps(dict(queries=qs)))
            (root/'configs/evaluation/reliability_unseen_v1/operating_rule.json').write_text(json.dumps(baseline))
            old=root/'runs/guardtel_calibration/value_reliability_v1';old.mkdir(parents=True)
            write_new(old/'plan.json',dict(source_hashes={}))
            write_new(old/'calibration_synthetic.json',dict(role='calibration',workload_sha256=digest(cal_path),features=fs,auxiliary=aux,value_features=values))
            write_new(old/'selection_details.json',oof)
            write_new(old/'seal.json',dict(sha256={p.name:digest(p) for p in old.iterdir()}))
            oracle=root/'runs/guardtel_calibration/oracle_v1';oracle.mkdir()
            write_new(oracle/'calibration_truth.json',dict(role='calibration',workload_sha256=digest(cal_path),reference_sha256='b'*64,labels=labels))
            write_new(oracle/'manifest.json',dict(reference_sha256='b'*64,reference_rows=20000,final_queries_evaluated=False,
                      sha256={'calibration':digest(oracle/'calibration_truth.json')}))
            bundle=root/'runs/serving/consensus_v1';bundle.mkdir(parents=True);write_new(bundle/'manifest.json',{})
            out=root/'runs/guardtel_calibration/mean_design_v1';public=root/'docs/results/mean_design_v1'
            candidate=original_candidate();params=dict(candidate=candidate,coverage_control=candidate,fit_diagnostics={})
            selection=dict(selected_basis='baseline',quota=6,defined_means=12,oof={})
            observed=[]
            def fake_git(args,**kwargs):
                return b'' if args[1]=='status' else ('a'*40 if args[1]=='rev-parse' else runner.UPSTREAM_COMMIT)+'\n'
            def fake_worker(*args,**kwargs):
                self.assertTrue((out/'selection_seal.json').exists());observed.append('inference_after_selection')
                indexes=[j for j,q in enumerate(qs) if q['aggregate']['function']=='mean'];prototype=indexes[0]
                new_fs=[dict(fs[prototype],query_id=q['id']) for q in fresh]
                new_aux=[dict(aux[prototype],query_id=q['id']) for q in fresh]
                new_values=[dict(values[prototype],query_id=q['id']) for q in fresh]
                frozen=policy.freeze(fresh,new_fs,new_aux,new_values,candidate,candidate,baseline)
                write_new(out/'synthetic.json',dict(role=study['role'],reference_rows=20000,rows_per_seed=4096,
                          inference_seeds=study['inference_seeds'],workload_sha256=digest(directory/'queries.json'),feature_read_guard=True,
                          features=new_fs,auxiliary=new_aux,value_features=new_values,frozen=frozen))
            def fake_reference(*args):
                runner.read_sealed(out,fresh,study,baseline);observed.append('raw_after_decisions')
                return [fixtures.row()]*20000,'b'*64
            def fake_labels(rows,queries):
                observed.append('truth_computed_once');return [dict(query_id=q['id'],truth=20,truth_defined=True,truth_support=100) for q in queries]
            with (patch.multiple(runner,ROOT=root,DIRECTORY=directory,OUT=out,OLD=old,ATTEMPT=out.with_suffix('.attempt.json'),
                                 PUBLIC=public,REPORT=root/'docs/report.md'),
                  patch.object(runner,'load',return_value=(study,fresh,{})),patch.object(runner,'verify_bundle'),
                  patch.object(runner,'select',return_value=(selection,{})),patch.object(runner,'fit_selected',return_value=(candidate,candidate,{})),
                  patch.object(runner.subprocess,'check_output',side_effect=fake_git),patch.object(runner.subprocess,'run',side_effect=fake_worker),
                  patch.object(runner.platform,'platform',return_value='invented'),patch.object(runner.metadata,'version',return_value='invented'),
                  patch('guardtel.offline_oracle.read_reference',side_effect=fake_reference),patch('guardtel.offline_oracle.labels',side_effect=fake_labels),
                  contextlib.redirect_stdout(io.StringIO())):
                runner.run()
                with self.assertRaises(FileExistsError):runner.run()
            self.assertEqual(observed,['inference_after_selection','raw_after_decisions','truth_computed_once'])
            summary=json.loads((public/'summary.json').read_text())
            self.assertTrue(summary['calibration_design_fixed']);self.assertFalse(summary['final_queries_evaluated'])
            self.assertFalse(summary['matched_comparison']['informative'])


if __name__=='__main__':unittest.main()
