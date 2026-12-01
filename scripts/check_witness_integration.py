#!/usr/bin/env python3
"""Smoke-check optional witness routing without raw truth, Gemini or GPU calls.

Requires Playwright in an isolated browser environment. Starts its own temporary
localhost server, blocks external browser requests and always stops owned processes.
Public illustrative queries only; this does not grade or rerun a final experiment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python', default='/home/yjlee/miniforge3/envs/cse310/bin/python')
    parser.add_argument('--port', type=int, default=18941)
    args = parser.parse_args()
    out = ROOT/'docs/results/witness_integration_2026-12-01'
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='',
               OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
    base = f'http://127.0.0.1:{args.port}'

    def request(path, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(base+path, data=data,
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)

    probes = []
    with tempfile.TemporaryFile(mode='w+') as log:
        proc = subprocess.Popen([args.python, '-B', '-m', 'app.chat.server',
                                 '--no-llm', '--port', str(args.port)],
                                cwd=ROOT, env=env, stdout=log, stderr=log,
                                start_new_session=True)
        try:
            for _ in range(150):
                if proc.poll() is not None:
                    log.seek(0)
                    raise RuntimeError(log.read()[-2000:])
                try:
                    status = request('/api/status')
                    break
                except (urllib.error.URLError, TimeoutError):
                    time.sleep(.1)
            else:
                raise RuntimeError('Owned server startup timeout')
            assert status['worker']['engine'] == 'hybrid'
            assert not status['llm']['enabled']
            assert any(e['id']=='witness' and e['ready'] for e in status['engines'])
            for text, engine, expected in [
                    ('count where PROTOCOL = 6', 'hybrid', 'answer'),
                    ('count where L4_DST_PORT = 3306', 'witness', 'answer'),
                    ('count where L4_DST_PORT = 53', 'witness', 'abstain'),
                    ('Top 5 destination ports', 'witness', 'abstain')]:
                result = request('/api/chat', dict(text=text, lang='en', context={'engine': engine}))
                card = result['cards'][0]
                assert card['decision']==expected, result
                if engine=='witness':
                    assert card['record']['engine']=='witness', card
                if '3306' in text:
                    assert card['number']==0 and 'not verified' in result['text'], result
                probes.append(dict(text=text, engine=engine, card=card))
            switch = request('/api/chat', dict(text='/mode witness', lang='en'))
            assert switch['context']['engine']=='witness'
            switch = request('/api/chat', dict(text='/mode hybrid', lang='ko'))
            assert switch['context']['engine']=='hybrid'

            errors, requests, responses = [], [], []
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True)
                try:
                    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
                    page.route('**/*', lambda route: route.continue_()
                               if route.request.url.startswith(base+'/') else route.abort())
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.on('request', lambda r: requests.append(r.url))
                    page.on('response', lambda r: responses.append(r.url))
                    page.goto(base+'/?lang=en&motion=basic', wait_until='networkidle')
                    assert page.locator('#engineName').inner_text()=='hybrid'
                    page.locator('#modelBtn').click()
                    page.locator('[data-action="engine:witness"]').click()
                    assert page.locator('#engineName').inner_text()=='witness'

                    def send(text):
                        page.locator('#input').fill(text)
                        with page.expect_response(lambda r: r.url==base+'/api/chat') as response:
                            page.locator('#input').press('Enter')
                        result = response.value.json()
                        page.wait_for_timeout(250)
                        return result

                    assert send('count where L4_DST_PORT = 3306')['cards'][0]['number']==0
                    page.screenshot(path=str(out/'witness_zero_en.png'))
                    res = send('count where L4_DST_PORT = 53')
                    assert res['cards'][0]['decision']=='abstain'
                    toggle = page.locator('.raw-toggle').last
                    assert toggle.get_attribute('aria-expanded')=='false'
                    toggle.click()
                    assert toggle.get_attribute('aria-expanded')=='true'
                    toggle.click()
                    assert send('/mode hybrid')['context']['engine']=='hybrid'
                    assert page.locator('#engineName').inner_text()=='hybrid'
                    assert send('/mode witness')['context']['engine']=='witness'
                    assert page.locator('#engineName').inner_text()=='witness'
                    page.goto(base+'/?lang=ko&motion=basic', wait_until='networkidle')
                    res = send('count where L4_DST_PORT = 3306')
                    assert '확인한 것은 아니' in res['text']
                    page.screenshot(path=str(out/'witness_zero_ko.png'))
                    assert not errors, errors
                    assert all(u.startswith(base+'/') for u in responses), responses
                finally:
                    browser.close()
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()

    # A separate retained-only worker exposes its read audit; no labels or scores.
    query = dict(function='count', column=None, predicates=[
        dict(column='PROTOCOL', op='eq', value=6),
        dict(column='TOTAL_PKTS', op='gt', value=10)], group_by=None, limit=None, order='desc')
    payload = '\n'.join(json.dumps(v) for v in [dict(op='witness',query=query),dict(op='status')])+'\n'
    result = subprocess.run([args.python,'-B','-m','app.chat.worker'], cwd=ROOT, env=env,
                            input=payload, capture_output=True, text=True, check=True, timeout=45)
    lines = [json.loads(line) for line in result.stdout.splitlines()]
    response, audit = lines[1], lines[2]
    assert response['ok'], response
    assert response['result']['verdict']=='not_confirmed', response
    assert response['result']['decision']=='ABSTAIN', response
    assert audit['ok'] and not audit['forbidden_attempts'], audit
    report = dict(status='passed', default_engine='hybrid', witness_opt_in=True,
                  public_http_probes=probes, worker_unconfirmed_probe=response['result'],
                  worker_forbidden_attempts=audit['forbidden_attempts'],
                  actual_browser_languages=['en','ko'], browser_errors=errors,
                  external_browser_responses=0,
                  blocked_external_requests=[u for u in requests if not u.startswith(base+'/')],
                  gemini_calls=0, gpu_training_runs=0,
                  numerical_policy='Unchanged K9; median zero is not four exact zeros',
                  raw_estimate_collapsed_by_default=True, owned_server_stopped=True,
                  final_queries_executed=0, scope='Illustrative smoke check, not an accuracy evaluation',
                  privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
                  checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'smoke_check.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(dict(status='passed',http_probes=len(probes),browser_languages=['en','ko'])))


if __name__=='__main__':
    main()
