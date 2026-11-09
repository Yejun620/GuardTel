"""Collect synthetic-only development features in a separate guarded process."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.feature_boundary import protect_feature_process
from guardtel import calibration_workload as workload
from guardtel.gate_features import collect


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',choices=['fresh','replay'],required=True)
    p.add_argument('--role',choices=workload.ROLES,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--artifact',type=Path);a=p.parse_args()
    output=a.out.resolve()
    if not output.is_relative_to(ROOT/'runs'):raise ValueError('Features must remain under ignored runs/')
    if output.exists():raise FileExistsError(output)
    protect_feature_process(ROOT)
    qs=workload.load()[a.role]
    if a.backend=='fresh':
        if not a.artifact:raise ValueError('Fresh backend needs a verified retained artifact')
        from guardtel.generator import PrvTelGenerator
        generator=PrvTelGenerator(a.artifact,device='cpu')
        m=json.loads((a.artifact/'manifest.json').read_text())
        if m['training_rows']!=20000:raise ValueError('Wrong model reference N')
    else:
        from guardtel.team_demo import CsvReplayGenerator
        generator=CsvReplayGenerator(ROOT/'examples/nonprivate_demo')
    payload=collect(generator,qs,20000,role=a.role,mode=a.backend)
    payload.update(workload_sha256=workload.digest(workload.DIRECTORY/(a.role+'.json')),
                   feature_read_guard=True,final_queries_evaluated=False)
    output.parent.mkdir(parents=True,exist_ok=True);workload.write_new(output,payload)
    print(f'{a.role}: {len(payload["features"])} features, backend={a.backend}, fresh={payload["fresh_vae_inference"]}')


if __name__=='__main__':main()
