"""New value reliability features and protocol checks on invented inputs only."""
import copy
import contextlib
import io
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from guardtel.calibration_workload import digest,write_new
from guardtel.gate_features import features_from_batches
from guardtel.query_spec import FIELDS,canonical
from guardtel.reliability_score import FEATURES as BASE_FEATURES,VERSION as BASE_VERSION,FUNCTIONS
from guardtel.reliability_score import score as baseline_score,decide_score as baseline_decide
from guardtel.saved_zero_consensus import counts_from_rows
from guardtel import value_features as vf,value_score as vs,value_workload as workload
from guardtel import value_fit,value_protocol
import collect_value_features as collector
import run_value_reliability as runner


def row(value=0,duration=0,protocol=6):
    result={name:0 for name in FIELDS}
    result.update(IN_BYTES=value,FLOW_DURATION_MILLISECONDS=duration,PROTOCOL=protocol)
    return result


def query(i='invented',fn='sum',protocol=6):
    return dict(id=i,aggregate=dict(function=fn,column={
        'count':None,'sum':'IN_BYTES','mean':'FLOW_DURATION_MILLISECONDS'}[fn]),
        predicates=[dict(column='PROTOCOL',operator='eq',value=protocol)])


def bundle(query_value=None,batches=None,auxiliary_rows=None):
    q=query_value or query()
    batches=batches or [[row(10,1),row(0,0)],[row(10,1),row(0,0)]]
    auxiliary_rows=auxiliary_rows or {'43':[row(10,2),row(10,2)],'44':[row(0,0),row(40,6)]}
    primary=features_from_batches(batches,[q],4)[0]
    auxiliary=dict(query_id=q['id'],support_by_training_seed={
        seed:counts_from_rows(rows,[q])[q['id']] for seed,rows in auxiliary_rows.items()})
    value=vf.collect_value_features(batches,[q],auxiliary_rows,reference_rows=4)[0]
    return q,primary,auxiliary,value


def score_model(mode='combined',intercept=0):
    names=list(vs.features_for(mode))
    return dict(version=vs.VERSION,features=names,mode=mode,models={
        fn:dict(center=[0.0]*len(names),scale=[1.0]*len(names),weights=[0.0]*len(names),intercept=intercept)
        for fn in FUNCTIONS})


def baseline_rule():
    return dict(model=dict(version=BASE_VERSION,features=list(BASE_FEATURES),mode='per_aggregate',
                models={fn:dict(center=[0.0]*len(BASE_FEATURES),scale=[1.0]*len(BASE_FEATURES),
                                weights=[0.0]*len(BASE_FEATURES),intercept=0.0) for fn in FUNCTIONS}),
                thresholds={fn:.5 for fn in FUNCTIONS})


def training_fixture():
    queries,primary,auxiliary,values,labels=[],[],[],[],[]
    for family_index,column in enumerate(('PROTOCOL','L4_SRC_PORT','L4_DST_PORT','IN_BYTES','OUT_BYTES','IN_PKTS')):
        for fn in FUNCTIONS:
            for bad in (0,1):
                i=f'invented_{family_index}_{fn}_{bad}'
                q=query(i,fn);q['predicates']=[dict(column=column,operator='ge',value=bad)]
                f=dict(query_id=i,estimate=20.0,defined=True,support_min=4,support_total=20,
                       relative_se=.3 if bad else .01,replicates=5,sample_rows=20480)
                a=dict(query_id=i,support_by_training_seed={'43':20,'44':20})
                v=dict(query_id=i,auxiliary_estimates_by_training_seed={'43':20.0,'44':20.0},
                       primary_concentration=dict(applicable=fn!='count',positive_total=fn!='count',
                         effective_contributors=20.0 if fn!='count' else None,
                         maximum_share=.05 if fn!='count' else None))
                queries.append(q);primary.append(f);auxiliary.append(a);values.append(v)
                labels.append(dict(query_id=i,truth=100.0 if bad else 20.0,
                                   truth_defined=True,truth_support=100 if bad else 20))
    return queries,primary,auxiliary,values,labels


CONFIG=dict(l2_penalty=.1,gradient_steps=2000,learning_rate=.2,cv_folds=5)


class ValueFeatureTests(unittest.TestCase):
    def test_hand_calculated_sum_disagreement_and_concentration(self):
        q,p,a,v=bundle()
        self.assertEqual(p['estimate'],20)
        self.assertEqual(v['auxiliary_estimates_by_training_seed'],{'43':40,'44':80})
        self.assertEqual(v['primary_concentration'],dict(applicable=True,positive_total=True,
                         effective_contributors=2.0,maximum_share=.5))
        vector=vs.vector(q,p,a,v,'combined');by_name=dict(zip(vs.features_for('combined'),vector))
        self.assertAlmostEqual(by_name['log_estimate_range'],math.log1p(80)-math.log1p(20))
        self.assertAlmostEqual(by_name['primary_aux_log_gap_max'],math.log1p(80)-math.log1p(20))
        self.assertAlmostEqual(by_name['log_effective_contributors'],math.log1p(2))
        self.assertEqual(by_name['maximum_share'],.5)

    def test_mean_uses_unscaled_estimates_and_qualifying_value_concentration(self):
        q,p,a,v=bundle(query('invented_mean','mean'))
        self.assertEqual(p['estimate'],.5)
        self.assertEqual(v['auxiliary_estimates_by_training_seed'],{'43':2,'44':3})
        self.assertEqual(v['primary_concentration']['effective_contributors'],2)
        self.assertEqual(v['primary_concentration']['maximum_share'],.5)
        self.assertTrue(all(math.isfinite(x) for x in vs.vector(q,p,a,v,'combined')))

    def test_uniform_dominant_zero_and_empty_contribution_cases(self):
        q=query()
        cases=[([[row(5),row(5)],[row(5),row(5)]],4,.25),
               ([[row(30),row(0)],[row(0),row(0)]],1,1)]
        for batches,ess,share in cases:
            _,_,_,v=bundle(q,batches=batches)
            self.assertAlmostEqual(v['primary_concentration']['effective_contributors'],ess)
            self.assertAlmostEqual(v['primary_concentration']['maximum_share'],share)
        for q0,batches in [(query('zero','sum'),[[row(),row()],[row(),row()]]),
                           (query('empty','mean',protocol=17),[[row(),row()],[row(),row()]])]:
            q0,p,a,v=bundle(q0,batches=batches)
            c=v['primary_concentration'];self.assertFalse(c['positive_total'])
            self.assertIsNone(c['effective_contributors']);self.assertIsNone(c['maximum_share'])
            self.assertTrue(all(math.isfinite(x) for x in vs.vector(q0,p,a,v,'combined')))

    def test_concentration_is_invariant_to_common_value_units(self):
        batches=[[row(3,2),row(1,1)],[row(5,4),row(0,0)]]
        _,_,_,original=bundle(batches=batches)
        scaled=[[dict(r,IN_BYTES=r['IN_BYTES']*1000) for r in b] for b in batches]
        _,_,_,changed=bundle(batches=scaled)
        self.assertEqual(original['primary_concentration'],changed['primary_concentration'])

    def test_count_keeps_all_extra_value_predictors_zero(self):
        q,p,a,v=bundle(query('invented_count','count'))
        self.assertEqual(v['primary_concentration'],dict(applicable=False,positive_total=False,
                         effective_contributors=None,maximum_share=None))
        for mode in ('disagreement','concentration','combined'):
            vector=vs.vector(q,p,a,v,mode)
            self.assertEqual(vector[len(BASE_FEATURES):],[0.0]*(len(vector)-len(BASE_FEATURES)))

    def test_partial_auxiliary_mean_absence_is_explicit_and_not_a_finite_zero(self):
        q,p,a,v=bundle(query('partial_mean','mean',17),
                        auxiliary_rows={'43':[row(10,2,17),row(10,4,17)],'44':[row(),row()]})
        self.assertEqual(v['auxiliary_estimates_by_training_seed'],{'43':3,'44':None})
        vector=vs.vector(q,p,a,v,'disagreement')
        self.assertEqual(dict(zip(vs.features_for('disagreement'),vector))['aux_undefined_fraction'],.5)
        changed=copy.deepcopy(v);changed['auxiliary_estimates_by_training_seed']['44']=0
        with self.assertRaises(ValueError):vs.vector(q,p,a,changed,'disagreement')

    def test_strict_schema_rejects_labels_invalid_numbers_and_identity_drift(self):
        q,p,a,v=bundle()
        for key in ('truth','truth_support','error'):
            with self.assertRaises(ValueError):vf.validate_value_feature(dict(v,**{key:1}))
        for invalid in (float('nan'),-1,True):
            changed=copy.deepcopy(v);changed['auxiliary_estimates_by_training_seed']['43']=invalid
            with self.assertRaises(ValueError):vf.validate_value_feature(changed)
        with self.assertRaises(ValueError):vs.vector(q,p,a,dict(v,query_id='wrong'),'combined')
        changed=copy.deepcopy(v);changed['primary_concentration']['maximum_share']=1.1
        with self.assertRaises(ValueError):vf.validate_value_feature(changed)
        with self.assertRaises(ValueError):vf.index_value_features([v,v],[q['id']])

    def test_modes_have_fixed_features_and_models_reject_label_or_dimension_changes(self):
        q,p,a,v=bundle()
        for mode in ('disagreement','concentration','combined'):
            model=score_model(mode);self.assertEqual(vs.score(q,p,a,v,model),.5)
            self.assertEqual(len(vs.vector(q,p,a,v,mode)),len(vs.features_for(mode)))
            for kind in ('truth','dimension','nonfinite'):
                changed=copy.deepcopy(model)
                if kind=='truth':changed['models']['sum']['truth']=1
                if kind=='dimension':changed['models']['sum']['weights'].pop()
                if kind=='nonfinite':changed['models']['sum']['scale'][0]=float('nan')
                with self.assertRaises(ValueError):vs.validate_model(changed)
        with self.assertRaises(ValueError):vs.features_for('unregistered_search_mode')

    def test_undefined_estimate_abstains_and_defined_estimate_is_never_corrected(self):
        q,p,a,v=bundle();m=score_model();thresholds={fn:1 for fn in FUNCTIONS}
        decision=vs.decide_score(q,p,a,v,m,thresholds)
        self.assertTrue(decision['answer']);self.assertEqual(decision['estimate'],p['estimate'])
        decision=vs.decide_score(q,p,a,v,m,{fn:.4 for fn in FUNCTIONS})
        self.assertFalse(decision['answer']);self.assertIsNone(decision['estimate'])
        q,p,a,v=bundle(query('empty_mean','mean',17))
        decision=vs.decide_score(q,p,a,v,m,thresholds)
        self.assertFalse(decision['answer']);self.assertEqual(decision['reason'],'undefined_estimate')
        self.assertIsNone(decision['estimate'])


class ValueWorkloadTests(unittest.TestCase):
    def test_deterministic_balanced_public_build_excludes_canonical_identities(self):
        initial=workload.build([])
        reserved=[dict(q,id=f'renamed_prior_{i}') for i,q in enumerate(initial[:12])]
        queries=workload.build(reserved)
        self.assertEqual(queries,workload.build(list(reversed(reserved))))
        self.assertEqual(len(queries),180);self.assertEqual(len({canonical(q) for q in queries}),180)
        self.assertFalse({canonical(q) for q in queries}&{canonical(q) for q in reserved})
        for arity in (1,2,3):
            for fn in FUNCTIONS:
                self.assertEqual(sum(len(q['predicates'])==arity and q['aggregate']['function']==fn for q in queries),20)

    def test_workload_hash_scope_and_existing_output_guards(self):
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)/'package';directory.mkdir()
            with patch.object(workload,'excluded_catalogues',side_effect=AssertionError('Read before refusal')):
                with self.assertRaises(FileExistsError):workload.prepare(directory)
            study=copy.deepcopy(workload.STUDY);queries=workload.build([])
            write_new(directory/'study.json',study)
            write_new(directory/'queries.json',dict(role=workload.ROLE,queries=queries))
            write_new(directory/'manifest.json',dict(version=1,scope='fresh_query_development_only',
                      sha256={n:digest(directory/n) for n in ('study.json','queries.json')},
                      exclusion_catalogues_sha256={},reserved_before_new_feature_or_truth_inspection=True,
                      final_outcome_values_used=False,unseen_field_families_claimed=False))
            self.assertEqual(len(workload.load(directory)[1]),180)
            (directory/'queries.json').write_text('{}')
            with self.assertRaises(ValueError):workload.load(directory)


class ValueFitProtocolTests(unittest.TestCase):
    def test_family_folds_are_deterministic_and_keep_all_aggregates_together(self):
        qs,_,_,_,_=training_fixture();folds=value_fit.grouped_folds(qs)
        self.assertEqual(folds,value_fit.grouped_folds(list(reversed(qs))))
        groups={}
        for q in qs:
            family=tuple(sorted(p['column'] for p in q['predicates']))
            groups.setdefault(family,set()).add(folds[q['id']])
        self.assertTrue(all(len(f)==1 for f in groups.values()))
        self.assertEqual(set(folds.values()),set(range(5)))

    def test_fit_and_selection_refuse_noncalibration_roles_before_input_access(self):
        with self.assertRaises(ValueError):value_fit.fit_mode(None,None,None,None,None,CONFIG,mode='combined',role='validation')
        with self.assertRaises(ValueError):value_fit.select_mode(None,None,None,None,None,CONFIG,None,role='fresh_development')

    def test_fixed_mode_selection_tie_order_and_training_only_fit(self):
        qs,fs,aux,values,truth=training_fixture()
        selected,details=value_fit.select_mode(qs,fs,aux,values,truth,CONFIG,baseline_rule(),role='calibration')
        self.assertEqual(selected['selected_mode'],'disagreement')
        self.assertEqual(set(selected['oof_metrics_by_mode']),{'disagreement','concentration','combined'})
        reversed_selection,_=value_fit.select_mode(list(reversed(qs)),list(reversed(fs)),list(reversed(aux)),
              list(reversed(values)),list(reversed(truth)),CONFIG,baseline_rule(),role='calibration')
        self.assertEqual(reversed_selection['selected_mode'],selected['selected_mode'])
        self.assertEqual(reversed_selection['quotas'],selected['quotas'])
        self.assertEqual({m:s['serious_answered'] for m,s in reversed_selection['oof_metrics_by_mode'].items()},
                         {m:s['serious_answered'] for m,s in selected['oof_metrics_by_mode'].items()})
        model,diagnostics=value_fit.fit_mode(qs,fs,aux,values,truth,CONFIG,mode=selected['selected_mode'],role='calibration')
        self.assertEqual(model['mode'],'disagreement');vs.validate_model(model)
        for detail in diagnostics.values():self.assertTrue(math.isfinite(detail['objective']))

    def test_optimizer_and_family_count_cannot_be_retuned_silently(self):
        qs,fs,aux,values,truth=training_fixture()
        changed=dict(CONFIG,gradient_steps=1)
        with self.assertRaises(ValueError):value_fit.fit_mode(qs,fs,aux,values,truth,changed,mode='combined')
        with self.assertRaises(ValueError):value_fit.grouped_folds(qs[:12])
        with self.assertRaises(ValueError):value_fit.grouped_folds(qs+[qs[0]])

    def test_frozen_sets_use_equal_aggregate_quotas_and_keep_points_unchanged(self):
        qs,fs,aux,values,truth=training_fixture();model=score_model()
        thresholds=value_protocol.thresholds_from_calibration(qs,fs,aux,values,model,target=.5)
        frozen=value_protocol.freeze_decisions(qs,fs,aux,values,baseline_rule(),model,thresholds)
        by_id={q['id']:q for q in qs}
        for name,ids in frozen['matched']['answer_sets'].items():
            for fn,count in frozen['matched']['quotas'].items():
                self.assertEqual(sum(by_id[i]['aggregate']['function']==fn for i in ids),count)
        self.assertEqual(len(frozen['fixed_sets']['candidate']),len(qs))
        self.assertTrue(all(t==.5 for t in thresholds.values()))

    def test_preserved_count_component_matches_original_scores_without_mutating_inputs(self):
        qs,fs,aux,values,_=training_fixture();model=score_model();baseline=baseline_rule()
        baseline['model']['models']['count']['weights'][0]=.4
        baseline['model']['models']['count']['intercept']=-.2
        baseline['thresholds']['count']=.7
        thresholds={fn:.4 for fn in FUNCTIONS};snapshot=copy.deepcopy((model,thresholds,baseline))
        updated,cutoffs=value_protocol.preserve_count_component(model,thresholds,baseline)
        self.assertEqual(snapshot,(model,thresholds,baseline))
        self.assertEqual(cutoffs['count'],.7);self.assertEqual(cutoffs['sum'],.4)
        self.assertEqual(updated['models']['sum'],model['models']['sum'])
        for q,f,a,v in zip(qs,fs,aux,values):
            if q['aggregate']['function']!='count':continue
            self.assertEqual(vs.score(q,f,a,v,updated),baseline_score(q,f,a,baseline['model']))
            self.assertEqual(vs.decide_score(q,f,a,v,updated,cutoffs)['answer'],
                             baseline_decide(q,f,a,baseline['model'],baseline['thresholds'])['answer'])

    def test_fresh_payload_requires_frozen_rule_and_rejects_budget_label_or_set_drift(self):
        qs,fs,aux,values,_=training_fixture();model=score_model();baseline=baseline_rule()
        thresholds=value_protocol.thresholds_from_calibration(qs,fs,aux,values,model)
        frozen=value_protocol.freeze_decisions(qs,fs,aux,values,baseline,model,thresholds)
        payload=dict(role='fresh_development',reference_rows=20000,inference_seeds=list(workload.INFERENCE_SEEDS),
                     rows_per_seed=4096,workload_sha256='d'*64,model_artifact_version='native_nonprivate_seed42_v1',
                     fresh_primary_inference=True,auxiliary_backend='saved_synthetic_outputs',raw_truth_reads_denied=True,
                     features=fs,auxiliary=aux,value_features=values,frozen=frozen)
        self.assertEqual(value_protocol.validate_payload(payload,qs,workload.STUDY,'d'*64,baseline,model,thresholds),payload)
        with self.assertRaises(ValueError):value_protocol.validate_payload(payload,qs,workload.STUDY,'d'*64,baseline)
        for kind in ('role','seed','label','set'):
            changed=copy.deepcopy(payload)
            if kind=='role':changed['role']='final'
            if kind=='seed':changed['inference_seeds'][0]=42
            if kind=='label':changed['value_features'][0]['truth_support']=5
            if kind=='set':changed['frozen']['matched']['answer_sets']['candidate'].pop()
            with self.assertRaises(ValueError):value_protocol.validate_payload(changed,qs,workload.STUDY,'d'*64,baseline,model,thresholds)
        calibration={k:v for k,v in payload.items() if k!='frozen'}
        calibration.update(role='calibration',inference_seeds=[104729,130363,155921,181081,206369])
        value_protocol.validate_payload(calibration,qs,workload.STUDY,'d'*64,baseline)

    def test_undefined_mean_is_excluded_from_all_answer_sets_and_quota_rankings(self):
        qs,fs,aux,values,_=training_fixture();index=next(j for j,q in enumerate(qs) if q['aggregate']['function']=='mean')
        fs[index].update(estimate=None,defined=False,support_min=0,support_total=0,relative_se=None)
        values[index]['primary_concentration'].update(positive_total=False,effective_contributors=None,maximum_share=None)
        frozen=value_protocol.freeze_decisions(qs,fs,aux,values,baseline_rule(),score_model(),{fn:1 for fn in FUNCTIONS})
        absent=qs[index]['id']
        for ids in frozen['fixed_sets'].values():self.assertNotIn(absent,ids)
        for ids in frozen['matched']['answer_sets'].values():self.assertNotIn(absent,ids)

    def test_actual_child_guard_denies_truth_old_runs_raw_and_final_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'public.json').write_text('public')
            code='''import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from collect_value_features import protect
root=Path(sys.argv[2]);protect(root,root/'runs/new',root/'runs/serving/bundle')
for name in ('a_truth.json','data/raw.csv','runs/old/features.json','runs/guardtel_final/x.json','docs/results/old/summary.json','configs/evaluation/query_split_v1/final_queries.json'):
 try:(root/name).read_text()
 except PermissionError:pass
 else:raise AssertionError(name)
assert (root/'public.json').read_text()=='public'
'''
            subprocess.run([sys.executable,'-B','-S','-c',code,str(ROOT/'scripts'),str(root)],check=True)

    def test_existing_collector_output_refuses_before_guard_or_generator_import(self):
        with patch.object(Path,'exists',return_value=True),patch.object(collector,'protect',side_effect=AssertionError('Guard/model touched')):
            with self.assertRaises(FileExistsError):collector.collect(ROOT/'runs/invented','calibration')
            with self.assertRaises(FileExistsError):collector.collect(ROOT/'runs/invented','fresh_development')
            with self.assertRaises(ValueError):collector.collect(ROOT/'runs/invented','final')

    def test_selection_and_decision_seals_reject_tampering_before_truth(self):
        qs,fs,aux,values,_=training_fixture();model=score_model();thresholds={fn:.5 for fn in FUNCTIONS}
        baseline=baseline_rule();frozen=value_protocol.freeze_decisions(qs,fs,aux,values,baseline,model,thresholds)
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp);directory=out/'public_queries';directory.mkdir()
            write_new(directory/'queries.json',dict(role='fresh_development',queries=qs));sha=digest(directory/'queries.json')
            for name in runner.SELECTION_FILES:
                if name.endswith('.log'):(out/name).write_text('invented log')
                else:write_new(out/name,{})
            (out/'candidate.json').write_text(json.dumps(dict(selected_mode='combined',model=model,thresholds=thresholds)))
            (out/'selection.json').write_text(json.dumps(dict(selected_mode='combined')))
            write_new(out/'selection_seal.json',dict(fresh_features_collected=False,
                      sha256={n:digest(out/n) for n in runner.SELECTION_FILES}))
            payload=dict(role='fresh_development',reference_rows=20000,inference_seeds=list(workload.INFERENCE_SEEDS),
                         rows_per_seed=4096,workload_sha256=sha,model_artifact_version='native_nonprivate_seed42_v1',
                         fresh_primary_inference=True,auxiliary_backend='saved_synthetic_outputs',raw_truth_reads_denied=True,
                         features=fs,auxiliary=aux,value_features=values,frozen=frozen)
            write_new(out/'fresh_synthetic.json',payload);(out/'fresh_worker.log').write_text('invented worker')
            write_new(out/'decision_seal.json',dict(fresh_raw_reference_opened=False,
                      sha256={n:digest(out/n) for n in runner.DECISION_FILES}))
            with patch.object(runner,'DIRECTORY',directory):
                self.assertEqual(runner.read_sealed(out,qs,workload.STUDY,baseline,model,thresholds),payload)
                original=(out/'fresh_synthetic.json').read_bytes();(out/'fresh_synthetic.json').write_text('{}')
                with self.assertRaises(ValueError):runner.read_sealed(out,qs,workload.STUDY,baseline,model,thresholds)
                (out/'fresh_synthetic.json').write_bytes(original)
                (out/'candidate.json').write_text('{}')
                with self.assertRaises(ValueError):runner.read_sealed(out,qs,workload.STUDY,baseline,model,thresholds)

    def test_existing_controller_attempt_refuses_before_git_worker_or_fitting(self):
        with (patch.object(Path,'exists',return_value=True),patch.object(runner.subprocess,'check_output') as git,
              patch.object(runner,'worker',side_effect=AssertionError('Inference touched')),
              patch.object(runner,'select_mode',side_effect=AssertionError('Fitting touched'))):
            with self.assertRaises(FileExistsError):runner.run()
            git.assert_not_called()

    def test_controller_lifecycle_selects_before_fresh_features_and_seals_before_raw_truth(self):
        cal_q,cal_f,cal_a,cal_v,cal_t=training_fixture();baseline=baseline_rule()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);directory=root/'configs/evaluation/value_reliability_v1';directory.mkdir(parents=True)
            study=copy.deepcopy(workload.STUDY);study['reference_sha256']='b'*64
            fresh_q=workload.build([]);write_new(directory/'queries.json',dict(role=workload.ROLE,queries=fresh_q))
            write_new(directory/'study.json',study);write_new(directory/'manifest.json',{})
            for name in runner.SOURCES:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
                if not p.exists():p.write_text('invented source')
            cal_path=root/'configs/evaluation/calibration_v1/calibration.json'
            cal_path.write_text(json.dumps(dict(role='calibration',queries=cal_q)))
            base_path=root/'configs/evaluation/reliability_unseen_v1/operating_rule.json';base_path.write_text(json.dumps(baseline))
            (root/'docs/datasets/nf_unsw_nb15_v2_profile.json').write_text(json.dumps(dict(selected_sha256='b'*64)))
            old_primary=root/'runs/guardtel_calibration/fresh_v1/calibration_features.json';old_primary.parent.mkdir(parents=True)
            write_new(old_primary,dict(features=cal_f))
            old_aux=root/'runs/guardtel_calibration/saved_zero_consensus_v1/auxiliary_features.json';old_aux.parent.mkdir()
            write_new(old_aux,dict(features=cal_a))
            oracle=root/'runs/guardtel_calibration/oracle_v1';oracle.mkdir()
            write_new(oracle/'calibration_truth.json',dict(role='calibration',workload_sha256=digest(cal_path),labels=cal_t,
                      reference_rows=20000,reference_sha256='b'*64))
            write_new(oracle/'manifest.json',dict(reference_sha256='b'*64,reference_rows=20000,
                      privacy_guarantee_claimed=False,final_queries_evaluated=False,
                      workload_manifest_sha256=digest(cal_path.parent/'manifest.json'),
                      sha256={'calibration':digest(oracle/'calibration_truth.json')}))
            bundle_root=root/'runs/serving/consensus_v1';bundle_root.mkdir(parents=True);write_new(bundle_root/'manifest.json',{})
            out=root/'runs/guardtel_calibration/value_reliability_v1'
            public=root/'docs/results/value_reliability_v1';public.parent.mkdir(parents=True)
            report=root/'docs/VALUE_RELIABILITY_RESULTS.md';observed=[]

            def make_payload(qs,fs,aux,values,role,sha):
                return dict(role=role,reference_rows=20000,
                    inference_seeds=([104729,130363,155921,181081,206369] if role=='calibration' else study['inference_seeds']),
                    rows_per_seed=4096,workload_sha256=sha,model_artifact_version='native_nonprivate_seed42_v1',
                    fresh_primary_inference=True,auxiliary_backend='saved_synthetic_outputs',raw_truth_reads_denied=True,
                    features=fs,auxiliary=aux,value_features=values)

            def fake_worker(role):
                if role=='calibration':
                    observed.append('calibration_features')
                    write_new(out/'calibration_synthetic.json',make_payload(cal_q,cal_f,cal_a,cal_v,role,digest(cal_path)))
                    (out/'calibration_worker.log').write_text('invented calibration worker')
                else:
                    candidate=runner.read_selection(out);observed.append('fresh_features_after_selection')
                    fs=[];aux=[];values=[]
                    for j,q in enumerate(fresh_q):
                        fn=q['aggregate']['function'];i=q['id']
                        fs.append(dict(cal_f[j%len(cal_f)],query_id=i))
                        aux.append(dict(cal_a[j%len(cal_a)],query_id=i))
                        values.append(dict(query_id=i,auxiliary_estimates_by_training_seed={'43':20.0,'44':20.0},
                            primary_concentration=dict(applicable=fn!='count',positive_total=fn!='count',
                            effective_contributors=20.0 if fn!='count' else None,maximum_share=.05 if fn!='count' else None)))
                    payload=make_payload(fresh_q,fs,aux,values,role,digest(directory/'queries.json'))
                    payload['frozen']=value_protocol.freeze_decisions(fresh_q,fs,aux,values,baseline,candidate['model'],candidate['thresholds'])
                    write_new(out/'fresh_synthetic.json',payload);(out/'fresh_worker.log').write_text('invented fresh worker')

            def fake_reference(*args):
                candidate=runner.read_selection(out)
                runner.read_sealed(out,fresh_q,study,baseline,candidate['model'],candidate['thresholds'])
                observed.append('raw_truth_after_both_seals')
                return [{key:0 for key in FIELDS}]*20000,'b'*64

            def fake_labels(rows,qs):
                observed.append('truth_computed_once')
                return [dict(query_id=q['id'],truth=20.0,truth_defined=True,truth_support=20) for q in qs]

            def fake_git(args,**kwargs):
                if args[1]=='status':return b''
                return ('a'*40 if args[1]=='rev-parse' else runner.UPSTREAM_COMMIT)+'\n'

            with (patch.multiple(runner,ROOT=root,DIRECTORY=directory,OUT=out,ATTEMPT=out.with_suffix('.attempt.json'),
                                 PUBLIC=public,REPORT=report,BASE_RULE=base_path),
                  patch.object(runner,'load',return_value=(study,fresh_q,{})),
                  patch.object(runner,'verify_bundle',return_value={'manifest':{'artifact_version':'invented'}}),
                  patch.object(runner.subprocess,'check_output',side_effect=fake_git),
                  patch.object(runner.platform,'platform',return_value='invented'),
                  patch.object(runner.metadata,'version',return_value='invented'),
                  patch.object(runner,'worker',side_effect=fake_worker),
                  patch('guardtel.offline_oracle.read_reference',side_effect=fake_reference),
                  patch('guardtel.offline_oracle.labels',side_effect=fake_labels),
                  contextlib.redirect_stdout(io.StringIO())):
                runner.run()
                with self.assertRaises(FileExistsError):runner.run()
            self.assertEqual(observed,['calibration_features','fresh_features_after_selection','raw_truth_after_both_seals','truth_computed_once'])
            summary=json.loads((public/'summary.json').read_text())
            self.assertFalse(summary['final_queries_evaluated']);self.assertFalse(summary['threshold_refitting_on_fresh_data'])
            self.assertFalse(summary['point_estimates_changed']);self.assertFalse(summary['conditional_resource_gate_passed'])


if __name__=='__main__':unittest.main()
