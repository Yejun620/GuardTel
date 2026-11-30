#!/usr/bin/env python3
"""Check the merged chat without Gemini calls, capture its real presentation view.

Run with the isolated browser environment and PLAYWRIGHT_BROWSERS_PATH set.
The owned localhost server is always stopped; no other processes are touched.
"""
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'docs/final_presentation_2026-11-30'
PORT = 18940


def main():
    from playwright.sync_api import sync_playwright
    OUT.joinpath('assets').mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='',
               OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2')
    with (OUT/'assets/chat_check_server.log').open('w') as log:
        server = subprocess.Popen(['/home/yjlee/miniforge3/envs/cse310/bin/python',
            '-B','-m','app.chat.server','--no-llm','--port',str(PORT)], cwd=ROOT,
            env=env, stdout=log, stderr=log)
        try:
            url = f'http://127.0.0.1:{PORT}'
            for _ in range(80):
                if server.poll() is not None:
                    raise RuntimeError('Owned chat server exited')
                try:
                    with urllib.request.urlopen(url+'/api/status', timeout=2) as response:
                        status = json.load(response)
                    break
                except (urllib.error.URLError, TimeoutError):
                    time.sleep(.1)
            else:
                raise RuntimeError('Chat startup timeout')
            probes = []
            for text, lang in [('count where PROTOCOL = 6','en'),
                               ('sum IN_BYTES where L4_DST_PORT = 443','en'),
                               ('TCP 흐름은 몇 개야?','ko'),
                               ('median IN_BYTES','en')]:
                body = json.dumps(dict(text=text, lang=lang)).encode()
                req = urllib.request.Request(url+'/api/chat', data=body,
                                              headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(req, timeout=20) as response:
                    result = json.load(response)
                assert result.get('cards'), result
                probes.append(dict(text=text, lang=lang, cards=result['cards'], route=result.get('route')))
            with sync_playwright() as play:
                browser = play.chromium.launch(headless=True)
                page = browser.new_page(viewport=dict(width=1440,height=900),device_scale_factor=1)
                # Use local fonts/fallbacks in this capture; make no external requests.
                page.route('**/*',lambda route: route.continue_() if
                           route.request.url.startswith(url) else route.abort())
                errors = []
                page.on('pageerror',lambda error: errors.append(str(error)))
                page.goto(url+'/?lang=en&theme=light&motion=basic',wait_until='networkidle')
                page.locator('#input').fill('count where PROTOCOL = 6')
                page.locator('#input').press('Enter')
                page.wait_for_function("document.querySelectorAll('.card').length > 0",timeout=20000)
                page.wait_for_timeout(500)
                page.screenshot(path=str(OUT/'assets/chat_demo.png'),full_page=False)
                page.goto(url+'/?lang=ko&theme=light&motion=basic',wait_until='networkidle')
                page.screenshot(path=str(OUT/'assets/chat_demo_ko.png'),full_page=False)
                assert not errors, errors
                browser.close()
            (OUT/'chat_verification.json').write_text(json.dumps(dict(
                status='passed', gemini_calls=0, actual_http_probes=probes,
                actual_browser_languages=['en','ko'], browser_errors=[],
                server_stopped_after_capture=True, upstream_chat_commit='a626cfa',
                scope='Integration smoke check, not a final accuracy evaluation',
                privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False),
                indent=2,ensure_ascii=False)+'\n')
        finally:
            server.terminate()
            try:
                server.wait(timeout=8)
            except subprocess.TimeoutExpired:
                server.kill();server.wait()


if __name__ == '__main__':
    main()
