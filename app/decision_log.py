"""Append-only JSONL decision log (plan §7.2). Never contains truth or true support."""
import fcntl
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOG = ROOT / 'runs/logs/decisions.jsonl'  # override per process with GUARDTEL_LOG
FIELDS = ('ts', 'source', 'release_commit', 'gate', 'threshold', 'query', 'query_canonical', 'decision',
          'reason', 'estimate', 'score', 'signals', 'latency_ms')
FORBIDDEN = ('truth', 'true_support', 'serious', 'abs_error', 'rel_error', 'support_bin')


def check_record(record):
    missing = [f for f in FIELDS if f not in record]
    if missing:
        raise ValueError('Decision record is missing: ' + ', '.join(missing))
    text = json.dumps(record)
    bad = [f for f in FORBIDDEN if f'"{f}"' in text]
    if bad:
        raise ValueError('Decision record must not contain truth fields: ' + ', '.join(bad))


class DecisionLog:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get('GUARDTEL_LOG') or DEFAULT_LOG)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record):
        check_record(record)
        line = json.dumps(record, sort_keys=True, allow_nan=False) + '\n'
        with open(self.path, 'a') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            stream.write(line)
            stream.flush()
            fcntl.flock(stream, fcntl.LOCK_UN)

    def tail(self, n=20):
        if not self.path.exists():
            return []
        lines = self.path.read_text().splitlines()[-n:]
        return [json.loads(line) for line in lines]
