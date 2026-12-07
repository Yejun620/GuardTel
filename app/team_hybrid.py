"""Development integration of the frozen G2 rule and retained-summary routing.

Uses the original G2 sampling contract, its unchanged parameters, and Sunghyun's
unchanged summary reader/R1 check. This is a new development candidate, not a
replacement for any frozen release or an evaluated final result.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from guardtel.contract import load_contract  # noqa: E402
from guardtel.estimate import pooled_estimate, reference_estimates  # noqa: E402
from guardtel.features import signals  # noqa: E402
from guardtel.gate import decide as g2_decide  # noqa: E402
from guardtel.pools import load_pools, load_references, load_vocabulary  # noqa: E402
from guardtel.query import validate  # noqa: E402
from studio.guard3 import Summary, direct_disagreement, fits  # noqa: E402

VERSION = 'team-hybrid-development-v1'
DEFAULT_RUNTIME = ROOT / 'runs/team_integration_2026-11-21'
SUMMARY_PATH = ROOT / 'sunghyun_lab/guard3/artifacts/summary_table.json'
GATE_PATH = ROOT / 'configs/release/gate_v1.json'


def combine(signal, gate_config, summary_answer=None, summary_sd=None, summary_supported=False):
    """Fixed routing order: summary conflict -> G2 -> summary fallback -> abstain."""
    g2 = g2_decide(gate_config['params'], gate_config['threshold'], signal)
    estimate = signal['estimate']
    summary_supported = bool(summary_supported and summary_answer is not None)
    check = dict(fits=summary_supported, estimate=estimate,
                 summary_answer=summary_answer, summary_sd=summary_sd,
                 function=signal['function'])
    if direct_disagreement(check):
        decision, answer, source, reason = ('SUMMARY', summary_answer, 'retained_summary',
            'R1: model-summary disagreement exceeds tolerance and summary noise')
    elif g2['decision'] == 'ANSWER':
        decision, answer, source, reason = ('ANSWER', estimate, 'model_pools', g2['reason'])
    elif summary_supported:
        decision, answer, source, reason = ('SUMMARY', summary_answer, 'retained_summary',
            'G2 abstained; the retained summary supports this query')
    else:
        decision, answer, source, reason = ('ABSTAIN', None, None,
            'G2 abstained and the retained summary does not support this query')
    return dict(decision=decision, estimate=answer, source=source, reason=reason,
                model_estimate=estimate, summary_estimate=summary_answer,
                summary_sd=summary_sd, g2_decision=g2['decision'],
                g2_score=g2['score'] if math.isfinite(g2['score']) else None,
                g2_threshold=gate_config['threshold'])


class TeamHybrid:
    def __init__(self, runtime=DEFAULT_RUNTIME):
        self.runtime = Path(runtime)
        self.contract = load_contract(require_frozen=True)
        self.gate = json.loads(GATE_PATH.read_text())
        self.pools, self.pool_manifest = load_pools(self.contract, self.runtime / 'pools.npz')
        # A matching hash is required before reusing the frozen G2 threshold.
        if self.pool_manifest['sha256'] != self.gate['pool_sha256']:
            raise ValueError('Pool differs from frozen G2 sampling state; do not reuse its cutoff')
        self.references = load_references(self.contract)
        self.vocabulary = load_vocabulary(self.contract)
        self.summary = Summary(SUMMARY_PATH)
        self.archive_rows = self.contract['archive']['rows']
        meta_rows = self.summary.meta.get('rows', self.summary.meta.get('archive_rows'))
        if meta_rows is not None and int(meta_rows) != self.archive_rows:
            raise ValueError('Summary and generator refer to different archive sizes')

    def ask(self, query):
        validate(query)
        aggregate = query['aggregate']
        if aggregate not in ({'function': 'count', 'column': None},
                              {'function': 'sum', 'column': 'IN_BYTES'}):
            raise ValueError('Development integration supports COUNT(*) and SUM(IN_BYTES) only')
        started = time.perf_counter()
        est = pooled_estimate(query, self.pools, self.archive_rows)
        refs = reference_estimates(query, self.references, self.archive_rows)
        signal = signals(query, est, refs, self.vocabulary, self.contract, self.archive_rows)
        signal.update(estimate=est['estimate'], function=aggregate['function'])
        supported = fits(query)
        answer, sd = self.summary.answer(query, with_noise=True) if supported else (None, None)
        decision = combine(signal, self.gate, answer, sd, supported)
        return dict(query=query, **decision,
                    signals=dict(support=signal['support'], seed_disagreement=signal['d_seed']),
                    elapsed_ms=1000 * (time.perf_counter() - started),
                    policy_version=VERSION, privacy_guarantee_claimed=False,
                    scope='development serving smoke; no correctness label',
                    sampling='frozen generated pools reused; no fresh generation per query')


def prepare(runtime):
    """CPU-only fresh pool generation, in a new path outside the frozen release."""
    from guardtel.pools import build_pools
    runtime = Path(runtime)
    path = runtime / 'pools.npz'
    contract = load_contract(require_frozen=True)
    if not path.exists():
        print('Generating the original G2 pools on CPU; no model training.', flush=True)
        build_pools(contract, out=path)
    _, manifest = load_pools(contract, path)
    expected = json.loads(GATE_PATH.read_text())['pool_sha256']
    if manifest['sha256'] != expected:
        raise ValueError('Generated pool hash differs from the frozen G2 reference')
    return dict(pool_sha256=manifest['sha256'], matches_frozen_g2=True,
                generated_rows=contract['estimation']['pools'] * contract['estimation']['pool_rows'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--query', type=Path)
    parser.add_argument('--demo', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        print(json.dumps(prepare(args.runtime), indent=2))
    if args.query or args.demo:
        service = TeamHybrid(args.runtime)
        queries = (json.loads(args.query.read_text()),) if args.query else json.loads(
            (ROOT / 'app/team_demo_queries.json').read_text())['queries']
        results = [service.ask(query) for query in queries]
        print(json.dumps(results[0] if args.query else results, indent=2, allow_nan=False))
    if not (args.prepare or args.query or args.demo):
        parser.error('Choose --prepare, --demo or --query <public query JSON>')


if __name__ == '__main__':
    main()
