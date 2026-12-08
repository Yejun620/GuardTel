"""Share completed CIC/CPU aggregate evidence while excluding scored examples."""
import copy
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_common import read,write,sha,verify,now,FLAGS
from scripts.paper_closeout_common import OUT,CIC,DEFS,CIC_DEFS


def scored(value):
    if isinstance(value,dict):
        estimate=any(k in value for k in ('point','estimate','truth','reference'))
        if estimate and any(k in value for k in ('id','query_id','question')):return True
        return any(scored(v) for v in value.values())
    return isinstance(value,list) and any(scored(v) for v in value)


def aggregate_only(name,value):
    result=copy.deepcopy(value)
    if name=='02_seed_family_failures.json':
        examples=result.pop('examples',[])
        result['offline_examples_omitted']=len(examples)
        result['publication_scope']='Aggregate seed/family metrics only; scored examples remain in ignored local runs/.'
    if scored(result):raise ValueError('Scored question records cannot be published: '+name)
    return result


def publish():
    for directory in (OUT,CIC):
        if read(directory/'completed.json')['status']!='completed':raise RuntimeError('Incomplete study')
    p=read(DEFS/'protocol.json');verify(p['code_files']);verify(p['inputs']);verify(p['protected_files'])
    cpu=ROOT/'docs/results/paper_cpu_closeout_2026-12-08_v1'
    gpu=ROOT/'docs/results/paper_cic_gpu_2026-12-07_v2'
    cpu.mkdir(parents=True,exist_ok=True);gpu.mkdir(parents=True,exist_ok=True)
    previous=read(cpu/'manifest.json') if (cpu/'manifest.json').exists() else {}
    for name,digest in previous.get('files',{}).items():
        if sha(cpu/name)!=digest:raise ValueError('Preserve edited public file: '+name)
    files={};sources={}
    for source in sorted((OUT/'analysis').glob('0[1-7]_*.json')):
        name=source.name;value=aggregate_only(name,read(source));write(cpu/name,value)
        files[name]=sha(cpu/name);sources[name]=dict(source=str(source.relative_to(ROOT)),source_sha256=sha(source),
            transformation='Drop scored examples' if name=='02_seed_family_failures.json' else 'None')
    csvname='cic_method_summary.csv'
    if not (cpu/csvname).exists():raise FileNotFoundError('Original completed CPU CSV missing')
    (cpu/csvname).write_bytes((cpu/csvname).read_bytes().replace(b'\r\n',b'\n'))
    files[csvname]=sha(cpu/csvname)
    write(cpu/'manifest.json',dict(version='aggregate-only-export-v2',status='completed',files=files,sources=sources,
        protocol_sha256=sha(DEFS/'protocol.json'),scope=p['scope'],sampling_scope=p['sampling_scope'],
        per_question_labels_included=False,raw_archives_included=False,weights_included=False,
        utc=now(),**FLAGS))
    gpu_files={};gpu_sources={}
    def add(source,name):
        value=aggregate_only(name,read(source));write(gpu/name,value)
        gpu_files[name]=sha(gpu/name);gpu_sources[name]=dict(source=str(source.relative_to(ROOT)),source_sha256=sha(source))
    for filename in ('completed.json','gpu_completed.json','environment.json'):
        add(CIC/filename,filename)
    add(CIC/'evaluation/summary.json','evaluation_summary.json')
    plan=read(CIC_DEFS/'protocol.json');costs=[]
    for job in plan['jobs']:
        done=CIC/'jobs'/job['id']/'completed.json';monitor=CIC/'monitor'/(job['id']+'.json')
        add(done,'jobs/'+job['id']+'.json');value=read(done)
        costs.append(dict(id=job['id'],family=job['family'],seed=job['seed'],profile=job['profile'],
            epochs=job['epochs'],seconds=value['seconds'],torch_peak_allocated_mib=value['result']['torch_peak_mib'],
            process_peak_gpu_mib=read(monitor)['peak_mib'],generated_rows=value['result'].get('generated_rows')))
    write(gpu/'training_costs.json',dict(rows=costs,scope='Per-job wall times under shared load; do not sum them as exclusive GPU wall time.',**FLAGS))
    gpu_files['training_costs.json']=sha(gpu/'training_costs.json')
    add(ROOT/'runs/paper_cic_gpu_2026-12-07_v1/aborted.json','initial_attempt_aborted.json')
    write(gpu/'manifest.json',dict(status='completed',files=gpu_files,sources=gpu_sources,
        protocol_sha256=sha(CIC_DEFS/'protocol.json'),scope=plan['scope'],
        per_question_labels_included=False,raw_archives_included=False,weights_included=False,utc=now(),**FLAGS))
    for directory in (cpu,gpu):
        manifest=read(directory/'manifest.json')
        for name,digest in manifest['files'].items():
            if sha(directory/name)!=digest:raise ValueError('Export hash mismatch')
            if name.endswith('.json') and scored(read(directory/name)):raise ValueError('Unexpected scored records')
    print(dict(status='published_aggregates',cpu_files=len(files),gpu_files=len(gpu_files),scored_examples_exported=0))


if __name__=='__main__':publish()
