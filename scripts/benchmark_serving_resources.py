"""Prespecified three-process resource audit; approved development requests only."""
import argparse
import hashlib
import http.client
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import queue
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.resource_audit import directory_footprint,select_probes,summarize_runs
from guardtel.serving_artifacts import sha256,verify_bundle

CHILD='''import os,runpy,sys
from pathlib import Path
bundle=Path(sys.argv[1]).resolve();denied=Path(sys.argv[2]).resolve()
names={'development_truth.json','calibration_truth.json','validation_truth.json','final_truth.json','pilot_selected.csv','pilot_raw.csv','reference_input.csv','training.parquet'}
def guard(event,args):
    if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
        path=Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(denied) or path.name in names:raise PermissionError('Workspace/oracle read denied')
sys.addaudithook(guard);sys.dont_write_bytecode=True
sys.argv=[str(bundle/'scripts/serve_guardtel.py'),'--bundle',str(bundle),'--port','0']
try:runpy.run_path(sys.argv[0],run_name='__main__')
except KeyboardInterrupt:pass
'''


def write_new(path,value):
    with Path(path).open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')
    Path(path).chmod(0o600)


def one_process(bundle,out,deny_root,probes,validation_probe,version):
    import psutil
    lines=[];messages=queue.Queue();samples=[];errors=[];phase=['startup'];stop=threading.Event()
    with tempfile.TemporaryDirectory() as scratch:
        env=dict(os.environ);env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
        env.update(PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',MPLCONFIGDIR=str(Path(scratch)/'mpl'))
        started=time.perf_counter()
        process=subprocess.Popen([sys.executable,'-B','-c',CHILD,str(bundle),str(deny_root)],cwd=scratch,env=env,
                                 stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        def read_output():
            for line in process.stdout:lines.append(line);messages.put(line)
        reader=threading.Thread(target=read_output,daemon=True);reader.start()
        def sample():
            main=psutil.Process(process.pid)
            while not stop.is_set():
                try:
                    rss=main.memory_info().rss;children=main.children(recursive=True);tree=rss
                    for child in children:
                        try:tree+=child.memory_info().rss
                        except psutil.NoSuchProcess:pass
                    samples.append(dict(seconds=time.perf_counter()-started,phase=phase[0],main_rss_bytes=rss,
                                        tree_rss_bytes=tree,processes=1+len(children)))
                except psutil.NoSuchProcess:break
                except psutil.Error as exc:errors.append(type(exc).__name__)
                stop.wait(.02)
        monitor=threading.Thread(target=sample,daemon=True);monitor.start()
        try:
            port=None;deadline=time.monotonic()+30
            while time.monotonic()<deadline:
                if process.poll() is not None:raise RuntimeError('Resource server exited before startup')
                try:line=messages.get(timeout=.2)
                except queue.Empty:continue
                match=re.search(r'GuardTel development API: http://127.0.0.1:(\d+)',line)
                if match:port=int(match.group(1));break
            if port is None:raise TimeoutError('No startup in30seconds')
            def request(method,path,payload=None):
                connection=http.client.HTTPConnection('127.0.0.1',port,timeout=180)
                t=time.perf_counter()
                try:
                    connection.request(method,path,body=json.dumps(payload) if payload is not None else None,
                                       headers={'Content-Type':'application/json'})
                    response=connection.getresponse();raw=response.read();elapsed=time.perf_counter()-t
                    data=json.loads(raw)
                    if response.status!=200:raise RuntimeError('API request failed: '+str(response.status))
                    if data['artifact_version']!=version:raise ValueError('Artifact version changed')
                    return data,elapsed,len(raw)
                finally:connection.close()
            health,_,_=request('GET','/health')
            if health['model_loaded']:raise ValueError('Expected lazy model initialization')
            startup=time.perf_counter()-started
            phase[0]='first_calibration_request'
            first,first_seconds,_=request('POST','/query',probes[0])
            hashes={};timed=[]
            def check(query,result):
                if result['scope']!='development_only' or result['privacy_guarantee_claimed'] is not False:
                    raise ValueError('API scope changed')
                if result['decision']=='abstain' and result['estimate'] is not None:raise ValueError('Abstention estimate exposed')
                if {'truth','truth_support','error','raw_support'}&set(result):raise ValueError('Oracle response field exposed')
                value=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
                if query['id'] in hashes and hashes[query['id']]!=value:raise ValueError('Repeated response changed')
                hashes[query['id']]=value
            check(probes[0],first);phase[0]='untimed_warmup'
            for query in probes:
                result,_,_=request('POST','/query',query);check(query,result)
            phase[0]='warm_calibration'
            for cycle in range(5):
                for query in probes:
                    result,seconds,size=request('POST','/query',query);check(query,result)
                    timed.append(dict(query_id=query['id'],aggregate=query['aggregate']['function'],arity=len(query['predicates']),
                                      cycle=cycle+1,seconds=seconds,decision=result['decision'],response_bytes=size))
            phase[0]='first_validation_request'
            result,validation_seconds,_=request('POST','/query',validation_probe);check(validation_probe,result)
            phase[0]='idle_both_caches';time.sleep(.2)
        finally:
            stop.set();monitor.join(timeout=3)
            process.send_signal(signal.SIGINT) if process.poll() is None else None
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=10)
            reader.join(timeout=2)
            (out/'server.log').write_text(''.join(lines));(out/'server.log').chmod(0o600)
            write_new(out/'memory_samples.json',dict(samples=samples,sampling_errors=errors))
        if process.returncode!=0 or len(samples)<10 or errors:raise RuntimeError('Incomplete resource process/memory sample')
        result=dict(startup_seconds=startup,first_calibration_seconds=first_seconds,
                    first_validation_seconds=validation_seconds,warm_requests=timed,
                    peak_main_rss_bytes=max(s['main_rss_bytes'] for s in samples),
                    peak_tree_rss_bytes=max(s['tree_rss_bytes'] for s in samples),samples=len(samples),
                    maximum_sample_gap_seconds=max(b['seconds']-a['seconds'] for a,b in zip(samples,samples[1:])),
                    maximum_process_count=max(s['processes'] for s in samples),
                    phase_peaks={p:max(s['main_rss_bytes'] for s in samples if s['phase']==p) for p in {s['phase'] for s in samples}},
                    repeated_responses_identical=True,server_stopped=True)
        write_new(out/'result.json',result);return result


def run(bundle,out,deny_root):
    import psutil
    bundle=Path(bundle).resolve();out=Path(out).resolve();deny_root=Path(deny_root).resolve()
    if out.exists():raise FileExistsError('Preserve previous measurements')
    if bundle.is_relative_to(deny_root):raise ValueError('Use a copied bundle outside the denied workspace')
    verified=verify_bundle(bundle);version=verified['manifest']['artifact_version']
    calibration=json.loads((bundle/'configs/evaluation/calibration_v1/calibration.json').read_text())
    probes=select_probes(calibration)
    validation=json.loads((bundle/'configs/evaluation/calibration_v1/validation.json').read_text())
    if validation['role']!='validation':raise ValueError('Wrong secondary role')
    secondary=next(q for q in validation['queries'] if q['aggregate']['function']=='count' and len(q['predicates'])==1)
    source=['docs/RESOURCE_AUDIT_PROTOCOL.md','src/guardtel/resource_audit.py','scripts/benchmark_serving_resources.py']
    bindings={name:sha256(ROOT/name) for name in source}
    plan=dict(scope='Resource measurements only; no oracle/accuracy/final scoring',artifact_version=version,
              bundle_manifest_sha256=sha256(bundle/'manifest.json'),process_repetitions=3,warm_cycles=5,
              probes=probes,secondary_probe=secondary,rss_poll_seconds=.02,source_hashes=bindings,
              runtime=dict(python=sys.version,executable=sys.executable,platform=platform.platform(),machine=platform.machine(),
                           packages=dict(sorted((d.metadata['Name'],d.version) for d in metadata.distributions()))),
              hardware=dict(logical_cpus=psutil.cpu_count(),physical_cpus=psutil.cpu_count(logical=False),
                            system_ram_bytes=psutil.virtual_memory().total),final_queries_evaluated=False)
    out.mkdir(parents=True,mode=0o700);write_new(out/'plan.json',plan)
    runs=[]
    for index in range(3):
        folder=out/f'process_{index+1}';folder.mkdir(mode=0o700)
        print(f'Resource repetition {index+1}/3: fixed development queries, no oracle scoring.',flush=True)
        result=one_process(bundle,folder,deny_root,probes,secondary,version);runs.append(result)
        print(f"Completed repetition {index+1}: {len(result['warm_requests'])} warm requests; server stopped.",flush=True)
    aggregate=summarize_runs(runs)
    files=verified['manifest']['files'];parts={}
    for prefix in ('artifacts/model/','artifacts/auxiliary/'):
        parts[prefix]=sum(info['bytes'] for name,info in files.items() if name.startswith(prefix))
    total=sum(p.stat().st_size for p in bundle.rglob('*') if p.is_file())
    parts['code_configs_docs_manifest']=total-sum(parts.values())
    aggregate.update(artifact_version=version,process_repetitions=3,warm_requests=135,
                     bundle_bytes=total,bundle_storage_components=parts,
                     environment_prefix=directory_footprint(sys.prefix),hardware=plan['hardware'],
                     runtime=plan['runtime'],process_runs=runs,source_hashes=bindings,
                     final_queries_evaluated=False,no_oracle_scoring=True,thresholds_changed=False,
                     rss_units='bytes, sampled process resident set; process-tree sum may double-count shared pages')
    for name,sha in bindings.items():
        if sha256(ROOT/name)!=sha:raise ValueError('Measurement code/protocol drift')
    verify_bundle(bundle)
    write_new(out/'aggregate.json',aggregate)
    write_new(out/'seal.json',dict(sha256={str(p.relative_to(out)):sha256(p) for p in out.rglob('*') if p.is_file()}))
    print('Resource audit sealed; all servers stopped and no final queries evaluated.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('bundle','out','deny-root'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();run(a.bundle,a.out,a.deny_root)
