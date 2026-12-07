#!/usr/bin/env python3
"""Stage8: real fresh environment plus existing HTTP/JSON/static integration."""
import json
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import venv
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,CPU_ENV,read,write,sha


def main():
    from http.server import ThreadingHTTPServer
    from scripts.serve_final_demo import RetainedBackend,make_handler
    d=OUT/'stage8';d.mkdir(parents=True,exist_ok=True)
    vpath=d/'fresh_env';venv.EnvBuilder(with_pip=True,system_site_packages=False).create(vpath)
    python=vpath/'bin/python';bundle=ROOT/'artifacts/research/guard_refinement_v1'
    with (d/'install.log').open('x') as log:
        subprocess.run([str(python),'-m','pip','install','numpy==1.26.4','pandas==2.2.3'],
            stdout=log,stderr=subprocess.STDOUT,env=CPU_ENV,check=True)
    subprocess.run([str(python),'-m','pip','check'],capture_output=True,text=True,env=CPU_ENV,check=True)
    info=subprocess.run([str(python),'-I','-c','import sys,numpy,pandas,json;print(json.dumps(dict(prefix=sys.prefix,base=sys.base_prefix,numpy=numpy.__version__,pandas=pandas.__version__)))'],
        capture_output=True,text=True,check=True,env=CPU_ENV)
    env_info=json.loads(info.stdout);assert env_info['prefix']!=env_info['base']
    for name,expected in read(bundle/'manifest.json')['files'].items():assert sha(bundle/name)==expected
    isolated=Path(tempfile.mkdtemp(prefix='guard-auto-clean-',dir='/tmp'))
    server=None;backend=None;thread=None
    try:
        shutil.copytree(bundle,isolated/'bundle');clean=isolated/'bundle'
        replay=subprocess.run([str(python),'-I','-B','run.py','--self-check'],cwd=clean,env=CPU_ENV,
            capture_output=True,text=True,check=True);assert json.loads(replay.stdout)['passed']
        latencies=[]
        child=subprocess.Popen([str(python),'-I','-B','run.py'],cwd=clean,env=CPU_ENV,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        try:
            for i in range(31):
                start=time.perf_counter();child.stdin.write(json.dumps(dict(text='count where PROTOCOL = 6'))+'\n');child.stdin.flush()
                value=json.loads(child.stdout.readline());assert value['ok'] and not value['scored']
                if i:latencies.append((time.perf_counter()-start)*1000)
            # Malformed query must be rejected while the JSON-lines worker survives.
            child.stdin.write(json.dumps(dict(text='drop table flows'))+'\n');child.stdin.flush()
            assert not json.loads(child.stdout.readline())['ok']
            status=Path(f'/proc/{child.pid}/status').read_text()
            rss=int(next(line.split()[1] for line in status.splitlines() if line.startswith('VmRSS:')))
        finally:
            child.terminate();child.wait(timeout=10);child.stdin.close();child.stdout.close()
        # Fresh dependencies run the team's currently published demo worker too.
        # Its historical research evidence is deliberately a different serving profile.
        backend=RetainedBackend(python);backend.start()
        server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(backend));server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f'http://127.0.0.1:{server.server_port}';http=[]
        def request(path,data=None,headers=None):
            req=urllib.request.Request(url+path,data=data,headers=headers or {})
            try:
                with urllib.request.urlopen(req,timeout=30) as r:return r.status,r.read()
            except urllib.error.HTTPError as e:return e.code,e.read()
        for path in ('/?lang=ko','/?lang=en','/demo.js','/demo.css','/api/status','/api/questions','/api/evidence'):
            code,body=request(path);assert code==200 and body;http.append(dict(path=path,status=code,bytes=len(body)))
        for text in ('count where PROTOCOL = 6','sum IN_BYTES where L4_DST_PORT = 443'):
            code,body=request('/api/query',json.dumps(dict(text=text)).encode(),{'Content-Type':'application/json'})
            result=json.loads(body);assert code==200 and result['ok'] and result['scored'] is False
            assert result['record']['query']['aggregate']['function'] in ('count','sum')
            http.append(dict(path='/api/query',text=text,status=code,decision=result['record']['decision']))
        for raw,expected in ((b'{"text":"count","text":"count"}',400),(b'{"text":"drop table flows"}',400)):
            code,body=request('/api/query',raw,{'Content-Type':'application/json'});assert code==expected
        code,body=request('/api/status',headers={'Origin':'https://example.invalid'});assert code==403
        import statistics
        write(d/'report.json',dict(state='completed',fresh_environment=env_info,system_site_packages=False,
            portable_summary_replay=json.loads(replay.stdout),portable_summary_latency_ms=dict(median=statistics.median(latencies),
                p95=sorted(latencies)[int(.95*(len(latencies)-1))],requests=len(latencies)),portable_summary_rss_kib=rss,
            http_checks=http,malformed_requests_rejected=True,cross_origin_rejected=True,
            scope='Fresh dependency install and actual HTTP/JSON/static resource tests. Summary export and published hybrid demo tested separately.',
            rendered_browser_test=False,existing_demo_process_replaced=False,**FLAGS),True)
    finally:
        if server:server.shutdown();server.server_close()
        if thread:thread.join(timeout=5)
        if backend:backend.close()
        shutil.rmtree(isolated)


if __name__=='__main__':main()
