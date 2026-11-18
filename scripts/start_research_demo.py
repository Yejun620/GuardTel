"""Start a restartable local demo outside the lifetime of a task's terminal.

No packages are installed. State/logs stay in ignored runs/demo_app. Existing
instances are identified by service, workspace and PID before reuse or stopping.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'runs/demo_app'
WORKSPACE_ID = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
SERVICE = 'guardtel_research_demo_v1'


def status(port):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/status', timeout=5) as response:
            data = json.load(response)
        if (data.get('service') == SERVICE and data.get('workspace_id') == WORKSPACE_ID
                and type(data.get('pid')) is int and data['pid'] > 1):
            return data
    except (OSError, ValueError, urllib.error.URLError):
        pass
    return None


def compatible(runtime):
    probe = ('import importlib.util,sys; '
             "sys.exit(0 if all(importlib.util.find_spec(m) for m in "
             "('torch','numpy','annoy','DataSynthesizer','pandas','opacus')) else 1)")
    try:
        return subprocess.run([str(runtime), '-B', '-c', probe], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=8).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def choose_runtime(explicit=None):
    if explicit:
        candidate = Path(explicit).expanduser().resolve()
        if not candidate.is_file() or not compatible(candidate):
            raise ValueError('The requested Python is missing the existing inference dependencies')
        return candidate
    candidates = [os.environ.get('GUARDTEL_DEMO_PYTHON'),
                  ROOT / '.conda-inference/bin/python', ROOT / '.venv/bin/python',
                  Path('/tmp/guardtel-generator-challenge-conda-v1/bin/python'), sys.executable]
    for value in candidates:
        if value:
            candidate = Path(value).expanduser().resolve()
            if candidate.is_file() and compatible(candidate):
                return candidate
    return None


def stop_instance(port, state_file):
    running = status(port)
    if running is None:
        print('No matching demo is listening on this port.', flush=True)
        return
    if not state_file.is_file():
        raise ValueError('This demo was started elsewhere; stop it from its launch terminal')
    owned = json.loads(state_file.read_text())
    if owned.get('pid') != running['pid'] or owned.get('workspace_id') != WORKSPACE_ID:
        raise ValueError('The running instance does not match the launcher state; leaving it running')
    os.kill(running['pid'], signal.SIGTERM)
    for _ in range(60):
        if status(port) is None:
            state_file.unlink(missing_ok=True)
            print('Stopped the local demo and its API.', flush=True)
            return
        time.sleep(.15)
    raise ValueError('The demo has not stopped yet; inspect its log before restarting')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8870)
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--no-open', action='store_true', help='Do not open a browser automatically')
    parser.add_argument('--stop', action='store_true')
    parser.add_argument('--restart', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Use a fixed port between 1 and 65535')
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    state_file = STATE / f'instance-{args.port}.json'
    log_file = STATE / f'demo-{args.port}.log'
    url = f'http://127.0.0.1:{args.port}/'
    try:
        if args.stop or args.restart:
            stop_instance(args.port, state_file)
            if args.stop:
                return
        running = status(args.port)
        if running:
            if args.offline and running.get('available'):
                raise ValueError('A live demo is already running here. Use --restart --offline or choose another port.')
            print(f'Demo already running: {url}', flush=True)
        else:
            runtime = None if args.offline else choose_runtime(args.runtime)
            offline = args.offline or runtime is None
            command = [sys.executable, '-B', str(ROOT / 'scripts/serve_research_demo.py'),
                       '--port', str(args.port)]
            command += ['--offline'] if offline else ['--runtime', str(runtime)]
            with log_file.open('ab') as log:
                process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=log, start_new_session=True, close_fds=True)
            state_file.write_text(json.dumps({'pid': process.pid, 'port': args.port,
                'workspace_id': WORKSPACE_ID, 'log': str(log_file)}, indent=2) + '\n')
            state_file.chmod(0o600)
            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise ValueError(f'Demo exited during startup. See {log_file}')
                running = status(args.port)
                if running:
                    if running['pid'] != process.pid:
                        process.terminate()
                        raise ValueError('Another process acquired the demo port; no instance was replaced')
                    break
                time.sleep(.2)
            else:
                process.terminate()
                raise ValueError(f'Demo did not become ready. See {log_file}')
            print(f'Demo started: {url}', flush=True)
        print('Live model: ' + ('connected' if running.get('available') else 'unavailable; offline tools ready'), flush=True)
        print(f'Log: {log_file}', flush=True)
        print(f'Stop: python3 -B scripts/start_research_demo.py --port {args.port} --stop', flush=True)
        if not args.no_open:
            webbrowser.open(url)
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
