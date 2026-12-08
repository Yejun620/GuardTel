#!/usr/bin/env python3
"""Inventory pinned branch heads and import peer provenance without loading models.

No training, inference, unpickling, scoring, network requests, branch switches
or existing-file replacements. Branch heads are supplied from a live GitHub
inventory. Only small, explicitly named public metadata files are imported.
"""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,stderr=subprocess.DEVNULL)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--heads',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    if a.out.exists():raise FileExistsError('Preserve earlier search records; choose a new output')
    heads=json.loads(a.heads.read_text())['branches']
    target_ref='34e1f7eed5288f85a579a7f32fcf623724812696'
    protocol_path='configs/paper_cic_gpu_2026-12-07_v2/protocol.json'
    protocol=json.loads(git('show',target_ref+':'+protocol_path))
    target=protocol['archive'];needle=target['sha256']
    branches=[];artifacts={};packages={}
    for head in heads:
        ref=head['commit'];git('cat-file','-e',ref+'^{commit}')
        files={}
        for line in git('ls-tree','-r','-l',ref).decode().splitlines():
            info,name=line.split('\t',1);mode,kind,oid,size=info.split()
            if kind=='blob':files[name]=dict(blob=oid,bytes=int(size))
        matches=subprocess.run(['git','grep','-l','-I','-i','-e',needle,'-e','CIC-IDS2018',ref,'--','*.json','*.md','*.tex'],
            cwd=ROOT,capture_output=True,text=True)
        if matches.returncode not in (0,1):raise RuntimeError('Git metadata search failed')
        matches=[s.split(':',1)[1] for s in matches.stdout.splitlines()]
        cic_jobs=[p for p in files if p.endswith('.json') and 'cic' in p.lower() and ('/native/' in p or '/jobs/' in p)]
        branch_artifacts=[]
        for name,item in files.items():
            is_package=name.endswith(('.zip','.tar.gz','.tgz'))
            is_payload=(name.endswith(('.npz','.npy','.pt','.pth','.ckpt','.pkl','.pickle','.safetensors','.onnx')) or
                        (name.endswith('.csv') and ('artifacts/' in name or 'synthetic' in name)))
            if is_package:packages.setdefault(item['blob'],dict(**item,path=name,source_commit=ref,branches=[]))['branches'].append(head['branch'])
            if is_payload or is_package:
                branch_artifacts.append(name)
                artifacts.setdefault(item['blob'],dict(**item,paths=[],branches=[]))
                artifacts[item['blob']]['paths'].append(name);artifacts[item['blob']]['branches'].append(head['branch'])
        branches.append(dict(**head,tree=git('rev-parse',ref+'^{tree}').decode().strip(),
            target_metadata_matches=matches,cic_job_metadata=cic_jobs,potential_artifact_paths=branch_artifacts))
    # Inspect package member names and small manifests only. Never load any
    # checkpoint, pickle, NumPy array, executable module or numerical label.
    package_results=[]
    for oid,pkg in packages.items():
        data=git('cat-file','blob',oid);names=[];manifests=[]
        if pkg['path'].endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(data)) as z:names=z.namelist()
        else:
            with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as z:
                names=z.getnames()
                for m in z.getmembers():
                    if m.isfile() and m.name.endswith('manifest.json') and m.size<100000:
                        info=json.load(z.extractfile(m))
                        manifests.append(dict(name=m.name,metadata=info))
        package_results.append(dict(**pkg,sha256=sha(data),member_count=len(names),
            model_payload_members=[n for n in names if n.endswith(('.pt','.pth','.ckpt','.pkl','.pickle','.safetensors','.onnx'))],
            cic_named_members=[n for n in names if 'cic' in n.lower()],small_manifests=manifests))
    evidence={};cic_jobs=[]
    base='docs/results/paper_cic_gpu_2026-12-07_v2/jobs/'
    paths=[protocol_path]+[base+f'cic_{family}_{seed}.json' for family in ('native','tvae') for seed in (42,43,44)]
    paths += [base+'profile_native.json',base+'profile_tvae.json',
        'artifacts/serving/final_demo_v1/serving_index.json','artifacts/witness_v1/retained_manifest.json',
        'configs/paper_ton_models_2026-12-04/protocol.json',
        'docs/results/paper_2026-12-05/paper_ton_models_2026-12-04/gpu_completed.json']
    a.out.mkdir(parents=True)
    for path in paths:
        data=git('show',target_ref+':'+path)
        imported=a.out/'evidence'/path
        imported.parent.mkdir(parents=True,exist_ok=True)
        with imported.open('xb') as f:f.write(data)
        evidence[path]=dict(source_commit=target_ref,sha256=sha(data),imported_path=str(imported.relative_to(a.out)))
        if path.startswith(base):
            report=json.loads(data);job=report['job'];result=report['result']
            archive=result.get('archive',{})
            cic_jobs.append(dict(id=job['id'],family=job['family'],seed=job['seed'],epochs=job['epochs'],profile=job['profile'],
                completed=report['status']=='completed',archive_sha256=archive.get('sha256'),
                same_archive=archive.get('sha256')==needle,bank=result.get('bank'),bank_sha256=result.get('bank_sha256'),
                bank_in_parent_git=any(result.get('bank') in b['potential_artifact_paths'] for b in branches),
                local_bank_present=bool(result.get('bank') and (ROOT/result['bank']).is_file()),
                new_native_peer=(job['family']=='native' and not job['profile'] and job['seed'] not in protocol['seeds'] and archive.get('sha256')==needle)))
    ton=json.loads(git('show',target_ref+':configs/paper_ton_models_2026-12-04/protocol.json'))
    serving=json.loads(git('show',target_ref+':artifacts/serving/final_demo_v1/serving_index.json'))
    for artifact in artifacts.values():
        artifact['paths']=sorted(set(artifact['paths']));artifact['branches']=sorted(set(artifact['branches']))
    result=dict(repository='Yejun620/GuardTel',branch_count=len(heads),target_dataset=protocol['dataset'],
        target_archive_sha256=needle,target_training_seeds=protocol['seeds'],required_other_peers=protocol['gates']['min_defined_native_peers'],
        total_native_models_needed=protocol['gates']['min_defined_native_peers']+1,
        additional_compatible_native_peers_found=sum(j['new_native_peer'] for j in cic_jobs),
        verified_compatible_peer_payloads_imported=0,public_metadata_files_imported=len(evidence),
        branch_inventory=branches,distinct_artifacts=list(artifacts.values()),package_inspections=package_results,
        cic_jobs=cic_jobs,other_dataset_groups=[dict(dataset=ton['dataset'],archive_sha256=ton['archive']['sha256'],seeds=ton['seeds'],
            compatible_with_target=False,reason='different dataset and archive; public registrations/completion record are not checkpoint payloads'),
            dict(dataset='NF-UNSW-NB15-v2',archive_sha256=serving['contract']['archive_sha256'],seeds=serving['contract']['training_seeds'],
            compatible_with_target=False,reason='different dataset and archive; copies across branches and same-checkpoint sampling batches are not extra independent models')],
        evidence=evidence,no_model_execution=True,no_training=True,no_new_scoring=True,no_frozen_policy_change=True,
        limitation='Search covers the 11 published branch heads and their tracked packages, not unpublished teammate machines, deleted historical refs, or private training artifacts.')
    write(a.out/'search_results.json',result)
    print(json.dumps({k:result[k] for k in ('branch_count','target_dataset','target_training_seeds','total_native_models_needed',
        'additional_compatible_native_peers_found','verified_compatible_peer_payloads_imported','public_metadata_files_imported')},indent=2))


if __name__=='__main__':main()
