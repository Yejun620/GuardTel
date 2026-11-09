"""Bounded paired real-CPU HTTP/resource check, without oracle or final scoring."""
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
from guardtel.optin_artifacts import BASE_VERSION,CONFIG_PREFIX,verify_optin_bundle
from guardtel.optin_resources import ORDER,summarize
from guardtel.resource_audit import select_probes
from guardtel.serving_artifacts import sha256

CHILD='''import os,runpy,sys
from pathlib import Path
bundle=Path(sys.argv[1]).resolve();denied=Path(sys.argv[2]).resolve();mode=sys.argv[3]
def guard(event,args):
 if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
  path=Path(os.fsdecode(args[0])).resolve()
  if path.is_relative_to(denied) or path.name.endswith('_truth.json') or path.name in ('pilot_selected.csv','pilot_raw.csv','reference_input.csv','training.parquet'):
   raise PermissionError('Workspace/raw/oracle reads denied')
sys.addaudithook(guard);sys.dont_write_bytecode=True
sys.argv=[str(bundle/'scripts/serve_guardtel_optin.py'),'--bundle',str(bundle),'--port','0']
if mode=='reliability':sys.argv.extend(['--policy','reliability'])
try:runpy.run_path(sys.argv[0],run_name='__main__')
except KeyboardInterrupt:pass
'''


def write_new(path,value):
    with Path(path).open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')
    Path(path).chmod(0o600)


def one_process(bundle,out,deny_root,mode,probes,secondary,new_probe,version):
    import psutil
    lines=[];messages=queue.Queue();samples=[];errors=[];phase=['startup'];stop=threading.Event()
    with tempfile.TemporaryDirectory() as scratch:
        env=dict(os.environ);env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
        env.update(PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',MPLCONFIGDIR=str(Path(scratch)/'mpl'))
        started=time.perf_counter()
        process=subprocess.Popen([sys.executable,'-B','-c',CHILD,str(bundle),str(deny_root),mode],cwd=scratch,env=env,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        def read_output():
            for line in process.stdout:lines.append(line);messages.put(line)
        reader=threading.Thread(target=read_output,daemon=True);reader.start()
        def monitor_memory():
            main=psutil.Process(process.pid)
            while not stop.is_set():
                try:
                    rss=main.memory_info().rss;tree=rss;children=main.children(recursive=True)
                    for child in children:
                        try:tree+=child.memory_info().rss
                        except psutil.NoSuchProcess:errors.append('child_disappeared_during_sample')
                    samples.append(dict(seconds=time.perf_counter()-started,phase=phase[0],
                                        main_rss_bytes=rss,tree_rss_bytes=tree,processes=1+len(children)))
                except psutil.NoSuchProcess:break
                except psutil.Error as exc:errors.append(type(exc).__name__)
                stop.wait(.02)
        monitor=threading.Thread(target=monitor_memory,daemon=True);monitor.start()
        try:
            port=None;deadline=time.monotonic()+30
            while time.monotonic()<deadline:
                if process.poll() is not None:raise RuntimeError('Opt-in server exited before startup')
                try:line=messages.get(timeout=.2)
                except queue.Empty:continue
                match=re.search(r'GuardTel development API: http://127.0.0.1:(\d+)',line)
                if match:port=int(match.group(1));break
            if port is None:raise TimeoutError('No localhost startup in30seconds')
            def request(method,path,payload=None,expected=200):
                connection=http.client.HTTPConnection('127.0.0.1',port,timeout=180);t=time.perf_counter()
                try:
                    connection.request(method,path,body=json.dumps(payload) if payload is not None else None,
                                       headers={'Content-Type':'application/json'})
                    response=connection.getresponse();raw=response.read();elapsed=time.perf_counter()-t;data=json.loads(raw)
                    if response.status!=expected:raise RuntimeError('Unexpected HTTP status: '+str(response.status))
                    if expected==200 and data['artifact_version']!=version:raise ValueError('Serving artifact changed')
                    return data,elapsed,len(raw)
                finally:connection.close()
            health,_,_=request('GET','/health')
            if health['model_loaded']:raise ValueError('Expected lazy model initialization')
            startup=time.perf_counter()-started
            unknown=json.loads(json.dumps(probes[0]));unknown['predicates'][0]['value']=10001
            request('POST','/query',unknown,403)
            if mode=='consensus':request('POST','/query',new_probe,403)
            if request('GET','/health')[0]['model_loaded']:raise ValueError('Rejected query triggered inference')
            hashes={};timed=[]
            def check(query,result):
                if result['scope']!='development_only' or result['privacy_guarantee_claimed'] is not False:raise ValueError('Serving scope changed')
                if result['decision'] not in ('answer','abstain'):raise ValueError('Unknown decision')
                if result['decision']=='abstain' and result['estimate'] is not None:raise ValueError('Abstention leaked estimate')
                if {'truth','truth_support','error','raw_support'}&set(result):raise ValueError('Offline response field exposed')
                if mode=='reliability' and result.get('policy_mode')!='reliability_opt_in':raise ValueError('Wrong opt-in mode')
                if mode=='consensus' and 'policy_mode' in result:raise ValueError('Default metadata changed')
                value=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
                if query['id'] in hashes and hashes[query['id']]!=value:raise ValueError('Repeated response changed')
                hashes[query['id']]=value
            phase[0]='first_calibration_request';result,first_seconds,_=request('POST','/query',probes[0]);check(probes[0],result)
            phase[0]='untimed_warmup'
            for query in probes:
                result,_,_=request('POST','/query',query);check(query,result)
            phase[0]='warm_calibration'
            for cycle in range(5):
                for query in probes:
                    result,seconds,size=request('POST','/query',query);check(query,result)
                    timed.append(dict(query_id=query['id'],aggregate=query['aggregate']['function'],arity=len(query['predicates']),
                                      cycle=cycle+1,seconds=seconds,response_bytes=size))
            phase[0]='first_validation_request';result,second_seconds,_=request('POST','/query',secondary);check(secondary,result)
            phase[0]='idle_two_roles';time.sleep(.2)
            common_main=max(s['main_rss_bytes'] for s in samples);common_tree=max(s['tree_rss_bytes'] for s in samples)
            new_seconds=None
            if mode=='reliability':
                phase[0]='first_new_development_request';result,new_seconds,_=request('POST','/query',new_probe);check(new_probe,result)
                result,_,_=request('POST','/query',new_probe);check(new_probe,result)
                phase[0]='idle_three_roles';time.sleep(.2)
        finally:
            stop.set();monitor.join(timeout=3)
            if process.poll() is None:process.send_signal(signal.SIGINT)
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=10)
            reader.join(timeout=2)
            (out/'server.log').write_text(''.join(lines));(out/'server.log').chmod(0o600)
            write_new(out/'memory_samples.json',dict(samples=samples,sampling_errors=errors))
        if process.returncode!=0 or len(samples)<10 or errors:raise RuntimeError('Incomplete process or RSS samples')
        result=dict(mode=mode,startup_seconds=startup,first_calibration_seconds=first_seconds,first_validation_seconds=second_seconds,
                    new_role_seconds=new_seconds,warm_requests=timed,common_peak_main_rss_bytes=common_main,
                    common_peak_tree_rss_bytes=common_tree,peak_main_rss_bytes=max(s['main_rss_bytes'] for s in samples),
                    peak_tree_rss_bytes=max(s['tree_rss_bytes'] for s in samples),samples=len(samples),
                    maximum_sample_gap_seconds=max(b['seconds']-a['seconds'] for a,b in zip(samples,samples[1:])),
                    maximum_process_count=max(s['processes'] for s in samples),
                    phase_peak_main_rss_bytes={p:max(s['main_rss_bytes'] for s in samples if s['phase']==p) for p in {s['phase'] for s in samples}},
                    repeated_responses_identical=True,rejected_before_inference=True,
                    new_role_admitted=(mode=='reliability'),new_role_rejected_before_inference=(mode=='consensus'),server_stopped=True)
        write_new(out/'result.json',result);return result


def run(bundle,out,deny_root):
    import psutil
    bundle=Path(bundle).resolve();out=Path(out).resolve();deny_root=Path(deny_root).resolve()
    if out.exists():raise FileExistsError('Preserve previous resource measurements')
    if bundle.is_relative_to(deny_root):raise ValueError('Copy the verified bundle outside the denied workspace')
    verified=verify_optin_bundle(bundle);version=verified['manifest']['artifact_version']
    probes=select_probes(json.loads((bundle/'base/configs/evaluation/calibration_v1/calibration.json').read_text()))
    validation=json.loads((bundle/'base/configs/evaluation/calibration_v1/validation.json').read_text())
    secondary=next(q for q in validation['queries'] if q['aggregate']['function']=='count' and len(q['predicates'])==1)
    new_probe=next(q for q in verified['queries'] if q['aggregate']['function']=='count')
    names=['docs/OPTIN_API.md','docs/OPTIN_RESOURCE_PROTOCOL.md','src/guardtel/optin_api.py',
           'src/guardtel/optin_artifacts.py','src/guardtel/optin_resources.py','src/guardtel/reliability_score.py',
           'src/guardtel/resource_audit.py','scripts/serve_guardtel_optin.py','scripts/build_optin_bundle.py',
           'scripts/benchmark_optin_resources.py']
    bindings={name:sha256(ROOT/name) for name in names}
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():raise ValueError('Commit resource methods before measuring')
    plan=dict(scope='Paired resource/integration measurements; no oracle/accuracy/final scoring',source_revision=revision,
              artifact_version=version,bundle_manifest_sha256=sha256(bundle/'manifest.json'),source_hashes=bindings,
              process_order=list(ORDER),warm_cycles=5,rss_poll_seconds=.02,probes=probes,secondary_probe=secondary,new_probe=new_probe,
              runtime=dict(python=sys.version,executable=sys.executable,platform=platform.platform(),
                           packages={n:metadata.version(n) for n in ('psutil','torch','numpy','pandas')}),
              hardware=dict(logical_cpus=psutil.cpu_count(),physical_cpus=psutil.cpu_count(logical=False),system_ram_bytes=psutil.virtual_memory().total),
              final_queries_evaluated=False,no_oracle_scoring=True)
    out.mkdir(parents=True,mode=0o700);write_new(out/'plan.json',plan);runs=[]
    for index,mode in enumerate(ORDER):
        folder=out/f'process_{index+1}_{mode}';folder.mkdir(mode=0o700)
        print(f'Paired resource process {index+1}/6: {mode}, fixed development requests only.',flush=True)
        result=one_process(bundle,folder,deny_root,mode,probes,secondary,new_probe,BASE_VERSION if mode=='consensus' else version)
        runs.append(result);print(f'Completed process {index+1};45 warm requests, server stopped.',flush=True)
    aggregate=summarize(runs)
    total=sum(p.stat().st_size for p in bundle.rglob('*') if p.is_file())
    base_bytes=sum(p.stat().st_size for p in (bundle/'base').rglob('*') if p.is_file())
    aggregate.update(artifact_version=version,bundle_bytes=total,unchanged_base_bytes=base_bytes,
                     overlay_and_manifest_bytes=total-base_bytes,source_hashes=bindings,runtime=plan['runtime'],hardware=plan['hardware'],process_runs=runs)
    for name,sha in bindings.items():
        if sha256(ROOT/name)!=sha:raise ValueError('Resource source drift')
    verify_optin_bundle(bundle);write_new(out/'aggregate.json',aggregate)
    write_new(out/'seal.json',dict(sha256={str(p.relative_to(out)):sha256(p) for p in out.rglob('*') if p.is_file()}))
    print('Paired resources sealed; all six servers stopped; no accuracy/final scoring.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('bundle','out','deny-root'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();run(args.bundle,args.out,args.deny_root)
