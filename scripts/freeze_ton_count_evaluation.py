"""Write public COUNT definitions/criteria and seal them before real inference."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import ton_count_evaluation as evaluation


def controller():
    spec=importlib.util.spec_from_file_location('ton_count_controller',ROOT/'scripts/run_ton_count_evaluation.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def prepare():
    module=controller();directory=module.DIRECTORY
    if (directory/'queries.json').exists() or (directory/'study.json').exists():raise FileExistsError('Preserve the prepared public protocol')
    old_study=json.loads((ROOT/'configs/evaluation/simple_evidence_v1/study.json').read_text())
    paths=[*old_study['excluded_catalogues'],'configs/evaluation/simple_evidence_v1/queries.json']
    hashes={p:module.digest(ROOT/p) for p in paths}
    excluded=[q for p in paths for q in json.loads((ROOT/p).read_text())['queries']]
    records=evaluation.public_workload(excluded)
    private,construction=module.verify_construction()
    study=dict(version=1,scope='frozen_public_benchmark_ton_COUNT_v1',construction_seed=evaluation.SEED,
        query_count=180,queries_per_slice=60,prior_canonical_count=2264,excluded_catalogues=hashes,
        method_plan_path='configs/evaluation/count_comparison_v1/plan.json',
        method_plan_sha256=module.digest(ROOT/'configs/evaluation/count_comparison_v1/plan.json'),
        candidate_construction_receipt_sha256=module.digest(module.CANDIDATES/'completion.json'),
        measurements={m['identifier']:{k:m[k] for k in ('sha256','bytes','kind','epsilon')} for m in construction['measurements']},
        runtime=module.runtime(),runtime_disk=construction['runtime_disk'],parallel_workers=2,
        real_reference_access_after_seal_only=True,noise_reconstruction_allowed=False,target_calibration_allowed=False,
        role_order=list(evaluation.ROLES),
        criteria=dict(descriptive_serious_rate_ceiling=.05,serious_error_definition='abs(answer-truth)/max(truth,1) > 0.5',
            minimum_additional_within_tolerance_answers=9,materiality='5 percentage points of the fixed 180-query catalogue',
            hybrid_primary='At least 9 more within-tolerance answers than the best eligible predeclared full-budget summary policy; positive answers, <=5% serious errors and all caps required',
            learned_additional='At least 9 additional within-tolerance answers versus eligible simple hybrid, while meeting target/caps',
            reliability_tradeoff='Eligible hybrid while generator-only is ineligible is reported as a tradeoff, not coverage/error dominance',
            adaptive_same_state='Containment invariant; not an empirical novelty/success claim',
            inference='Descriptive criteria only; no iid-query, significance, independent-network or future-risk claim'),
        generator_scope='Fixed full eight-field retention baseline, not optimized COUNT-only or SOTA; no optimality claim',
        interpretation_limits=[
            'COUNT-only structured source-level diagnostic, not a representative deployment workload',
            'All methods use the same source cohort used to construct the retained measurements; no held-out-record or independence claim',
            'Fixed full eight-field generator uses budget on numeric tables irrelevant to this catalogue; no best-COUNT-generator claim',
            'The two adaptive summary controls are predeclared pure postprocessing; same-state hybrid certificate coverage is contained algebraically',
            'Exact public-benchmark utility outputs are a nonprivate release channel; the complete publication is not epsilon-2 or epsilon-6 private',
            'OpenDP contrib, trusted-host/Python file-boundary assumptions and incomplete OS deployment closure remain unresolved',
            'Historical learned-prior training compute is unknown; no full lifecycle efficiency claim',
            'One fixed noisy construction and fixed postprocessing seeds; no model/noise/threshold retuning or rerolls'])
    directory.mkdir(parents=True,exist_ok=True)
    module.write(directory/'queries.json',dict(scope='fresh_public_COUNT_definitions_only',records=records))
    module.write(directory/'study.json',study)
    print('Prepared 180 public queries and success criteria without target inference or labels.')


def seal():
    module=controller();directory=module.DIRECTORY
    names=[str(directory.relative_to(ROOT)/p) for p in ('queries.json','study.json')]
    names.extend(('configs/evaluation/count_comparison_v1/plan.json','docs/studies/19_ton_count_evaluation/PROTOCOL.md'))
    module.write(directory/'freeze.json',dict(stage='scientific_freeze_before_any_query_inference_or_reference',
        files={name:module.digest(ROOT/name) for name in names},source_hashes=module.component_sources(),
        predictions_collected=False,reference_opened=False))
    print('Sealed protocol, catalogue, component plan and code; commit before execution.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--phase',choices=('prepare','seal'),required=True)
    args=parser.parse_args();prepare() if args.phase=='prepare' else seal()
