"""GuardTel serving facade for the CLI and dashboard (plan §5.3).

Uses only frozen, serving-safe modules: ServingContext (pools, references,
vocabulary) and the frozen gate. Never touches the raw archive or any truth file.
"""
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))

from guardtel.gate import decide  # noqa: E402
from guardtel.query import canonical  # noqa: E402
from guardtel.serving import ServingContext  # noqa: E402

from .decision_log import DecisionLog  # noqa: E402
from .query_dsl import parse  # noqa: E402

KST = timezone(timedelta(hours=9))
RELEASE = ROOT / 'configs/release/release_v1.json'
GATE = ROOT / 'configs/release/gate_v1.json'


def _finite(x):
    return None if x is None or (isinstance(x, float) and math.isinf(x)) else x


class GuardTelService:
    def __init__(self, log=None, source='cli'):
        self.gate = json.loads(GATE.read_text())
        self.release = json.loads(RELEASE.read_text()) if RELEASE.exists() else {}
        self.ctx = ServingContext()
        self.log = log
        self.source = source

    def ask(self, query_or_text, log=True):
        query = parse(query_or_text) if isinstance(query_or_text, str) else query_or_text
        started = time.perf_counter()
        signal = self.ctx.describe(query)
        decision = decide(self.gate['params'], self.gate['threshold'], signal)
        latency = (time.perf_counter() - started) * 1000
        record = {
            'ts': datetime.now(KST).isoformat(timespec='seconds'), 'source': self.source,
            'release_commit': self.release.get('git_commit'), 'gate': self.gate['params']['family'],
            'threshold': self.gate['threshold'],
            'query': {'aggregate': query['aggregate'], 'predicates': query['predicates']},
            'query_canonical': canonical(query), 'decision': decision['decision'], 'reason': decision['reason'],
            'estimate': signal['estimate'], 'score': _finite(decision['score']),
            'signals': {'support': signal['support'], 's_var': _finite(signal['s_var']),
                        'd_seed': _finite(signal['d_seed']), 'd_all': _finite(signal['d_all']),
                        'oov': signal['features'][10]},
            'latency_ms': round(latency, 2)}
        if log and self.log is not None:
            self.log.append(record)
        return record


def default_service(source='cli', log_path=None):
    return GuardTelService(log=DecisionLog(log_path) if log_path else DecisionLog(), source=source)
