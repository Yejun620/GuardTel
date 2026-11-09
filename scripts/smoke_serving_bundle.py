"""Bounded real-CPU HTTP check from an empty cwd with original workspace reads denied."""
import argparse
import http.client
import json
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time


CHILD = '''import os,runpy,sys
from pathlib import Path
bundle=Path(sys.argv[1]).resolve();denied=Path(sys.argv[2]).resolve()
forbidden={'development_truth.json','calibration_truth.json','validation_truth.json','pilot_selected.csv','pilot_raw.csv','reference_input.csv','training.parquet'}
def guard(event,args):
    if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
        path=Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(denied) or path.name in forbidden:
            raise PermissionError('Original workspace/offline data access denied: '+str(path))
sys.addaudithook(guard)
sys.dont_write_bytecode=True
sys.argv=[str(bundle/'scripts/serve_guardtel.py'),'--bundle',str(bundle),'--port','0']
runpy.run_path(sys.argv[0],run_name='__main__')
'''


def smoke(bundle, out, deny_root):
    bundle = Path(bundle).resolve(); out = Path(out).resolve(); deny_root = Path(deny_root).resolve()
    if bundle.is_relative_to(deny_root): raise ValueError('Copy the bundle outside the denied workspace first')
    if out.exists(): raise FileExistsError('Preserve prior smoke results')
    out.mkdir(parents=True)
    public = json.loads((bundle / 'configs/evaluation/calibration_v1/calibration.json').read_text())['queries']
    manifest = json.loads((bundle / 'manifest.json').read_text())
    lines = []; messages = queue.Queue()
    with tempfile.TemporaryDirectory() as cwd:
        import os
        env = dict(os.environ); env.pop('PYTHONPATH', None); env.pop('PYTHONHOME', None)
        env['PYTHONNOUSERSITE'] = '1'; env['PYTHONDONTWRITEBYTECODE'] = '1'
        env['MPLCONFIGDIR'] = str(out / 'matplotlib-cache')
        process = subprocess.Popen([sys.executable, '-B', '-c', CHILD, str(bundle), str(deny_root)],
                                   cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        def read_output():
            for line in process.stdout:
                lines.append(line); messages.put(line)
        reader = threading.Thread(target=read_output, daemon=True); reader.start()
        started = time.perf_counter()
        try:
            port = None; deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if process.poll() is not None: raise RuntimeError('Server exited before startup')
                try: line = messages.get(timeout=.2)
                except queue.Empty: continue
                match = re.search(r'GuardTel development API: http://127.0.0.1:(\d+)', line)
                if match: port = int(match.group(1)); break
            if port is None: raise TimeoutError('No localhost startup within30seconds')
            def request(method, path, payload=None):
                connection = http.client.HTTPConnection('127.0.0.1', port, timeout=180)
                try:
                    body = json.dumps(payload) if payload is not None else None
                    connection.request(method, path, body=body, headers={'Content-Type':'application/json'})
                    response = connection.getresponse(); result = json.loads(response.read())
                    return response.status, result
                finally: connection.close()
            status, health = request('GET','/health')
            assert status == 200 and health['artifact_version'] == manifest['artifact_version']
            assert health['model_loaded'] is False
            unknown = json.loads(json.dumps(public[0])); unknown['predicates'][0]['value'] = 10001
            status, _ = request('POST','/query',unknown); assert status == 403
            assert request('GET','/health')[1]['model_loaded'] is False
            print('Isolated startup and pre-inference query rejection passed. Loading the real CPU model...', flush=True)
            results = []
            probes = public[:2] + [next(q for q in public if q['id'] == 'calibration_c1_count_12')]
            for index, query in enumerate(probes):
                query = dict(query, id=f'isolated_smoke_{index+1}')
                status, result = request('POST','/query',query)
                if status != 200: raise RuntimeError('Learned query failed: '+json.dumps(result))
                assert result['artifact_version'] == manifest['artifact_version']
                assert result['scope'] == 'development_only' and result['privacy_guarantee_claimed'] is False
                assert not {'truth','truth_support','error','raw_support'} & set(result)
                if result['decision'] == 'abstain': assert result['estimate'] is None
                results.append(result)
                print('Real CPU response:',result['decision'],result['reason'],flush=True)
            assert {r['decision'] for r in results} == {'answer','abstain'}
            assert any(r['reason'] == 'saved_output_support_disagreement' for r in results)
            status, repeated = request('POST','/query',dict(public[1],id='isolated_smoke_2'))
            assert status == 200 and repeated == results[1]
            summary = dict(artifact_version=manifest['artifact_version'], actual_fresh_cpu_inference=True,
                           auxiliary_backend='saved_synthetic_outputs', empty_cwd=True,
                           original_workspace_reads_denied=str(deny_root), oracle_names_denied=True,
                           unknown_query_status=403, answer_and_abstain_verified=True,
                           consensus_abstention_verified=True,
                           repeated_response_identical=True, server_stopped_after_check=True,
                           final_queries_evaluated=False, no_oracle_scoring=True,
                           primary_role_tested='calibration', secondary_role_live_tested=False,
                           responses=results, seconds=time.perf_counter()-started)
            (out/'result.json').write_text(json.dumps(summary,indent=2)+'\n')
            print('Passed isolated learned-inference HTTP check; no oracle/final scoring.',flush=True)
        finally:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=10)
            reader.join(timeout=2)
            (out/'server.log').write_text(''.join(lines))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('bundle','out','deny-root'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();smoke(a.bundle,a.out,a.deny_root)
