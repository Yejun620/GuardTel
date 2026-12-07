#!/usr/bin/env python3
"""Versioned UI error recovery; existing research/demo assets stay unchanged."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts import serve_final_demo as original

_make_handler=original.make_handler


def javascript(source):
    old="event.preventDefault();$('ask').disabled=true;$('ask').textContent=t('loading');$('queryError').hidden=true;"
    new=old+"\n  record=null;$('answer').replaceChildren();$('details').hidden=true;for(const d of ['ANSWER','SUMMARY','ABSTAIN'])$('route'+d).classList.remove('selected');"
    status="const value=await response.json();if(!response.ok)throw new Error(value.error||t('error'));"
    checked="const value=await response.json();if(!response.ok){if(response.status>=500){available=false;$('connection').classList.remove('ready');$('connection').textContent=t('unavailable');}throw new Error(value.error||t('error'));}"
    if source.count(old)!=1 or source.count(status)!=1:raise ValueError('Unrecognized base demo JavaScript; review the UI adapter')
    return source.replace(old,new).replace(status,checked)


def make_handler(backend,startup_error=None):
    base=_make_handler(backend,startup_error)
    class CheckedHandler(base):
        def do_GET(self):
            if self.path.split('?',1)[0]!='/demo.js':return super().do_GET()
            if not self.local_request():return self.respond(403,dict(error='Use the local demo address'))
            body=javascript((original.ASSETS/'demo.js').read_text()).encode()
            self.send_response(200);self.send_header('Content-Type','text/javascript; charset=utf-8')
            self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    return CheckedHandler


if __name__=='__main__':
    original.make_handler=make_handler
    if '--port' not in sys.argv:sys.argv+=['--port','8881']
    original.main()
