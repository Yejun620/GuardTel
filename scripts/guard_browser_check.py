#!/usr/bin/env python3
"""Stage4: actual Chromium UI/HTTP/worker lifecycle checks on an owned port."""
import argparse
import json
import os
from pathlib import Path
import sys
import threading
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import FLAGS,read,write,sha,item,verify,now
OUT=ROOT/'runs/guard_followup_2026-11-28'
RUNTIME='/home/yjlee/miniforge3/envs/cse310/bin/python'


def main():
    from http.server import ThreadingHTTPServer
    from playwright.sync_api import sync_playwright,expect
    from scripts.serve_final_demo import RetainedBackend,make_handler
    m=read(OUT/'manifest.json');verify(m['files']);verify(m['protected_files'])
    for stage in (1,2,3):assert read(OUT/f'stage{stage}/report.json')['state']=='completed'
    d=OUT/'stage4';d.mkdir(parents=True,exist_ok=False)
    state=dict(state='running',phase='stage4_browser',completed=[1,2,3],updated_at=now(),**FLAGS);write(OUT/'state.json',state)
    checks=[];observations=[];page_errors=[];server=None;backend=None;thread=None;port=0
    def start_server(requested_port=0):
        backend=RetainedBackend(RUNTIME);backend.start()
        server=ThreadingHTTPServer(('127.0.0.1',requested_port),make_handler(backend));server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        return server,backend,thread
    def stop_server():
        if server:server.shutdown();server.server_close()
        if thread:thread.join(timeout=5)
        if backend:backend.close()
    def checked(name,**extra):
        checks.append(dict(name=name,passed=True,**extra));print('Browser passed:',name,flush=True)
        write(d/'progress.json',dict(checks=checks,observations=observations,**FLAGS))
    try:
        server,backend,thread=start_server();port=server.server_port;url=f'http://127.0.0.1:{port}'
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=['--disable-dev-shm-usage'])
            context=browser.new_context(viewport=dict(width=1280,height=900),device_scale_factor=1)
            context.tracing.start(screenshots=True,snapshots=True,sources=True)
            page=context.new_page();page.on('pageerror',lambda error:page_errors.append(str(error)))
            cases=read(ROOT/'artifacts/serving/final_demo_v1/questions.json')['questions']
            for lang in ('en','ko'):
                page.goto(url+f'/?lang={lang}');expect(page.locator('#ask')).to_be_enabled();expect(page.locator('html')).to_have_attribute('lang',lang)
                checked('startup_'+lang,service_ready=backend.available(),port=port)
                for i,case in enumerate(cases):
                    page.select_option('#examples',str(i));expect(page.locator('#query')).to_have_value(case['text'])
                    with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:
                        page.click('#ask')
                    value=response.value.json();assert response.value.status==200 and value['ok'] and value['scored'] is False
                    record=value['record'];assert record['decision']==case['expected_decision']
                    expect(page.locator('#answer .badge')).to_have_text(record['decision'])
                    expect(page.locator('#route'+record['decision'])).to_have_class('selected')
                    expect(page.locator('#ask')).to_be_enabled();expect(page.locator('#queryError')).to_be_hidden()
                    answer=page.locator('#answer .answerValue').inner_text();assert 'NaN' not in answer and 'undefined' not in answer
                    if record['decision']=='ABSTAIN':assert '≈' not in answer
                    else:assert '≈' in answer
                    page.locator('#details summary').click();expect(page.locator('#signals')).to_be_visible()
                    page.locator('#details summary').click()
                    if i<3:page.screenshot(path=str(d/f'{lang}_{record["decision"]}.png'),full_page=True)
                    checked(f'{lang}_query_{i}',decision=record['decision'],displayed=answer,scored=False)
                page.click('#resultsTab');expect(page.locator('#resultsView')).to_be_visible();expect(page.locator('#liveView')).to_be_hidden()
                assert page.locator('#comparisonRows tr').count()==4
                assert '18.3' in page.locator('#metricCards').inner_text()
                page.screenshot(path=str(d/f'{lang}_results.png'),full_page=True);checked('results_tab_'+lang)
                page.click('#liveTab');expect(page.locator('#liveView')).to_be_visible()
            page.click('#language');expect(page.locator('html')).to_have_attribute('lang','en')
            page.click('#language');expect(page.locator('html')).to_have_attribute('lang','ko');checked('language_toggle')
            # Invalid input: API and UI reject it and remain usable.
            old_answer=page.locator('#answer').inner_text()
            for text in ('drop table flows','mean FLOW_DURATION_MILLISECONDS where PROTOCOL = 6',
                         'count where PROTOCOL = 6 and L4_DST_PORT = 443 and IN_BYTES > 1 and OUT_BYTES > 1'):
                page.fill('#query',text)
                with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
                assert response.value.status==400 and 'record' not in response.value.json()
                expect(page.locator('#queryError')).to_be_visible();expect(page.locator('#ask')).to_be_enabled()
                checked('invalid_query_'+str(len(checks)),status=400,text=text)
            if page.locator('#answer').inner_text()==old_answer:
                observations.append(dict(code='previous_answer_visible_after_invalid_query',severity='usability',
                    detail='The error is visible but the previous successful answer remains. No new answer is substituted.'))
            page.fill('#query',cases[0]['text'])
            with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
            assert response.value.status==200;expect(page.locator('#queryError')).to_be_hidden();checked('recovers_after_invalid_input')
            # Stop only the child owned by this test server. The running user demo is untouched.
            backend.close();page.fill('#query',cases[0]['text'])
            with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
            assert response.value.status==503 and 'record' not in response.value.json();expect(page.locator('#queryError')).to_be_visible()
            checked('worker_loss_shows_error',status=503)
            page.reload();expect(page.locator('#ask')).to_be_disabled();assert not backend.available();checked('reload_disables_unavailable_service')
            stop_server();server=None;backend=None;thread=None
            server,backend,thread=start_server(port)
            page.reload();expect(page.locator('#ask')).to_be_enabled();page.fill('#query',cases[0]['text'])
            with page.expect_response(lambda r:r.url.endswith('/api/query')) as response:page.click('#ask')
            assert response.value.status==200;checked('server_restart_recovers')
            for viewport,name in ((dict(width=390,height=844),'mobile'),(dict(width=1280,height=900),'desktop')):
                page.set_viewport_size(viewport);page.screenshot(path=str(d/(name+'.png')),full_page=True)
                overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                assert not overflow;checked('layout_'+name,horizontal_overflow=overflow)
            assert not page_errors
            checked('no_javascript_page_errors')
            context.tracing.stop(path=str(d/'trace.zip'));version=browser.version;context.close();browser.close()
        verify(m['files']);verify(m['protected_files'])
        report=dict(state='completed',browser='Chromium',browser_version=version,headless=True,rendered_browser_test=True,
            checks=checks,observations=observations,javascript_page_errors=page_errors,isolated_owned_port=port,
            existing_user_demo_replaced=False,profile='Published hybrid demo; research summary export was tested separately in prior CPU8',**FLAGS)
        write(d/'report.json',report,True)
        write(OUT/'report.json',dict(state='completed',stages={str(i):item(OUT/f'stage{i}/report.json') for i in range(1,5)},**FLAGS),True)
        write(OUT/'state.json',dict(state='completed',phase='completed',completed=[1,2,3,4],updated_at=now(),**FLAGS))
    except BaseException as error:
        write(d/'failure.json',dict(error=f'{type(error).__name__}: {error}',checks=checks,observations=observations,page_errors=page_errors,**FLAGS))
        write(OUT/'state.json',dict(state='failed',phase='stage4_browser',error=f'{type(error).__name__}: {error}',updated_at=now(),**FLAGS));raise
    finally:stop_server()


if __name__=='__main__':main()
