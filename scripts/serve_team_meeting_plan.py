"""Serve only the meeting plan and its evidence files on loopback."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT=Path(__file__).resolve().parents[1]
PLAN='team_meeting_plan_2026-10-28'
ASSETS={
    '/':(ROOT/'docs'/f'{PLAN}.html','text/html; charset=utf-8'),
    '/plan.html':(ROOT/'docs'/f'{PLAN}.html','text/html; charset=utf-8'),
    '/plan.pdf':(ROOT/'docs'/f'{PLAN}.pdf','application/pdf'),
    '/preview.png':(ROOT/'docs'/f'{PLAN}_preview.png','image/png'),
}
for name in ['ENVIRONMENT.md','UPSTREAM.md','SETUP.md','EVALUATION_PROTOCOL.md','ERROR_ANALYSIS_2026-10-28.md','datasets/NF_UNSW_NB15_V2.md']:
    ASSETS['/'+name]=(ROOT/'docs'/name,'text/plain; charset=utf-8')
for name in ['CSE310_Final_Proposal.pdf','GuardTel_Research_Proposal_and_QA_EN.pdf']:
    ASSETS['/프로젝트 내용/'+name]=(ROOT/'프로젝트 내용'/name,'application/pdf')
for name in ['gmm100_stability_v1/report.md','gmm100_stability_v1/diagnostics/report.md','overnight_plan_v1/report.md','epoch_comparison/report.md']:
    ASSETS['/runs/nf_unsw_nb15_v2/'+name]=(ROOT/'runs/nf_unsw_nb15_v2'/name,'text/plain; charset=utf-8')


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        host=urlsplit('http://'+self.headers.get('Host','')).hostname
        if host not in ['localhost','127.0.0.1','::1']:
            self.send_error(403);return
        route=unquote(urlsplit(self.path).path)
        if route=='/health':
            data=json.dumps({'service':'guardtel-meeting-plan','file':PLAN+'.html'}).encode()
            mime='application/json; charset=utf-8'
        elif route in ASSETS:
            path,mime=ASSETS[route]
            try:data=path.read_bytes()
            except OSError:self.send_error(404);return
        elif route=='/favicon.ico':
            self.send_response(204);self.end_headers();return
        else:
            self.send_error(404);return
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'self'; base-uri 'self'")
        self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass

    def log_message(self,*args):pass


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8766)
    args=parser.parse_args()
    if not 1024<=args.port<=65535:parser.error('Invalid port')
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    server.daemon_threads=True
    print(f'GuardTel team meeting plan: http://127.0.0.1:{args.port}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()


if __name__=='__main__':main()
