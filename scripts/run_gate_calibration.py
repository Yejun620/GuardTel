"""Run one development calibration/validation pass; final scoring is unavailable."""
import argparse
from importlib import metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import calibration_workload as workload
from guardtel import calibration

SOURCES=['src/guardtel/'+s+'.py' for s in ('query_spec','calibration_workload','offline_oracle',
         'gate_features','feature_boundary','gating','calibration','generator','team_demo')]+[
         'scripts/run_gate_calibration.py','scripts/collect_gate_features.py',
         'docs/GATE_CALIBRATION_PROTOCOL.md','configs/inference/team_model.json',
         'configs/evaluation/calibration_v1/manifest.json',
         'configs/evaluation/calibration_v1/calibration.json',
         'configs/evaluation/calibration_v1/validation.json',
         'configs/evaluation/query_split_v1/manifest.json',
         'configs/evaluation/query_split_v1/final_queries.json',
         'configs/evaluation/query_split_v1/development.json']


def run(oracle,out,backend,artifact=None):
    qs=workload.load(enforce_reserved=True);oracle=Path(oracle).resolve();out=Path(out).resolve()
    if not out.is_relative_to(ROOT/'runs'):raise ValueError('Run output must remain under ignored runs/')
    if out.exists():raise FileExistsError(out)
    source=workload.DIRECTORY
    om=json.loads((oracle/'manifest.json').read_text())
    expected=json.loads((ROOT/'docs/datasets/nf_unsw_nb15_v2_profile.json').read_text())['selected_sha256']
    if (om['reference_rows']!=20000 or om['reference_sha256']!=expected or
        om['workload_manifest_sha256']!=workload.digest(source/'manifest.json')):raise ValueError('Oracle/source identity mismatch')
    for role in workload.ROLES:
        if workload.digest(oracle/(role+'_truth.json'))!=om['sha256'][role]:raise ValueError('Offline label drift')
    out.mkdir(parents=True)
    bindings={name:workload.digest(ROOT/name) for name in SOURCES}
    runtime=dict(python=sys.version,platform=platform.platform(),
                 versions={d.metadata['Name']:d.version for d in metadata.distributions()})
    workload.write_new(out/'plan.json',dict(mode='development_only',backend=backend,reference_rows=20000,
        code_hashes=bindings,runtime=runtime,workload_manifest_sha256=workload.digest(source/'manifest.json'),
        oracle_manifest_sha256=workload.digest(oracle/'manifest.json'),coverage_targets=calibration.TARGETS,
        final_queries_evaluated=False,privacy_guarantee_claimed=False))
    start=time.monotonic();features={}
    for role in workload.ROLES:
        command=[sys.executable,str(ROOT/'scripts/collect_gate_features.py'),'--backend',backend,
                 '--role',role,'--out',str(out/(role+'_features.json'))]
        if artifact:command+=['--artifact',str(Path(artifact).resolve())]
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=900)
        (out/(role+'_worker.log')).write_text(result.stdout+result.stderr)
        if result.returncode:raise RuntimeError(role+' feature worker failed; inspect its local log')
        features[role]=json.loads((out/(role+'_features.json')).read_text());f=features[role]
        if f['role']!=role or f['backend']!=backend or f['fresh_vae_inference']!=(backend=='fresh') or f['workload_sha256']!=workload.digest(source/(role+'.json')) or f['reference_rows']!=20000 or not f['feature_read_guard']:
            raise ValueError('Feature provenance mismatch')
        print(result.stdout.strip(),flush=True)
    if features['calibration']['model_artifact_version']!=features['validation']['model_artifact_version']:
        raise ValueError('Different model artifacts across development roles')
    if set(features['calibration']['inference_seeds'])&set(features['validation']['inference_seeds']):raise ValueError('Sampling seeds cross roles')
    labels={role:json.loads((oracle/(role+'_truth.json')).read_text()) for role in workload.ROLES}
    for role,payload in labels.items():
        if (payload['role']!=role or payload['reference_rows']!=20000 or payload['reference_sha256']!=expected
                or payload['workload_sha256']!=workload.digest(source/(role+'.json'))):
            raise ValueError('Offline label role/source/workload mismatch')
    fitted=calibration.fit(qs['calibration'],features['calibration']['features'],labels['calibration']['labels'],20000)
    workload.write_new(out/'fitted.json',fitted)
    # Deployment parameters omit raw labels/support and all calibration diagnostics.
    workload.write_new(out/'gate_parameters.json',dict(version=1,model_artifact_version=features['calibration']['model_artifact_version'],
          backend=backend,reference_rows=20000,workload_manifest_sha256=workload.digest(source/'manifest.json'),
          policies={key:value['policy'] if value else None for key,value in fitted['selected'].items()}))
    report=calibration.validate(qs['validation'],features['validation']['features'],labels['validation']['labels'],fitted,20000)
    report.update(scope='Development-validation only, not final or an independent dataset test',backend=backend,
         fresh_vae_inference=backend=='fresh',model_artifact_version=features['calibration']['model_artifact_version'],
         model_training_seeds=[42] if backend=='fresh' else [],inference_replicates=5,rows_per_replicate=4096,
         final_queries_evaluated=False,privacy_guarantee_claimed=False,seconds=time.monotonic()-start)
    if any(workload.digest(ROOT/name)!=sha for name,sha in bindings.items()):raise ValueError('Code changed during development run')
    if workload.digest(oracle/'manifest.json')!=json.loads((out/'plan.json').read_text())['oracle_manifest_sha256']:
        raise ValueError('Oracle manifest changed during run')
    for role in workload.ROLES:
        if workload.digest(oracle/(role+'_truth.json'))!=om['sha256'][role]:raise ValueError('Oracle labels changed during run')
    workload.write_new(out/'validation_report.json',report)
    paths=[p for p in out.iterdir() if p.is_file()]
    workload.write_new(out/'seal.json',dict(sha256={p.name:workload.digest(p) for p in paths}))
    print('Development comparison sealed; final queries remain unscored',flush=True)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--oracle',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--backend',choices=['fresh','replay'],required=True)
    p.add_argument('--artifact',type=Path);a=p.parse_args();run(a.oracle,a.out,a.backend,a.artifact)
