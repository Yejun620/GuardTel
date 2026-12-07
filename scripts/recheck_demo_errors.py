#!/usr/bin/env python3
"""Real-browser regression check for versioned stale-answer/worker-error fix."""
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
import threading
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import FLAGS,read,write,item,verify
OUT=ROOT/'runs/guard_followup_2026-11-28'


def main():
    from playwright.sync_api import sync_playwright,expect
    from scripts.serve_checked_demo import make_handler
    from scripts.serve_final_demo import RetainedBackend
    m=read(OUT/'manifest.json');verify(m['files']);verify(m['protected_files'])
    d=OUT/'stage4/error_fix';d.mkdir(parents=True,exist_ok=False)
    write(d/'manifest.json',dict(files=[item(ROOT/name) for name in ('scripts/serve_checked_demo.py','scripts/recheck_demo_errors.py','app/final_demo_assets/demo.js')],
        baseline_report=item(OUT/'stage4/report.json'),**FLAGS),True)
    backend=RetainedBackend('/home/yjlee/miniforge3/envs/cse310/bin/python');server=None;thread=None;checks=[]
    try:
        backend.start();server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(backend));server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f'http://127.0.0.1:{server.server_port}'
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=['--disable-dev-shm-usage']);page=browser.new_page(viewport=dict(width=1280,height=900))
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            cases=read(ROOT/'artifacts/serving/final_demo_v1/questions.json')['questions']
            for lang in ('en','ko'):
                page.goto(url+f'/?lang={lang}');expect(page.locator('#ask')).to_be_enabled()
                for case in cases:
                    page.fill('#query',case['text'])
                    with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
                    assert response.value.status==200 and response.value.json()['record']['decision']==case['expected_decision']
                    expect(page.locator('#answer .badge')).to_have_text(case['expected_decision'])
                page.fill('#query','drop table flows')
                with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
                assert response.value.status==400;expect(page.locator('#queryError')).to_be_visible()
                assert page.locator('#answer').inner_text()=='';expect(page.locator('#details')).to_be_hidden()
                assert page.locator('.routes .selected').count()==0;expect(page.locator('#ask')).to_be_enabled()
                page.screenshot(path=str(d/f'{lang}_invalid_input.png'),full_page=True)
                checks.append(dict(name='invalid_input_clears_previous_answer_'+lang,passed=True))
                page.fill('#query',cases[0]['text'])
                with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
                assert response.value.status==200;expect(page.locator('#queryError')).to_be_hidden()
                checks.append(dict(name='valid_query_recovers_'+lang,passed=True))
            backend.close()
            with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
            assert response.value.status==503;expect(page.locator('#queryError')).to_be_visible()
            assert page.locator('#answer').inner_text()=='';expect(page.locator('#ask')).to_be_disabled()
            assert 'ready' not in (page.locator('#connection').get_attribute('class') or '')
            page.screenshot(path=str(d/'worker_unavailable.png'),full_page=True)
            checks.append(dict(name='worker_error_clears_answer_and_marks_unavailable',passed=True))
            assert not errors;version=browser.version;browser.close()
        verify(m['files']);verify(m['protected_files'])
        write(d/'report.json',dict(state='completed',checks=checks,browser_version=version,javascript_errors=errors,
            base_sources_unchanged=True,new_entry_point='scripts/serve_checked_demo.py --port 8881',**FLAGS),True)
        print('Checked demo regression passed:',len(checks),'checks')
    finally:
        if server:server.shutdown();server.server_close()
        if thread:thread.join(timeout=5)
        backend.close()


if __name__=='__main__':main()
